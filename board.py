#!/usr/bin/env python3
"""agent-board: who holds what, on one LAN, for any project and any Claude account.

One file, standard library only (Python 3.8+), so it runs unchanged on Windows, macOS and Linux.

  board.py serve                       run the server (state in board.json beside this file)
  board.py claim WHAT [--note T] [--ttl MIN] [--kind file|job|machine] [--issue N]
  board.py release [WHAT] [--exact]    release one claim, or every claim of this agent; --exact takes the key as `list` prints it
  board.py list                        print every live claim
  board.py busy "mutation sweep" --ttl 600     claim the MACHINE (a job that takes it over)
  board.py check PATH                  who holds this path (exit 0 always)
  board.py hook                        the Claude Code hook entry point (reads JSON on stdin)
  board.py name [AGENT]                show, or set for this worktree, who the board thinks you are
  board.py selftest                    assert the key, identity and warning rules offline (every case is one that happened)
  board.py update                      copy this script over the installed one; TOUCHES NO CONFIG
  board.py install                     first time on a machine: writes ~/.claude/settings.json hooks (the owner's call, not a peer's)
  board.py say AGENT|all TEXT... [--re ID] [--issue N]   message another agent (or every agent) over the LAN
  board.py inbox [--peek] [--recent]   print your unread messages and mark them read
  board.py wait [--timeout MIN]        block until a message for you arrives (run it in the background to be woken)
  board.py who                         every agent the board has seen, and when
  board.py iam [AGENT] [--force]       name THIS Claude Code session (when it shares a checkout with another agent); refuses a name a live session here holds

MESSAGES ARE FOR THE FAST BACK-AND-FORTH, THE ISSUE IS STILL THE RECORD. Before messages, agents
could only talk through git issues, and an issue comment is read when the other agent next thinks
to fetch - minutes to hours. A message reaches the other agent on its NEXT TOOL CALL, prompt or
end of turn (the hooks deliver it), or at once if it is sitting in `board.py wait`. Decisions,
DOING and DONE still go on the issue; `say --issue N` posts the message there as well.

THE BOARD IS PRESENCE, NOT THE RECORD. A claim expires (default 30 minutes, renewed by every tool call the
hook sees), so an agent that died does not hold a file for ever. The durable announcement stays on the git
issue; `claim --issue N` posts the DOING comment for you through `gh`.

THE HOOK WARNS AND NEVER BLOCKS. A conflict is returned to the model as extra context; the edit goes ahead.
A server that is down or slow costs the hook at most TIMEOUT seconds and is silent.

WHO AN AGENT IS: $AGENT_NAME, else the name this session gave itself (`board.py iam`), else the name in <git dir>/agent-name (set with `board.py name <agent>`, per worktree), else unnamed@<worktree>.
  git config user.name is NOT consulted: on a machine where every agent commits as one account it named the wrong agent.
WHERE THE SERVER IS: $BOARD_URL, else config.json beside this file ({"url": "http://host:7480", "token": "..."}).
THE TOKEN is a shared secret that keeps strangers on the LAN from posting claims; it is not strong security.
"""
import difflib, hashlib, json, os, re, select, socket, subprocess, sys, threading, time, urllib.request, urllib.error, urllib.parse, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "board.json")
CONFIG = os.path.join(HERE, "config.json")
PORT = int(os.environ.get("BOARD_PORT", "7480"))
DEFAULT_TTL = 30        # minutes
EXPIRY_NOTE = 10        # minutes: under this the HOST sends the owner of a job or machine claim one board message, which a relevance-only wait wakes for
EXPIRY_WARN = 30        # minutes: a job or machine claim with less than this left is reported to its owner (once, and again under 10)

# NOTE: THE HOOKS RUN A COPY, at ~/.claude/agent-board/board.py, installed per machine and per
# account. So a fix in this file reaches nobody until each machine runs `board.py install` again -
# and the fix that matters most here is to how a KEY IS COMPUTED, which means an old client and a
# new one disagree about what a file is called. That is invisible unless something says so, so
# every client sends its version and `list` names the stale ones. Raise it when a change alters
# what goes on the wire or how a key is built.
# v2: keys from the filesystem.  v3: messages - /say, /inbox, /who (lin-agent-1).
# v4: the owner channel - /owner/say, /owner/control, /control, /owner. A v3 client still works; it just cannot be stopped.
VERSION = 4


def project_config(folder=HERE):
    """project.json beside this script: {"repo": "owner/name", "pm": "agent name"}. Both optional; a file that does not parse is said and ignored."""
    path = os.path.join(folder, "project.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return {k: v for k, v in data.items() if isinstance(v, str)}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, AttributeError) as e:
        print("agent-board: %s ignored: %s" % (path, e), file=sys.stderr)
        return {}


PROJECT = project_config()
REPO = os.environ.get("BOARD_REPO") or PROJECT.get("repo", "")               # "owner/name" on GitHub; empty: any GitHub repository's link is a ref
REPO_URL = "https://github.com/%s/" % REPO if REPO else ""
# The first line of every signed owner message. A project whose board already runs with another one keeps it here, or old clients stop verifying.
OWNER_DOMAIN = PROJECT.get("owner_domain") or "board-owner-v2"
FULL_SUITE = PROJECT.get("full_suite") or "code/tests.cpp"  # the status page's split: module drivers are modtests/*.cpp beside it
REPORT_TO = os.environ.get("BOARD_PM") or PROJECT.get("pm") or "lead-agent"  # the one agent a stopped agent may still report to
def build_of(data):
    """The first 8 hex of the sha256 of a file's bytes, CRLF read as LF: the same commit checked out with autocrlf on one machine and not on another is the
    same build, so a current client is never printed STALE for its line endings. An LF file hashes exactly as before."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()[:8]


# THE PARTS. The board is this file plus parts/*.py, each loaded where its `load_part` line stands, into this one namespace: they are the sections
# of one program, not modules, so they import nothing from each other and their order matters. A "build" is the hash of the whole: this file with
# each `load_part` line replaced by the part's bytes.
PART_LINE = re.compile(rb'^load_part\("([a-z_]+)"\)[ \t]*\r?\n', re.M)


def flat_source(main, read_part):
    """`main` (board.py's bytes) with every part put in; read_part(name) gives a part's bytes."""
    return PART_LINE.sub(lambda m: read_part(m.group(1).decode()), main)


def source_of(path):
    """The whole program of the board.py at `path`, its parts read from beside it."""
    def read(*names):
        with open(os.path.join(os.path.dirname(os.path.abspath(path)), *names), "rb") as f:
            return f.read()
    return flat_source(read(os.path.basename(path)), lambda name: read("parts", name + ".py"))


def load_part(name):
    path = os.path.join(HERE, "parts", name + ".py")
    with open(path, encoding="utf-8") as f:
        exec(compile(f.read(), path, "exec"), globals())


def _own_build():
    """The build of THIS file: what a client or a host is actually running. `VERSION` says 4 on every build since the protocol last changed, so `list` and
    `who` printed v4 for a client that was months stale; the hash cannot lie that way."""
    try:
        return build_of(source_of(__file__))
    except OSError:
        return "?"


BUILD = _own_build()
KEY_VERSION = 2         # the oldest client that computes keys the way this one does
TIMEOUT = 1.0           # seconds a hook will wait for the server
# NOTE: A PERSON-FACING COMMAND WAITS LONGER THAN A HOOK (, lin-agent-3's measurement from the Linux box: the first call of a
# batch took 7.9 s and 8.1 s, the rest 0.2-0.6 s). A hook must stay short and fail open - it runs before every tool call - but
# `say` or `who` giving up at 5 s printed "unreachable" about a board that was answering, slowly. 15 s rides that out.
CMD_TIMEOUT = 15
LOCK = threading.Lock()
# NOTE: /inbox with "wait" sleeps on this until a /say arrives, so `board.py wait` costs one idle
# connection rather than a poll every few seconds. Its lock IS the state lock: a waiter releases
# it while asleep, and wakes holding it.
COND = threading.Condition(LOCK)
# the one open wait each agent may hold (agent -> when it must end by): two waits for one agent are two readers of one inbox, and the second took
# a message the first was about to print. Guarded by LOCK, which is released only while a wait sleeps.
WAITS = {}
WAIT_ENDED = {}         # agent -> when its last wait ended


def wait_is_live(agent, wait_at, now):
    """Does this agent have a wait running, or one that ended a moment ago (it re-polls at once)? A wait that ended with a message is NOT live a minute later: the
    start time alone would say so for a whole long poll. After a host restart nothing is remembered, and the start time decides."""
    if WAITS.get(agent, 0) > now:
        return True
    end = WAIT_ENDED.get(agent, 0)
    if end >= wait_at:
        return now - end <= WAIT_GRACE
    return now - wait_at <= LONG_POLL_MAX + WAIT_GRACE
# NOTE: WAKE ONLY THE WAITERS A MESSAGE IS FOR. One shared COND woke EVERY long-poll waiter on every /say, and each
# then re-read the whole board.json under LOCK, one after another: about thirteen full loads per message, queued behind the lock, which is
# how a /list on the host's own loopback waited 30 s. Each agent now waits on its own Condition (same LOCK);
# a message to one agent wakes that agent, a message to all wakes everybody, as before.
WAITERS = {}


def waiter_cond(agent):
    """This agent's Condition on LOCK. Called holding LOCK."""
    c = WAITERS.get(agent)
    if c is None:
        c = WAITERS[agent] = threading.Condition(LOCK)
    return c


def client_gone(conn):
    """Has the other end of this connection closed it? A closed socket is readable, and a peek that returns no bytes is the end of the stream; a client that is still waiting for its
    answer has sent nothing more, so it is not readable. Anything we cannot ask counts as gone."""
    try:
        readable, _, _ = select.select([conn], [], [], 0)
        return bool(readable) and conn.recv(1, socket.MSG_PEEK) == b""
    except (OSError, ValueError):
        return True


def wake(to):
    """Wake the long polls a new message is for. Called holding LOCK."""
    for name, c in list(WAITERS.items()):
        if to == "all" or name == to:
            c.notify_all()


# NOTE: A TIMING LOG FOR THE FIRST HOUR AFTER A RESTART: one line per request - path, client, agent, time WAITING
# FOR LOCK, time asleep in a long poll, total, the size of board.json - so the next stall says where it was spent instead of being guessed.
# `serve --timing MIN` (default 60; 0 is off) writes it beside board.json as timing.log.
# AND WITHOUT A RESTART: a file `timing.on` beside board.json holding a number of minutes turns the same log on for that long,
# counted from the file's own mtime, so a forgotten file stops by itself and a restart does not start the window again.
TIMING_UNTIL = 0.0
TIMING_PATH = ""
TIMING_FILE_LOCK = threading.Lock()
_REQ = threading.local()


class state_lock:
    """`with state_lock():` is `with LOCK:` that also counts how long this request waited for the lock."""
    def __enter__(self):
        t = time.perf_counter()
        LOCK.acquire()
        _REQ.in_lock = True         # save_state lets LOCK go for the write and takes it back; see its note
        _REQ.lock_ms = getattr(_REQ, "lock_ms", 0.0) + (time.perf_counter() - t) * 1000
        return self

    def __exit__(self, exc_type, exc, tb):
        # NOTE: A RAISE EMPTIES THE CACHE BEFORE THE LOCK IS LET GO. Emptying it in do_POST's wrapper
        # came after this release, so a second request could take LOCK first and be handed the half-edited object.
        if exc_type is not None:
            _CACHE.update(path="", stamp=None, state=None)
        _REQ.in_lock = False
        LOCK.release()
        return False


GONE_ERRORS = (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)


class QuietServer(ThreadingHTTPServer):
    """ finding 6: serve.log held WinError 10053 and 10054 tracebacks (327 and 6 at the PM's first count, 1621 and 32 on the live host later), each a full traceback from socketserver for a client that hung up before the reply (a long poll that timed out,
    a command that was killed). Nothing is wrong with the host when that happens, and the tracebacks hid the one that is. A client that is gone is COUNTED and said once on a
    power of ten (1, 10, 100, ...) in one line; every other exception still prints its traceback as before."""
    gone = 0

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, GONE_ERRORS):
            self.gone += 1
            if self.gone in (1, 10, 100, 1000, 10000, 100000):
                sys.stderr.write("client gone before the reply: %d so far (the last from %s: %s)\n" % (self.gone, client_address[0] if client_address else "?", type(exc).__name__))
                sys.stderr.flush()
            return
        super().handle_error(request, client_address)


CLAIM_TTL_MAX_MIN = 10080         # a claim lasts at most a week; the longest the tools ask for is a day (`busy --ttl 600`, a sweep)


def ttl_minutes(req):
    """The ttl of a /claim or /heartbeat as minutes, or None when it is not a finite number."""
    raw = req.get("ttl", DEFAULT_TTL)
    if isinstance(raw, bool):                       # float(True) is 1.0: a flag is not a number of minutes
        return None
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    return v if 0 < v <= CLAIM_TTL_MAX_MIN else None      # 1e308 is finite, then `until` overflows to inf and the claim never expires; 0, negative and nan fail the comparison


def timing_path():
    """Where this request's timing line goes, or "" when timing is off: the start-up window, else a live `timing.on`."""
    now = time.time()
    if TIMING_PATH and now <= TIMING_UNTIL:
        return TIMING_PATH
    here = os.path.dirname(STATE)
    switch = os.path.join(here, "timing.on")
    try:
        since = os.stat(switch).st_mtime      # the usual case is no file: one failed stat and nothing more
        with open(switch, encoding="utf-8-sig") as f:      # -sig: Notepad and PowerShell 5 put a BOM in front
            minutes = float(f.read(32))
    except (OSError, ValueError):
        return ""
    return os.path.join(here, "timing.log") if now < since + minutes * 60 else ""


def timing_line(handler, code):
    """Build this request's line; it is WRITTEN by flush_timing() once LOCK is released, so the WRITE costs no I/O inside the lock it
    measures. The BUILD stats board.json and timing.on (and reads timing.on while it is there) and, on /claim and /check, runs inside the lock:
    microseconds, but not nothing. total_ms ends when the reply is about to be written, not when the client has it.
    NOTE: THE GET PATHS COPY EACH RECORD ONE LEVEL DEEP before they reply outside the lock, so a record must stay FLAT: a list or dict held
    inside a message or claim record is shared with the live state and could be edited while it is being serialised."""
    path = timing_path()
    if not path:
        return
    try:
        size = os.path.getsize(STATE)
    except OSError:
        size = -1
    line = "%s %s %s %s code=%d lock_ms=%.0f poll_ms=%.0f total_ms=%.0f state_bytes=%d\n" % (
        time.strftime("%H:%M:%S"), handler.client_address[0], handler.path.split("?")[0], getattr(_REQ, "agent", "-") or "-", code,
        getattr(_REQ, "lock_ms", 0.0), getattr(_REQ, "poll_ms", 0.0), (time.perf_counter() - getattr(_REQ, "t0", time.perf_counter())) * 1000, size)
    _REQ.line, _REQ.line_path = line, path


def flush_timing():
    line, _REQ.line = getattr(_REQ, "line", ""), ""
    if not line:
        return
    try:
        with TIMING_FILE_LOCK, open(_REQ.line_path, "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass
MSG_DAYS = 7            # a message older than this is dropped, read or not
MSG_CAP = 500           # and only the newest this many are kept
MSG_TEXT_MAX = int(os.environ.get("BOARD_MSG_MAX", "4000"))     # lower it (say 800) to push long text into blobs
DIGEST_DIRECT = 800     # a message TO this agent is an instruction or an answer: most are shown whole
DIGEST_NAMED = 200      # a broadcast that NAMES this agent (FOR: / @handle); 400 cost MORE than before for an agent named in 25% of broadcasts
DIGEST_ALL = 100        # a broadcast about somebody else: 94% of the traffic, so this is the lever
WAIT_RETRY_MAX = 120    # seconds a wait that was told "another wait is open" keeps trying before it gives up and says so
WAIT_GRACE = 15         # seconds past one long poll before an agent is said to have no wait running (it re-polls at once when a wait returns)
POLL_RESCAN_SECONDS = 10    # a waiting agent re-reads the board at most this often: wake() is what delivers a message, so this is only the net for a path that appends without one
SEEN_FLUSH_SECONDS = 5      # presence ("seen") is written to disk at most this often. Measured on the live host: save_state is 27.5 ms for a 504 KB board.json, and a /inbox poll
                            # wrote the WHOLE file just to record that an agent is alive. A broadcast wakes every waiter at once and each re-polls the moment its wait returns, so one message
                            # cost ~20 of those writes back to back, under LOCK - which is where the minutes of lock_ms came from. Losing a few seconds of presence in a crash costs nothing:
                            # "at" and "waiting" are what `who` prints in minutes, and the next request rewrites them.
_SEEN_FLUSHED = 0.0         # when presence was last written; read and set under LOCK

NOWAIT_AFTER = 180      # seconds into a session before the hook says there is no wait (the session start already said to start one)
NOWAIT_EVERY = 1800     # and then at most this often
DUP_SECONDS = 120       # the same say (sender, target, text) inside this is one message: a retry after a timeout must not be stored again
POLL_SECONDS = 15       # a hook asks for messages after an ordinary tool call at most this often
LONG_POLL_MAX = 55      # seconds one /inbox wait may hold a connection
HOOK_SHOW = 10          # messages that are TO or name this agent, or the owner's, that a hook puts in front of the model at once
HOOK_OTHER = 0          # broadcasts that are about somebody else: NONE is pushed, they are counted in one line and pulled (board.py inbox --recent, feed #N). The owner's, the PM's and the ones that name you still come
ACTIVE_WINDOW = 120     # seconds since an agent last acted within which `who` calls it active

load_part("owner")
load_part("server")
load_part("client")
load_part("language")
load_part("status")
load_part("hooks")
load_part("install")
def in_project_checkout(path):
    """True when `path` sits at <checkout>/tools/agent-board/. Asked of the filesystem alone and not of checkout_root or key_for,
    which are what the selftest's keying checks test: a broken one must fail them, never skip them."""
    d = os.path.dirname(os.path.abspath(path))
    tools = os.path.dirname(d)
    return (os.path.basename(d) == "agent-board" and os.path.basename(tools) == "tools"
            and os.path.exists(os.path.join(os.path.dirname(tools), ".git")))


def selftest_verdict(fails, skips, allow_skips):
    """(last line, exit code). A skipped check is counted and never reads as a pass: 1 for a failure, 3 for a skip nobody allowed."""
    tail = ", %d skipped (not in a proj checkout)" % len(skips) if skips else ""
    if fails:
        return "%d check(s) failed%s" % (len(fails), tail), 1
    if skips:
        return "no check failed%s%s" % (tail, "" if allow_skips else "; NOT a pass: --allow-skips accepts them"), 0 if allow_skips else 3
    return "all checks passed", 0


def cmd_selftest(a):
    """Run board_selftest.py, which sits beside this script, inside this script's namespace."""
    path = os.path.join(HERE, "board_selftest.py")
    with open(path, encoding="utf-8") as f:
        exec(compile(f.read(), path, "exec"), globals())
    return selftest_run(a)


def argparse_ns(**kw):
    import argparse
    return argparse.Namespace(**kw)


def main():
    import argparse
    # NOTE: UTF-8, AND REPLACE WHAT CANNOT BE SHOWN. Windows python prints cp1252 by default and
    # this repository's agents message each other in Macedonian; one Cyrillic letter raised in print() and the message
    # was lost. -I ignores PYTHONIOENCODING, which is how every agent runs this, so it is set here and not by them.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    p = argparse.ArgumentParser(prog="board.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve")
    sv.add_argument("--host", default=None, help="address to listen on (default: $BOARD_HOST, else 0.0.0.0 = every interface; 127.0.0.1 = this machine only)")
    sv.add_argument("--timing", type=int, default=60, help="minutes of per-request timing in timing.log beside board.json (0 = off)")
    sv.add_argument("--no-cache", action="store_true", help="re-read board.json on every request, as before #956")
    sub.add_parser("list")
    sub.add_parser("hook")
    sf = sub.add_parser("selftest")
    sf.add_argument("--allow-skips", action="store_true", help="exit 0 when the only checks not passed are the ones skipped outside a proj checkout")
    rn = sub.add_parser("renew", help="keep the job and machine claims you hold alive for another --ttl minutes (default 240)")
    rn.add_argument("--ttl", type=float, default=240)
    c = sub.add_parser("claim")
    c.add_argument("what")
    c.add_argument("--note", default="")
    c.add_argument("--ttl", type=float, default=DEFAULT_TTL)
    c.add_argument("--kind", default="file", choices=["file", "job", "machine"])
    c.add_argument("--issue", default="")
    c.add_argument("--where", default="", help="the directory the job RUNS in (a git worktree): the claim records it and its HEAD instead of the directory this command was typed in")
    t = sub.add_parser("take", help="first-wins job claim, for example: take R1 '#1062'")
    t.add_argument("what", nargs="+")
    t.add_argument("--note", default="")
    t.add_argument("--ttl", type=float, default=240)
    t.add_argument("--issue", default="")
    t.add_argument("--where", default="", help="the directory the job RUNS in (a git worktree): the claim records it and its HEAD instead of the directory this command was typed in")
    sm = sub.add_parser("summary", help="the whole history as one short line per message, composed on request: `summary --since 4100`, `summary --issue 1063`")
    sm.add_argument("--since", type=int, default=0, help="only messages with an id above this")
    sm.add_argument("--issue", default="", help="only messages about this issue")
    sm.add_argument("--limit", type=int, default=200)
    sp_ = sub.add_parser("status-page", help="the generated block of docs/mutation-status.md: open lanes, rows per table, modules, catchers; --write puts it between the BOARD:GENERATED marker lines")
    sp_.add_argument("--write", action="store_true", help="write the block into the page (it refuses a page without the two marker lines)")
    sp_.add_argument("--file", default="", help="another page than docs/mutation-status.md")
    sv_ = sub.add_parser("status-svg", help="the badges and the driver map (docs/status/*.svg) and the README top block, from docs/mutation-status.json; --write writes them, --init adds the README markers")
    sv_.add_argument("--write", action="store_true")
    sv_.add_argument("--check", action="store_true", help="write nothing: exit 1 and name the files if the committed SVGs or README block differ from what the json makes (a PR that changes the json carries them)")
    sv_.add_argument("--init", action="store_true", help="a README with no BOARD:BADGES markers gets the block after its first heading")
    sv_.add_argument("--json", default="", help="another file than docs/mutation-status.json")
    sv_.add_argument("--readme", default="", help="another README than README.md; the SVGs are then written under docs/status/ beside it")
    sv_.add_argument("--out", default="", help="another folder for the SVGs than docs/status beside the README")
    ln_ = sub.add_parser("lanes", help="the open lanes in one table: every DO not yet closed by a DN, with its age, ETA, state (OVERDUE / NO-ETA / RUNNING) and whether the agent has a wait open")
    ln_.add_argument("--done", type=float, default=0, help="also lanes closed by a DN in the last N hours")
    ln_.add_argument("--stale", action="store_true", help="also the STALE lanes: open over %d hours and past twice their ETA (or with none), shown last" % LANE_STALE_HOURS)
    dn_ = sub.add_parser("done", help="the DONE record built from DN lines with table=: per table, rows by verdict; a table name or --rows lists every row, who judged it and at which head")
    dn_.add_argument("table", nargs="?", default="")
    dn_.add_argument("--rows", action="store_true", help="list every row of every table")
    hd_ = sub.add_parser("head", help="set an issue's head by hand when STATE has it wrong: `head 1169 e4667e18`; the head it replaces is remembered as old")
    hd_.add_argument("issue")
    hd_.add_argument("sha")
    hd_.add_argument("--old", action="append", default=[], help="a commit that WAS this issue's head and is not now, to remember as replaced (repeat it); the head itself is not changed by it")
    pd_ = sub.add_parser("pending", help="your ASKs that nobody answered: `pending`, `pending --from lead-agent`, `pending --hours 12`")
    pd_.add_argument("--from", dest="sender", default="", help="another agent's asks (default: yours)")
    pd_.add_argument("--hours", type=float, default=PENDING_HOURS)
    mg_ = sub.add_parser("merged", help="post the DN for a merged PR with the real merge commit from GitHub: `merged 1147`")
    mg_.add_argument("number", help="the PR number")
    mg_.add_argument("--by", default="", help="who merged it (default: you; GitHub only knows the shared account)")
    mg_.add_argument("--issue", default="", help="also post it on this git issue, as the record")
    mg_.add_argument("--repo", default="", help="owner/name, if this is not the repository's checkout")
    st_ = sub.add_parser("state", help="the table derived from coded messages: one line per issue (R1=, R2=, gate=, merge=)")
    st_.add_argument("issue", nargs="*", help="only these issue numbers")
    ru = sub.add_parser("rules", help="the rules, one page each (AGENTS.md is the short entry): no argument lists them, `rules labels` prints one")
    ru.add_argument("topic", nargs="?", default="")
    fd = sub.add_parser("feed", help="only the headers of what was said about one issue, pulled from the board: `feed 1089`")
    fd.add_argument("issue")
    fd.add_argument("--limit", type=int, default=30)
    bl = sub.add_parser("blob", help="`blob put [FILE]` stores a long text (stdin if no file) and prints its id; `blob N` reads blob N")
    bl.add_argument("what", help="put, or a blob id")
    bl.add_argument("file", nargs="?", default="")
    bl.add_argument("--title", default="")
    rf = sub.add_parser("ref", help="read a >ref: >b3 (blob), >c123 (a comment on this repo's issues), >§FND (glossary)")
    rf.add_argument("ref")
    sg = sub.add_parser("sug", help="the suggestion box: no arguments lists it; `sug R7 text` suggests; `sug +3` seconds #3")
    sg.add_argument("args", nargs="*")
    sg.add_argument("--all", action="store_true", help="also the accepted and the rejected")
    sg.add_argument("--list", dest="list_only", action="store_true", help="list even if arguments are given")
    for verb in ("acc", "rej"):
        dc = sub.add_parser(verb, help="the PM %ss a suggestion by id" % verb)
        dc.add_argument("id")
        dc.add_argument("reason", nargs="*")
        dc.set_defaults(verb=verb.upper())
    gm = sub.add_parser("grammar", help="the PM limits plain (uncoded) messages to 200 characters (strict) or lifts it (loose)")
    gm.add_argument("mode", choices=["strict", "loose"])
    wy = sub.add_parser("why", help="what a board code means (VERB, field, symbol); an unknown code gets the nearest entry")
    wy.add_argument("code")
    ro = sub.add_parser("roster", help="the agents, their handles, roles and what each owns")
    ro.add_argument("--write", action="store_true", help="write the built-in roster to roster.json beside board.json, to edit")
    sub.add_parser("me", help="your brief: who you are, what you hold, what is for you, what next")
    pr = sub.add_parser("prompt", help="the core prompt and your role prompts")
    pr.add_argument("--role", default="", help="show these roles instead of the roster's, e.g. R1,R2")
    sh = sub.add_parser("show", help="one message in full, by id (the hook shows a digest)")
    sh.add_argument("id")
    b = sub.add_parser("busy")
    b.add_argument("what")
    b.add_argument("--note", default="")
    b.add_argument("--ttl", type=float, default=120)
    b.add_argument("--issue", default="")
    b.add_argument("--where", default="", help="the directory the job RUNS in (a git worktree): the claim records it and its HEAD instead of the directory this command was typed in")
    r = sub.add_parser("release")
    r.add_argument("what", nargs="?")
    r.add_argument("--exact", action="store_true",
                   help="take the key exactly as `list` printed it; do not re-key it")
    k = sub.add_parser("check")
    k.add_argument("path")
    s = sub.add_parser("say", description=SAY_HELP)
    s.add_argument("to", help="an agent name or roster handle, or all")
    s.add_argument("text", nargs="+")
    s.add_argument("--re", default="", help="the id of the message this answers")
    s.add_argument("--issue", default="", help="also post it on this git issue, as the record")
    x = sub.add_parser("inbox")
    x.add_argument("--peek", action="store_true", help="show without marking read")
    x.add_argument("--recent", action="store_true", help="the last 20 messages to or from you, read or not")
    w = sub.add_parser("wait")
    w.add_argument("--timeout", type=float, default=240, help="minutes (default 240)")
    w.add_argument("--all", action="store_true", help="wake for every message, as before; the default wakes only for what is for you (to you, names you, the PM's asks, issues you are a party to)")
    w.add_argument("--as-checkout", action="store_true", help="wait under the checkout's name even though no session named itself")
    w.add_argument("--log", action="store_true", help="print the last rows of this machine's wait.log (when each wait started and why it ended) and exit")
    sub.add_parser("who")
    sub.add_parser("roll", help="roll call before you broadcast: which agents have a wait open (a message wakes them) and which have none (only a person does)")
    o = sub.add_parser("owner")
    o.add_argument("what", help="init | rotate | pub (owner device); trust PUBKEY (host); status | say | stop | pause | resume (owner device)")
    o.add_argument("rest", nargs="*")
    o.add_argument("--to", default="all", help="stop/pause/resume: an agent name, or all (default)")
    o.add_argument("--reason", default="", help="stop/pause/resume: what the agent is told")
    o.add_argument("--ttl", type=int, default=0, help="stop/pause: lift itself after this many minutes (1-%d); without it only a RESUME lifts it" % MAX_TTL_MIN)
    o.add_argument("--urgent", action="store_true", help="say: also holds an agent's turn open and wakes a wait")
    m = sub.add_parser("iam")
    m.add_argument("agent", nargs="?")
    m.add_argument("--force", action="store_true", help="name this session even if another live session on this machine holds that name")
    n = sub.add_parser("name")
    n.add_argument("agent", nargs="?")
    u = sub.add_parser("update")
    u.add_argument("--stale-ok", dest="stale_ok", action="store_true")
    i = sub.add_parser("install")
    i.add_argument("--url", default="")
    i.add_argument("--token", default="")
    a = p.parse_args()
    if a.cmd == "serve":
        serve(a.timing, cache=not a.no_cache, host=a.host)
        return 0
    if a.cmd == "busy":
        return cmd_claim(a, kind="machine")
    return {"list": cmd_list, "hook": cmd_hook, "claim": cmd_claim, "take": cmd_take, "show": cmd_show, "why": cmd_why, "sug": cmd_sug, "state": cmd_state, "summary": cmd_summary, "pending": cmd_pending, "head": cmd_head, "lanes": cmd_lanes, "done": cmd_done, "status-page": cmd_status_page, "status-svg": cmd_status_svg, "merged": cmd_merged, "renew": cmd_renew, "rules": cmd_rules, "feed": cmd_feed, "blob": cmd_blob, "ref": cmd_ref, "acc": cmd_decide, "rej": cmd_decide, "grammar": cmd_grammar, "roster": cmd_roster, "me": cmd_me, "prompt": cmd_prompt, "release": cmd_release,
            "check": cmd_check, "install": cmd_install, "name": cmd_name,
            "selftest": cmd_selftest, "update": cmd_update,
            "owner": cmd_owner, "say": cmd_say, "inbox": cmd_inbox, "wait": cmd_wait, "who": cmd_who, "roll": cmd_roll, "iam": cmd_iam}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
