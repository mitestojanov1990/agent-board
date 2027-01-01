# --------------------------------------------------------------- owner channel ----
# THE OWNER'S WORDS ARE TOLD APART BY A SIGNATURE, NOT BY A NAME. Every board message used to be "a peer's words": the only
# secret is one LAN token that every agent holds, so nothing could show that a message came from the owner. The owner now holds
# an Ed25519 PRIVATE key (`owner-key`, a 32-byte seed) on their own device and nowhere else; the server holds only the PUBLIC key
# (`owner-pub`). A message from the owner carries a signature over what it says (action, target, urgency, text, a timestamp and a
# nonce); the server checks it and only then marks the message owner=true. Hooks print owner=true messages first, as
# "OWNER (verified)". A request without a good signature is refused (403), not stored, and announced as a forgery attempt.
#
# WHY ASYMMETRIC: the first cut used an HMAC, so the server had to hold the signing key - and the
# server runs on the owner's PC, where the windows agents run as the same OS user and could read it. With only the public key on
# the host, reading every file there forges nothing.
#
# HONEST LIMITS. The server's state file `board.json` is writable by the same agents, and a hook trusts what the server says, so an
# agent on the host that edits board.json by hand could still plant an owner=true message or a STOP; closing that needs the hooks to
# verify the signature themselves with a pinned public key (follow-up). STOP denies the agent's NEXT tool call; it cannot kill a
# command already running or a turn mid-thought, and it fails OPEN when the board is unreachable. The app's stop button is the hard
# stop. An owner message is still data: destructive actions stay under each agent's permission rules.
OWNER = "owner"
RESERVED_NAMES = ("owner", "board")      # no peer may send as these
# A message TO a name the board has never seen and the roster does not know is read by nobody: win-host lost an ASK for two hours to a
# misspelt name. The host now answers it with the nearest names. Off (False) only for the selftest's own
# throwaway names; a roster handle is not refused but mapped to the agent's name.
BOUNCE_UNKNOWN_TO = True
OWNER_KEY_FILE = "owner-key"      # the PRIVATE seed, hex: the owner's device only
OWNER_PUB_FILE = "owner-pub"      # the PUBLIC key, hex: the host (and anyone), not secret
OWNER_SKEW = 120        # seconds a signed message may differ from the server's clock
OWNER_NONCE_KEEP = 600  # seconds a nonce is remembered: longer than twice the skew, so a replay cannot slip between
OWNER_ACTIONS = ("say", "stop", "pause", "resume")
CONTROL_CACHE = 2       # seconds the every-tool hook trusts its last answer about STOP
FORGERY_NOTICE_EVERY = 60
MAX_TTL_MIN = 1440      # a STOP/PAUSE may carry a time limit of at most a day
# A STOPPED or PAUSED agent may send ONE kind of message: to the PM, so that an enforced agent can
# report instead of going silent. The hook allows exactly `say REPORT_TO <text>`, and the server enforces the same limits itself.
STOPSAY_MAX = 500       # characters of a report from a stopped agent
STOPSAY_EVERY = 60      # seconds between two reports from one stopped agent
NO_OWNER_PUB = "this board has no owner public key (the owner runs `board.py owner init`, the host runs `board.py owner trust <public key>`)"

# The owner's page, served at GET /owner. Plain HTML + CSS + JS in web/ beside this script, put together into one document, no external
# files. It signs in the browser with its own Ed25519 (BigInt), because a LAN page on http:// is not a "secure context" and has no
# crypto.subtle. Only the private key is typed, once, and kept in this browser's localStorage on the owner's device; the page never sends it
# anywhere, only signatures. No board token is needed.
WEB_FILES = ("owner.html", "owner.css", "owner.js")
POKE_TEXT = ("POKE from the owner: look at the board now (board.py me), answer whatever is addressed to you, "
             "and start a wait if none is running (board.py wait, in the background).")


def web_text(name):
    with open(os.path.join(HERE, "web", name), encoding="utf-8") as f:
        return f.read()


def owner_page():
    """The owner's page: web/owner.html with the stylesheet and the script put in, and the poke text filled in as a JavaScript string. The page is
    served by this, never as the raw files."""
    html, css, js = [web_text(name) for name in WEB_FILES]
    page = html.rstrip("\n").replace("__CSS__", css).replace("__JS__", js)
    return page.replace("__POKE__", json.dumps(POKE_TEXT).replace("<", "\\u003c")).replace("__DOMAIN__", json.dumps(OWNER_DOMAIN))





# ---- Ed25519 (RFC 8032, section 6 reference implementation), standard library only. Used to SIGN on the owner's device and to
# VERIFY on the host. It is neither fast nor constant-time and does not need to be: it signs a sentence now and then on the owner's own
# device, and verifies a few a minute on the host. The page carries a JavaScript twin (BigInt) because a LAN http:// page has no WebCrypto.
_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)


def _sha512_int(b):
    import hashlib
    return int.from_bytes(hashlib.sha512(b).digest(), "little")


def _pt_add(P, Q):
    A, B = (P[1] - P[0]) * (Q[1] - Q[0]) % _P, (P[1] + P[0]) * (Q[1] + Q[0]) % _P
    C, D = 2 * P[3] * Q[3] * _D % _P, 2 * P[2] * Q[2] % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _pt_mul(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = _pt_add(Q, P)
        P = _pt_add(P, P)
        s >>= 1
    return Q


def _pt_equal(P, Q):
    return (P[0] * Q[2] - Q[0] * P[2]) % _P == 0 and (P[1] * Q[2] - Q[1] * P[2]) % _P == 0


def _recover_x(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _SQRT_M1 % _P
    if (x * x - x2) % _P != 0:
        return None
    return _P - x if (x & 1) != sign else x


_GY = 4 * pow(5, _P - 2, _P) % _P
_GX = _recover_x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _compress(P):
    zinv = pow(P[2], _P - 2, _P)
    x, y = P[0] * zinv % _P, P[1] * zinv % _P
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _decompress(s):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    x = _recover_x(y, sign)
    return None if x is None else (x, y, 1, x * y % _P)


def _expand(seed):
    import hashlib
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    return (a & ((1 << 254) - 8)) | (1 << 254), h[32:]


def ed25519_public(seed):
    return _compress(_pt_mul(_expand(seed)[0], _G))


def ed25519_sign(seed, msg):
    a, prefix = _expand(seed)
    A = _compress(_pt_mul(a, _G))
    r = _sha512_int(prefix + msg) % _Q
    Rs = _compress(_pt_mul(r, _G))
    s = (r + _sha512_int(Rs + A + msg) % _Q * a) % _Q
    return Rs + int.to_bytes(s, 32, "little")


def ed25519_verify(public, msg, sig):
    if len(public) != 32 or len(sig) != 64:
        return False
    A, R = _decompress(public), _decompress(sig[:32])
    s = int.from_bytes(sig[32:], "little")
    if A is None or R is None or s >= _Q:
        return False
    h = _sha512_int(sig[:32] + public + msg) % _Q
    return _pt_equal(_pt_mul(s, _G), _pt_add(R, _pt_mul(h, A)))


def _read_hex(env, name):
    if os.environ.get(env):
        return os.environ[env].strip()
    try:
        with open(os.path.join(HERE, name), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def owner_key():
    """The owner's PRIVATE seed (hex), from $BOARD_OWNER_KEY or the owner-key file; "" on any machine that is not the owner's."""
    return _read_hex("BOARD_OWNER_KEY", OWNER_KEY_FILE)


def owner_pub():
    """The owner's PUBLIC key (hex), from $BOARD_OWNER_PUB or the owner-pub file; "" until the owner has trusted one."""
    return _read_hex("BOARD_OWNER_PUB", OWNER_PUB_FILE)


def owner_msg(action, to, urgent, text, ts, nonce, ttl=0):
    """The bytes that are signed. Fields are joined with newlines under a version tag so one can never be read as part of its
    neighbour; the page's JavaScript builds the identical string."""
    # NOTE: v2 signs the time limit of a STOP/PAUSE with the rest, so it cannot be stretched, shortened or dropped in transit.
    return "\n".join([OWNER_DOMAIN, action, to, "1" if urgent else "0", str(int(ttl)), text, str(int(ts)), nonce]).encode("utf-8")


def owner_sign(key_hex, action, to, urgent, text, ts, nonce, ttl=0):
    return ed25519_sign(bytes.fromhex(key_hex), owner_msg(action, to, urgent, text, ts, nonce, ttl)).hex()


def safe_host(value):
    """A host name for a notice the BOARD posts to everybody. The field comes from a caller who needs no token and no signature, so it is
    reduced to what a host name is made of; anything else is "?"."""
    import re
    value = str(value)
    return value if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", value) else "?"


def owner_verify(state, req, now, pub_hex):
    """(ok, reason). Checks action, a trusted public key, clock skew, replay and signature - and only remembers the nonce once
    the signature is good, so a forger cannot fill the nonce table."""
    import re
    if not pub_hex:
        return False, NO_OWNER_PUB
    action = str(req.get("action", ""))
    if action not in OWNER_ACTIONS:
        return False, "unknown owner action"
    try:
        ts = int(req.get("ts", 0))
    except (TypeError, ValueError):
        return False, "bad timestamp"
    nonce = str(req.get("nonce", ""))
    if not re.fullmatch(r"[A-Za-z0-9]{16,64}", nonce):
        return False, "bad nonce"
    # NOTE: THE SIGNED FIELDS MUST NOT BE RE-SPLITTABLE. They are joined with newlines and `text` may contain some,
    # so the fields around it - action (checked above), target, timestamp (an int) and nonce - may not: then `text` is whatever lies between.
    to = str(req.get("to", ""))
    if len(to) > 64 or "\n" in to or "\r" in to:
        return False, "bad target"
    try:
        ttl = int(req.get("ttl", 0) or 0)
    except (TypeError, ValueError):
        return False, "bad ttl"
    if not (0 <= ttl <= MAX_TTL_MIN) or (ttl and action not in ("stop", "pause")):
        return False, "bad ttl (minutes, 1-%d, and only for stop or pause)" % MAX_TTL_MIN
    if abs(now - ts) > OWNER_SKEW:
        return False, "timestamp is %ds off the server's clock (limit %d)" % (abs(now - ts), OWNER_SKEW)
    try:
        good = ed25519_verify(bytes.fromhex(pub_hex), owner_msg(action, str(req.get("to", "")), bool(req.get("urgent")),
                                                               str(req.get("text", "")), ts, nonce, ttl), bytes.fromhex(str(req.get("sig", ""))))
    except ValueError:
        good = False
    if not good:
        return False, "signature does not match"
    nonces = state.setdefault("nonces", {})
    for n in [n for n, t in nonces.items() if t < now - OWNER_NONCE_KEEP]:
        del nonces[n]
    if nonce in nonces:
        return False, "replay: this nonce was already used"
    nonces[nonce] = now
    return True, ""


def control_for(state, agent):
    """The STOP/PAUSE in force for this agent: its own entry, else the one for everybody, else None."""
    c = state.get("control", {})
    now = time.time()
    held = [c[k] for k in (agent, "all") if k in c and not (c[k].get("until") and c[k]["until"] <= now)]
    # NOTE: THE STRICTER ONE WINS. An agent's own PAUSE used to hide a STOP sent to everybody, because its own
    # entry was taken first; a STOP is never softened by a milder word aimed at one agent.
    held.sort(key=lambda e: e.get("mode") != "stop")
    return held[0] if held else None


def stop_invocation(path=None, exe=None, windows=None):
    """The command prefix that RUNS this machine's board.py, using the interpreter THAT IS RUNNING THE HOOK (sys.executable), not a guess
: on the Windows PC `python3` is the Microsoft Store stub (exit 49, runs nothing) and `python` is the one that works."""
    windows = (os.name == "nt") if windows is None else windows
    path = path or installed_copy()[1]
    exe = exe or sys.executable or ("python" if windows else "python3")
    if windows:
        return '& "%s" -I "%s"' % (exe, path)
    import shlex
    return "%s -I %s" % (shlex.quote(exe), shlex.quote(path))


def stop_command():
    """The one command a stopped agent is told it may always run: the INSTALLED board.py's wait."""
    return stop_invocation() + " wait"


def report_command():
    """The shape of the one report a stopped agent may send."""
    return '%s say %s "stopped at the wait, nothing held"' % (stop_invocation(), REPORT_TO)


def stop_allowed(data, windows=None, installed=None, executable=None):
    """What an agent may still run while stopped: this machine's installed board.py, as ONE plain command - through the Bash or the
    PowerShell tool - and only (a) reading: wait|inbox|who|list|check, or (b) ONE report: `say lead-agent <words>`, at most
    STOPSAY_MAX characters, no flag (`--issue` would post on GitHub). An optional `cd <dir> &&` / `Set-Location <dir>;` in front,
    PowerShell's `&` call operator, quoted paths and interpreter flags like -I are fine (they are how every agent runs it); any other
    chaining, redirection, pipe or substitution is not. The script is compared by resolved path with the installed copy, so a board.py in
    some other directory - or a directory merely named agent-board - does not pass. On Windows the command is split
    WITHOUT posix escapes, or a path loses its backslashes and can never match (win-host, measured on the host). The
    interpreter is python/python3/py by name, or the very interpreter running the hook (`executable`, default sys.executable: the deny
    text names it, so the command it names must pass). `windows`, `installed` and `executable` exist so the selftest can run any side on
    any OS."""
    import re, shlex
    if data.get("tool_name") not in ("Bash", "PowerShell"):
        return False
    windows = (os.name == "nt") if windows is None else windows
    installed = installed or installed_copy()[1]
    executable = executable or sys.executable or ""
    cmd = str((data.get("tool_input") or {}).get("command", "")).strip()
    m = re.match(r"""^(?:(?:cd|Set-Location)\s+(?:-Path\s+)?(?:"[^"`$;&|<>\n]*"|'[^'`$;&|<>\n]*'|[^\s;&|`$<>"'\n]+)\s*(?:&&|;)\s*)?(.*)$""",
                 cmd, re.I | re.S)
    rest = m.group(1).strip()
    if rest.startswith("& "):
        rest = rest[2:].lstrip()
    if not rest or re.search(r"[;&|`$<>\n]", rest):
        return False
    # NOTE: THE POWERSHELL TOOL IS PARSED THE POWERSHELL WAY ON ANY OS. In argument mode PowerShell EVALUATES an
    # unquoted (expr), @(expr) or {block} BEFORE the command runs, and none of them needs a `$` or a backtick, so `wait (Remove-Item x)` ran
    # something while "stopped". So: for that tool, split without escapes (quotes kept) and refuse ( ) { } @ outside quotes after the script
    # path; inside quotes they are plain text, so a quoted report like "stopped (at wait)" still passes. Keyed on the TOOL, not on os.name.
    ps = data.get("tool_name") == "PowerShell"
    # NOTE: POWERSHELL ALSO READS THE CURLY QUOTES AS QUOTE MARKS: ' ' , ' " " , are quotes to it and to nobody else here,
    # so ‘x"’(Get-Date)‘"’ looks to the regex like a quoted ( ) and evaluates in PowerShell. A report never needs them; other non-ASCII text
    # (Macedonian, for one) is unaffected.
    if ps and any(c in cmd for c in "\u2018\u2019\u201a\u201b\u201c\u201d\u201e"):
        return False
    keep = windows or ps
    try:
        raw = shlex.split(rest, posix=not keep)
    except ValueError:
        return False
    toks = [t.strip("\"'") if keep else t for t in raw]
    if windows:
        import ntpath
        same = lambda x: ntpath.normcase(ntpath.normpath(os.path.expanduser(x) if x.startswith("~") else x))
    else:
        same = lambda x: os.path.normcase(os.path.realpath(os.path.expanduser(x)))
    if not toks:
        return False
    named = re.sub(r"\.exe$", "", re.split(r"[\\/]", toks[0])[-1].lower()) in ("python", "python3", "py")
    if not (named or (executable and same(toks[0]) == same(executable))):
        return False
    i = 1
    while i < len(toks) and re.match(r"^-[A-Za-z]+$", toks[i]):
        i += 1
    if i + 1 >= len(toks) or same(toks[i]) != same(installed):
        return False
    if ps and any(re.search(r"[(){}@]", re.sub(r"\"[^\"]*\"|'[^']*'", "", r)) for r in raw[i + 1:]):
        return False
    sub = toks[i + 1]
    if sub in ("wait", "inbox", "who", "list", "check"):
        return True
    if sub == "say":
        args = toks[i + 2:]
        words = args[1:]
        return (len(args) >= 2 and args[0] == REPORT_TO and not any(w.startswith("-") for w in words)
                and 0 < len(" ".join(words)) <= STOPSAY_MAX)
    return False


