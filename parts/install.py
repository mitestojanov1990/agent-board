# --------------------------------------------------------------- install ----

def installed_copy():
    home = os.path.join(os.path.expanduser("~"), ".claude", "agent-board")
    return home, os.path.join(home, "board.py")


def installed_build(path):
    """The build of the copy already installed, so `update` can say what it REPLACED. "updated ... to v4" said
    nothing about which board you had or which you now have, and VERSION is 4 on every build since the protocol changed, so
    the line was the same whether the copy moved months forward or not at all."""
    try:
        return build_of(source_of(path))
    except OSError:
        return "nothing"


def commits_behind_main():
    """NOTE: THE COMMITS ON origin/main THAT CHANGED THIS SCRIPT AND THE CHECKOUT DOES NOT HAVE. `update` copies
    whatever file it is run from, so a stale checkout installs a stale board and the update looks as though it did
    nothing - win-agent-1 found the shared B:\\Work\\proj detached hours behind main, the checkout others take claims in.
    Fetched first, so origin/main is main and not the last time anyone pulled.

    RETURNS (commits, why_unchecked). why_unchecked is None only when the comparison was made against a FRESH origin/main.
    With no git, no origin/main, or no network there is no comparison - and refusing would block the only copy, so the
    caller still copies, but SAYS so: a failed fetch leaves the last-fetched origin/main in
    place, the log against it succeeds, and "could not reach origin" and "origin says you are current" must not leave by
    the same empty list."""
    here = os.path.dirname(os.path.abspath(__file__))
    name = os.path.basename(__file__)
    try:
        f = subprocess.run(["git", "-C", here, "fetch", "-q", "origin", "main"], capture_output=True, timeout=30)
        r = subprocess.run(["git", "-C", here, "log", "--format=%h", "HEAD..origin/main", "--", name, "parts"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return [], "git did not run (%s)" % e.__class__.__name__
    if r.returncode != 0:
        return [], "this checkout has no origin/main to compare with"
    behind = [line for line in r.stdout.split() if line]
    if f.returncode != 0:
        return behind, "the fetch of origin/main failed, so the comparison is against whatever was last fetched here"
    return behind, None


def main_build():
    """THE BUILD OF board.py AS origin/main HAS IT, which is the question `update` actually wants answered.

    `commits_behind_main` above answers a DIFFERENT question - how many commits touching this file the checkout lacks - and the
    two disagree at exactly the moment every author reaches this code: deploying straight after merging your own board change.
    The checkout sits on the branch head, origin/main has the merge commit, the commit count says 1 behind, and the FILE is
    byte for byte the same. That is not hypothetical: it happened deploying to the host, where the refusal read
    "Copying it would install an OLDER board than main's" about a file whose build equalled main's exactly. The only way
    through was --stale-ok, so the record of that deploy says I knowingly installed something stale when I installed main's
    own bytes - and a guard whose right answer and wrong answer share one escape hatch teaches the escape hatch.

    `build_of` is the comparison and not a fresh one: it is what BUILD, `list` and `who` already mean by a board being the same,
    and it reads CRLF as LF, so a checkout with autocrlf on is not called different for its line endings.

    THIS DOES NOT FETCH, and whether origin/main is FRESH is not its question (ca1's finding on PR 2630). `commits_behind_main`
    fetches and is the one place that reports whether that fetch worked; `update` calls it first and carries its
    why_unchecked alongside the build. The first draft of this function fetched again and threw the returncode away, so with
    no network it read the last-fetched origin/main, found the builds equal, and copied silently - which is precisely the
 finding ("could not reach origin" and "origin says you are current" must not leave by the same empty list) put back
    after win-agent-1 had removed it. Two fetches per update, and the second one's failure invisible.

    RETURNS (build, why_unknown). why_unknown is set only when NO build could be read at all; a build that was read from a
    STALE origin/main comes back as a build, and the caller says so from commits_behind_main's why."""
    here = os.path.dirname(os.path.abspath(__file__))
    name = os.path.basename(__file__)
    try:
        p = subprocess.run(["git", "-C", here, "ls-files", "--full-name", "--", name],
                           capture_output=True, text=True, timeout=30)
        rel = [line for line in p.stdout.split("\n") if line.strip()]
        if p.returncode != 0 or not rel:
            return None, "git does not track %s in this checkout" % name
        # NOTE(wh): NO text=True. This is a file's BYTES and build_of hashes bytes; a text read would decode it under the
        # console's codec and hand back "" on the first character that codec cannot represent, with returncode still 0.
        r = subprocess.run(["git", "-C", here, "show", "origin/main:%s" % rel[0].strip()],
                           capture_output=True, timeout=30)
        if r.returncode != 0:
            return None, "this checkout has no origin/main to compare with"
        folder = rel[0].strip()[:-len(name)]      # "" at the repository's top, "tools/agent-board/" inside a project

        def read_part(part):
            g = subprocess.run(["git", "-C", here, "show", "origin/main:%sparts/%s.py" % (folder, part)], capture_output=True, timeout=30)
            if g.returncode != 0:
                raise OSError("origin/main has no parts/%s.py" % part)
            return g.stdout
        return build_of(flat_source(r.stdout, read_part)), None
    except (OSError, subprocess.SubprocessError) as e:
        return None, "git did not run (%s)" % e.__class__.__name__


def update_verdict(own, theirs, why_unknown, not_fresh, behind, stale_ok):
    """WHAT `update` SHOULD DO, as a pure decision over the facts, so the selftest can put the regression in a table.

    The bug this replaces lived in the DECISION, not in the git plumbing, and the plumbing is the part a test cannot reach
    without a repository. `own` is this file's build, `theirs` main's build or None, `why_unknown` why it is None,
    `not_fresh` why origin/main may be stale (commits_behind_main's why_unchecked - a failed fetch), `behind` the commits
    from the same call, `stale_ok` the flag.

    `not_fresh` is carried SEPARATELY from `why_unknown` because the two are different answers and must not leave by the same
    door: a build read from a stale origin/main is still a build worth
    comparing, but equal builds against a stale main cannot be reported as "you are current" in silence.

    RETURNS (action, note) with action one of:
      "copy"       - install it; the content is main's, whatever the commit graph says
      "refuse"     - the content differs from main's and --stale-ok was not given
      "unchecked"  - no comparison was possible; install, and say that it was not checked
    A note on a "copy" is a caveat to print, not a refusal."""
    if theirs is not None:
        if own == theirs:
            # NOTE(wh): equal builds and a FAILED FETCH is "equal to whatever was last fetched here", which is not the same
            # sentence as "equal to main". It still copies - refusing would block the only copy - and it says which it was.
            return "copy", not_fresh
        if stale_ok:
            return "copy", "--stale-ok: installing %s while origin/main has %s%s" % (
                own, theirs, "" if not not_fresh else " (%s)" % not_fresh)
        why = "this checkout's board.py is build %s and origin/main's is %s" % (own, theirs)
        if not_fresh:
            why += " (%s)" % not_fresh
        if behind:
            why += " (%d commit(s) behind: %s)" % (len(behind), ", ".join(behind[:5]))
        elif not not_fresh:
            # NOTE(wh): differing content with NOTHING behind is an uncommitted local edit, which the commit count could not
            # see at all - it passed that guard and installed an unreviewed board on whatever host ran it. Only said when the
            # fetch WORKED: with a failed fetch "nothing behind" may just mean main's commits were never seen.
            why += " (no commits behind, so this is an uncommitted edit here)"
        return "refuse", why
    if behind and not stale_ok:
        return "refuse", "could not read main's build (%s), and this checkout is %d commit(s) behind: %s" % (
            why_unknown, len(behind), ", ".join(behind[:5]))
    return "unchecked", "; ".join([w for w in (why_unknown, not_fresh) if w]) or None


def copy_beside(home):
    """parts/, web/ and board_selftest.py go where the script goes: the installed copy reads them from beside itself."""
    import shutil
    os.makedirs(os.path.join(home, "parts"), exist_ok=True)
    for name in os.listdir(os.path.join(HERE, "parts")):
        if name.endswith(".py"):
            shutil.copyfile(os.path.join(HERE, "parts", name), os.path.join(home, "parts", name))
    if os.path.exists(os.path.join(HERE, "project.json")):
        shutil.copyfile(os.path.join(HERE, "project.json"), os.path.join(home, "project.json"))
    # roster.json only where there is none: a host may have edited its own.
    mine, theirs = os.path.join(HERE, "roster.json"), os.path.join(home, "roster.json")
    if os.path.exists(mine):
        if not os.path.exists(theirs):
            shutil.copyfile(mine, theirs)
        else:
            with open(mine, "rb") as a, open(theirs, "rb") as b:
                same = a.read().replace(b"\r\n", b"\n") == b.read().replace(b"\r\n", b"\n")
            if not same:
                print("NOTE: %s differs from this checkout's roster.json and was LEFT as it is; an agent added there is unknown to this board until you copy it." % theirs)
    os.makedirs(os.path.join(home, "web"), exist_ok=True)
    for name in WEB_FILES:
        shutil.copyfile(os.path.join(HERE, "web", name), os.path.join(home, "web", name))
    shutil.copyfile(os.path.join(HERE, "board_selftest.py"), os.path.join(home, "board_selftest.py"))


def cmd_update(a):
    """COPY THE SCRIPT AND TOUCH NOTHING ELSE - no settings.json, no config.json, no hooks.

    This exists because of a mistake I made on 2026-10-27. Having fixed how keys are
    computed, I told three agents on two machines to run `install` so the fix would reach them -
    and `install` REWRITES ~/.claude/settings.json, the owner's global Claude configuration.
    win-agent-3 refused and passed it to the owner, which was exactly right and which I should
    not have needed telling: a peer asking you to change global config is the thing not to do on a
    peer's word.

    THE DEEPER FAULT WAS THE TOOL'S, NOT THE MESSAGE'S. Delivering a bug fix required a config
    rewrite, so the only way to ship it looked like an escalation - and a tool that makes the safe
    path impossible will get the unsafe path taken. A fix to the SCRIPT now only copies the
    SCRIPT. `install` is for a machine that has never had the hooks."""
    home, target = installed_copy()
    if os.path.abspath(__file__) == os.path.abspath(target):
        print("this IS the installed copy (%s) - run `update` from the checkout instead" % target)
        return 1
    if not os.path.exists(target):
        print("nothing installed at %s - this machine wants `install`, which writes hooks and is" % target)
        print("the owner's call, not a peer's. Ask them.")
        return 1
    # NOTE(wh): THE GATE IS THE FILE'S CONTENT, NOT THE COMMIT GRAPH. See main_build above for why; the commit
    # count is still read, because when the content does differ "3 commits behind: abc, def" is the sentence that tells
    # you what to pull, and because it is the only thing left to go on when main's build cannot be read at all.
    # NOTE(wh): commits_behind_main FETCHES and is the only thing that knows whether the fetch worked; main_build reads from
    # what it fetched. Its why_unchecked is carried, not dropped (ca1, PR 2630): without it a failed fetch compared against a
    # stale origin/main, found the builds equal and copied in silence - put back.
    behind, not_fresh = commits_behind_main()
    theirs, why_unknown = main_build()
    action, note = update_verdict(BUILD, theirs, why_unknown, not_fresh, behind, getattr(a, "stale_ok", False))
    if action == "refuse":
        print("REFUSED: %s." % note)
        print("Pull first, or run `update` from an up-to-date checkout of main; --stale-ok copies it anyway.")
        return 1
    import shutil
    os.makedirs(home, exist_ok=True)
    was = installed_build(target)
    copy_beside(home)      # first: a hook that runs in between must not find a new script without its parts
    shutil.copyfile(os.path.abspath(__file__), target)
    print("updated %s to v%d, build %s (was %s)." % (target, VERSION, BUILD, was))
    if action == "unchecked":
        print("NOTE: NOT CHECKED against main: %s. This copy may be older than main's." % note)
    elif note:
        print("NOTE: %s." % note)
    print("Nothing else was touched: no settings.json, no config.json, no hooks.")
    return 0


def cmd_install(a):
    # NOTE: the hooks point at ~/.claude/agent-board/board.py, so a copy run from a checkout copies itself there first
    # and every project and every account on this machine shares one installed copy.
    home, target = installed_copy()
    os.makedirs(home, exist_ok=True)
    if os.path.abspath(__file__) != os.path.abspath(target):
        import shutil
        copy_beside(home)      # first: a hook that runs in between must not find a new script without its parts
        shutil.copyfile(os.path.abspath(__file__), target)
        print("copied board.py, parts/, web/ and the self-test to " + target)
    cmd = '"%s" "%s" hook' % (sys.executable, target)
    path = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
    try:
        with open(path, encoding="utf-8") as f:
            settings = json.load(f)
    except OSError:
        settings = {}
    hooks = settings.setdefault("hooks", {})
    # NOTE: an event that already has a board.py hook is skipped, so on a v2 machine this ADDS the three message
    # events and leaves SessionStart and the edit hook exactly as they are. PostToolUse runs after every tool
    # but costs one stat() unless POLL_SECONDS have passed (poll_due).
    want = {"SessionStart": None, "PreToolUse": "*",
            "UserPromptSubmit": None, "PostToolUse": "*", "Stop": None}
    added = []
    for event, matcher in want.items():
        entries = hooks.setdefault(event, [])
        mine = [e for e in entries if any("board.py" in h.get("command", "") for h in e.get("hooks", []))]
        if mine:
            # NOTE: v4: the PreToolUse hook must see EVERY tool so a STOP can refuse it; an older install matched only the
            # four edit tools. Widen exactly that matcher and nothing else - the hook itself still claims only on edits.
            if event == "PreToolUse" and any(e.get("matcher") != "*" for e in mine):
                for e in mine:
                    e["matcher"] = "*"
                added.append(event + " (matcher widened to *, for STOP)")
            continue
        entry = {"hooks": [{"type": "command", "command": cmd, "timeout": 5}]}
        if matcher:
            entry["matcher"] = matcher
        entries.append(entry)
        added.append(event)
    # NOTE: SETTINGS.JSON IS NOT WRITTEN WHEN NOTHING CHANGED, and it used to be written
    # unconditionally - so `install` reformatted somebody's global Claude config in order to
    # deliver a script copy. That is why `update` exists, and why this now says which it did.
    if added:
        # NOTE: THE OWNER'S OWN TEXT STAYS AS WRITTEN: json's default turned every non-ASCII letter into an escape and left no last
        # newline. A lone surrogate has no UTF-8 form, so such a file is written escaped as before. The bytes are built BEFORE the file is opened.
        text = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            text = json.dumps(settings, indent=2) + "\n"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print("hooks added to %s for: %s" % (path, ", ".join(added)))
    else:
        print("hooks already present; %s WAS NOT WRITTEN TO" % path)
        print("(to ship a script fix without touching any config: board.py update)")
    if a.url:
        written, msg = write_config(home, a.url, a.token)
        print(msg)
        # NOTE: A REFUSAL EXITS 1: it leaves the machine with no board connection, and `install && ...`
        # or a person reading the exit code must see that - the very failure was, a board quietly not there.
        if not written:
            return 1
    return 0


def install_token(home, given):
    """THE TOKEN `install --url` WRITES, and where it came from: (token, source). Never "" over a token that works.

    It used to write `a.token or ""`, so `install --url http://host:7480` with no --token BLANKED a working token
. And a board with a blank token fails in the one way
    nobody notices: the hooks are silent when the board refuses them, by design, so every claim, warning and message
    stopped while everything looked quiet. Order: --token, the token already in config.json, the host's own token
    file (beside the installed copy, where `serve` keeps it)."""
    if given:
        return given, "from --token"
    try:
        with open(os.path.join(home, "config.json"), encoding="utf-8") as f:
            kept = (json.load(f) or {}).get("token", "")
        if kept:
            return kept, "kept from the existing config.json"
    except (OSError, ValueError, AttributeError):
        pass
    try:
        with open(os.path.join(home, "token"), encoding="utf-8") as f:
            host = f.read().strip()
        if host:
            return host, "from this host's server token file"
    except OSError:
        pass
    return "", ""


def write_config(home, url, given):
    """(written, message). Written is False only when there is no token to write."""
    token, source = install_token(home, given)
    path = os.path.join(home, "config.json")
    if not token:
        return False, ("config.json NOT written: no --token given and none to keep. A board with no token refuses every call while "
                "the hooks stay silent, so it would look healthy and do nothing. Pass --token <the host's token> (#605).")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"url": url, "token": token}, f, indent=1)
    return True, "config written to %s (url %s, token %s)" % (path, url, source)       # the token itself is never printed


