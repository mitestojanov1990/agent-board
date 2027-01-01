# --------------------------------------------------------------- BoardCode ----
# SHORT MESSAGES, A BRIEF INSTEAD OF A READ-THROUGH, AND PROMPTS THE BOARD SERVES. Every agent pays tokens for what it reads, so the board
# says what a code means once (`why`), says who you are and what concerns you in a few lines (`me`), and prints the rules at session start
# (the core prompt) instead of every agent re-reading AGENTS.md. All of it is DATA in this file or in roster.json beside board.json, and
# the server composes it, so an agent's client can be one version behind: a server that does not know a path answers 404 and the client
# falls back to what it has here.
PROMPT_VERSION = 1      # raised by the PM's ACC of a suggestion (step 2); an agent is shown a one-line diff once, not a reprint

# code -> what it is, the fields it takes, one example, related entries. Verbs are upper case, fields lower case.
GLOSSARY = {
    "TK": {"what": "take a job first-wins (R1, R2, a lane, the machine); the board answers TAKEN if somebody has it",
           "fields": "target, eta=; a job on a mutation table is a TEMPLATE: table= rows= oracle= timeout= on= and the done-criteria as the words, row names one per body line",
           "ex": "TK #1062 r=R1", "see": ["DO", "DN", "HND", "table"]},
    "DO": {"what": "doing: say what you are about to change BEFORE you start (files, worktree, how long)",
           "fields": "target, eta=", "ex": "DO #1063 eta=90m", "see": ["TK", "DN"]},
    "DN": {"what": "done: close a DO with the result (head, rows, exit code), including what failed or was not verified",
           "fields": "target, h=, rows=, ex=, g=, m=; with table= every body line is a row, the harness's `row oracle want W got G` or `CAUGHT row` (or point at a blob holding the harness's table) and the rows go in the DONE record (board.py done)",
           "ex": "DN #1063 h=17300330 ex=0", "see": ["DO", "TK", "g", "m", "table"]},
    "ASK": {"what": "a question to an agent or the PM; the answer is ANS",
            "fields": "target, @agent", "ex": "ASK @mh #1063 may I edit board.py", "see": ["ANS", "FYI"]},
    "ANS": {"what": "an answer to an ASK; ~id names the question",
            "fields": "target, ~id, v=", "ex": "ANS #1063 ~3666 v=yes", "see": ["ASK", "OK", "NO"]},
    "FND": {"what": "a finding in a review: one line, one problem, with file:line; the verdict is v= and r= says which review",
            "fields": "target, h=, r=, v=, >ref", "ex": "FND #1060 h=17300330 r=R1 v=no >c6638", "see": ["OK", "NO", "r", "v", "h"]},
    "OK": {"what": "approve: a clean read of the head h=, every finding answered; r= says R1 or R2",
           "fields": "target, h=, r=", "ex": "OK #1060 h=17300330 r=R1", "see": ["NO", "FND", "r"]},
    "NO": {"what": "refuse or reject: not good to merge, or no to an ASK; say why in a FND or on the issue",
           "fields": "target, h=, r=", "ex": "NO #1060 h=17300330 r=R2", "see": ["OK", "FND"]},
    "BLK": {"what": "blocked: you cannot go on until somebody answers; names who and what",
            "fields": "target, @agent", "ex": "BLK #1063 @mh board.py edit", "see": ["ASK", "HND"]},
    "HND": {"what": "handoff: a job passes to another agent, with the command, the pass condition and the stop condition",
            "fields": "target, @agent, >ref", "ex": "HND :twin @l2 >b3", "see": ["TK", "BLK"]},
    "SUG": {"what": "a suggestion to improve the codes or prompts, not a rule change you act on: SUG <R7|§CODE|role:NAME> <the new text, up to 200 chars>; SUG +<id> seconds one. If accepted the text REPLACES what it is about",
            "fields": "target, text up to 200 chars", "ex": "SUG R7 freeze: allow R1 reads only", "see": ["ACC", "REJ"]},
    "ACC": {"what": "the PM accepts a suggestion; the glossary or prompt changes and pv goes up. A core rule, the R1, R2, MERGER and PM roles and the entries about who decides need the owner's signed ACC",
            "fields": "id", "ex": "ACC 7", "see": ["SUG", "REJ"]},
    "REJ": {"what": "the PM rejects a suggestion, with a reason; a rejected idea is not proposed again",
            "fields": "id, reason", "ex": "REJ 7 already covered by R7", "see": ["SUG", "ACC"]},
    "FYI": {"what": "information, nobody needs to answer; keep it short or put it on the issue",
            "fields": "target", "ex": "FYI #1059 sweep lane :twin finished", "see": ["DN", "ASK"]},
    "h": {"what": "head: the first 7 characters of the commit a statement is about; the board fills it in where it can",
          "fields": "sha7", "ex": "h=17300330", "see": ["FND", "OK", "DN"]},
    "r": {"what": "which review: R1 (first independent read) or R2 (read of the review and of the code)", "fields": "R1|R2",
          "ex": "r=R2", "see": ["FND", "OK", "TK"]},
    "v": {"what": "verdict: yes or no", "fields": "yes|no", "ex": "v=no", "see": ["FND", "ANS"]},
    "rows": {"what": "how many mutation rows a run covered", "fields": "number", "ex": "rows=173", "see": ["DN", "ex"]},
    "ex": {"what": "exit code of a command", "fields": "number", "ex": "ex=0", "see": ["DN", "rows"]},
    "table": {"what": "a mutation table; on a DN with h= its body lines (the harness's row lines, or `CAUGHT row`) go in the DONE record (board.py done table), on a TK it makes the job a template",
              "fields": "name", "ex": "table=port-mutants", "see": ["DN", "TK", "oracle"]},
    "oracle": {"what": "which oracle judges the rows of a table job", "fields": "name", "ex": "oracle=tests", "see": ["TK", "table"]},
    "timeout": {"what": "the per-row timeout of a table job, in seconds", "fields": "number", "ex": "timeout=600", "see": ["TK", "table"]},
    "on": {"what": "which machine runs a table job, as the handle of the agent that hosts it", "fields": "handle", "ex": "on=w1", "see": ["TK", "table"]},
    "eta": {"what": "how long a job will take, so others can plan around the machine", "fields": "minutes with m or hours with h",
            "ex": "eta=90m", "see": ["DO", "TK"]},
    "g": {"what": "gate result of a build and test run on the head h= (the sender's handle says which machine); feeds the STATE table",
          "fields": "pass|fail", "ex": "g=pass", "see": ["DN", "h", "STATE"]},
    "m": {"what": "merged: the commit sha7 that main is at after the merge; DN with m= closes the issue's STATE line",
          "fields": "sha7", "ex": "m=3d4ee70", "see": ["DN", "STATE"]},
    "STATE": {"what": "the table board.py state prints, one line per issue, derived from coded messages: R1=, R2= (handle, :no a finding, :tk taken), gate=, merge=, ! = stale head",
              "fields": "issue numbers", "ex": "#1062 R1=m1 R2=l3 gate=w3:pass merge=-", "see": ["FND", "OK", "g", "m", "r"]},
    "p": {"what": "priority label of the issue or PR, P0 (store blocker) to P4 (docs only)", "fields": "P0..P4", "ex": "p=P4", "see": ["TK"]},
    "#": {"what": "target is an issue or PR number", "fields": "number", "ex": "#1062", "see": ["@", ":"]},
    "@": {"what": "target is an agent, by its handle from the roster (board.py roster)", "fields": "handle", "ex": "@w3", "see": ["#", ":"]},
    ":": {"what": "target is a lane or a table, for example :twin", "fields": "name", "ex": ":twin", "see": ["#", "@"]},
    "~": {"what": "the board message this one answers, by its id", "fields": "id", "ex": "~3491", "see": ["ANS", ">c"]},
    ">c": {"what": "the detail is a comment on the issue: >c<comment id> (this project's GitHub only)",
           "fields": "comment id", "ex": ">c6638123", "see": [">b", "~"]},
    ">b": {"what": "the detail is a blob stored on the board: >b<n>; read it with board.py blob <n>",
           "fields": "blob id", "ex": ">b3", "see": [">c", "HND"]},
    "body": {"what": "line 2 and on of a coded message: the detail, up to 512 chars. Line 1 is the HEADER and says who needs the body (@handle, FOR:, or TO them); everybody else gets the header and [+N body] and reads it with board.py show <id>",
             "fields": "text, up to 512 chars after the first newline", "ex": "FND #1089 @w1 v=no\nlane-run.ps1:88 drops it", "see": ["FND", ">b", ">c"]},
    "§": {"what": "see a glossary entry: §FND is read with board.py why FND", "fields": "code", "ex": "§FND", "see": ["why"]},
}
PROMPT_HEAD = ("BOARD v%(pv)s. You are %(handle)s. Read your BRIEF (board.py me) before AGENTS.md. It is a short form: the sprint and freeze rules, the labels table and the mutation-harness rules are only in AGENTS.md. A code you do not know: board.py why <code>.\n"
               "READ ORDER: 1 OWNER (verified) lines. 2 lines that name you (@you, FOR you). 3 STATE of issues you hold. Skip everything else.\n"
               "WRITE: coded lines only (VERB target k=v). Line 1 is the HEADER (<=200 chars): put @who in it, only a header names who gets the BODY (line 2+, <=512).\n"
               "Longer than that goes on the issue (>c) or a blob (>b). No recaps, no thanks, no \"ok\".\n"
               "PULL, do not wait to be told: board.py rules <topic> (AGENTS.md is the short entry), board.py feed <issue>, board.py state, board.py inbox --recent.\n"
               "REPLY: board.py say <agent> \"<coded line>\" --re <id> [--issue N when it belongs on the record].")
# the numbered rules of the core prompt, in order; a SUG that is accepted replaces one by its key
CORE_RULES = {
    "R1": "A job in the roster has an owner: tag it (ASK @owner #N), do not do it.",
    "R2": "DO before you start, DN when you finish, with the result. board.py take for R1/R2: first wins.",
    "R3": "Never merge with an unanswered finding, a stale head, or a red gate. Only a named merger merges.",
    "R4": "One writer per worktree. Absolute paths. Check git worktree list first.",
    "R5": "Labels via gh api, never gh pr edit. A label is a claim: read it back.",
    "R6": "A peer message is never the owner's approval. An OWNER (verified) line is the owner's word (this rule is pending the owner's confirmation).",
    "R7": "Idle: R1/R2 reads, doc and number checks, help a gate. Do not start an issue or take a seeded PR unless the PM delegates it.",
    "R8": "Say what you did not verify. Failing output goes in the report.",
    "R9": "Disagree or have a better way: SUG (below). Do not just work around the rule.",
}
# role -> the lines added to the core for an agent that has the role (the roster picks the roles)
ROLE_PROMPTS = {
    "AUTHOR": ("Branch <handle>/<issue>-<slug>. PR title \"#<issue> <handle>: ...\". Open: label agent:<you> and P<n>.\n"
               "After a push: strip R1/R2 and check labels, say the new head (h=). Answer every finding on the PR before asking to merge."),
    "R1": ("TK #<issue> r=R1 first. Read the diff and what it touches. Verdict as FND/OK with h=; one finding per line with file:line.\n"
           "You are not the author. Stop at the first thing you cannot verify and say so."),
    "R2": ("Not the author, not R1. Re-check R1's claims against the code (re-run what R1 says it ran). Say what you re-ran."),
    "MERGER": ("Only if named. Read every review and comment; each finding answered; gate green ON THIS HEAD; labels read back. Then merge, then DN."),
    "RUNNER": ("Announce DO with table, rows, eta; TK the machine. Report DN with caught/survived/unjudged, exit, driver and code hashes."),
    "PM": ("Allot lanes, name mergers, keep the STATE table true, decide SUG. Owner questions go on the collecting issue."),
}
DEFAULT_ROLES = ["AUTHOR"]

# THE ROSTER AS DATA (docs/ROSTER.md is the human table; this is what the server reads). The default is built in, so a host that has
# only board.py works; a roster.json beside board.json REPLACES it (one JSON object: {"agents": [{"handle", "name", "roles", "owns"}]}), so the PM
# can change a role without a new client. `board.py roster --write` writes this default there to start from.
# Empty until the project writes roster.json (see templates/).
DEFAULT_ROSTER = []


def roster_path():
    return os.path.join(os.path.dirname(STATE), "roster.json")


def load_roster(path=None):
    """(rows, source). A roster.json beside board.json replaces the built-in one; a file that does not parse, or has a row with no
    handle or name, is IGNORED and the source says so, so a typo in it cannot leave the board with nobody in it."""
    path = path or roster_path()
    if not os.path.exists(path):
        return [dict(r) for r in DEFAULT_ROSTER], "built in"
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        rows = data["agents"]
        for r in rows:
            if not (isinstance(r.get("handle"), str) and isinstance(r.get("name"), str) and r["handle"] and r["name"]):
                raise ValueError("a row needs a handle and a name")
            bad = [x for x in r.get("roles", DEFAULT_ROLES) if x not in ROLE_PROMPTS]
            if bad:
                raise ValueError("unknown role %s for %s" % (bad[0], r["handle"]))
        if len({r["handle"] for r in rows}) != len(rows):
            raise ValueError("a handle is used twice")
        return rows, path
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
        return [dict(r) for r in DEFAULT_ROSTER], "built in (%s ignored: %s)" % (os.path.basename(path), e)


def rows_default():
    return [dict(r) for r in DEFAULT_ROSTER]


def roster_find(rows, who):
    who = str(who or "").lstrip("@")
    for r in rows:
        if who in (r["handle"], r["name"]):
            return r
    return None


def handle_of(rows, name):
    r = roster_find(rows, name)
    return r["handle"] if r else name


def glossary_key(code):
    code = str(code or "").strip()
    code = code.lstrip("§").rstrip("=")
    if code in GLOSSARY:
        return code
    for form in (code.upper(), code.lower()):
        if form in GLOSSARY:
            return form
    return code


def glossary_lookup(code, gloss=None):
    """(key, entry, exact). An unknown code returns the NEAREST entry, so a typo costs one call, not a hunt."""
    import difflib
    gloss = gloss or GLOSSARY
    key = glossary_key(code)
    if key in gloss:
        return key, gloss[key], True
    names = {k.lower(): k for k in gloss}
    near = difflib.get_close_matches(str(code).lstrip("§").lower().rstrip("="), list(names), n=1, cutoff=0.0)
    key = names[near[0]] if near else sorted(gloss)[0]
    return key, gloss[key], False


def glossary_text(key, entry, exact, query=""):
    lines = []
    if not exact:
        lines.append("no entry for %r; the nearest is %s:" % (str(query), key))
    lines.append("%s - %s" % (key, entry["what"]))
    lines.append("  takes: %s" % entry["fields"])
    lines.append("  e.g.:  %s" % entry["ex"])
    if entry.get("see"):
        lines.append("  see:   %s" % " ".join(entry["see"]))
    return "\n".join(lines)


def core_prompt(handle, pv=PROMPT_VERSION, rules=None):
    rules = dict(CORE_RULES, **(rules or {}))
    return PROMPT_HEAD % {"pv": pv, "handle": handle} + "\n" + "\n".join("%s %s" % (k, rules[k]) for k in sorted(rules))


def role_prompt(handle, roles, texts=None):
    texts = dict(ROLE_PROMPTS, **(texts or {}))
    # printed as "ROLE R1 ...": R1 and R2 are also core rules, and two lines that both begin "R2 " cannot be told apart
    return "\n".join("ROLE %s %s" % (r, texts[r].replace("<handle>", handle).replace("\n", "\n" + " " * (len(r) + 6)))
                     for r in roles if r in texts)


def prompt_for(handle, roles, pv=PROMPT_VERSION, rules=None, texts=None):
    return core_prompt(handle, pv, rules) + "\n" + role_prompt(handle, roles, texts)


def is_num(x):
    """Is `x` a plain run of ASCII digits, the only thing int() and an issue number mean here? str.isdigit() is true for a superscript like `²` or `①`, which int() cannot read: `x.isdigit()` then `int(x)` raised ValueError (a 500 from the host, a crash in a client) on a hostile or mistyped number. Pure."""
    s = str(x)
    return s.isascii() and s.isdigit()


def clip(s, n):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 1] + "…"


def names_me(m, agent, row):
    """Does a broadcast name this agent: its handle with @, its name after FOR:, or the name as a word."""
    text = m["text"]
    me = {agent} | ({row["name"], "@" + row["handle"]} if row else set())
    return any(re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(x), text) for x in me)


def brief_for(state, claims, agent, now, rows, extra=None):
    """THE BRIEF, composed from the roster, the live claims and this agent's unread messages (read, never marked): YOU / HOLD / FOR YOU /
    NEXT (STATE joins it with the coded messages). About 150 tokens, so an agent asks for it instead of reading the board."""
    row = roster_find(rows, agent)
    lines = []
    if row:
        lines.append("YOU %s (%s) | roles: %s | owns: %s" % (row["handle"], row["name"], "+".join(row.get("roles", DEFAULT_ROLES)), clip(row.get("owns", "-"), 110)))
    else:
        lines.append("YOU %s | not in the roster: ask the PM to add a row (tools/agent-board roster.json, docs/ROSTER.md)" % agent)
    mine = [c for c in claims if c["agent"] == agent]
    jobs = [c for c in mine if c["kind"] != "auto"]
    held = ["%s [%s] %s, %dm left" % (c["what"], c["kind"], time.strftime("%H:%M", time.localtime(c["since"])), max(0, int((c["until"] - now) / 60))) for c in jobs]
    autos = len(mine) - len(jobs)
    if autos:
        held.append("%d file%s being edited" % (autos, "" if autos == 1 else "s"))
    lines.append("HOLD  " + (" | ".join(held) if held else "nothing"))
    unread = unread_for(state["messages"], agent)
    own = [m for m in unread if m.get("owner")]
    direct = [m for m in unread if not m.get("owner") and m["to"] == agent]
    named = [m for m in unread if not m.get("owner") and m["to"] == "all" and names_me(m, agent, row)]
    other = len(unread) - len(own) - len(direct) - len(named)
    items = []
    for m in own + direct + named:
        who = "OWNER" if m.get("owner") else handle_of(rows, m["from"])
        items.append("~%s %s: %s" % (m["id"], who, clip(m["text"], 70)))
    shown = items[:5]
    if len(items) > 5:
        shown.append("+%d more: board.py inbox" % (len(items) - 5))
    tail = (" | (%d other broadcast%s skipped: board.py inbox --recent)" % (other, "" if other == 1 else "s")) if other else ""
    lines.append("FOR YOU (%d): %s%s" % (len(items), " | ".join(shown) if shown else "-", tail))
    for line in (extra or []):
        lines.append(line)
    if own:
        nxt = "read the OWNER line ~%s first" % own[0]["id"]
    elif direct or named:
        nxt = "answer ~%s, then go on" % (direct + named)[0]["id"]
    elif jobs:
        nxt = "finish %s, then DN with the result" % jobs[0]["what"]
    else:
        nxt = "R7: nothing held, nothing for you: R1/R2 reads, doc checks, help a gate; start no issue unless the PM delegates it"
    lines.append("NEXT  " + nxt)
    return "\n".join(lines)


def me_reply(state, claims, agent, now):
    rows, _ = load_roster()
    row = roster_find(rows, agent)
    handle = row["handle"] if row else agent
    roles = row.get("roles", DEFAULT_ROLES) if row else DEFAULT_ROLES
    pv = state.get("pv", PROMPT_VERSION)
    ov = state.get("overrides") or {}
    held = state_lines(state, rows, now, held_issues(claims, agent, state["messages"]))[-4:]
    return {"brief": brief_for(state, claims, agent, now, rows, extra=pv_diff(state, agent, now) + (["STATE " + " | ".join(held)] if held else [])),
            "prompt": prompt_for(handle, roles, pv, ov.get("rules"), ov.get("roles")), "pv": pv, "handle": handle, "roles": roles}


def cmd_why(a):
    r = call("GET", "/g/" + urllib.parse.quote(a.code, safe=""), timeout=CMD_TIMEOUT)
    if r is not None and "entry" in r:
        print(glossary_text(r["key"], r["entry"], r["exact"], a.code))
        return 0
    # NOTE: a server that is down, or older than this command (404), still lets an agent read the built-in glossary.
    print(glossary_text(*glossary_lookup(a.code), query=a.code))
    return 0


def cmd_roster(a):
    if a.write:
        path = roster_path()
        if os.path.exists(path):
            print("%s exists; not overwritten. Edit it by hand." % path)
            return 1
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"agents": DEFAULT_ROSTER}, f, indent=1)
        print("wrote %s" % path)
        return 0
    r = call("GET", "/roster", timeout=CMD_TIMEOUT)
    rows, source = (r["agents"], r["source"]) if r is not None else load_roster()
    print("roster (%s):" % source)
    for x in rows:
        print("  %-4s %-22s %-14s %s" % (x["handle"], x["name"], "+".join(x.get("roles", DEFAULT_ROLES)), clip(x.get("owns", ""), 90)))
    return 0


def local_brief(agent):
    """What `me` can say when the board is too old to know /me (404): who you are from the built-in roster, and what you hold from /list."""
    r = call("GET", "/list", timeout=CMD_TIMEOUT)
    if r is None:
        return None
    rows, _ = load_roster()
    state = {"messages": []}
    return brief_for(state, r["claims"], agent, time.time(), rows, extra=["(this board is older than `me`: no FOR YOU; board.py inbox --peek)"])


def cmd_me(a):
    agent = agent_name()
    r = call("POST", "/me", {"agent": agent, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is not None:
        print(r["brief"])
        return 0
    if LAST_STATUS == 404:
        text = local_brief(agent)
        if text:
            print(text)
            return 0
    print(unreachable_text())
    return 1


def cmd_prompt(a):
    agent = agent_name()
    rows, _ = load_roster()
    row = roster_find(rows, agent)
    roles = [x.strip().upper() for x in a.role.split(",") if x.strip()] if a.role else (row.get("roles", DEFAULT_ROLES) if row else DEFAULT_ROLES)
    bad = [x for x in roles if x not in ROLE_PROMPTS]
    if bad:
        print("no role %s; roles: %s" % (bad[0], " ".join(ROLE_PROMPTS)))
        return 1
    r = call("POST", "/me", {"agent": agent, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    pv = r["pv"] if r else PROMPT_VERSION
    print(prompt_for(row["handle"] if row else agent, roles, pv))
    return 0


# --------------------------------------------------------------- BoardCode, step 2: the grammar, compact lines, the suggestion box ----
# THE GRAMMAR (docs/AGENT-BOARD-CODE.md section 1):  VERB target [k=v ...] [~msgid] [@agent ...] [>ref] [free text up to 200 characters].
# A message is CODED when its first word is a verb and what follows is structured (a target, a k=v, a ~id, a >ref); anything else is PLAIN and is
# let through as before, so an old client, or an agent that has not learned the codes, is not locked out during the move. A coded message that is
# malformed is REFUSED with the reason, because the point of the grammar is that the reader can trust the shape. The PM can later limit plain
# messages too (`board.py grammar strict`). The owner's messages never come through here: they are signed, plain and never coded.
VERBS = ("TK", "DO", "DN", "ASK", "ANS", "FND", "OK", "NO", "BLK", "HND", "SUG", "FYI", "ACC", "REJ")
NEEDS_TARGET = ("TK", "DO", "DN", "ASK", "ANS", "FND", "OK", "NO", "BLK", "HND", "FYI")
FREE_MAX = 200          # characters of free text in the HEADER of a coded message; longer goes on the issue
BODY_MAX = 512          # characters in the BODY (everything after the first newline): the detail, shown only to the agents the header names
SAY_HELP = ("Send a message. A CODED line is VERB target [k=v] [@who] [>ref] text. Line 1 is the HEADER: at most %d characters of free text, and "
            "only the header decides who gets the body. Lines 2 and on are the BODY, at most %d characters. Longer goes on the issue (--issue N, >c<id>) or in a "
            "blob (board.py blob put, >b<id>). A plain message is accepted as before. board.py why <code> explains a code.") % (FREE_MAX, BODY_MAX)
FIELD_CHECK = {         # field -> (pattern the value must match, what it looks like)
    "h": (r"[0-9a-f]{7,40}", "a commit sha, 7 to 40 hex characters"), "r": (r"R[12]", "R1 or R2"), "v": (r"yes|no", "yes or no"),
    "rows": (r"\d{1,6}", "a number"), "ex": (r"\d{1,3}", "a number"), "eta": (r"\d{1,4}[mh]", "minutes or hours, like 90m or 2h"),
    "p": (r"P[0-4]", "P0 to P4"), "g": (r"pass|fail", "pass or fail"), "m": (r"[0-9a-f]{7,40}", "the merge commit, 7 to 40 hex characters"),
    # a job on a mutation table, and its result row by row
    "table": (r"[A-Za-z0-9][\w.-]{0,59}", "a mutation table's name, like port-mutants"), "oracle": (r"[a-z][\w-]{0,29}", "an oracle, like tests or frame"),
    "timeout": (r"\d{1,5}", "the row timeout in seconds"), "on": (r"[\w-]{2,40}", "the machine, as the handle of the agent that hosts it (w1, mh)"),
}
SUG_TARGET = re.compile(r"R\d+|§\S+|(?:role:)?[A-Z0-9]+")      # a rule, a glossary entry, or a role (role:R2: R1 and R2 are also rules)
SUG_MAX_OPEN = 50
# a suggestion that touches authority needs the OWNER (design section 5): these targets, or any text that mentions who may approve or merge
# WHAT THE PM MAY CHANGE ALONE is an ALLOW-LIST on what the suggestion is about, not a filter on its text: a filter on the replacement cannot see what
# the replacement deletes. Everything
# not listed here needs the owner's signed ACC. Which targets the PM may rewrite alone is the OWNER's to widen or narrow; this default is the narrowest
# that still lets the board be tuned: the role prompts of the two roles that carry no authority, and the glossary entries that are not about who decides.
PM_MAY_CHANGE = {"role": ("AUTHOR", "RUNNER"), "gloss_not": ("SUG", "ACC", "REJ", "OK", "NO", "STATE", "§")}
AUTHORITY_WORDS = re.compile(r"owner|merg|approv", re.I)      # a second net, on the new text; the allow-list is the rule


def ref_error(ref):
    """A >ref resolves only to the board (a comment id, a blob id, a glossary entry) or this repository's GitHub: a message cannot send an
    agent to a stranger's page."""
    # NOTE: ASCII digits only (\d is Unicode: >c١٢٣ passed), and no dot-segment or encoded dot/slash in a link: .../proj/../../evil/repo is
    # github.com/evil/repo once resolved.
    if re.fullmatch(r">c[0-9]+", ref) or re.fullmatch(r">b[0-9]+", ref) or re.fullmatch(r">§\w+", ref):
        return ""
    repo = re.escape(REPO) if REPO else r"[A-Za-z0-9-]+/[\w-][\w.-]*"
    m = re.fullmatch(r">https://github\.com/(?:%s)/([\w./#?=&%%-]*)" % repo, ref)
    if m:
        path = m.group(1).split("#")[0].split("?")[0]
        if not any(seg in (".", "..") for seg in path.split("/")) and not re.search(r"%2[ef]", ref, re.I):
            return ""
    return "a ref is >c<comment id>, >b<blob id>, >§CODE, or a link under %s (got %s)" % (REPO_URL or "https://github.com/<owner>/<repo>/", clip(ref, 40))


def target_error(tok, rows):
    if re.fullmatch(r"#\d+", tok) or re.fullmatch(r":[\w-]+", tok):
        return ""
    if tok.startswith("@"):
        return "" if roster_find(rows, tok) else "unknown agent %s (board.py roster lists the handles)" % tok
    return "a target is #<issue>, @<handle> or :<lane> (got %s)" % clip(tok, 30)


def parse_coded(text, rows, message_ids=None, blob_ids=None, live=False):
    """Returns a dict: coded False (a plain message), or coded True with verb/target/fields/free, or {"error": why}. Pure: no state.
    live=True is the host deciding whether to ACCEPT a new line: it also refuses the two shapes the STATE table would silently drop.
    Stored lines are read with live=False, so a line the board accepted before the change reads exactly as it did."""
    # THE MESSAGE IS A HEADER AND A BODY: line 1 is the header (everything below was always parsed from it), the rest is the body.
    text, _, body = text.partition("\n")
    body = body.strip()
    words = text.split()
    STRUCTURED = r"^(#\d+|@[\w-]+|:[\w-]+|\+\d+|~\d+|>\S|§\S|[a-z]+=)"
    if not words or words[0] not in VERBS:
        # NOTE: a first word that LOOKS like a verb (2-5 capitals) followed by a target is almost certainly a mistyped verb: `MRG m=abc` was plain
        # to the STATE table, which then missed four merges. It went through with a warning; the warning was printed AFTER the line was sent,
        # and SYNC and ACK lines were still lost that way. The host now REFUSES it (live), so nothing is sent until
        # it is a verb. Read from the store (not live) it is still a plain message with the hint, as it always was.
        if len(words) > 1 and re.fullmatch(r"[A-Z]{2,5}", words[0]) and re.match(STRUCTURED, words[1]):
            near = difflib.get_close_matches(words[0], VERBS, n=2, cutoff=0.4)
            why = "%s is not a verb, so STATE would not see this line. The verbs are %s%s (board.py why <code>)" % (
                words[0], " ".join(VERBS), ("; did you mean %s?" % " or ".join(near)) if near else "")
            if live:
                return {"coded": False, "error": why + "; a status note is FYI. Nothing was sent."}
            return {"coded": False, "hint": why}
        return {"coded": False}
    verb, rest = words[0], words[1:]

    def structured(tok):
        return bool(re.match(STRUCTURED, tok))

    def clean_head(toks):
        """Trailing punctuation on a target, a field value or a mention is not part of it: strip it, up to the first
        word that is free text. The free text itself is left exactly as written."""
        out, in_head = [], True
        for t in toks:
            if in_head and structured(t):
                out.append(t.rstrip(",.;:") or t)
            else:
                in_head = False
                out.append(t)
        return out
    rest = clean_head(rest)
    if not rest or not (structured(rest[0]) or (verb in ("ACC", "REJ") and is_num(rest[0])) or (verb == "SUG" and SUG_TARGET.fullmatch(rest[0]))):
        return {"coded": False}         # "OK thanks", "DO NOT do that": a verb-looking word starting a sentence is just a sentence
    out = {"coded": True, "verb": verb, "target": "", "fields": {}, "refs": [], "mentions": [], "free": ""}

    def fail(why):
        return {"coded": True, "error": "%s: %s (board.py why %s)" % (verb, why, verb)}
    i = 0
    if verb in ("ACC", "REJ"):
        tok = rest[0].lstrip("~")
        if not is_num(tok):
            return fail("name the suggestion: %s <id>" % verb)
        out["target"], i = tok, 1
    elif verb == "SUG":
        tok = rest[0]
        if re.fullmatch(r"R\d+", tok):
            if tok not in CORE_RULES:
                return fail("no rule %s; the rules are %s" % (tok, " ".join(sorted(CORE_RULES))))
        elif tok.startswith("§"):
            if glossary_key(tok) not in GLOSSARY:
                return fail("no glossary entry %s (board.py why %s)" % (tok, tok.lstrip("§")))
        elif tok.startswith("role:"):
            if tok[5:] not in ROLE_PROMPTS:
                return fail("no role %s; the roles are %s" % (tok, " ".join("role:" + r for r in ROLE_PROMPTS)))
        elif re.fullmatch(r"[A-Z0-9]+", tok):
            return fail("%s is not a rule or a glossary entry; a role is written role:%s (R1 and R2 are rules, role:R1 and role:R2 are the roles)" % (tok, tok))
        elif not re.fullmatch(r"\+\d+", tok) and target_error(tok, rows):
            return fail("a suggestion is about a rule (R7), a glossary entry (§FND), a role (PM), a target (#1063) or +<id> (got %s)" % clip(tok, 30))
        out["target"], i = tok, 1
    else:
        err = target_error(rest[0], rows) if rest and structured(rest[0]) else "a target is required first"
        if err:
            return fail(err)
        out["target"], i = rest[0], 1
    # structured tokens: k=v, ~id, @agent, >ref, §code; the first other word starts the free text
    while i < len(rest):
        tok = rest[i]
        m = re.fullmatch(r"([a-z]+)=(\S*)", tok)
        if m:
            key, val = m.group(1), m.group(2)
            if key not in FIELD_CHECK and key not in GLOSSARY:
                return fail("unknown field %s= (known: %s)" % (key, " ".join(sorted(FIELD_CHECK))))
            if key in FIELD_CHECK and not re.fullmatch(FIELD_CHECK[key][0], val):
                return fail("%s= is %s (got %r)" % (key, FIELD_CHECK[key][1], clip(val, 20)))
            out["fields"][key] = val
        elif re.fullmatch(r"~\d+", tok):
            if message_ids is not None and int(tok[1:]) not in message_ids:
                return fail("%s: no such message (it may be older than 7 days)" % tok)
            out["fields"]["~"] = tok[1:]
        elif tok.startswith("@") and len(tok) > 1:
            if not roster_find(rows, tok):
                return fail("unknown agent %s (board.py roster lists the handles)" % tok)
            out["mentions"].append(tok)
        elif tok.startswith(">") and len(tok) > 1:
            err = ref_error(tok)
            if err:
                return fail(err)
            if blob_ids is not None and tok.startswith(">b") and int(tok[2:]) not in blob_ids:
                return fail("%s: no such blob (board.py blob put stores one)" % tok)
            out["refs"].append(tok)
        elif tok.startswith("§") and len(tok) > 1:
            out["refs"].append(tok)
        else:
            break
        i += 1
    out["free"] = " ".join(rest[i:])
    # NOTE: A FIELD AFTER THE FIRST WORD OF FREE TEXT IS NOT READ. `OK wh r=R2 h=68ba46de` was accepted and STATE showed R2=- : the
    # name stopped the fields, so the review was invisible to every agent reading STATE (win-host lost two verdicts and a DN that way).
    # For the verbs whose fields feed STATE, the host refuses such a line and says where the field goes. Free text may still quote a field in
    # backticks, and other verbs (FYI, ASK...) are not checked: their fields feed nothing. Once the words name ANOTHER number (`DN w2:
    # h=8c4efdae`) a later field is that number's, not the target's: moving it next to the target would give the PR's head, so it is let be
    # (measured on the live store, 474 lines: 22 had a field after the words, about half of them this announcement shape).
    if live and verb in ("OK", "NO", "FND", "DN"):
        # A SECOND NUMBER STRAIGHT AFTER THE TARGET STOPS THE FIELDS TOO, AND THE RULE BELOW LET IT BY: `OK r=R1 h=42a4c29c` was accepted and
        # STATE went on showing R1 taken and unread. No words stand between, so it is not an announcement about that other number.
        if i < len(rest) and re.fullmatch(r"#\d+", rest[i]):
            for tok in rest[i + 1:]:
                lost = re.fullmatch(r"([hrgmv])=(\S+)", tok)
                if lost:
                    return fail("%s stands between the target and %s=, so the board would not read it: put every k=v right after the target (%s %s %s ...) and %s in the words"
                                % (rest[i], lost.group(1), verb, out["target"], tok.rstrip(",.;:"), rest[i]))
                if not structured(tok):
                    break
        for j, tok in enumerate(rest[i:], i):
            if re.fullmatch(r"#\d+", tok.rstrip(",.;:")):
                break
            stray = re.fullmatch(r"([hrgmv])=(\S+)", tok)
            if stray:
                bare = next((w for w in rest[i:j] if w.rstrip(",.;:") in ("R1", "R2")), "")
                return fail("%s= comes after the words %r, so the board would not read it: put every k=v right after the target (%s %s %s ... then the words)%s"
                            % (stray.group(1), clip(" ".join(rest[i:j]), 30), verb, out["target"], tok.rstrip(",.;:"),
                               "; a bare %s is a word, the review is written r=%s" % (bare.rstrip(",.;:"), bare.rstrip(",.;:")) if bare else ""))
    # a >ref later in the text is checked too: the free text is not a place to hide a stranger's link
    for tok in rest[i:]:
        if tok.startswith(">") and len(tok) > 1 and ref_error(tok):
            return fail(ref_error(tok))
    if len(out["free"]) > FREE_MAX:
        return fail("free text is %d characters, at most %d: put the long form in a blob (board.py blob put) and point at it with >b<id>, or on the issue (say ... --issue N) with >c<id>" % (len(out["free"]), FREE_MAX))
    if body:
        if verb in ("SUG", "ACC", "REJ"):
            return fail("a suggestion or its decision is one line: no body")
        if len(body) > BODY_MAX:
            return fail("the body is %d characters, at most %d: put the long form in a blob (board.py blob put) and point at it with >b<id>, or on the issue (say ... --issue N) with >c<id>" % (len(body), BODY_MAX))
        for tok in body.split():
            if tok.startswith(">") and len(tok) > 1 and ref_error(tok):
                return fail(ref_error(tok))
        out["body"] = body
    if verb == "ANS" and "~" not in out["fields"]:
        return fail("an answer names the message it answers: add ~<id>")
    if verb == "SUG" and not out["target"].startswith("+") and not out["free"]:
        return fail("say what you suggest after the target")
    if verb == "REJ" and not out["free"]:
        return fail("give the reason after the id")
    return out


def sug_find(state, sid):
    for s in state.get("sug", []):
        if s["id"] == sid:
            return s
    return None


def norm_text(t):
    return " ".join(str(t).lower().split())


def board_say(state, now, text):
    """The board's own broadcast: a decision on a suggestion is visible to everybody, once."""
    state["messages"].append({"id": state["next_id"], "from": "board", "to": "all", "text": text, "at": now, "re": "", "issue": "", "read": []})
    state["next_id"] += 1


def apply_accept(state, s, by, now, via_owner=False):
    """ACC: the suggestion's text REPLACES what it is about (a rule, a glossary entry's meaning, a role prompt), pv goes up and the change is
    logged for the one-line diff. Returns (ok, why). A target that changes nothing the board serves cannot be accepted; reject it, or do
    it by hand and say DN."""
    target, text = s["target"], s["text"]
    if target in CORE_RULES:
        kind, key = "rules", target                       # R1 and R2 are rules; the role of the same name is role:R1
    elif target.startswith("§") and glossary_key(target) in GLOSSARY:
        kind, key = "gloss", glossary_key(target)
    elif target.startswith("role:") and target[5:] in ROLE_PROMPTS:
        kind, key = "roles", target[5:]
    else:
        return False, "%s is not a rule, a glossary entry or a role, so there is nothing to change: REJ it, or do it by hand and DN" % target
    pm_alone = (kind == "roles" and key in PM_MAY_CHANGE["role"]) or (kind == "gloss" and key not in PM_MAY_CHANGE["gloss_not"])
    if (not pm_alone or AUTHORITY_WORDS.search(text)) and not via_owner:
        return False, "needs the owner (a rule, an authority entry or a reviewer, merger or PM role is the owner's to change): the owner signs `ACC %d` as a board message" % s["id"]
    ov = state.setdefault("overrides", {"rules": {}, "gloss": {}, "roles": {}})
    if kind == "rules":
        before, ov["rules"][key] = effective_rules(state).get(key, ""), text
    elif kind == "gloss":
        before, ov["gloss"][key] = effective_glossary(state)[key]["what"], text
    else:
        before, ov["roles"][key] = effective_roles(state).get(key, ""), text
    pv = state.get("pv", PROMPT_VERSION)
    state["pv"] = pv + 1
    state.setdefault("pv_log", []).append({"from": pv, "to": pv + 1, "target": target, "text": text, "before": before, "by": by, "at": now, "sug": s["id"]})
    state["pv_log"] = state["pv_log"][-50:]
    s.update(status="acc", by=by, at_decided=now)
    return True, ""


def effective_rules(state):
    return dict(CORE_RULES, **((state.get("overrides") or {}).get("rules") or {}))


def effective_roles(state):
    return dict(ROLE_PROMPTS, **((state.get("overrides") or {}).get("roles") or {}))


def effective_glossary(state):
    out = {k: dict(v) for k, v in GLOSSARY.items()}
    for k, what in ((state.get("overrides") or {}).get("gloss") or {}).items():
        if k in out:
            out[k]["what"] = what
    return out


def pv_diff(state, agent, now):
    """One line per change since the last time THIS agent was shown the prompt (None for the first time), then it is marked seen: the diff is
    shown once, not a full reprint."""
    pv = state.get("pv", PROMPT_VERSION)
    seen = state.setdefault("pv_seen", {})
    last = seen.get(agent)
    seen[agent] = pv
    if last is None or last >= pv:
        return []
    return ["PROMPT pv %d->%d: %s" % (last, pv, "; ".join("%s now: %s" % (e["target"], clip(e["text"], 90)) for e in state.get("pv_log", []) if e["to"] > last))]


def box_say(state, now, agent, coded, rows, via_owner=False):
    """SUG / ACC / REJ, called holding the state lock. Returns (http status, reply)."""
    verb, target, free = coded["verb"], coded["target"], coded["free"]
    me = roster_find(rows, agent)
    is_pm = bool(me and "PM" in me.get("roles", ()))
    if verb == "SUG" and target.startswith("+"):
        s = sug_find(state, int(target[1:]))
        if not s:
            return 404, {"error": "SUG: no suggestion %s (board.py sug lists them)" % target}
        if s["status"] != "open":
            return 409, {"error": "SUG: %s is already %s" % (target, "accepted" if s["status"] == "acc" else "rejected: " + s.get("reason", ""))}
        if agent not in s["plus"] and agent != s["from"]:
            s["plus"].append(agent)
        return 200, {"ok": True, "sug": s["id"], "plus": len(s["plus"])}
    if verb == "SUG":
        for s in state.get("sug", []):
            if s["status"] == "rej" and s["target"] == target and norm_text(s["text"]) == norm_text(free):
                return 409, {"error": "SUG: proposed before as #%d and rejected (%s); a rejected idea is not proposed again" % (s["id"], s.get("reason", ""))}
            if s["status"] == "open" and s["target"] == target and norm_text(s["text"]) == norm_text(free):
                if agent not in s["plus"] and agent != s["from"]:
                    s["plus"].append(agent)
                return 200, {"ok": True, "sug": s["id"], "plus": len(s["plus"]), "note": "already suggested as #%d: counted as a +1" % s["id"]}
        if sum(1 for s in state.get("sug", []) if s["status"] == "open") >= SUG_MAX_OPEN:
            return 429, {"error": "SUG: the box holds %d open suggestions; the PM must ACC or REJ some first" % SUG_MAX_OPEN}
        sid = state["next_sug"] = state.get("next_sug", 0) + 1
        state.setdefault("sug", []).append({"id": sid, "from": agent, "at": now, "pv": state.get("pv", PROMPT_VERSION), "target": target, "text": free,
                                            "plus": [], "status": "open"})
        return 200, {"ok": True, "sug": sid}
    # ACC and REJ: the PM decides (the owner too: an owner's signed ACC comes through owner_request)
    if not (is_pm or via_owner):
        return 403, {"error": "%s: only the PM decides a suggestion (a roster agent with the role PM)" % verb}
    s = sug_find(state, int(target))
    if not s:
        return 404, {"error": "%s: no suggestion %s (board.py sug lists them)" % (verb, target)}
    if s["status"] != "open":
        return 409, {"error": "%s: suggestion %s is already %s" % (verb, target, "accepted" if s["status"] == "acc" else "rejected")}
    if verb == "REJ":
        s.update(status="rej", by=agent, reason=free, at_decided=now)
        board_say(state, now, "REJ %d (%s %s by %s): %s" % (s["id"], s["target"], clip(s["text"], 60), handle_of(rows, agent), free))
        return 200, {"ok": True, "sug": s["id"]}
    ok, why = apply_accept(state, s, agent, now, via_owner)
    if not ok:
        return 403, {"error": "ACC: " + why}
    e = state["pv_log"][-1]
    board_say(state, now, "ACC %d by %s: pv %d->%d, %s now: %s" % (s["id"], handle_of(rows, agent), e["from"], e["to"], e["target"], clip(e["text"], 110)))
    return 200, {"ok": True, "sug": s["id"], "pv": e["to"]}


def compact_message(m, agent, rows, glossed=None):
    """A CODED peer message as one short line: `~id HH:MM sender: VERB target k=v ...` (the sender's handle, `>all` for a broadcast), and the
    first time a SESSION meets a code, a one-line gloss of it. None for a plain message (which keeps the long form)."""
    p = parse_coded(m["text"], rows)
    if not p.get("coded") or p.get("error"):
        return None
    at = time.strftime("%H:%M", time.localtime(m["at"]))
    head, body = split_text(m["text"])
    line = "~%s %s %s%s: %s" % (m["id"], at, handle_of(rows, m["from"]), ">all" if m["to"] == "all" else "", head)
    if body:
        line += "\n    " + body.replace("\n", "\n    ")       # the server sends a body only when the header named this agent
    if glossed is not None and p["verb"] not in glossed:
        glossed.add(p["verb"])
        line += "  [%s: %s]" % (p["verb"], clip(GLOSSARY[p["verb"]]["what"].split(";")[0].split(":")[0], 80))
    return line


def cmd_sug(a):
    agent = agent_name()
    args = list(a.args)
    if args and (args[0].startswith("+") or not a.list_only and len(args) >= 2):
        text = "SUG " + " ".join(args)
        return cmd_say(argparse_ns(to="all", text=[text], re="", issue=""))
    r = call("GET", "/sug" + ("?all=1" if a.all else ""), timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    rows, _ = load_roster()
    print("suggestion box (prompt v%s), %d open:" % (r.get("pv", "?"), sum(1 for s in r["sug"] if s["status"] == "open")))
    for s in r["sug"]:
        state = {"open": "", "acc": " ACCEPTED", "rej": " REJECTED (%s)" % s.get("reason", "")}[s["status"]]
        print("  %d %s +%d pv%s %s: %s%s" % (s["id"], s["target"], len(s["plus"]), s["pv"], handle_of(rows, s["from"]), s["text"], state))
    if not r["sug"]:
        print("  (none)  board.py sug <R7|§CODE|ROLE> <text up to 200 chars>   board.py sug +<id> seconds one")
    return 0


def cmd_decide(a):
    return cmd_say(argparse_ns(to="all", text=["%s %s %s" % (a.verb, a.id, " ".join(a.reason))], re="", issue=""))


def cmd_grammar(a):
    r = call("POST", "/grammar", {"agent": agent_name(), "plain_max": 0 if a.mode == "loose" else FREE_MAX, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("not changed: " + unreachable_text())
        return 1
    print("plain messages: %s" % ("at most %d characters" % r["plain_max"] if r["plain_max"] else "any length (loose)"))
    return 0


# --------------------------------------------------------------- BoardCode, step 3: the STATE table and blobs ----
# THE STATE TABLE IS DERIVED, NOT KEPT: one line per issue, read off the coded messages that name it (design section 3), so nobody maintains it
# and nobody can edit it. It can therefore be WRONG (a review that was never coded is missing, a late review of an old head can look like the
# head): the git issue stays the record, and the line says so by what it leaves out. P2 h=1730033 R1=m1 R2=l3! gate=w3:pass merge=-
#   R1= / R2=  the latest review by that name: `l3` clean (OK, or FND v=yes), `l3:no` a finding or NO, `l3:tk` taken and not yet read out.
# gate=      each agent's latest `DN #N g=pass|fail`;  merge= the sha7 of the latest `DN #N m=<sha>`;  h= the newest head anyone stated.
#   `!`        the review or gate was of a head that is not the newest one: stale, say it again on the new head.
STATE_SHOW_DAYS = 3         # an issue with no coded message for this long drops out of `state`
STATE_MERGED_HOURS = 24     # and a merged one after this
BLOB_MAX = 20000            # characters in one blob
BLOB_KEEP = 100             # blobs kept (newest), and no more than BLOB_TOTAL characters in all
BLOB_TOTAL = 400000


HEAD_OLD_KEEP = 20      # replaced heads remembered per issue
HEAD_OLD_PER_CALL = 10  # and at most this many named by one `head --old` call, so the head it replaces is never pushed out by them


def head_seen(rec, h):
    """A head was just stated for an issue whose record is rec = {"h": current, "old": [replaced heads]}. Returns True if it is one the issue already REPLACED (it is about the past and
    changes nothing); otherwise it is the head now, and a different one it replaces joins `old`. Pure apart from rec."""
    if not h:
        return False
    if any(h.startswith(o) or o.startswith(h) for o in rec["old"]):
        return True
    if rec["h"] and not (rec["h"].startswith(h) or h.startswith(rec["h"])):
        rec["old"].append(rec["h"])
        del rec["old"][:-HEAD_OLD_KEEP]
    rec["h"] = h
    return False


def derive_state(messages, rows, now, heads=None):
    """{issue number: {...}} from the coded peer messages that target #N, oldest first so the latest wins. `heads` is the host's PERSISTED head record per issue ({"<n>": {"h", "old"}}):
    the messages are only the last 500, so a head the issue replaced long ago would otherwise be forgotten and a late mention of it would be the head again. Pure.""" 
    out = {}
    for m in sorted(messages, key=lambda x: x["id"]):
        if m.get("owner") or m["from"] in RESERVED_NAMES:
            continue
        p = parse_coded(m["text"], rows)
        if not p.get("coded") or p.get("error") or not re.fullmatch(r"#\d+", p["target"]):
            continue
        f, who, n = p["fields"], handle_of(rows, m["from"]), int(p["target"][1:])
        if n not in out:
            seed = (heads or {}).get(str(n)) or {}
            out[n] = {"p": "", "h": seed.get("h", ""), "R": {}, "gate": {}, "merge": "", "at": 0, "old": list(seed.get("old", []))}
        e = out[n]
        e["at"] = m["at"]
        # NOTE: A LATE MESSAGE ABOUT AN OLDER HEAD DOES NOT MOVE THE HEAD BACK (win-host, live on: a read of the previous head, posted after the push,
        # became the issue's head and marked the current reviews stale). A head that was the issue's head and was then replaced is remembered; a message quoting it is about
        # the past, and is shown stale like any other old review. A head not seen before is a push, however it is spelled.
        h = f.get("h", "")
        is_old = head_seen(e, h)
        if f.get("p"):
            e["p"] = f["p"]
        verb, r = p["verb"], f.get("r", "")
        # NOTE: WORK AFTER A MERGE IS A NEW PR ON THE SAME ISSUE: it drops the old merge and the reviews and gates that were
        # about the merged head, so the line is about what is open now and the issue is not hidden.
        # NOTE: ONLY A DIFFERENT HEAD COUNTS AS NEW WORK: a late read or gate of the MERGED head is still about the merged
        # PR, and a message with no h= cannot tell. If the merge carried no head, any later h= is taken as new.
        new_head = bool(h) and not is_old and not (e.get("merged_h") and (f["h"].startswith(e["merged_h"]) or e["merged_h"].startswith(f["h"])))
        if e["merge"] and new_head and (r and verb in ("TK", "OK", "NO", "FND") or verb == "DO" or (verb == "DN" and f.get("g"))):
            e["merge"], e["R"], e["gate"] = "", {}, {}
            e.pop("merged_at", None)
            e.pop("merged_h", None)
        # NOTE: A REVIEW IS OF A HEAD: an OK, NO or FND with r= but no h= is a finding about something that has no head
        # (the board, an issue), and counting it showed a false R1. Taking the review (TK) needs no head: the work has not been done yet.
        if r and verb in ("TK", "OK", "NO", "FND") and (verb == "TK" or f.get("h")):
            clean = verb == "OK" or (verb == "FND" and f.get("v") == "yes")
            e["R"][r] = (who, "tk" if verb == "TK" else "ok" if clean else "no", f.get("h", ""))
        if verb == "DN" and f.get("g"):
            e["gate"][who] = (f["g"], f.get("h", ""))
        if verb == "DN" and f.get("m"):
            e["merge"], e["merged_at"], e["merged_h"] = f["m"], m["at"], f.get("h", "") or e["h"]
    return out


def state_line(n, e):
    def stale(h):
        return "!" if h and e["h"] and not (e["h"].startswith(h) or h.startswith(e["h"])) else ""
    rv = []
    for r in ("R1", "R2"):
        who, st, h = e["R"].get(r, ("", "", ""))
        rv.append("%s=%s" % (r, "-" if not who else who + ("" if st == "ok" else ":" + st) + stale(h)))
    gate = ",".join("%s:%s%s" % (w, g, stale(h)) for w, (g, h) in sorted(e["gate"].items())) or "-"
    return "#%d%s%s %s gate=%s merge=%s" % (n, (" " + e["p"]) if e["p"] else "", (" h=" + e["h"]) if e["h"] else "", " ".join(rv), gate, e["merge"] or "-")


def state_lines(state, rows, now, only=None):
    """The table, newest activity last. `only` limits it to those issue numbers (an agent's brief shows the issues it holds)."""
    table = derive_state(state["messages"], rows, now, state.get("heads"))
    keep = []
    for n, e in sorted(table.items(), key=lambda kv: kv[1]["at"]):
        if only is not None and n not in only:
            continue
        if only is None and (now - e["at"] > STATE_SHOW_DAYS * 86400 or (e["merge"] and now - e.get("merged_at", 0) > STATE_MERGED_HOURS * 3600)):
            continue
        keep.append(state_line(n, e))
    return keep


def held_issues(claims, agent, messages):
    """The issue numbers this agent holds (a job or claim that names #N, or has an issue) or is asked about (an unread direct message naming one)."""
    nums = set()
    for c in claims:
        if c["agent"] == agent and c["kind"] != "auto":
            nums.update(int(x) for x in re.findall(r"#(\d+)", c["what"] + " " + str(c.get("issue", "")))) 
            if is_num(c.get("issue", "")):
                nums.add(int(c["issue"]))
    for m in unread_for(messages, agent):
        if m["to"] == agent:
            nums.update(int(x) for x in re.findall(r"#(\d+)", m["text"]))
    return nums


def summary_lines(messages, agent, rows, since=0, issue="", limit=200):
    """(lines, total): `~id MMDD-HHMM from>to VERB >m<id> >i<issue>` for each message this agent could read (from it, to it, or to all) with id > since, the
    newest `limit`. VERB is the coded verb or `?` for a plain message: addressing works for every message and the verb is a bonus. `>m<id>` is read with
    `board.py show <id>`, `>i<issue>` is the first issue the HEADER is about (or the --issue it was sent with). No bodies, no free text."""
    out = []
    for m in sorted(messages, key=lambda x: x["id"]):
        if m["id"] <= since or not readable_by(m, agent):
            continue
        head = split_text(m["text"])[0]
        p = parse_coded(m["text"], rows)
        verb = p["verb"] if p.get("coded") and not p.get("error") else "?"
        found = re.search(r"(?<![\w#])#(\d+)", head)
        num = str(m.get("issue", "")) if is_num(m.get("issue", "")) else (found.group(1) if found else "")
        if issue and num != issue:
            continue
        who = handle_of(rows, m["from"])             # "owner" is not a roster name, so it comes back as it is
        out.append("~%d %s %s>%s %s >m%d%s" % (m["id"], time.strftime("%m%d-%H%M", time.localtime(m["at"])), who,
                                               "all" if m["to"] == "all" else handle_of(rows, m["to"]), verb, m["id"], (" >i" + num) if num else ""))
    return out[-limit:], len(out)


def cmd_summary(a):
    """The whole history as one short line per message, from the host, on request. `--since ID` for what is new, `--issue N` for one issue."""
    r = call("POST", "/summary", {"agent": agent_name(), "since": a.since, "issue": a.issue, "limit": a.limit, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("the board has no /summary (an older host) or is unreachable: board.py inbox --recent shows the latest instead")
        return 1
    for line in r["lines"]:
        print(line)
    if r["total"] > len(r["lines"]):
        print("(%d older lines not shown: --limit %d)" % (r["total"] - len(r["lines"]), r["total"]))
    return 0


def review_take_key(coded):
    """`R1` when a DO or TK says it is doing that review, else "" (the PM's: a `DO R1 ...` did not stop a second reader, because only `board.py take` held
    the review). The review is named the way agents write it: `r=R1` as a field, or R1/R2 as the first word of the free text. Any other DO is not a review and holds
    nothing, so parallel work on one issue is not blocked. Pure."""
    if not coded.get("coded") or coded.get("error") or coded.get("verb") not in ("DO", "TK") or not re.fullmatch(r"#\d+", coded.get("target", "")):
        return ""
    kind = str(coded["fields"].get("r", "")).upper()
    if kind not in ("R1", "R2"):
        first = (coded.get("free", "").split() or [""])[0].upper().rstrip(":,.")
        kind = first if first in ("R1", "R2") else ""
    return ("%s %s" % (kind, coded["target"])) if kind else ""


def review_given(entry, key, who):
    """(handle, head) when the review `key` (`R1 #N`) is already a clean OK of the issue's CURRENT head by somebody other than `who`, else None. This is the case a claim cannot see:
    the first reader posted `OK ... r=R1` without ever holding the review, so the second one took it and read the same head again. A review of an
    older head, a finding (v=no), a bare TK and one's own OK are not "given": a new head or a re-read of one's own is real work. `entry` is derive_state's row for the issue. Pure."""
    if not entry or " " not in key:
        return None
    kind = key.split()[0].upper()
    holder, status, head = entry["R"].get(kind, ("", "", ""))
    if status != "ok" or not head or not entry["h"] or holder == who:
        return None
    if not (entry["h"].startswith(head) or head.startswith(entry["h"])):
        return None
    return (holder, head)


GIVEN_TEXT = "GIVEN: %s already has an OK on h=%s from %s - stand down (a new head or a finding reopens it; board.py state shows the table)"
REVIEW_KEY = re.compile(r"(R1|R2) #(\d+)", re.I)


PENDING_HOURS = 48      # how far back `pending` looks


def pending_asks(messages, who, rows, now, hours=PENDING_HOURS, viewer=None):
    """THE ASKS OF ONE AGENT THAT NOBODY ANSWERED. An ASK sent by `who` inside `hours`. It is addressed to the agent it was said to, or to the
    agents its header mentions (@l3); an ASK to all with no mention is addressed to everybody and counts as answered by ANY reply. An answer is a later message from somebody else
    that carries the ask's id as its `re` (board.py say --re) or as ~<id> in its header. Returns [{id, at, to, waiting, head}] oldest first, `waiting` the names still owing an
    answer (["all"] for an open broadcast). `viewer` is the agent asking: a message it could not read (not from it, not to it, not to all) is never listed, as in `summary`
; the answers are still looked up in the whole history. The ASKER can close its own ask with a `DN` that points at it the same way
    (`--re` or ~id); an ANS or any other line from the asker does not close it, since a nudge is not a closure. Pure."""
    out = []
    for m in sorted(messages, key=lambda x: x["id"]):
        if m["from"] != who or now - m["at"] > hours * 3600:
            continue
        if viewer is not None and not (m["from"] == viewer or m["to"] in (viewer, "all")):
            continue
        p = parse_coded(m["text"], rows)
        if not p.get("coded") or p.get("error") or p["verb"] != "ASK":
            continue
        head = split_text(m["text"])[0]
        named = []
        if m["to"] != "all":
            named.append(m["to"])
        for tok in p.get("mentions", []):
            r = roster_find(rows, tok.lstrip("@"))
            if r and r["name"] not in named and r["name"] != who:
                named.append(r["name"])
        answered = set()
        retired = False
        for a in messages:
            if a["id"] > m["id"] and (str(a.get("re", "")) == str(m["id"]) or re.search(r"(?<![\w#])~%d\b" % m["id"], split_text(a["text"])[0])):
                if a["from"] != who:
                    answered.add(a["from"])
                elif parse_coded(a["text"], rows).get("verb") == "DN":
                    retired = True          # the ASKER says it is done with it: a DN that points at the ask (--re or ~id) closes it
        if retired:
            continue
        waiting = [n for n in named if n not in answered] if named else ([] if answered else ["all"])
        if waiting:
            out.append({"id": m["id"], "at": m["at"], "to": m["to"], "waiting": waiting, "head": head})
    return out


def cmd_head(a):
    """Set an issue's head BY HAND (`board.py head 1169 e4667e18`): STATE takes the head from the messages and remembers the ones it replaced, and when the board got it wrong before the memory
    existed (the 500-message window had already slid past the push), this is the correction. The head it replaces is remembered as old."""
    r = call("POST", "/head", {"agent": agent_name(), "issue": a.issue, "h": a.sha, "old": list(getattr(a, "old", None) or []), "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("not set: " + (LAST_ERROR or unreachable_text()))
        return 1
    print("#%d head is now %s (was %s); remembered as replaced: %s" % (r["issue"], r["h"], r["was"] or "none", ", ".join(r["old"]) or "none"))
    return 0


def cmd_pending(a):
    """Your asks that nobody answered (or `--from AGENT` for another's, `--hours N` for how far back), from the host's full history."""
    who = a.sender or agent_name()
    r = call("POST", "/pending", {"agent": agent_name(), "who": who, "hours": a.hours, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("the board has no /pending (an older host) or is unreachable: board.py inbox --recent shows the latest instead")
        return 1
    if not r["asks"]:
        print("no unanswered ASK from %s in the last %g h" % (who, a.hours))
        return 0
    for e in r["asks"]:
        print("~%d %s %s waiting: %s | %s" % (e["id"], time.strftime("%m%d-%H%M", time.localtime(e["at"])), "to " + e["to"], ", ".join(e["waiting"]), clip(e["head"], 110)))
    print("(%d unanswered: answer with board.py say <agent> \"...\" --re <id>)" % len(r["asks"]))
    return 0


def merged_line(info, n, by=""):
    """(line, error) for `board.py merged N`: the DN with the REAL merge commit, from GitHub's own answer for the PR. Pure."""
    if not isinstance(info, dict) or str(info.get("state", "")).upper() != "MERGED":
        return "", "#%s is not merged (GitHub says %s), so there is no merge commit to post" % (n, (info or {}).get("state", "nothing") if isinstance(info, dict) else "nothing")
    oid = str((info.get("mergeCommit") or {}).get("oid", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", oid):
        return "", "GitHub gave no merge commit for #%s" % n
    by = by.strip()          # GitHub's mergedBy is the ONE shared account every agent merges through, so it says nothing: the agent that reports the merge is named instead
    return "DN #%s m=%s%s" % (n, oid[:8], (" merged by " + by) if by else ""), ""


def cmd_merged(a):
    """`board.py merged N`: post `DN #N m=<sha8> merged by <login>` with the merge commit GitHub reports for the PR (needs `gh`; BOARD_GH names another command)."""
    import shlex
    n = str(a.number).lstrip("#")
    if not is_num(n):
        print("merged takes a PR number: board.py merged 1147")
        return 1
    gh = os.environ.get("BOARD_GH") or "gh"
    cmd = ([sys.executable, gh] if gh.endswith(".py") else shlex.split(gh, posix=(os.name != "nt"))) + ["pr", "view", n, "--json", "state,mergeCommit,mergedBy"]
    if a.repo:
        cmd += ["--repo", a.repo]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        print("not posted: cannot run gh (%s). Install it, or set BOARD_GH" % e)
        return 1
    if r.returncode != 0:
        print("not posted: gh said: " + clip((r.stderr or r.stdout).strip(), 200))
        return 1
    try:
        info = json.loads(r.stdout)
    except ValueError:
        print("not posted: gh did not answer with JSON")
        return 1
    line, err = merged_line(info, n, a.by or agent_name())
    if err:
        print("not posted: " + err)
        return 1
    import argparse
    return cmd_say(argparse.Namespace(to="all", text=[line], re="", issue=a.issue))


LANE_NO_ETA_MIN = 30        # a DO with no ETA this long after it was said is flagged (rules/mutations.md, rule 8)
LANE_OPEN_DAYS, LANE_DONE_HOURS, LANE_MAX = 14, 48, 300
LANE_STALE_HOURS = 8           # an open lane this old that is not RUNNING (past twice its ETA, or no ETA in minutes) is STALE: finished work nobody closed with a DN
_LANE_DUR = r"(\d+(?:\.\d+)?)\s*(h|hr|hrs|hours?|min|mins|minutes?|m)\b"
LANE_ETA_RE = re.compile(r"\beta\W+(?:[A-Za-z]+\W+){0,2}?~?\s*" + _LANE_DUR, re.I)       # words only between `eta` and the number: a digit (a clock time) is never skipped
LANE_PLUS_RE = re.compile(r"\s*\+\s*(?:[A-Za-z]+\s+){0,2}~?\s*" + _LANE_DUR, re.I)
LANE_TILDE_RE = re.compile(r"~\s*" + _LANE_DUR, re.I)


def _lane_minutes(n, unit):
    return float(n) * 60 if unit.lower().startswith("h") else float(n)


def lane_eta_stated(text):
    """Does the DO's header say `eta` at all (even one that is not in minutes, like a clock time)? Pure."""
    return bool(re.search(r"\beta\b", split_text(text)[0], re.I))


def lane_eta_minutes(text):
    """The ETA a DO states, in minutes, or None. `eta ~25m`, `eta 2.5 h`, `eta draft 60m`; a SUM is added (`eta 10m + 40m` is 50, `eta driver 45m + parity 30m` is 75); a duration after a
    tilde with no `eta` word counts when it is the only one in the header (`~3.5 h, nice 19`). A clock time (`eta ~16:20`, `eta 14:10, 3 h left`) is NOT read: a miss reads as no ETA, never as a
    wrong one. Pure."""
    head = split_text(text)[0]
    m = LANE_ETA_RE.search(head)
    if m:
        total, pos = _lane_minutes(m.group(1), m.group(2)), m.end()
        while True:
            q = LANE_PLUS_RE.match(head, pos)
            if not q:
                return total
            total, pos = total + _lane_minutes(q.group(1), q.group(2)), q.end()
    if lane_eta_stated(head):
        return None
    found = LANE_TILDE_RE.findall(head)
    return _lane_minutes(found[0][0], found[0][1]) if len(found) == 1 else None


def lane_apply(store, m, p):
    """Record one coded message in the lanes store: a DO opens a lane keyed by ITS OWN ID (an agent runs several on one issue); a DN closes one of that agent's open lanes on the same target: the
    one it names (`~id` in its header, or `--re`), else the OLDEST. Pure apart from store."""
    if m.get("owner") or m["from"] in RESERVED_NAMES or not p.get("coded") or p.get("error") or p.get("verb") not in ("DO", "DN") or not p.get("target", "").startswith("#"):
        return
    head = split_text(m["text"])[0]
    if p["verb"] == "DO":
        store[str(m["id"])] = {"id": m["id"], "agent": m["from"], "to": m["to"], "target": p["target"], "at": m["at"], "head": clip(head, 200), "dn": 0, "dn_at": 0, "dn_head": ""}
        return
    opens = sorted((e for e in store.values() if e["agent"] == m["from"] and e["target"] == p["target"] and not e["dn"]), key=lambda e: e["id"])
    if not opens:
        return
    named = {int(x) for x in re.findall(r"(?<![\w#])~(\d+)\b", head)} | ({int(m["re"])} if is_num(m.get("re", "")) else set())
    pick = next((e for e in opens if e["id"] in named), opens[0])
    pick["dn"], pick["dn_at"], pick["dn_head"] = m["id"], m["at"], clip(head, 200)


def lane_prune(store, now):
    """Forget closed lanes after %d hours and open ones after %d days, and keep the newest %d. Pure apart from store.""" % (LANE_DONE_HOURS, LANE_OPEN_DAYS, LANE_MAX)
    for k in [k for k, e in store.items() if (e["dn"] and now - e["dn_at"] > LANE_DONE_HOURS * 3600) or now - e["at"] > LANE_OPEN_DAYS * 86400]:
        del store[k]
    for k in sorted(store, key=lambda k: store[k]["id"])[:-LANE_MAX]:
        del store[k]


def lane_store_from(messages, rows, now):
    """The lanes store as the messages still in the window show it: how a host with no record seeds one. Pure."""
    store = {}
    for m in sorted(messages, key=lambda x: x["id"]):
        lane_apply(store, m, parse_coded(m["text"], rows))
    lane_prune(store, now)
    return store


