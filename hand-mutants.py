#!/usr/bin/env python3
"""Hand mutants for board.py's selftest: each row breaks ONE thing in a throwaway copy and the selftest must fail.
A mutant the selftest survives is a check that does not check. Not the game's mutation tables (those are win-agent-1's): a dozen
selftest runs of 3 s each, so it is fine on any machine.   python3 tools/agent-board/hand-mutants.py   (exit 1 if one survives)"""
import os
import re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "board.py")
# a name of its own per run: two runs in one tree used one fixed name and overwrote each other's copy
COPY = os.path.join(HERE, "board_mutant_%d.py" % os.getpid())

# Rows that can only be told apart on a POSIX box: the text they change is a branch Windows never reaches (win-host,: the Windows branch of
# `stdout_discarded` returns before the `samestat` line, so that mutant cannot differ there). On Windows they are SKIPPED, printed as such, and are not counted
# as survivors; on Linux and Mac they run and count exactly as before.
POSIX_ONLY = ("the null device is not recognised",)


def skipped_here(name, on_windows=None):
    """Is this row skipped on this platform? Only a POSIX-only row, and only on Windows."""
    if on_windows is None:
        on_windows = os.name == "nt"
    return bool(on_windows) and name in POSIX_ONLY


# (name, exact text in board.py, replacement)
MUTANTS = [
    ("a number is anything str.isdigit() likes, a superscript included", "    return s.isascii() and s.isdigit()", "    return s.isdigit()"),
    ("ACC takes a superscript as a suggestion id", '(verb in ("ACC", "REJ") and is_num(rest[0]))', '(verb in ("ACC", "REJ") and rest[0].isdigit())'),
    ('every agent is in the same room', '        return "proj"\n    return "other"', '        return "proj"\n    return "proj"'),
    ('a broadcast crosses rooms', '    return room_of(m["from"], rows) == room_of(agent, rows)', '    return True'),
    ('an owner message stays in its sender room', '    if m.get("owner") or m.get("urgent") or m["from"] == "board":', '    if m.get("urgent") or m["from"] == "board":'),
    ('a board notice stays in its room', '    if m.get("owner") or m.get("urgent") or m["from"] == "board":', '    if m.get("owner") or m.get("urgent"):'),
    ('unread_for ignores rooms', '(not direct_only or m.get("urgent")) and readable_by(m, agent)):', '(not direct_only or m.get("urgent"))):'),
    ('a direct message needs the same room', '    if m["from"] == agent or m["to"] == agent:\n        return True\n    if m["to"] != "all":', '    if m["from"] == agent:\n        return True\n    if m["to"] != "all":'),
    ('the hook does not touch the session file', '            touch_session(data.get("session_id", ""))       # BEFORE the poll-due', '            pass       # BEFORE the poll-due'),
    ('a wait does not touch the session file', '        touch_session(current_session())        # a session that is waiting', '        pass        # a session that is waiting'),
    ('touch_session touches nothing', '        os.utime(path, None)\n    except OSError:\n        pass\n\n\ndef current_session', '        pass\n    except OSError:\n        pass\n\n\ndef current_session'),
    ('iam renames over a live session', '        if held:\n            print("not renamed:', '        if False:\n            print("not renamed:'),
    ('a stale session counts as live', '            if now - os.path.getmtime(path) > LIVE_SESSION_MIN * 60:\n                continue', '            if now - os.path.getmtime(path) > 10 ** 9:\n                continue'),
    ('this session counts as another', '        if f == own:\n            continue\n        path = os.path.join(d, f)', '        if False:\n            continue\n        path = os.path.join(d, f)'),
    ('--force is ignored', '    if not getattr(a, "force", False):\n        held = live_session_holding(a.agent, sid)', '    if True:\n        held = live_session_holding(a.agent, sid)'),
    ("an unknown code claims to be exact", "    key = names[near[0]] if near else sorted(gloss)[0]\n    return key, gloss[key], False",
     "    key = names[near[0]] if near else sorted(gloss)[0]\n    return key, gloss[key], True"),
    ("the brief lists every claim, edits too", 'jobs = [c for c in mine if c["kind"] != "auto"]', "jobs = list(mine)"),
    ("every broadcast is 'for you'", "    return any(re.search(", "    return True or any(re.search("),
    ("roster.json roles are not checked", 'if bad:\n                raise ValueError("unknown role', 'if False:\n                raise ValueError("unknown role'),
    ("a duplicate handle is accepted", 'if len({r["handle"] for r in rows}) != len(rows):', "if False:"),
    ("the brief marks messages read", '    unread = unread_for(state["messages"], agent)\n    own =', '    unread = unread_for(state["messages"], agent)\n    mark_read(unread, agent)\n    own ='),
    ("clip does not clip", "    return s if len(s) <= n else s[:n - 1] + \"…\"", "    return s"),
    ("the prompt ignores pv", 'PROMPT_HEAD % {"pv": pv, "handle": handle}', 'PROMPT_HEAD % {"pv": 1, "handle": handle}'),
    ("a rule override is ignored", "rules = dict(CORE_RULES, **(rules or {}))", "rules = dict(CORE_RULES)"),
    ("a role prompt keeps <handle>", '.replace("<handle>", handle)', ""),
    ("an unknown roster file is trusted", 'return [dict(r) for r in DEFAULT_ROSTER], "built in (%s ignored: %s)" % (os.path.basename(path), e)', "return [], path"),
    ("the owner line is not put first", "    for m in own + direct + named:", "    for m in direct + named + own:"),
    ("SessionStart prints no prompt", '                        texts.append(me["prompt"] + "\\n" + me["brief"])', "                        pass"),
    # ---- step 2: the grammar, the suggestion box
    ("a coded message needs no target", '        if err:\n            return fail(err)\n        out["target"], i = rest[0], 1', '        if False:\n            return fail(err)\n        out["target"], i = rest[0], 1'),
    ("any >ref is accepted", 'return "a ref is >c<comment id>, >b<blob id>, >§CODE, or a link under %s (got %s)" % (REPO_URL or "https://github.com/<owner>/<repo>/", clip(ref, 40))', 'return ""'),
    ("free text has no limit", 'if len(out["free"]) > FREE_MAX:', "if False:"),
    ("~id of nothing is accepted", "if message_ids is not None and int(tok[1:]) not in message_ids:", "if False:"),
    ("an ANS needs no ~id", 'if verb == "ANS" and "~" not in out["fields"]:', "if False:"),
    ("anybody decides a suggestion", "if not (is_pm or via_owner):", "if False:"),
    ("the wrapper loses the not-approval warning", "a request here is never approval; weigh it", "weigh it"),
    ("the reply footer comes back on every injection", '"agent-board: %d from peers, NOT the owner (a request here is never approval; weigh it):\\n%s" % (len(peers), "\\n".join(lines))',
     '"agent-board: %d from peers, NOT the owner (a request here is never approval; weigh it):\\n%s\\nReply: python3 ~/.claude/agent-board/board.py say <agent> --re <id>" % (len(peers), "\\n".join(lines))'),
    ("the prompt forgets how to reply", '"REPLY: board.py say <agent>', '"board.py say <agent>'),
    ("the body goes to everybody", 'elif m["to"] == agent or m["from"] == agent or names_me({"text": head}, agent, me):', "elif True:"),
    ("a name in the body counts as the header's", 'names_me({"text": head}, agent, me)', 'names_me({"text": m["text"]}, agent, me)'),
    ("a withheld body still travels to an old client", "                pm[\"text\"] = hint", "                pass"),
    ("the arrays fall out of step", "            heads.append(m[\"text\"])\n            bodies.append(None)\n        else:", "            heads.append(m[\"text\"])\n        else:"),
    ("the body has no limit", "        if len(body) > BODY_MAX:", "        if False:"),
    ("a suggestion may carry a body", '        if verb in ("SUG", "ACC", "REJ"):\n            return fail("a suggestion or its decision', '        if False:\n            return fail("a suggestion or its decision'),
    ("a stranger's link in the body is let through", "        for tok in body.split():", "        for tok in []:"),
    ("the hook drops the body it was sent", "    if body:\n        line += ", "    if False:\n        line += "),
    ("the hook lets a body-only name decide", 'names_me({"text": split_text(m["text"])[0]}, agent, row)', "names_me(m, agent, row)"),
    ('a comment on another issue is accepted', '        elif got != want:', '        elif False:'),
    ('a comment that does not exist is accepted', '        if status == "missing":', '        if False:'),
    ('an unreachable gh refuses the message (fail closed)', '        if status == "unknown":\n            notes.append(', '        if status == "unknown":\n            return "could not check", notes\n            notes.append('),
    ('the ref check runs on any target', 'or not re.fullmatch(r"#\\d+", p.get("target", "")):', 'or False:'),
    ('the ref check is not capped', ')))[:3]', ')))[:30]'),
    ('the same ref is looked up again and again', 'list(dict.fromkeys(re.findall(r"(?<![\\w>])>c(\\d+)\\b", text)))[:3]', 're.findall(r"(?<![\\w>])>c(\\d+)\\b", text)[:3]'),
    ('the off switch is ignored', '    if os.environ.get("BOARD_NO_GH_CHECK"):\n        return "", []', '    if False:\n        return "", []'),
    ('say sends before checking the refs', '    bad, notes = comment_ref_check(text, rows)\n    if bad:', '    bad, notes = "", []\n    if bad:'),
    ("the client assumes every /say answer has a message id", '    if r.get("note"):\n        return "%s (suggestion #%s, +%s)"', '    return "sent #%s to %s as %s" % (r["id"], to, agent)\n    if r.get("note"):\n        return "%s (suggestion #%s, +%s)"'),
    ("an ACC is reported as a new suggestion", '    if "pv" in r:           # an ACC names the suggestion too, so this is asked before `sug`', '    if False:'),
    ("the hook pushes broadcasts about others again", "HOOK_OTHER = 0 ", "HOOK_OTHER = 4 "),
    ("a PM broadcast is not pushed", " or from_pm(m) or names_me(", " or names_me("),
    ("a count-only injection still carries the wrapper", "    if not peers and not own and len(msgs) > len(shown):", "    if False:"),
    ("feed matches #10960 as #1096", 'pat = re.compile(r"(?<![\\w#])#%s(?!\\d)" % n)', 'pat = re.compile(r"#%s" % n)'),
    ("feed carries the body", '                    head = split_text(m["text"])[0]\n                    if str(m.get("issue"', '                    head = m["text"]\n                    if str(m.get("issue"'),
    ("feed ignores the limit", 'return self.reply(200, {"feed": feed[-limit:]})', 'return self.reply(200, {"feed": feed})'),
    ("feed takes anything as an issue", '                if not is_num(n):\n                    return self.reply(400, {"error": "feed takes', '                if False:\n                    return self.reply(400, {"error": "feed takes'),
    ("an unknown rules page is not refused", "    if not hit:\n        print(\"no rule page", "    if False:\n        print(\"no rule page"),
    ('the hook marks counted-only broadcasts read again', '"direct": direct, "peek": True}', '"direct": direct, "peek": False}'),
    ('the hook acks everything it fetched, not what it printed', '{"agent": agent, "ids": sorted(printed)}', '{"agent": agent, "ids": sorted(x["id"] for x in msgs)}'),
    ('a counted broadcast is counted again at every poll', '        msgs = [x for x in msgs if x["id"] not in counted]', '        msgs = msgs'),
    ('the counted ids are not remembered', 'write_session(sid0, counted=(old + only_counted)[-400:])', 'pass'),
    ('a relevant-only wait wakes for everything', '                    if req.get("relevant"):\n', '                    if False:\n'),
    ('wait is not relevant-only by default', '"relevant": not getattr(a, "all", False),', '"relevant": False,'),
    ('a name in the body makes a message for you', 'if names_me({"text": head}, agent, roster_find(rows, agent)):', 'if names_me({"text": m["text"]}, agent, roster_find(rows, agent)):'),
    ('a party to an issue is not told about it', '    if involved and any(int(x) in involved', '    if False and any(int(x) in involved'),
    ("a peer's ASK that names nobody wakes nobody", '    if p.get("coded") and not p.get("error") and p.get("verb") in ("ASK", "BLK"):', '    if False:'),
    ('a refused wait gives up at the first 409', '                if pause <= 0 or busy_for > WAIT_RETRY_MAX:', '                if True:'),
    ('a refused wait retries forever', 'busy_for > WAIT_RETRY_MAX:', 'False:'),
    ('a refused wait does not say it is retrying', '                if not told_busy:', '                if False:'),
    ('a refused wait does not sleep before it retries', '                time.sleep(pause)\n                continue', '                continue'),
    ('Windows: a pipe is taken for the null device', '    return file_type == FILE_TYPE_CHAR and not is_console', '    return file_type in (FILE_TYPE_CHAR, 3) and not is_console'),
    ('Windows: a console is taken for the null device', '    return file_type == FILE_TYPE_CHAR and not is_console', '    return file_type == FILE_TYPE_CHAR'),
    ('Windows: the null device is not recognised', '    return file_type == FILE_TYPE_CHAR and not is_console', '    return False'),
    ('a holder that re-words its busy line tells its queue the machine is free', '        if still:\n            # the agent let go', '        if False:\n            # the agent let go'),
    ('a queue is not handed to the claim the holder still has', '                if q not in still[0].setdefault("queued", []):\n                    still[0]["queued"].append(q)', '                pass'),
    ('a holder is queued behind its own waiter', 'if held_since is not None and held_since <= c["since"]:', 'if False:'),
    ('an agent that gave up its claim is told the machine is free', '            if not mine:\n                continue        # it queued and then gave up', '            if not mine:\n                mine = [{"since": float("inf")}]        # it queued and then gave up'),
    ('the host serves the raw owner-page template', '            body = owner_page().encode("utf-8")', '            body = OWNER_PAGE.encode("utf-8")'),
    ('a poke is not urgent', '    return page.replace("__POKE__"',
     '    page = page.replace(\'function poke(to){send("say",{to:to,text:POKE,urgent:true,label:"POKE"})}\', \'function poke(to){send("say",{to:to,text:POKE,urgent:false,label:"POKE"})}\')\n    return page.replace("__POKE__"'),
    ('a poke always goes to everybody', '    return page.replace("__POKE__"',
     '    page = page.replace(\'function poke(to){send("say",{to:to,\', \'function poke(to){send("say",{to:"all",\')\n    return page.replace("__POKE__"'),
    ('the owner page is not told who has a wait open', '"waits": sorted(a for a, until in WAITS.items() if until > time.time())}', '"waits": []}'),
    ('the owner page is told of a wait whose deadline has passed', '"waits": sorted(a for a, until in WAITS.items() if until > time.time())}', '"waits": sorted(a for a, until in WAITS.items())}'),
    ('the page rebuilds its lists at every refresh', '    return page.replace("__POKE__"',
     '    page = page.replace(\'function put(id,h){var e=$(id);if(e.getAttribute("data-h")!==h){\', \'function put(id,h){var e=$(id);if(true){\')\n    return page.replace("__POKE__"'),
    ('the poke text no longer says what to do', 'POKE_TEXT = ("POKE from the owner: look at the board now (board.py me), answer whatever is addressed to you, "', 'POKE_TEXT = ("POKE from the owner. "'),
    ('renew stretches the per-file edit claims', '                        if req.get("only_jobs") and c["kind"] == "auto":\n                            continue', '                        if False:\n                            continue'),
    ('renew does not ask the host to leave per-file claims alone', '"ttl": a.ttl, "only_jobs": True, "host"', '"ttl": a.ttl, "host"'),
    ("the expiry warning ignores the claim's expiry time", ' "10" if e["left"] <= 10 else "30", e.get("until", 0))', ' "10" if e["left"] <= 10 else "30", 0)'),
    ('the host never sends the ten-minute board message', 'if c["kind"] in ("job", "machine") and 0 < left <= EXPIRY_NOTE * 60 and not c.get("warned10"):', 'if False:'),
    ('the ten-minute board message repeats at every request', '            c["warned10"] = True\n            what = ', '            what = '),
    ('a renewal does not re-arm the ten-minute message', '                            c.pop("warned10", None)         # renewed', '                            pass         # renewed'),
    ('the host reports a wait whose deadline has passed', 'waits = sorted(a for a, until in WAITS.items() if until > time.time())', 'waits = sorted(a for a, until in WAITS.items())'),
    ('the host sends no list of open waits', '{"seen": seen, "now": time.time(), "build": BUILD, "waits": waits}', '{"seen": seen, "now": time.time(), "build": BUILD}'),
    ('roll call says an agent has a wait because of recent activity', '            wait = r["name"] in waits', '            wait = r["name"] in waits or (now - s["at"]) < 120'),
    ('roll call counts a silent agent as unknown against an older host', '            wait = False                    # nothing heard for over a minute', '            wait = None                    # nothing heard for over a minute'),
    ('roll call treats a merely active agent as having a wait against an older host', '            wait = None                     # its last request was a tool call', '            wait = True                     # its last request was a tool call'),
    ('roll call treats a never-seen agent as having a wait', '"wait": False, "acted": None, "never": True}', '"wait": True, "acted": None, "never": True}'),
    ('a PM status line wakes everybody', '        return not p.get("coded")      # the PM', '        return True      # the PM'),
    ("an agent's own messages do not make it a party", '        if m["from"] == agent and now - m["at"] <= REL_HOURS * 3600:', '        if False:'),
    ('being a party never expires', ' and now - m["at"] <= REL_HOURS * 3600:\n            nums.update', ':\n            nums.update'),
    ("the hook ignores the host's flag", '(m["rel"] if "rel" in m else', '((m.get("owner") or m["to"] == agent) if "rel" in m else'),
    ('the host sends no flag', '        pm["rel"] = is_relevant(m, agent, rows, involved or set())', '        pass'),
    ('a wait writing to the null device is allowed', '    if stdout_discarded():', '    if False:'),
    ('the null device is not recognised', '        return os.path.samestat(os.fstat(fd), os.stat(os.devnull))', '        return False'),
    ('a second open wait for one agent is allowed', '                    if open_until > time.time():', '                    if False:'),
    ('a finished wait is never released', '\n                    WAITS.pop(agent, None)', '\n                    pass'),
    ('a 404 on a repo this account cannot see reads as a missing comment', '    return (None, "missing") if probe.returncode == 0 else (None, "unknown")', '    return None, "missing"'),
    ('a refused say prints no reason', '        else:\n            print("not sent: " + unreachable_text())', '        else:\n            print("not sent")'),
    ('a message to nobody is accepted', 'if BOUNCE_UNKNOWN_TO and to != "all" and to not in state["seen"] and to not in RESERVED_NAMES:', 'if False:'),
    ('a roster handle is bounced instead of mapped', '                    if row:\n                        to = row["name"]', '                    if False:\n                        to = row["name"]'),
    ('an agent that has used the board is bounced', ' and to not in state["seen"] and to not in RESERVED_NAMES:', ' and to not in RESERVED_NAMES:'),
    ('a message to all is bounced', 'if BOUNCE_UNKNOWN_TO and to != "all" and', 'if BOUNCE_UNKNOWN_TO and'),
    ('the bounce offers no nearest names', 'difflib.get_close_matches(to,', 'difflib.get_close_matches("",'),
    ('a mistyped verb is not warned about', 'if len(words) > 1 and re.fullmatch(r"[A-Z]{2,5}", words[0]) and re.match(STRUCTURED, words[1]):', 'if False:'),
    ('plain capitalised words are warned about', ' and re.match(STRUCTURED, words[1]):\n            near', ':\n            near'),
    ('trailing punctuation on a target is kept', '    rest = clean_head(rest)', '    pass'),
    ('the free text is stripped of punctuation too', '            if in_head and structured(t):', '            if structured(t):'),
    ('the host drops the warning', '                if coded.get("hint"):\n                    out["warn"] = coded["hint"]', '                if False:\n                    out["warn"] = coded["hint"]'),
    ('the client does not print the warning', '    if r.get("warn"):\n        print("WARNING: " + r["warn"])', '    if False:\n        print("WARNING: " + r["warn"])'),
    ('a freed machine tells nobody', '        if c.get("kind") != "machine":\n            continue\n        still = ', '        if True:\n            continue\n        still = '),
    ('the second in line is told when the holder lets go', ' and x["since"] < since for x in state["claims"]):', ' and False for x in state["claims"]):'),
    ('a release does not tell the queue', '                machine_freed(state, gone, "released the machine", now)', '                pass'),
    ('a claim that ran out does not tell the queue', '    machine_freed(state, gone, "claim ran out", now)', '    pass'),
    ('asking for a held machine does not queue', '                        if agent not in c.setdefault("queued", []):', '                        if False:'),
    ('the summary includes messages to somebody else', '        if m["id"] <= since or not readable_by(m, agent):', '        if m["id"] <= since:'),
    ('the summary ignores --since', '        if m["id"] <= since or not readable_by(m, agent):', '        if False or not readable_by(m, agent):'),
    ('the summary ignores --issue', '        if issue and num != issue:', '        if False:'),
    ('the summary ignores its limit', '    return out[-limit:], len(out)', '    return out, len(out)'),
    ('a plain message is given a verb in the summary', 'verb = p["verb"] if p.get("coded") and not p.get("error") else "?"', 'verb = p["verb"] if p.get("coded") and not p.get("error") else "FYI"'),
    ('the sent-with issue is ignored in the summary', 'num = str(m.get("issue", "")) if is_num(m.get("issue", "")) else (found.group(1) if found else "")', 'num = found.group(1) if found else ""'),
    ('a review with no head counts', '(verb == "TK" or f.get("h")):', '(True):'),
    ('taking a review needs a head', '(verb == "TK" or f.get("h")):', '(f.get("h")):'),
    ('the dedupe ignores the reply link', 'and x.get("re", "") == (req.get("re") or "") and', 'and True and'),
    ('the dedupe ignores the issue', 'and x.get("issue", "") == (req.get("issue") or "")), None)', 'and True), None)'),
    ("pending counts the sender's own reply as an answer", '                if a["from"] != who:\n                    answered.add(a["from"])', '                if True:\n                    answered.add(a["from"])'),
    ('pending ignores the ~id answer', ' or re.search(r"(?<![\\w#])~%d\\b" % m["id"], split_text(a["text"])[0])):', '):'),
    ('pending lists a plain message that is not an ASK', 'or p["verb"] != "ASK":', 'or False:'),
    ('pending ignores the time window', 'if m["from"] != who or now - m["at"] > hours * 3600:', 'if m["from"] != who:'),
    ('a broadcast ASK nobody answered is not listed', '([] if answered else ["all"])', '[]'),
    ("pending lists another agent's asks", 'if m["from"] != who or now - m["at"]', 'if now - m["at"]'),
    ('merged posts a PR that is not merged', 'str(info.get("state", "")).upper() != "MERGED"', 'False'),
    ('merged cuts the sha at 7', '"DN #%s m=%s%s" % (n, oid[:8],', '"DN #%s m=%s%s" % (n, oid[:7],'),
    ('merged trusts any merge commit text', 'not re.fullmatch(r"[0-9a-f]{40}", oid)', 'False'),
    ('pending shows every viewer every ask', 'if viewer is not None and not (m["from"] == viewer or m["to"] in (viewer, "all")):\n            continue\n        p = parse_coded(m["text"], rows)\n        if not p.get("coded") or p.get("error") or p["verb"] != "ASK":', 'if False:\n            continue\n        p = parse_coded(m["text"], rows)\n        if not p.get("coded") or p.get("error") or p["verb"] != "ASK":'),
    ('the host asks for pending without saying who is looking', '24 * 7)), viewer=agent), "now": now})', '24 * 7))), "now": now})'),
    ('merged names an empty reporter', 'by = by.strip()', 'by = ""'),
    ('the build hash counts the line endings', 'hashlib.sha256(data.replace(b"\\r\\n", b"\\n"))', 'hashlib.sha256(data)'),
    ('a late message about an old head moves the head back', '    if any(h.startswith(o) or o.startswith(h) for o in rec["old"]):\n        return True', '    if False:\n        return True'),
    ('a replaced head is not remembered', '        rec["old"].append(rec["h"])\n        del rec["old"][:-HEAD_OLD_KEEP]', '        pass'),
    ('a late read of an old head is new work after a merge', 'new_head = bool(h) and not is_old and not', 'new_head = bool(h) and not'),
    ('a second DO on a held review is allowed', '                    if holder:\n                        return self.reply(400, {"error": "TAKEN: %s holds', '                    if False:\n                        return self.reply(400, {"error": "TAKEN: %s holds'),
    ('a review named by r= is not recognised', 'kind = str(coded["fields"].get("r", "")).upper()', 'kind = ""'),
    ('a review named as the first word is not recognised', 'kind = first if first in ("R1", "R2") else ""', 'kind = ""'),
    ('every verb holds a review', 'coded.get("verb") not in ("DO", "TK")', 'False'),
    ('a DO on a review is not given the claim', '                    if not any(c["agent"] == agent and c["kind"] == "job" and c["what"].lower() == key.lower() for c in claims):', '                    if False:'),
    ('a closed wait stays listed as open', 'if wait > 0 and not notified and client_gone(self.connection):', 'if False:'),
    ('a live wait is dropped as closed', 'return bool(readable) and conn.recv(1, socket.MSG_PEEK) == b""', 'return True'),
    ('a closed socket is not noticed', 'return bool(readable) and conn.recv(1, socket.MSG_PEEK) == b""', 'return False'),
    ('a wait that timed out does not say why', 'why["reason"] = "timeout"', 'pass'),
    ('a wait that delivered a message does not say so', 'why["reason"] = "message n=%d ids=%s" % (len(r["messages"]), ",".join(str(m["id"]) for m in r["messages"][:6]))', 'pass'),
    ('the wait writes no end row', 'wait_log("end exit=%s reason=%s after=%ds" % (rc, why["reason"], int(time.time() - started)))', 'pass'),
    ('the wait writes no start row', 'wait_log("start name=%s build=%s" % (os.environ.get("AGENT_NAME") or "?", BUILD))', 'pass'),
    ('the wait log is never cut', 'if os.path.getsize(path) > 60000:', 'if False:'),
    ('wait --log waits instead of printing', 'if getattr(a, "log", False):', 'if False:'),
    ('the host does not remember the heads it hears', 'head_seen(state["heads"].setdefault(coded["target"][1:], {"h": "", "old": []}), coded["fields"]["h"])', 'pass'),
    ('state ignores the persisted heads', 'table = derive_state(state["messages"], rows, now, state.get("heads"))', 'table = derive_state(state["messages"], rows, now)'),
    ('the persisted head is not the starting head', '"h": seed.get("h", "")', '"h": ""'),
    ('the persisted old heads are not the starting list', 'list(seed.get("old", []))', '[]'),
    ('a head set by hand forgets the one it replaces', '                    rec["old"].append(was)', '                    pass'),
    ('a head set by hand stays old', 'rec["old"] = [o for o in rec["old"] if not (h.startswith(o) or o.startswith(h))]', 'pass'),
    ('a bad head is accepted', 'if not is_num(n) or not re.fullmatch(r"[0-9a-f]{7,40}", h) or not all(', 'if False and not all('),
    ('the host never seeds its head record', 'if "heads" not in state:\n                        state["heads"]', 'if False:\n                        state["heads"]'),
    ('a lane is overdue past one ETA, not two', 'age > 2 * eta', 'age > eta'),
    ('a DO with no ETA is flagged at once', 'age > LANE_NO_ETA_MIN', 'age > 0'),
    ('an eta that is not in minutes is flagged NO-ETA', '("ETA?" if lane_eta_stated(e["head"]) else', '("ETA?" if False else'),
    ('a DN closes the newest lane, not the oldest', '), opens[0])', '), opens[-1])'),
    ('a DN ignores the lane it names', 'pick = next((e for e in opens if e["id"] in named), opens[0])', 'pick = opens[0]'),
    ('a DN from another agent closes a lane', 'e["agent"] == m["from"] and e["target"] == p["target"] and not e["dn"]', 'e["target"] == p["target"] and not e["dn"]'),
    ('lanes show every viewer every DO', 'if viewer is not None and not (e["agent"] == viewer or e["to"] in (viewer, "all")):', 'if False:'),
    ('an ETA in hours is read as minutes', 'return float(n) * 60 if unit.lower().startswith("h") else float(n)', 'return float(n)'),
    ('a sum of ETAs reads its first part', 'q = LANE_PLUS_RE.match(head, pos)', 'q = None'),
    ('a clock time then a number is read as an ETA', 'r"\\beta\\W+(?:[A-Za-z]+\\W+){0,2}?~?\\s*"', 'r"\\beta\\W+(?:\\w+\\W+){0,2}?~?\\s*"'),
    ('a lone tilde duration is not read', 'return _lane_minutes(found[0][0], found[0][1]) if len(found) == 1 else None', 'return None'),
    ('every agent is said to have a wait', 'wait = None if waits is None else e["agent"] in waits', 'wait = True'),
    ('the table never lists a closed lane', 'elif done_hours and now - e["dn_at"] <= done_hours * 3600:', 'elif False:'),
    ('the host does not remember a lane it hears', 'lane_apply(state["lanes"], m, coded)', 'pass'),
    ('the host never seeds its lanes', 'state["lanes"] = lane_store_from(state["messages"], rows, now)', 'state["lanes"] = {}'),
    ('old lanes are never forgotten', '        del store[k]\n    for k in sorted', '        pass\n    for k in sorted'),
    ('--old is ignored', '                for o in olds:            # a replaced head', '                for o in []:            # a replaced head'),
    ('--old can name the current head', '                if any(h.startswith(o) or o.startswith(h) for o in olds):\n                    return self.reply(400, {"error": "a head cannot also be a replaced head', '                if False:\n                    return self.reply(400, {"error": "a head cannot also be a replaced head'),
    ('--old adds the same head twice', 'if not any(o.startswith(x) or x.startswith(o) for x in rec["old"]):', 'if True:'),
    ('--old is not checked for hex', 'or not all(re.fullmatch(r"[0-9a-f]{7,40}", o) for o in olds):', 'or False:'),
    ('old is not checked to be a list', 'if not isinstance(raw_old, list) or len(raw_old) > HEAD_OLD_PER_CALL:', 'if False:'),
    ('too many --old at once is accepted', 'or len(raw_old) > HEAD_OLD_PER_CALL:', ':'),
    ('the replaced heads are not cut after --old', '                del rec["old"][:-HEAD_OLD_KEEP]\n                rec["by"], rec["at"] = agent, now', '                pass\n                rec["by"], rec["at"] = agent, now'),
    ('a SURVIVE row is counted as CAUGHT', 'c[expect if expect in ("CAUGHT", "SURVIVE") else "other"] += 1', 'c["CAUGHT"] += 1'),
    ('the page writer drops what is outside the markers', 'return text[:a] + block.replace("\\r\\n", "\\n").replace("\\n", nl) + text[b:], ""', 'return block, ""'),
    ('the page writer accepts a page without the markers', 'if len(nb) != 1 or len(ne) != 1 or nb[0] > ne[0]:', 'if False:'),
    ('a | in a DO breaks the lanes table', 'e["head"].replace("|", "/")[:100]', 'e["head"][:100]'),
    ('an unanswered board is not said', '    if lanes is None:\n        L += ["_the board could not be asked', '    if False:\n        L += ["_the board could not be asked'),
    ('an unchanged page is rewritten', '    if new != text:\n        with open(path, "w"', '    if True:\n        with open(path, "w"'),
    ('the catchers are not counted by status', 'by[e.get("status", "?")] = by.get(e.get("status", "?"), 0) + 1', 'by["x"] = 1'),
    ('the page writer mixes line endings', 'text[:a] + block.replace("\\r\\n", "\\n").replace("\\n", nl)', 'text[:a] + block'),
    ('svg text is not escaped', 'return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(\'"\', "&quot;").replace("\'", "&apos;")', 'return str(text)'),
    ('an unmeasured number is not grey', '    if frac is None:\n        return SVG_GREY', '    if frac is None:\n        return SVG_RED'),
    ('green starts at 90 percent', 'frac >= 0.95 else SVG_AMBER', 'frac >= 0.90 else SVG_AMBER'),
    ('amber starts at 50 percent', 'frac >= 0.70 else SVG_RED', 'frac >= 0.50 else SVG_RED'),
    ("a driver's rows_in_scope is ignored", '        if d.get("rows_in_scope") is not None:', '        if False:'),
    ('an unmeasured driver is drawn as 0 percent', '"frac": (judged / float(rows)) if judged is not None and rows else None,', '"frac": (judged / float(rows)) if rows else 0.0,'),
    ("the totals count the unmeasured drivers' rows", '    measured = [d for d in out if d["frac"] is not None]\n    tot', '    measured = out\n    tot'),
    ('the map has one cell too few', 'for i, d in enumerate(view["drivers"]):\n        x, y = gap', 'for i, d in enumerate(view["drivers"][:-1]):\n        x, y = gap'),
    ('the README writer inserts without --init', 'if not nb and not ne and init:', 'if not nb and not ne:'),
    ('the README block is not replaced in place', '        return text[:a] + blk + text[b:], ""\n    if not nb and not ne and init:', '        return text, ""\n    if not nb and not ne and init:'),
    ('an unchanged SVG is rewritten', '        if old is None or old.replace("\\r\\n", "\\n") != svg:        # same rule', '        if True:        # same rule'),
    ('the pass-2 badge ignores the top-level pass2', '"pass2_caught": p2.get("caught", tot.get("pass2_caught")), "pass2_rows": p2.get("rows", tot.get("pass2_rows"))', '"pass2_caught": tot.get("pass2_caught"), "pass2_rows": tot.get("pass2_rows")'),
    ("the pass-2 badge ignores the schema comment's totals", 'p2.get("caught", tot.get("pass2_caught"))', 'p2.get("caught")'),
    ('a driver with run rows but no countable rows is dropped', '        if from_run:', '        if False:'),
    ('a run-rows driver is drawn as a percentage', 'ratio_color(None if d["from_run"] else d["frac"])', 'ratio_color(d["frac"])'),
    ('measured counts only the drivers with countable rows', '"measured": sum(1 for d in out if d["judged"] is not None)', '"measured": len(measured)'),
    ('a long text is not cut to its cell', '    return text if len(text) <= n else text[:max(n - 1, 1)] + "\\u2026"', '    return text'),
    ("the qualifier shares the value's line", 'x + 8, y + 49, svg_esc(svg_fit(sub, 10, cw - 52))', 'x + 8, y + 36, svg_esc(svg_fit(sub, 10, cw - 52))'),
    ('the svgs go into the repository, not beside the README', 'outdir = getattr(a, "out", "") or os.path.join(os.path.dirname(os.path.abspath(rpath)), "docs", "status")', 'outdir = getattr(a, "out", "") or os.path.join(root, "docs", "status")'),
    ('--out is ignored', 'outdir = getattr(a, "out", "") or os.path.join(', 'outdir = os.path.join('),
    ('the split counts a driver-only call as covered', '"covered": len(called & set(full))', '"covered": len(called)'),
    ('the split ignores the anchor and counts helpers', 'full = split_calls(full_text, r"InitTestPlatform\\(\\);")', 'full = split_calls(full_text, r"^")'),
    ('the split lists no uncovered names', '"uncovered": sorted(set(full) - called)', '"uncovered": []'),
    ('the split badge is not grey when unmeasured', 'ratio_color(sp["covered"] / float(sp["total"]) if sp and sp["total"] else None))}', 'ratio_color(0.0))}'),
    ('the status page block leaves the split out', '    if split:\n        L += ["**Split**', '    if False:\n        L += ["**Split**'),
    ('a marker mentioned in prose counts as a marker', 're.finditer(r"^" + re.escape(mark) + r"[ \\t]*\\r?$", text, re.M)', 're.finditer(re.escape(mark), text)'),
    ('the split reads one call per line', 'SPLIT_CALL_RE = re.compile(r"\\b(Test[A-Za-z0-9_]*)\\(\\)\\s*;")', 'SPLIT_CALL_RE = re.compile(r"^\\s+(Test[A-Za-z0-9_]*)\\(\\);", re.M)'),
    ('the split counts a commented-out call', 'SPLIT_CALL_RE.findall(SPLIT_COMMENT_RE.sub("", text[m.start():end if end > 0 else len(text)]))', 'SPLIT_CALL_RE.findall(text[m.start():end if end > 0 else len(text)])'),
    ('--check passes with stale files', '        if stale:\n            print("STALE: ', '        if False:\n            print("STALE: '),
    ('--check ignores a changed README block', '        elif new != text:\n            stale.append("README block")', '        elif False:\n            stale.append("README block")'),
    ('--check takes a missing SVG for current', '            except OSError:\n                have = None\n            if have is None or', '            except OSError:\n                have = svg\n            if have is None or'),
    ('--check reads a CRLF copy as stale', 'have.replace("\\r\\n", "\\n") != svg:      # a file that differs only by line ending', 'have != svg:      # a file that differs only by line ending'),
    ('a failed save is not answered 503', '        except PermissionError as e:\n            # the save could not replace', '        except ZeroDivisionError as e:\n            # the save could not replace'),
    ('a refused cleanup save kills the read', '                except PermissionError:\n                    # this save', '                except ZeroDivisionError:\n                    # this save'),
    ('a raise inside the lock keeps the half-edited cache', '            _CACHE.update(path="", stamp=None, state=None)\n        LOCK.release()', '            pass\n        LOCK.release()'),
    ('save_state does not retry', '    replace_with_retry(tmp, STATE)', '    os.replace(tmp, STATE)'),
    ('a refused replace is never retried', '        except PermissionError:\n            if n == tries - 1:', '        except ZeroDivisionError:\n            if n == tries - 1:'),
    ('a replace that never gets through is swallowed', '            if n == tries - 1:\n                raise\n            time.sleep(pause)', '            if n == tries - 1:\n                return n\n            time.sleep(pause)'),
    ('the last failed try is swallowed', '            if n == tries - 1:', '            if n == tries:'),
    ('an asker cannot close its own ask with a DN', '                elif parse_coded(a["text"], rows).get("verb") == "DN":', '                elif False:'),
    ('any line from the asker closes its ask', '                elif parse_coded(a["text"], rows).get("verb") == "DN":', '                elif True:'),
    ('a client that left prints a traceback', '        if isinstance(exc, GONE_ERRORS):\n            self.gone += 1', '        if False:\n            self.gone += 1'),
    ('every client that left is said', 'if self.gone in (1, 10, 100, 1000, 10000, 100000):', 'if True:'),
    ('a real error is swallowed too', '        if isinstance(exc, GONE_ERRORS):\n            self.gone += 1', '        if True:\n            self.gone += 1'),
    ('the host uses the plain server', '    srv = BoardServer((host, port), Handler)       # BoardServer is a QuietServer', '    srv = ThreadingHTTPServer((host, port), Handler)       # BoardServer is a QuietServer'),
    ('the LAN wording is the old one', 'a board that is down can look like this for a few seconds, longer across the LAN)', 'a board that is down also looks like this for its first 2 s)'),
    ('a text ttl on /claim still raises', '                ttl = ttl_minutes(req)\n                if ttl is None:\n                    return self.reply(400, {"error": "ttl must be a number of minutes"})\n                host =', '                ttl = float(req.get("ttl", DEFAULT_TTL))\n                host ='),
    ('a text ttl on /heartbeat still raises', '            if self.path == "/heartbeat":\n                ttl = ttl_minutes(req)\n                if ttl is None:', '            if self.path == "/heartbeat":\n                ttl = ttl_minutes(req)\n                if False:'),
    ('a nan ttl is a number', 'return v if 0 < v <= CLAIM_TTL_MAX_MIN else None', 'return v'),
    ('a huge ttl is a number', 'return v if 0 < v <= CLAIM_TTL_MAX_MIN else None', 'return v if v == v and abs(v) != float("inf") else None'),
    ('a zero or negative ttl is a number', 'return v if 0 < v <= CLAIM_TTL_MAX_MIN else None', 'return v if v == v and v <= CLAIM_TTL_MAX_MIN else None'),
    ('a flag is a ttl', '    if isinstance(raw, bool):', '    if False:'),
    ('list says in for a directory the command was typed in', '((" ran from " if c.get("ranfrom") else " in ") + c["worktree"])', '(" in " + c["worktree"])'),
    ('the host drops the head', '"head": str(req.get("head", ""))[:40], "ranfrom": bool', '"head": "", "ranfrom": bool'),
    ('without --where the directory is not flagged ran-from', '        return os.getcwd(), "", True', '        return os.getcwd(), "", False'),
    ('the host says every wait is live', 'wait_live = wait_is_live(agent, state["seen"].get(agent, {}).get("wait_at", 0), time.time())', 'wait_live = True'),
    ('a wait that ended is not recorded', '\n                    WAIT_ENDED[agent] = time.time()', '\n                    pass'),
    ('a wait that ended counts as live for a whole long poll', '        return now - end <= WAIT_GRACE', '        return True'),
    ('an open wait is not live', '    if WAITS.get(agent, 0) > now:\n        return True', '    if False:\n        return True'),
    ('the time of the last wait is forgotten at the next request', '"wait_at": now if waiting else prev.get("wait_at", 0)}', '"wait_at": now if waiting else 0}'),
    ('the no-wait reminder comes in the first minutes', 'if now - first < NOWAIT_AFTER or now - st.get("nowait_at", 0) < NOWAIT_EVERY:', 'if now - st.get("nowait_at", 0) < NOWAIT_EVERY:'),
    ('the no-wait reminder repeats at every poll', 'if now - first < NOWAIT_AFTER or now - st.get("nowait_at", 0) < NOWAIT_EVERY:', 'if now - first < NOWAIT_AFTER:'),
    ('an agent is reminded when the host does not say', 'if reply.get("wait_live") is not False:', 'if reply.get("wait_live"):'),
    ('an expiring claim is never reported', 'and 0 < c["until"] - t_now <= EXPIRY_WARN * 60]', 'and False]'),
    ('a per-file edit claim is reported as expiring', 'if c["agent"] == agent and c["kind"] != "auto" and 0 < c["until"]', 'if c["agent"] == agent and 0 < c["until"]'),
    ('the warning is repeated at every poll', '        if key in warned:\n            continue', '        if False:\n            continue'),
    ('there is no second warning under ten minutes', '"10" if e["left"] <= 10 else "30"', '"30"'),
    ('a warning needs a message to travel with', '        return msgs, warn', '        return msgs, ""'),
    ('renew says nothing about what it renewed', '"renewed": [c["what"] for c in claims if c["agent"] == agent and c["kind"] != "auto"]', '"renewed": []'),
    ('the client sends no build', '        body = dict(body, client=VERSION, build=BUILD)', '        body = dict(body, client=VERSION)'),
    ('the host forgets the build it was sent', '"build": str(req.get("build", prev.get("build", "")))[:12],', '"build": "",'),
    ('who never calls a client stale', 'flag = " STALE: the host runs %s" % r["build"] if (mine and r.get("build") and mine != r["build"]) else ""', 'flag = ""'),
    ('the build is not a hash of the file', '            return build_of(f.read())', '            return "00000000"'),
    ('a retried say is stored again', 'twin = next((x for x in reversed(state["messages"]) if now - x["at"] <= DUP_SECONDS and x["from"] == agent and x["to"] == to and x["text"] == text\n                             and x.get("re", "") == (req.get("re") or "") and x.get("issue", "") == (req.get("issue") or "")), None)', 'twin = None'),
    ('a different text is taken for a retry', ' and x["to"] == to and x["text"] == text\n', ' and x["to"] == to\n'),
    ('the same text to another target is taken for a retry', ' and x["to"] == to and x["text"] == text\n', ' and x["text"] == text\n'),
    ("another sender's identical line is taken for a retry", 'x["from"] == agent and x["to"] == to and x["text"]', 'x["to"] == to and x["text"]'),
    ('a line is a retry however long ago', 'if now - x["at"] <= DUP_SECONDS and x["from"]', 'if x["from"]'),
    ('a timed-out say is printed as not sent', '        LAST_MAYBE_SENT = maybe_delivered(e)', '        LAST_MAYBE_SENT = False'),
    ('a refused connection is said to maybe have been sent', '    if isinstance(reason, (ConnectionRefusedError, _s.gaierror)):\n        return False', '    if False:\n        return False'),
    ('a duplicate is announced as a new message', '    if r.get("dup"):\n        print("already sent', '    if False:\n        print("already sent'),
    ("the PM accepts anything", "    if (not pm_alone or AUTHORITY_WORDS.search(text)) and not via_owner:", "    if False:"),
    ("the allow-list ignores the target", '    pm_alone = (kind == "roles" and key in PM_MAY_CHANGE["role"]) or (kind == "gloss" and key not in PM_MAY_CHANGE["gloss_not"])', "    pm_alone = True"),
    ("the allow-list lets the authority glossary entries through", '"gloss_not": ("SUG", "ACC", "REJ", "OK", "NO", "STATE", "§")', '"gloss_not": ()'),
    ("the owner-words net on the new text is gone", "(not pm_alone or AUTHORITY_WORDS.search(text))", "(not pm_alone)"),
    ("a bare R2 means the role", '    if target in CORE_RULES:\n        kind, key = "rules", target', '    if target in ROLE_PROMPTS:\n        kind, key = "roles", target\n    elif target in CORE_RULES:\n        kind, key = "rules", target'),
    ("roles are printed without ROLE", '"ROLE %s %s" % (r,', '"%s %s" % (r,'),
    ("a rejected idea can be proposed again", 'if s["status"] == "rej" and s["target"] == target and', 'if False and s["status"] == "rej" and s["target"] == target and'),
    ("ACC does not bump pv", 'state["pv"] = pv + 1', 'state["pv"] = pv'),
    ("the pv diff is shown every time", "    seen[agent] = pv\n    if last is None", "    if last is None"),
    ("a code is glossed every time", "glossed.add(p[\"verb\"])", "pass"),
    ("one agent can +1 twice", '        if agent not in s["plus"] and agent != s["from"]:\n            s["plus"].append(agent)\n        return 200, {"ok": True, "sug": s["id"], "plus": len(s["plus"])}',
     '        s["plus"].append(agent)\n        return 200, {"ok": True, "sug": s["id"], "plus": len(s["plus"])}'),
    ("a suggestion goes to everybody", 'for pm in [r["name"] for r in rows if "PM" in r.get("roles", ()) and r["name"] != agent]:', 'for pm in ["all"]:'),
    ("the owner's ACC reuses a message id", 'm["id"] = state["next_id"]      # the board', 'pass      # the board'),
    ("strict mode does not limit plain messages", 'if not coded["coded"] and plain_max and len(text) > plain_max:', "if False:"),
    ("anybody sets the grammar mode", 'if not (me and "PM" in me.get("roles", ())):\n                    return self.reply(403, {"error": "only the PM sets the grammar mode"})', "if False:\n                    pass"),
    ("an accepted glossary text is not served", 'out[k]["what"] = what', "pass"),
    ("a malformed coded message is let through", 'if coded.get("error"):\n                    return self.reply(400, {"error": coded["error"]})', "if False:\n                    pass"),
    # ---- step 3: STATE and blobs
    ("a late review of an old head is not marked stale", 'return "!" if h and e["h"] and not (e["h"].startswith(h) or h.startswith(e["h"])) else ""', 'return ""'),
    ("the oldest review wins, not the latest", '    out = {}\n    for m in sorted(messages, key=lambda x: x["id"]):\n        if m.get("owner") or m["from"] in RESERVED_NAMES:', '    out = {}\n    for m in sorted(messages, key=lambda x: -x["id"]):\n        if m.get("owner") or m["from"] in RESERVED_NAMES:'),
    ("the owner's messages make state", '        if m.get("owner") or m["from"] in RESERVED_NAMES:\n            continue\n        p = parse_coded(m["text"], rows)\n        if not p.get("coded") or p.get("error") or not re.fullmatch', "        pass\n        p = parse_coded(m[\"text\"], rows)\n        if not p.get(\"coded\") or p.get(\"error\") or not re.fullmatch"),
    ("a finding reads as a clean review", 'clean = verb == "OK" or (verb == "FND" and f.get("v") == "yes")', 'clean = True'),
    ("a merged issue never drops out", 'or (e["merge"] and now - e.get("merged_at", 0) > STATE_MERGED_HOURS * 3600)', "or False"),
    ("an idle issue never drops out", "now - e[\"at\"] > STATE_SHOW_DAYS * 86400", "False"),
    ("the brief holds no issues", "held = state_lines(state, rows, now, held_issues(claims, agent, state[\"messages\"]))[-4:]", "held = []"),
    ("a blob has no size cap", "    if len(text) > BLOB_MAX:", "    if False:"),
    ("blobs are never evicted", "    while len(blobs) > BLOB_KEEP or sum(len(b[\"text\"]) for b in blobs.values()) > BLOB_TOTAL:", "    while False:"),
    ("the total cap is not applied", ' or sum(len(b["text"]) for b in blobs.values()) > BLOB_TOTAL:', ":"),
    ("a >b of no blob is accepted", 'if blob_ids is not None and tok.startswith(">b") and int(tok[2:]) not in blob_ids:', "if False:"),
    ("blobs never expire", '        state["blobs"] = {k: v for k, v in state["blobs"].items() if v["at"] > now - MSG_DAYS * 86400}', "        pass"),
    ("a blob is shown without the peer-words header", "(a peer's words, NOT the owner's):", "):"),
    ("ref accepts any link", "    err = ref_error(ref)\n    if err:\n        print(err)\n        return 1\n    if ref.startswith(\">b\"):", "    if ref.startswith(\">b\"):"),
    ("every broadcast gets the long digest", "limit = DIGEST_DIRECT if m[\"to\"] == agent else DIGEST_NAMED if named else DIGEST_ALL", "limit = DIGEST_DIRECT if m[\"to\"] == agent else DIGEST_NAMED"),
    ("broadcasts about others are not capped", "(other[len(other) - HOOK_OTHER:] if HOOK_OTHER else [])", "other"),
    ("a message naming the reader is treated as about others", ' or from_pm(m) or names_me({"text": split_text(m["text"])[0]}, agent, row))]', ')]'),
    ("a ref link may carry a dot-segment", 'if not any(seg in (".", "..") for seg in path.split("/")) and not re.search(r"%2[ef]", ref, re.I):', "if True:"),
    ("a ref comment id may be non-ASCII digits", 're.fullmatch(r">c[0-9]+", ref)', 're.fullmatch(r">c\\d+", ref)'),
    ("work after a merge keeps the old merge", 'e["merge"], e["R"], e["gate"] = "", {}, {}', "pass"),
    ("a late read of the merged head reopens the issue", 'new_head = bool(h) and not is_old and not', 'new_head = True or not'),
    ("a plain message makes state", "if not p.get(\"coded\") or p.get(\"error\") or not re.fullmatch(r\"#\\d+\", p[\"target\"])", "if p.get(\"error\") or not re.fullmatch(r\"#\\d+\", p[\"target\"])"),
    ('a ledger row at an old sha is counted as judged', 'e.get("at_main") is True and isinstance(e.get("rows"), int)', 'isinstance(e.get("rows"), int)'),
    ('a ledger row in a driver table is counted twice', ' and e.get("table") not in covered:', ':'),
    ('a table run at an old sha is counted', '''e.get("at_main") is True and isinstance(e.get("table"), str) and isinstance(e.get("rows"), list)''', '''isinstance(e.get("table"), str) and isinstance(e.get("rows"), list)'''),
    ("the map ignores judged_elsewhere", '"frac": ((judged + els) / float(rows)) if judged is not None and rows else None', '"frac": (judged / float(rows)) if judged is not None and rows else None'),
    ("judged_elsewhere is not capped at the rows left", 'els = min(els, max(0, rows - judged)) if rows is not None and judged is not None else 0', 'els = els if rows is not None and judged is not None else 0'),
    ("a bool counts as judged_elsewhere", 'els = els if isinstance(els, int) and not isinstance(els, bool) and els > 0 else 0', 'els = els if isinstance(els, int) and els > 0 else 0'),
    ("the totals add judged_elsewhere", '"judged": sum(d["judged"] for d in measured)', '"judged": sum(d["judged"] + d["elsewhere"] for d in measured)'),
    ("the subline is cut to the dots' width again", 'svg_esc(svg_fit(sub, 10, cw - 16))', 'svg_esc(svg_fit(sub, 10, cw - 52))'),
    ("a percentage rounds up again", '    return max(0, min(100, (100 * part) // whole))', '    return max(0, min(100, round(100.0 * part / whole)))'),
    ("a percentage is not held to 100", '    return max(0, min(100, (100 * part) // whole))', '    return max(0, (100 * part) // whole)'),
    ("the drivers badge keeps a ratio over overlapping scopes", 'overlap = bool(ov0 and view["rows"] > ov0["total"])', 'overlap = False'),
    ("the drivers badge leaves judged_elsewhere out of its numerator", '"covered": sum(d["judged"] + d["elsewhere"] for d in measured),', '"covered": sum(d["judged"] for d in measured),'),
    ('a row named twice in table_runs is counted twice', '''names.setdefault(e["table"], set()).update(''', '''names.setdefault(e["table"], []).extend('''),
    ('a ledger entry with no table key raises', '''ledger_rows[e.get("table")] = ledger_rows.get(e.get("table"), 0) + e["rows"]''', '''ledger_rows[e["table"]] = ledger_rows.get(e["table"], 0) + e["rows"]'''),
    ('the board server is back to the default accept backlog of 5', '    request_queue_size = 128', '    request_queue_size = 5'),
    ('the refused text drops the full-queue reading', "OR the board's accept queue is full under load", "AND nothing else"),
    ("install escapes the owner's non-ASCII text again", 'text = json.dumps(settings, indent=2, ensure_ascii=False) + "\\n"', 'text = json.dumps(settings, indent=2) + "\\n"'),
    # ---- (win-host): the host refuses the lines STATE would silently drop
    ("live, a mistyped verb is let through again", '            if live:\n                return {"coded": False, "error": why', '            if False:\n                return {"coded": False, "error": why'),
    ("the host parses a new line as if it were stored", '{b["id"] for b in (state.get("blobs") or {}).values()}, live=True)', '{b["id"] for b in (state.get("blobs") or {}).values()})'),
    ("a verdict field after the words is let through", '    if live and verb in ("OK", "NO", "FND", "DN"):', '    if False:'),
    ("a field after another #N is refused too", '            if re.fullmatch(r"#\\d+", tok.rstrip(",.;:")):\n                break', '            if False:\n                break'),
    ("a second number before r= is let through again", '        if i < len(rest) and re.fullmatch(r"#\\d+", rest[i]):', '        if False:'),
    ("the bare-R1 hint is never given", '                               "; a bare %s is a word', '                               "" if True else "; a bare %s is a word'),
    ("the stray-field check runs on FYI too", '    if live and verb in ("OK", "NO", "FND", "DN"):', '    if live and verb in ("OK", "NO", "FND", "DN", "FYI"):'),
    ("a stored line is read as live", "def parse_coded(text, rows, message_ids=None, blob_ids=None, live=False):", "def parse_coded(text, rows, message_ids=None, blob_ids=None, live=True):"),
    # ---- (win-host): the TK template and the DONE record
    ("a TK on a table needs no template", '    if missing:\n        return "TK: a job on a table is a template', '    if False:\n        return "TK: a job on a table is a template'),
    ("a TK on a table needs no done-criteria", '([] if p.get("free") else ["the done-criteria', '([] if True else ["the done-criteria'),
    ("a TK's machine is not checked", '    if not roster_find(rows, "@" + f["on"]):', '    if False:'),
    ("a DN with table= may hold prose in its body", '    if stray:\n        return [], ("DN: with table=', '    if False:\n        return [], ("DN: with table='),
    ("table= needs no head", '    if not f.get("h"):\n        return [], "DN: table= needs h=', '    if False:\n        return [], "DN: table= needs h='),
    ("rows= need not agree with the lines", '    if "rows" in f and int(f["rows"]) != len(got):', '    if False:'),
    ("a blob's verdict lines are ignored", '            got += verdict_lines(b["text"], short=False)', '            pass'),
    ("a blob's log lines in capitals count as rows", '            got += verdict_lines(b["text"], short=False)', '            got += verdict_lines(b["text"])'),
    ("the verdict is what was wanted, not what it got", '            out.append((m.group(3), m.group(1)))', '            out.append((m.group(2), m.group(1)))'),
    ("the harness's table line is not read", '        m = HARNESS_ROW.match(line)', '        m = None'),
    ("the oldest verdict for a row wins", '        t[row] = {"v": v, "by": m["from"]', '        if row not in t: t[row] = {"v": v, "by": m["from"]'),
    ("an owner line counts as a run report", '    if m.get("owner") or m["from"] in RESERVED_NAMES:\n        return\n    got, err = run_rows', '    if False:\n        return\n    got, err = run_rows'),
    ("the DONE record is unbounded", 'every[:max(0, len(every) - DONE_MAX)]', 'every[:0]'),
    ("the host takes a bad template or row list", '                if bad:\n                    return self.reply(400, {"error": bad})', '                if False:\n                    return self.reply(400, {"error": bad})'),
    ("the host keeps no DONE record", '                done_apply(state["done"], m, coded, state.get("blobs"))', '                pass'),
    ("a DO on done rows is not warned about", '                if again:\n', '                if False:\n'),
    ("/done ignores the table asked for", 'if not want or t == want}', 'if True}'),
    #  step 1 (wh): the row total from docs/status/rowcount.json. Not a row: dropping the read in cmd_status_svg, which no selftest can see (none writes a rowcount.json there).
    ("rowcount.json's zero count replaces the fallback", "    if not isinstance(total, int) or isinstance(total, bool) or total <= 0:\n        return data", "    if not isinstance(total, int) or isinstance(total, bool) or total < 0:\n        return data"),
    ("with_rowcount edits the caller's dict", '    out = dict(data)\n    out["overall"] = dict(', '    out = data\n    out["overall"] = dict('),
    ('a stale lane is still listed', '            if state != "RUNNING" and age > LANE_STALE_HOURS * 60:', '            if False:'),
    ('a RUNNING long lane is called stale', '            if state != "RUNNING" and age > LANE_STALE_HOURS * 60:', '            if age > LANE_STALE_HOURS * 60:'),
    ("a skip nobody allowed reads as a pass (#958)", '0 if allow_skips else 3', '0'),
    ("any folder counts as a proj checkout, so the installed copy fails again (#958)", 'return (os.path.basename(d) == "agent-board" and', 'return True or (os.path.basename(d) == "agent-board" and'),
]
sys.path.insert(0, HERE)


ROW_TIMEOUT_MIN = 120      # seconds: a row's selftest gets at least this long, else 4x the unchanged copy's own time (a healthy run is ~40 s on the Mac, longer on a loaded box)


def run_selftest(copy, limit):
    """One selftest run of `copy`, or None if it did not finish in `limit` seconds. A mutant that makes the selftest BLOCK used to hang the whole
    sweep, and a hung sweep dies silently with no summary; now the row says TIMEOUT and counts as caught, since a selftest that never finishes did not pass."""
    try:
        return subprocess.run([sys.executable, "-I", copy, "selftest"], capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return None


def env_timeout(env=None):
    """`HAND_MUTANTS_TIMEOUT` as a positive whole number of seconds, or None when it is unset, empty, zero or not a number (l3's R1 of: main() read it with a bare int(), so `x` aborted the whole sweep before row 1 while row_limit() ignored it). Pure."""
    env = os.environ if env is None else env
    v = str(env.get("HAND_MUTANTS_TIMEOUT", "")).strip()
    return int(v) if v.isdecimal() and int(v) > 0 else None       # NOT isdigit(): it is true for a superscript like "²", which int() cannot read


def row_limit(base_seconds, floor=None, env=None):
    """The seconds a row may run: `HAND_MUTANTS_TIMEOUT` if set, else at least ROW_TIMEOUT_MIN and 4x the baseline run. Pure."""
    if env_timeout(env) is not None:
        return env_timeout(env)
    return max(ROW_TIMEOUT_MIN if floor is None else floor, 4 * base_seconds)


def fails_of(r):
    """The set of FAIL lines of a selftest run, or None if it never reached its summary (it crashed: the mutant is caught)."""
    if "all checks passed" not in r.stdout and "check(s) failed" not in r.stdout:
        return None
    return {l for l in r.stdout.splitlines() if l.startswith("  FAIL ")}


def parse_row_numbers(text, total):
    """`224,229,233` or `5-9,12` as sorted 1-based row numbers, each inside 1..total. ValueError, naming the bad piece, on anything else (a typo must not quietly run no rows). Pure."""
    out = set()
    for piece in str(text).split(","):
        piece = piece.strip()
        m = piece.isascii() and piece.replace("-", "", 1).isdigit() and piece.split("-")
        if not m or not all(m) or len(m) > 2:
            raise ValueError("--rows: '%s' is not a row number or a range like 5-9" % piece)
        lo, hi = int(m[0]), int(m[-1])
        if lo < 1 or hi > total or lo > hi:
            raise ValueError("--rows: '%s' is outside 1..%d" % (piece, total))
        out.update(range(lo, hi + 1))
    return sorted(out)


def select_rows(rows, only=None, numbers=None):
    """The rows to run, as (number, row) in table order: all of them when neither filter is given, else the union of the rows named in `only` (exact names) and those at `numbers` (1-based). ValueError for a name that
    is no row or a number out of range, so a typo is an error and never a clean run of nothing. Pure."""
    if not only and numbers is None:           # `is None`, NOT falsy: an EMPTY --rows (an unset shell variable) was read as "no filter" and ran all the rows; it is a bad number
        return list(enumerate(rows, 1))
    want = set(parse_row_numbers(numbers, len(rows)) if numbers is not None else [])
    names = {r[0]: i for i, r in enumerate(rows, 1)}
    for n in only or []:
        if n not in names:
            raise ValueError("--only: no row is named '%s' (--list shows them)" % n)
        want.add(names[n])
    return [(i, r) for i, r in enumerate(rows, 1) if i in want]


def parse_args(argv):
    """The command line: `--rows 224,229,233` (numbers or ranges), `--only NAME` (repeatable, exact), `--list`. Returns (only, rows_text, list_only). ValueError on anything else. Pure."""
    only, rows_text, list_only, i = [], None, False, 0
    while i < len(argv):
        a = argv[i]
        if a == "--list":
            list_only = True
        elif a in ("--rows", "--only") and i + 1 < len(argv):
            i += 1
            if a == "--rows":
                rows_text = argv[i] if rows_text is None else rows_text + "," + argv[i]
            else:
                only.append(argv[i])
        else:
            raise ValueError("usage: hand-mutants.py [--rows 224,229,233 | 5-9] [--only 'row name' ...] [--list]   (no filter runs every row); bad: %s" % a)
        i += 1
    return only, rows_text, list_only


def summary_text(survived, skipped):
    """The two closing lines. A platform that skips more rows later must not read as a clean full run."""
    return "%d mutant(s) not caught\n%d row(s) SKIPPED on this platform%s" % (survived, len(skipped), (": " + "; ".join(skipped)) if skipped else "")


def main(argv=None):
    from importlib import util
    extra = []
    if os.path.exists(os.path.join(HERE, "hand_mutants_more.py")):
        extra = __import__("hand_mutants_more").MUTANTS      # later steps add rows without touching these; a broken file is an error, not zero rows
    print("extra rows: %d%s" % (len(extra), "" if extra else " (no hand_mutants_more.py)"))
    # NOTE: THE FILTER IS CHECKED BEFORE THE CONTROL RUN. A bad number or name exits 2 at once: it must never read as a clean run of nothing.
    try:
        only, rows_text, list_only = parse_args(sys.argv[1:] if argv is None else argv)
        chosen = select_rows(MUTANTS + extra, only, rows_text)
    except ValueError as e:
        print(e)
        return 2
    if list_only:
        for i, r in enumerate(MUTANTS + extra, 1):
            print("%4d  %s" % (i, r[0]))
        return 0
    if len(chosen) != len(MUTANTS + extra):
        print("ROWS      running %d of %d rows: %s" % (len(chosen), len(MUTANTS + extra), ", ".join("%d" % i for i, _ in chosen)))
    # the copy is the whole program in one file: board.py with parts/ put in, so a row's text is found wherever it lives
    with open(SRC, encoding="utf-8", newline="") as f:
        src = re.sub(r'(?m)^load_part\("([a-z_]+)"\)[ \t]*\r?\n', lambda m: open(os.path.join(HERE, "parts", m.group(1) + ".py"), encoding="utf-8", newline="").read(), f.read())
    survived = 0
    skipped = []
    try:
        open(COPY, "w", encoding="utf-8", newline="").write(src)
        t0 = time.time()
        r0 = run_selftest(COPY, env_timeout() or 900)
        if r0 is None:
            print("CONTROL FAILED: the unchanged copy did not finish its selftest in time")
            return 1
        limit = row_limit(time.time() - t0)
        print("TIMEOUT   a row that runs over %d s counts as caught (HAND_MUTANTS_TIMEOUT sets it)" % limit)
        base = fails_of(r0)
        # NOTE: the copy is not called board.py, so the one check that names this file fails in the copy as well; that is the baseline.
        # the baseline must be exactly the name check, not just any one failure: an unrelated failing case would otherwise become the baseline
        # and every mutant that only trips that case would read SURVIVED
        if base is None or len(base) != 1 or "keys relative to the repo" not in next(iter(base)):
            print("CONTROL FAILED: the unchanged copy must fail exactly its name check and nothing else: %s" % base)
            return 1
        print("CONTROL   the unchanged copy fails only %s" % (sorted(base) or "nothing"))
        for number, (name, old, new) in chosen:
            if skipped_here(name):
                print("SKIPPED  %s (not reachable on this platform)" % name)
                skipped.append(name)
                continue
            if src.count(old) != 1:
                print("NOBUILD  %s (the text to change is there %d times)" % (name, src.count(old)))
                survived += 1
                continue
            open(COPY, "w", encoding="utf-8", newline="").write(src.replace(old, new))
            r1 = run_selftest(COPY, limit)
            got = None if r1 is None else fails_of(r1)
            caught = got is None or bool(got - base)
            print("%-8s %s%s" % ("CAUGHT" if caught else "SURVIVED", name, " (TIMEOUT: the selftest did not finish in %d s)" % limit if r1 is None else ""))
            survived += 0 if caught else 1
    finally:
        if os.path.exists(COPY):
            os.remove(COPY)
    print(summary_text(survived, skipped))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
