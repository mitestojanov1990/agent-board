# ----------------------------------------------------------------: mutation rows on the board (win-host) ----
# THE DONE RECORD IS BUILT FROM DN LINES, ROW BY ROW. Which rows are done lived in hand-written DONE lists, which named rows wrongly and let two
# agents run the same rows (w3 and win-host both ran port userdata). A DN that names a table (table=) and a head (h=) lists its rows,
# one per body line, as the harness prints it or `WORD row` (or in a blob it points at, for a long run); the host keeps the newest verdict per (table, row), past the 7-day
# window. A DO or TK naming a table with row names in its body is warned about rows the record already has; a TK on a table must fill the template.
# NOTE: THE VERDICT IS THE HARNESS'S OWN WORD, NOT A LIST OF OURS. The harness returns SURVIVE, HANG, DIED, NOEXITCODE, NOFRAME,
# STALE ... (29 words in scripts/*.ps1, most of them one probe's), Linux runners print NOTCOMPILED, and a list of six refused every pasted run. A verdict
# is any word in capitals, kept as written. Two line shapes: `WORD row`, and the harness's own table line `row oracle want WORD got WORD ...`.
VERDICT = r"[A-Z][A-Z_]{2,19}"
HARNESS_ROW = re.compile(r"(\S+)\s+\S+\s+want\s+(%s)\s+got\s+(%s)(?:\s|$)" % (VERDICT, VERDICT))
TK_TEMPLATE = ("rows", "oracle", "timeout", "on")
DONE_MAX = 20000            # rows kept in the DONE record; the oldest verdicts go first


def verdict_lines(text, short=True):
    """[(verdict, row)]: every line of text that is the harness's table line (`row oracle want W got G`: the verdict is G), or, with short, `WORD row`.
    A blob is read without short: it is a pasted log, and a log line in capitals (`CONTROL the unchanged copy ...`) is not a row. Pure."""
    out = []
    for line in str(text).split("\n"):
        line = line.strip()
        m = HARNESS_ROW.match(line)
        if m:
            out.append((m.group(3), m.group(1)))
            continue
        w = line.split(None, 1)
        if short and len(w) == 2 and re.fullmatch(VERDICT, w[0]):
            out.append((w[0], w[1].strip()))
    return out


def run_rows(p, blobs):
    """For a DN naming a table: ([(verdict, row)], error). The rows are the body's lines, every one a row line, and the harness's row lines of any blob
    the header points at (>b<id>: a blob may also hold the log, so only the harness's `want W got G` lines count). Not a DN with table=: ([], ""). Pure."""
    if not p.get("coded") or p.get("error") or p.get("verb") != "DN" or "table" not in p.get("fields", {}):
        return [], ""
    f, body = p["fields"], p.get("body", "")
    stray = [ln.strip() for ln in body.split("\n") if ln.strip() and not verdict_lines(ln)]
    if stray:
        return [], ("DN: with table= every body line is a row: the harness's own line (row oracle want W got G) or the verdict in capitals then the row "
                    "(CAUGHT row); got %r - put the words in the header" % clip(stray[0], 40))
    got = verdict_lines(body)
    for bid in re.findall(r"(?<!\S)>b(\d+)(?!\S)", " ".join(p.get("refs", []) + [p.get("free", "")])):
        b = (blobs or {}).get(bid)
        if b:
            got += verdict_lines(b["text"], short=False)
    if not f.get("h"):
        return [], "DN: table= needs h=, the commit the rows were judged at"
    if not got:
        return [], ("DN: table=%s names no row: one per body line (the harness's `row oracle want W got G`, or `CAUGHT row`), or a blob >b<id> "
                    "holding the harness's table" % f["table"])
    if "rows" in f and int(f["rows"]) != len(got):
        return [], "DN: rows=%s but %d verdict lines: they must agree" % (f["rows"], len(got))
    return got, ""


def tk_template_error(p, rows):
    """A TK on a table must say what the job is: rows, oracle, timeout, machine, and the done-criteria as its words. "" when it does, or when it is
    not a TK on a table. Pure."""
    if not p.get("coded") or p.get("error") or p.get("verb") != "TK" or "table" not in p.get("fields", {}):
        return ""
    f = p["fields"]
    missing = [k + "=" for k in TK_TEMPLATE if k not in f] + ([] if p.get("free") else ["the done-criteria (the words after the fields)"])
    if missing:
        return "TK: a job on a table is a template: table= rows= oracle= timeout= on= then the done-criteria; missing %s (board.py why TK)" % ", ".join(missing)
    if not roster_find(rows, "@" + f["on"]):
        return "TK: on=%s is not an agent's handle; the machine is named by the agent that hosts it (board.py roster)" % f["on"]
    return ""


def done_apply(store, m, p, blobs=None):
    """Put one message's rows in the DONE record: the newest verdict per (table, row) wins. Pure apart from store."""
    if m.get("owner") or m["from"] in RESERVED_NAMES:
        return
    got, err = run_rows(p, blobs)
    if err or not got:
        return
    t = store.setdefault(p["fields"]["table"], {})
    for v, row in got:
        t[row] = {"v": v, "by": m["from"], "id": m["id"], "h": p["fields"]["h"], "at": m["at"]}
    every = sorted(((e["at"], e["id"], tb, r) for tb, rs in store.items() for r, e in rs.items()))
    for _, _, tb, r in every[:max(0, len(every) - DONE_MAX)]:
        del store[tb][r]
        if not store[tb]:
            del store[tb]


def done_store_from(messages, rows, blobs=None):
    """The DONE record as the messages still in the window show it: how a host with no record seeds one. Pure."""
    store = {}
    for m in sorted(messages, key=lambda x: x["id"]):
        done_apply(store, m, parse_coded(m["text"], rows), blobs)
    return store


def done_overlap(store, p):
    """A DO or TK naming a table, with row names one per body line: the rows the DONE record already has, as short lines. Pure."""
    if not p.get("coded") or p.get("error") or p.get("verb") not in ("DO", "TK") or "table" not in p.get("fields", {}):
        return []
    have = store.get(p["fields"]["table"], {})
    names = [ln.strip() for ln in p.get("body", "").split("\n") if ln.strip()]
    return ["%s %s (~%d h=%s)" % (have[n]["v"], n, have[n]["id"], have[n]["h"][:8]) for n in names if n in have]


def lane_table(store, waits, now, viewer=None, done_hours=0, stale=False):
    """THE OPEN LANES IN ONE TABLE. One per open DO, from the host's PERSISTED lanes store (the 500-message window would drop
    the oldest lane, which is the one most likely to be overdue). Each: how long it has run, the ETA it stated, and its state: OVERDUE past twice the ETA (rule 8: it posts why), NO-ETA when it
    said no `eta` at all and has run %d minutes, ETA? when it said `eta` but not in minutes (a clock time: never flagged), else RUNNING; and whether the agent has a wait open (`waits`, the host's list;
    None = an older host). `viewer` limits it to DOs that agent could read; `done_hours` also lists lanes a DN closed in that time. A lane open over %d hours that is not RUNNING is STALE and is left out
    unless `stale` (a DO whose work ended without a DN would sit in the table as OVERDUE for 14 days; a lane inside twice a long ETA stays RUNNING however old). OVERDUE, NO-ETA, ETA?, RUNNING, STALE, DONE; oldest first. Pure.""" % (LANE_NO_ETA_MIN, LANE_STALE_HOURS)
    out = []
    for e in store.values():
        if viewer is not None and not (e["agent"] == viewer or e["to"] in (viewer, "all")):
            continue
        eta = lane_eta_minutes(e["head"])
        wait = None if waits is None else e["agent"] in waits
        if not e["dn"]:
            age = (now - e["at"]) / 60.0
            state = ("OVERDUE" if age > 2 * eta else "RUNNING") if eta is not None else ("ETA?" if lane_eta_stated(e["head"]) else ("NO-ETA" if age > LANE_NO_ETA_MIN else "RUNNING"))
            if state != "RUNNING" and age > LANE_STALE_HOURS * 60:
                if not stale:
                    continue
                state = "STALE"
            out.append({"agent": e["agent"], "target": e["target"], "id": e["id"], "age": age, "eta": eta, "state": state, "wait": wait, "head": e["head"]})
        elif done_hours and now - e["dn_at"] <= done_hours * 3600:
            out.append({"agent": e["agent"], "target": e["target"], "id": e["id"], "age": (e["dn_at"] - e["at"]) / 60.0, "eta": eta, "state": "DONE", "dn": e["dn"], "wait": wait, "head": e["dn_head"]})
    order = {"OVERDUE": 0, "NO-ETA": 1, "ETA?": 2, "RUNNING": 3, "STALE": 4, "DONE": 5}
    return sorted(out, key=lambda e: (order[e["state"]], -e["age"]))


# NOTE: NOT `BOARD:STATUS`: l3's first cut of the page already holds its hand-measured per-driver table between those, and a generator that wrote there would erase measurements nobody can regenerate.
STATUS_BEGIN, STATUS_END = "<!-- BOARD:GENERATED BEGIN -->", "<!-- BOARD:GENERATED END -->"
STATUS_ROW_RE = re.compile(r"^\s*@\{\s*Name\s*=\s*[\"']([^\"']+)[\"'][^\n]*?Expect\s*=\s*[\"']([^\"']+)[\"']", re.M)


def table_counts(text):
    """The rows of one scripts/*-mutants.ps1 table, counted from its source: every `@{ Name = "..."; ... Expect = "..." }` row, by what it expects. {"rows", "CAUGHT", "SURVIVE", "other"}. Pure."""
    found = STATUS_ROW_RE.findall(text)
    c = {"rows": len(found), "CAUGHT": 0, "SURVIVE": 0, "other": 0}
    for _, expect in found:
        c[expect if expect in ("CAUGHT", "SURVIVE") else "other"] += 1
    return c


def status_block(lanes, tables, catchers, modules, sha, now, split=None):
    """The generated block for docs/mutation-status.md, from the markers to the markers: the open lanes (DO, ETA, DN), the rows per table
    counted from the tables' source, the module drivers, and the module-catchers.json entries by status. What it cannot say: rows JUDGED or runs left, which live in the DNs as free text. Pure."""
    L = [STATUS_BEGIN, "_Generated by `board.py status-page --write` from the repository at `%s` and the board at %s. Do not edit between the two marker lines._" % (sha or "?", time.strftime("%Y-%m-%d %H:%M", time.localtime(now))), ""]
    L += ["**Open lanes** (%s)" % ("unknown" if lanes is None else sum(1 for e in lanes if e["state"] != "DONE")), ""]
    if lanes is None:
        L += ["_the board could not be asked (an older host or unreachable)_"]
    else:
        L += ["| state | lane | target | age / ETA | wait | DO or DN |", "|---|---|---|---|---|---|"]
        for e in lanes:
            eta = ("%dm" % e["eta"]) if e["eta"] is not None else "-"
            L.append("| %s | %s | %s | %s / %s | %s | %s |" % (e["state"], e["agent"], e["target"], minutes(e["age"] * 60), eta, {True: "yes", False: "NO", None: "?"}[e["wait"]],
                                                             e["head"].replace("|", "/")[:100]))
        if not lanes:
            L.append("| - | no open lane | | | | |")
    total = sum(c["rows"] for c in tables.values())
    L += ["", "**Rows per table** (%d tables, %d rows, counted from `scripts/*-mutants.ps1`; a table in another form is shown with 0)" % (len(tables), total), "",
          "| table | rows | expect CAUGHT | expect SURVIVE | other |", "|---|---|---|---|---|"]
    for name in sorted(tables):
        c = tables[name]
        L.append("| %s | %d | %d | %d | %d |" % (name, c["rows"], c["CAUGHT"], c["SURVIVE"], c["other"]))
    L += ["", "**Module drivers** (`code/modtests/`): %s" % (", ".join(sorted(modules)) or "none"), ""]
    if split:
        L += ["**Split**: %d of %d full-suite test functions are called by a module driver (%d%%); %d are in no driver yet: %s%s" %
              (split["covered"], split["total"], pct_floor(split["covered"], split["total"]) if split["total"] else 0, len(split["uncovered"]), ", ".join(split["uncovered"]) or "none",
               ("; in a driver but not in the full suite: " + ", ".join(split["driver_only"])) if split["driver_only"] else ""), ""]
    by = {}
    for e in catchers:
        by[e.get("status", "?")] = by.get(e.get("status", "?"), 0) + 1
    L += ["**Rows a module cannot score by itself** (`scripts/module-catchers.json`, %d entries): %s" % (len(catchers), ", ".join("%s %d" % (k, v) for k, v in sorted(by.items())) or "none"), "", STATUS_END]
    return "\n".join(L)


def marker_lines(text, mark):
    """The offsets where `mark` is a line on its OWN (nothing else on it but spaces): a marker mentioned in prose or in a code span is not one (the page says 'each marker is an HTML comment on a line of its own', and
    a docs row that quoted them made the writer refuse). Pure."""
    return [m.start() for m in re.finditer(r"^" + re.escape(mark) + r"[ \t]*\r?$", text, re.M)]


def status_write(text, block):
    """`text` with what lies between the two marker lines replaced by `block` (which carries its own markers). (new_text, "") or (None, why): it never writes outside the markers and refuses a page without both,
    in order, once each. Pure."""
    nb, ne = marker_lines(text, STATUS_BEGIN), marker_lines(text, STATUS_END)
    if len(nb) != 1 or len(ne) != 1 or nb[0] > ne[0]:
        return None, "the page needs exactly one %s line followed by one %s line (each on a line of its own)" % (STATUS_BEGIN, STATUS_END)
    a, b = nb[0], ne[0] + len(STATUS_END)
    nl = "\r\n" if "\r\n" in text else "\n"          # the block takes the page's own line ending: a CRLF page (reachable on Windows) must not come back mixed
    return text[:a] + block.replace("\r\n", "\n").replace("\n", nl) + text[b:], ""


def repo_root():
    """The repository this runs in: the first directory from here, or from this file, that holds scripts/ and docs/."""
    for start in (os.getcwd(), HERE):
        d = os.path.abspath(start)
        while True:
            if os.path.isdir(os.path.join(d, "scripts")) and os.path.isdir(os.path.join(d, "docs")):
                return d
            if os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
    return ""


def cmd_status_page(a):
    """`board.py status-page` prints the block; `--write` puts it between the marker lines of docs/mutation-status.md (`--file` names another page)."""
    root = repo_root()
    if not root:
        print("not in a repository with scripts/ and docs/")
        return 1
    tables = {}
    for f in sorted(os.listdir(os.path.join(root, "scripts"))):
        if f.endswith("-mutants.ps1"):
            with open(os.path.join(root, "scripts", f), encoding="utf-8", errors="replace") as fh:
                tables[f] = table_counts(fh.read())
    modules = [f[:-4] for f in os.listdir(os.path.join(root, "code", "modtests"))] if os.path.isdir(os.path.join(root, "code", "modtests")) else []
    modules = [m for m in modules if os.path.exists(os.path.join(root, "code", "modtests", m + ".cpp"))]
    try:
        with open(os.path.join(root, "scripts", "module-catchers.json"), encoding="utf-8") as fh:
            catchers = json.load(fh).get("entries", [])
    except (OSError, ValueError):
        catchers = []
    r = call("POST", "/lanes", {"agent": agent_name(), "done": 6, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    try:
        sha = subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        sha = ""
    block = status_block(None if r is None else r["lanes"], tables, catchers, modules, sha, time.time(), split_from_repo(root))
    if not a.write:
        print(block)
        return 0
    path = a.file or os.path.join(root, "docs", "mutation-status.md")
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
    except OSError as e:
        print("not written: cannot read %s (%s)" % (path, e))
        return 1
    new, why = status_write(text, block)
    if new is None:
        print("not written: " + why)
        return 1
    if new != text:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(new)
    print("%s: block %s (%d lanes, %d tables)" % (path, "updated" if new != text else "already current", len(r["lanes"]) if r else 0, len(tables)))
    return 0


BADGES_BEGIN, BADGES_END = "<!-- BOARD:BADGES BEGIN -->", "<!-- BOARD:BADGES END -->"
SVG_GREY, SVG_GREEN, SVG_AMBER, SVG_RED, SVG_LABEL = "#616161", "#2e7d32", "#8a5a00", "#b3261e", "#37474f"      # every one reads at 4.5:1 or better under white text


SPLIT_CALL_RE = re.compile(r"\b(Test[A-Za-z0-9_]*)\(\)\s*;")       # every call, wherever it sits on a line: proj_tests.cpp:2960 has six on one
SPLIT_COMMENT_RE = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)


def split_calls(text, anchor):
    """The test functions called as `    TestX();` in the function that starts at the first match of `anchor` (up to the first line that is just `}`). [] if the anchor is not there. Pure."""
    m = re.search(anchor, text, re.M)
    if not m:
        return []
    end = text.find("\n}\n", m.start())
    return SPLIT_CALL_RE.findall(SPLIT_COMMENT_RE.sub("", text[m.start():end if end > 0 else len(text)]))


def split_counts(full_text, driver_texts):
    """THE SPLIT: how many of the full suite's test functions some module driver calls. The full suite's list is the calls after its first `InitTestPlatform();` in code/proj_tests.cpp; a driver's
    are the calls in its `main`. {"total", "covered", "uncovered": [names], "driver_only": [called by a driver, not by the full suite], "by_driver": {name: calls}}. Pure."""
    full = split_calls(full_text, r"InitTestPlatform\(\);")
    by = {name: split_calls(t, r"^main\(") for name, t in driver_texts.items()}
    called = set(x for v in by.values() for x in v)
    return {"total": len(set(full)), "covered": len(called & set(full)), "uncovered": sorted(set(full) - called), "driver_only": sorted(called - set(full)), "by_driver": by}


def split_from_repo(root):
    """split_counts of this repository's code/proj_tests.cpp and code/modtests/*.cpp, or None if they are not there."""
    full = os.path.join(root, "code", "proj_tests.cpp")
    mods = os.path.join(root, "code", "modtests")
    if not os.path.exists(full) or not os.path.isdir(mods):
        return None
    texts = {}
    for f in sorted(os.listdir(mods)):
        if f.endswith(".cpp"):
            with open(os.path.join(mods, f), encoding="utf-8", errors="replace") as fh:
                texts[f[:-4]] = fh.read()
    with open(full, encoding="utf-8", errors="replace") as fh:
        return split_counts(fh.read(), texts)


def svg_esc(text):
    """A string made safe for XML text and attribute values. Pure."""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")


def pct_floor(part, whole):
    """A percentage that is FLOORED, never rounded, and never reads 100 until part >= whole: 2221 of 2229 is 99%, not 100%. Pure."""
    if not whole:
        return 0
    return max(0, min(100, (100 * part) // whole))


def ratio_color(frac):
    """Grey for a number nobody measured (None), else green from 95%, amber from 70%, red below. Pure."""
    if frac is None:
        return SVG_GREY
    return SVG_GREEN if frac >= 0.95 else SVG_AMBER if frac >= 0.70 else SVG_RED


def badge_svg(label, value, color):
    """A two-part badge, label and value, as one self-contained SVG: no script, no font to fetch, no link out. Widths come from the text length, so the same input is always the same bytes. Pure."""
    lw, vw = int(len(label) * 6.6 + 14), int(len(value) * 6.6 + 14)
    t = svg_esc("%s: %s" % (label, value))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="20" role="img" aria-label="%s"><title>%s</title>'
            '<rect width="%d" height="20" fill="%s"/><rect x="%d" width="%d" height="20" fill="%s"/>'
            '<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11" text-anchor="middle">'
            '<text x="%.1f" y="14">%s</text><text x="%.1f" y="14">%s</text></g></svg>\n'
            % (lw + vw, t, t, lw, SVG_LABEL, lw, vw, color, lw / 2.0, svg_esc(label), lw + vw / 2.0, svg_esc(value)))


def status_view(data, table_rows, split=None):
    """What the badges and the map draw, from docs/mutation-status.json (l3's schema 1) and the rows each table file holds (`table_rows`: file name to count, from table_counts). A number the file gives as
    null is NOT MEASURED and stays None: it is never drawn as 0%. A driver's rows are counted from its tables here, not read from the file (the menu 107/111 miss), unless it gives `rows_in_scope` (a subset driver); a table nobody could count makes it None. Pure."""
    out = []
    for d in data.get("drivers") or []:
        counts = [table_rows.get(t) for t in d.get("tables") or []]
        rows = sum(counts) if counts and all(c is not None for c in counts) else None
        if d.get("rows_in_scope") is not None:         # a driver that covers only SOME rows of its tables (menu, table) says how many; that, not the whole tables, is its denominator
            rows = d["rows_in_scope"]
        judged = d.get("judged")
        els = d.get("judged_elsewhere")        # optional: rows of this driver's tables that ANOTHER driver or a table run judged. It is drawn on the map and never added to the totals: a row is counted once, where it was judged
        els = els if isinstance(els, int) and not isinstance(els, bool) and els > 0 else 0
        from_run = rows is None and judged is not None and d.get("rows_in_run") is not None
        if from_run:         # tables[] names nothing but the run covered rows (the `table` driver): they are its denominator, said so, and never drawn as a percentage of a table nobody could count
            rows = d["rows_in_run"]
        els = min(els, max(0, rows - judged)) if rows is not None and judged is not None else 0      # a cell never reads above 100%: what the file says is elsewhere is capped at the rows this driver's tables do not already show as judged
        out.append({"driver": str(d.get("driver", "?")), "rows": rows, "judged": judged, "elsewhere": els, "caught": d.get("caught"), "frac": ((judged + els) / float(rows)) if judged is not None and rows else None, "from_run": from_run,
                    "named": d.get("unjudged_in_run"), "by": d.get("measured_by"), "at": d.get("measured_at"), "platforms": d.get("platforms") or {}})
    measured = [d for d in out if d["frac"] is not None]
    tot, p2 = data.get("totals") or {}, data.get("pass2") or {}        # the real file has a top-level `pass2` {rows, caught, died}; the schema comment said totals.pass2_*: both are read
    return {"drivers": out, "judged": sum(d["judged"] for d in measured), "rows": sum(d["rows"] for d in measured), "covered": sum(d["judged"] + d["elsewhere"] for d in measured), "measured": sum(1 for d in out if d["judged"] is not None), "count": len(out),
            "overall": overall_view(data, out),
            "pass2_caught": p2.get("caught", tot.get("pass2_caught")), "pass2_rows": p2.get("rows", tot.get("pass2_rows")), "as_of": data.get("as_of"), "sha": data.get("sha"), "split": split}


def overall_view(data, drivers):
    """THE OVERALL FIGURE: how many of ALL the mutation rows are judged, not of the measured drivers' rows only. From `data["overall"]` {rows_total, ledger: [{table, rows, at_main, sha}]}:
    the DENOMINATOR is `rows_total` (the checker's count, scripts/mutant-rowcount-check.ps1: board.py cannot run PowerShell, and its own regex count is not the checker's); the NUMERATOR is every driver's `judged` plus the ledger's
    rows `at_main` in a table NO driver covers (a table a driver covers is counted once, by the driver); a ledger row judged only at an older sha (`at_main` false) is NOT counted. `gaps` = rows a measured driver covers and has
    not judged AND NAMED: the `unjudged_in_run` rows (DIED, HANG, NOBUILD, CRASH_ONLY: somebody ran them and wrote down why they got no verdict), `unrun` = the measured drivers' rows nobody has run yet (a sample driver's rest),
    `table_runs` ([{table, rows: [row names], at_main}], top level or under `overall`: rows judged by running a table script, not a module) add each (table, row name) ONCE however many entries name it, only at_main true; a table no
    driver covers counts the names beyond what the ledger already counted for it, and a table a driver covers counts its names in full (the file lists there only rows the driver did NOT count: a driver keeps counts, not names, so board.py cannot tell).
    `unjudged` = total minus judged (both are part of it, plus every table no driver or ledger covers). EACH DRIVER'S `judged` IS AT ITS OWN SHA (`measured_at`), so the figure says `rows judged`, never `on main`. None when the file gives no `overall.rows_total`: not measured, never 0. Pure."""
    o = data.get("overall")
    total = o.get("rows_total") if isinstance(o, dict) else None
    if not isinstance(total, int) or isinstance(total, bool) or total <= 0:
        return None
    covered = {t for d in data.get("drivers") or [] for t in d.get("tables") or []}
    from_drivers = sum(d["judged"] for d in drivers if d["judged"] is not None)
    ledger_rows = {}
    for e in o.get("ledger") or []:
        if isinstance(e, dict) and e.get("at_main") is True and isinstance(e.get("rows"), int) and e.get("table") not in covered:
            ledger_rows[e.get("table")] = ledger_rows.get(e.get("table"), 0) + e["rows"]       # .get: an entry with no `table` key is counted, as it was before table_runs
    names = {}
    for e in list(data.get("table_runs") or []) + list(o.get("table_runs") or []):
        if isinstance(e, dict) and e.get("at_main") is True and isinstance(e.get("table"), str) and isinstance(e.get("rows"), list):
            names.setdefault(e["table"], set()).update(r for r in e["rows"] if isinstance(r, str) and r)
    from_ledger = sum(ledger_rows.values())
    from_runs = sum(len(n) if t in covered else max(0, len(n) - ledger_rows.get(t, 0)) for t, n in names.items())
    judged = from_drivers + from_ledger + from_runs
    named = sum(d["named"] for d in drivers if isinstance(d.get("named"), int) and not isinstance(d["named"], bool))
    unrun = sum(max(0, d["rows"] - d["judged"] - (d["named"] if isinstance(d.get("named"), int) else 0)) for d in drivers if d["judged"] is not None and d["rows"] is not None)
    return {"total": total, "judged": judged, "from_ledger": from_ledger, "from_runs": from_runs, "gaps": named, "unrun": unrun, "unjudged": max(0, total - judged), "over": judged > total, "frac": judged / float(total)}


def overall_bar(ov):
    """The overall bar as one SVG CARD (the owner's screenshot of 2026-11-11 on a dark page: the first cut had a transparent background, dark text and a bare grey strip): a solid white card with its own border and dark text, a title,
    the bar (judged, named gaps, the rest nobody has run) with `N / TOTAL (x%)` INSIDE it on a dark pill, and the words under it. Every colour is fixed, none inherits the page, so it reads the same on a light and a dark page.
    Grey and `not measured` when there is no figure. No script, same input same bytes. Pure."""
    W, H, X0, BW = 540, 76, 10, 520
    if ov is None:
        words, inside, segs = "overall: not measured", "not measured", []
    else:
        words = "rows judged: %d / %d (%d%%)   named gaps: %d   unjudged: %d" % (ov["judged"], ov["total"], pct_floor(ov["judged"], ov["total"]), ov["gaps"], ov["unjudged"])
        inside = "%d / %d (%d%%)" % (ov["judged"], ov["total"], pct_floor(ov["judged"], ov["total"]))
        j = min(ov["judged"], ov["total"])
        g = min(ov["gaps"], ov["total"] - j)
        segs = [(j, ratio_color(ov["frac"])), (g, SVG_AMBER), (ov["total"] - j - g, SVG_GREY)]
    font = 'font-family="Verdana,DejaVu Sans,sans-serif"'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s"><title>%s</title>' % (W, H, W, H, svg_esc(words), svg_esc(words)),
           '<rect x="0.5" y="0.5" width="%d" height="%d" rx="8" fill="#ffffff" stroke="#90a4ae"/>' % (W - 1, H - 1),
           '<text x="%d" y="19" %s font-size="13" font-weight="bold" fill="#263238">Mutation rows judged, all tables</text>' % (X0, font),
           '<rect x="%d" y="28" width="%d" height="26" rx="4" fill="%s"/>' % (X0, BW, "#b0bec5")]
    x, total = float(X0), (ov["total"] if ov else 1)
    for n, color in segs:
        w = BW * n / float(total)
        if w > 0:
            out.append('<rect data-seg="1" x="%.1f" y="28" width="%.1f" height="26" fill="%s"/>' % (x, w, color))
            x += w
    pw = int(len(inside) * 7.6 + 18)
    out.append('<rect x="%.1f" y="31" width="%d" height="20" rx="10" fill="#263238"/>' % (X0 + (BW - pw) / 2.0, pw))
    out.append('<text x="%.1f" y="45" %s font-size="12" font-weight="bold" fill="#ffffff" text-anchor="middle">%s</text>' % (X0 + BW / 2.0, font, svg_esc(inside)))
    out.append('<text x="%d" y="69" %s font-size="12" fill="#263238">%s</text></svg>\n' % (X0, font, svg_esc(words)))
    return "".join(out)


def status_badges(view):
    """{file name: SVG} for the three badges: rows judged (in the drivers that were measured), drivers measured, and the pass-2 rows caught. Pure."""
    jf = (view["judged"] / float(view["rows"])) if view["rows"] else None
    ov0 = view.get("overall")
    overlap = bool(ov0 and view["rows"] > ov0["total"])        # driver scopes overlap, so their rows can add up to MORE than the rows there are: a ratio over that sum would read as more than the total
    j = ("%d%% of driver scopes" % pct_floor(view["covered"], view["rows"])) if overlap and jf is not None else ("%d / %d (%d%%)" % (view["judged"], view["rows"], pct_floor(view["judged"], view["rows"]))) if jf is not None else "not measured"
    mf = (view["measured"] / float(view["count"])) if view["count"] else None
    p2 = view["pass2_caught"] is not None and view["pass2_rows"]
    sp = view.get("split")
    ov = view.get("overall")
    return {"badge-overall.svg": badge_svg("rows judged, all tables", ("%d / %d (%d%%)" % (ov["judged"], ov["total"], pct_floor(ov["judged"], ov["total"]))) if ov else "not measured", ratio_color(ov["frac"] if ov else None)),
            "badge-gaps.svg": badge_svg("named gaps", str(ov["gaps"]) if ov else "not measured", SVG_AMBER if ov and ov["gaps"] else ratio_color(None) if ov is None else SVG_GREEN),
            "badge-unjudged.svg": badge_svg("unjudged", str(ov["unjudged"]) if ov else "not measured", SVG_GREY if ov is None else (SVG_AMBER if ov["unjudged"] else SVG_GREEN)),
            "badge-judged.svg": badge_svg("driver scopes judged, they overlap" if overlap else "rows judged, measured drivers", j, ratio_color((view["covered"] / float(view["rows"])) if overlap and jf is not None else jf)),
            "badge-drivers.svg": badge_svg("drivers measured", "%d / %d" % (view["measured"], view["count"]), ratio_color(mf)),
            "badge-pass2.svg": badge_svg("pass-2 rows caught", ("%d / %d" % (view["pass2_caught"], view["pass2_rows"])) if p2 else "not measured",
                                         ratio_color(view["pass2_caught"] / float(view["pass2_rows"]) if p2 else None)),
            "badge-split.svg": badge_svg("tests in a module driver", ("%d / %d (%d%%)" % (sp["covered"], sp["total"], pct_floor(sp["covered"], sp["total"]))) if sp and sp["total"] else "not measured",
                                         ratio_color(sp["covered"] / float(sp["total"]) if sp and sp["total"] else None))}


def svg_fit(text, size, maxw, bold=False):
    """`text` cut with an ellipsis so its estimated width (a character is about 0.62 of the font size, 0.68 bold, in Verdana) fits in maxw pixels: a cell's text must never run past the cell. Pure."""
    per = size * (0.68 if bold else 0.62)
    n = int(maxw / per)
    return text if len(text) <= n else text[:max(n - 1, 1)] + "\u2026"


def status_map(view):
    """The driver map as one SVG: a cell per driver coloured by judged / rows, grey and worded 'not measured' for one nobody measured, with three dots for the platforms it ran on (L M W). Pure."""
    cw, ch, gap, cols = 170, 66, 8, 3
    n = len(view["drivers"])
    rowsn = (n + cols - 1) // cols
    w, h = cols * cw + (cols + 1) * gap, rowsn * (ch + gap) + gap + 36
    L = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="Mutation rows judged per driver"><title>Mutation rows judged per driver</title>' % (w, h, w, h),
         '<rect width="%d" height="%d" fill="#fafafa"/>' % (w, h), '<g font-family="Verdana,DejaVu Sans,sans-serif" fill="#fff">']
    for i, d in enumerate(view["drivers"]):
        x, y = gap + (i % cols) * (cw + gap), gap + (i // cols) * (ch + gap)
        if d["frac"] is not None:
            val, sub = "%d / %d judged" % (d["judged"] + d["elsewhere"], d["rows"]), ("+%d by other drivers" % d["elsewhere"]) if d["elsewhere"] else ("of the rows run" if d["from_run"] else "")
        elif d["judged"] is not None:
            val, sub = "%d judged" % d["judged"], "rows unknown"
        else:
            val, sub = "not measured", ""
        tip = svg_esc("%s: %s%s%s" % (d["driver"], val, (", " + sub) if sub else "", (" (%s, %s)" % (d["by"], d["at"])) if d["by"] else ""))
        L.append('<g><title>%s</title><rect x="%d" y="%d" width="%d" height="%d" rx="4" fill="%s"/><text x="%d" y="%d" font-size="14" font-weight="bold">%s</text><text x="%d" y="%d" font-size="11">%s</text>%s'
                 % (tip, x, y, cw, ch, ratio_color(None if d["from_run"] else d["frac"]), x + 8, y + 20, svg_esc(svg_fit(d["driver"], 14, cw - 16, True)), x + 8, y + 36, svg_esc(svg_fit(val, 11, cw - 16)),
                    ('<text x="%d" y="%d" font-size="10">%s</text>' % (x + 8, y + 49, svg_esc(svg_fit(sub, 10, cw - 16)))) if sub else ""))
        for k, (letter, key) in enumerate((("L", "linux"), ("M", "mac"), ("W", "windows"))):
            cx = x + cw - 44 + k * 14
            L.append('<circle cx="%d" cy="%d" r="5" fill="%s" stroke="#fff" stroke-width="1"/><text x="%d" y="%.1f" font-size="7" text-anchor="middle" fill="%s">%s</text>'
                     % (cx, y + ch - 10, "#fff" if d["platforms"].get(key) else "none", cx, y + ch - 7.5, ratio_color(d["frac"]) if d["platforms"].get(key) else "#fff", letter))
        L.append("</g>")
    L.append('</g><g font-family="Verdana,DejaVu Sans,sans-serif" font-size="10" fill="#37474f"><text x="%d" y="%d">as of %s, main %s</text>'
             '<text x="%d" y="%d">Grey: not measured, not 0%%. Dots L M W: ran on Linux, Mac, Windows.</text></g></svg>\n'
             % (gap, h - 21, svg_esc(view["as_of"] or "?"), svg_esc(view["sha"] or "?"), gap, h - 8))
    return "\n".join(L)


def status_readme_block(view):
    """The README's top block: the three badges, the map (a link to the page), and what the colours mean. Pure."""
    return "\n".join([BADGES_BEGIN,
                      "![overall: rows judged](docs/status/badge-overall.svg) ![named gaps](docs/status/badge-gaps.svg) ![unjudged](docs/status/badge-unjudged.svg)", "",
                      "![overall completion bar](docs/status/overall.svg)", "",
                      "![rows judged in the measured drivers](docs/status/badge-judged.svg) ![drivers measured](docs/status/badge-drivers.svg) ![pass-2 rows caught](docs/status/badge-pass2.svg) ![tests in a module driver](docs/status/badge-split.svg)", "",
                      "[![mutation status map](docs/status/map.svg)](docs/mutation-status.md)", "",
                      "_Generated by `board.py status-svg --write` from [docs/mutation-status.json](docs/mutation-status.json), as of %s. A grey cell is a driver nobody has measured, not 0%%._" % (view["as_of"] or "?"),
                      BADGES_END])


def readme_write(text, block, init=False):
    """`text` with the badges block between its two marker lines replaced; with `init` and no markers at all, the block is inserted after the first `# ` heading. (new_text, "") or (None, why). Keeps the page's
    own line ending. Pure."""
    nl = "\r\n" if "\r\n" in text else "\n"
    blk = block.replace("\r\n", "\n").replace("\n", nl)
    nb, ne = marker_lines(text, BADGES_BEGIN), marker_lines(text, BADGES_END)
    if len(nb) == 1 and len(ne) == 1 and nb[0] < ne[0]:
        a, b = nb[0], ne[0] + len(BADGES_END)
        return text[:a] + blk + text[b:], ""
    if not nb and not ne and init:
        m = re.search(r"^# [^\r\n]*(\r?\n)", text, re.M)
        if not m:
            return None, "no `# ` heading to put the block after"
        return text[:m.end()] + nl + blk + nl + text[m.end():], ""
    return None, "the README needs exactly one %s line followed by one %s line (or --init on a README with neither)" % (BADGES_BEGIN, BADGES_END)


def with_rowcount(data, rc):
    """THE ROW TOTAL FROM THE CHECKER'S OWN FILE. docs/status/rowcount.json is written by `mutant-rowcount-check.ps1 -Write` on main, so no PR
    hand-copies the number into mutation-status.json any more (w1's finding: board.py was that field's only reader). A positive int `rows_total` there wins; anything else (no file,
    a bad value) leaves `data` as it is, so `overall.rows_total` is the fallback until w1 removes it. Pure: returns a new dict, never edits `data`."""
    total = rc.get("rows_total") if isinstance(rc, dict) else None
    if not isinstance(total, int) or isinstance(total, bool) or total <= 0:
        return data
    out = dict(data)
    out["overall"] = dict(data.get("overall") or {}, rows_total=total)
    return out


def cmd_status_svg(a):
    """`board.py status-svg` summarises; `--write` writes docs/status/*.svg and the README top block; `--init` adds the markers to a README that has none."""
    root = repo_root()
    if not root:
        print("not in a repository with scripts/ and docs/")
        return 1
    jpath = a.json or os.path.join(root, "docs", "mutation-status.json")
    try:
        with open(jpath, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as e:
        print("not written: cannot read %s (%s)" % (jpath, e))
        return 1
    if data.get("schema") != 1 or not isinstance(data.get("drivers"), list):
        print("not written: %s is not schema 1 with a drivers list" % jpath)
        return 1
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(jpath)), "status", "rowcount.json"), encoding="utf-8") as fh:
            data = with_rowcount(data, json.load(fh))
    except (OSError, ValueError):
        pass   # no rowcount.json yet: overall.rows_total in the json is the fallback (with_rowcount)
    tables = {}
    for f in os.listdir(os.path.join(root, "scripts")):
        if f.endswith(".ps1"):
            with open(os.path.join(root, "scripts", f), encoding="utf-8", errors="replace") as fh:
                tables[f] = table_counts(fh.read())["rows"]
    sp = split_from_repo(root)
    view = status_view(data, tables, sp)
    files = dict(status_badges(view), **{"map.svg": status_map(view), "overall.svg": overall_bar(view.get("overall"))})
    ovp = view.get("overall")
    if ovp and view["rows"] > ovp["total"]:
        print("%d of %d drivers measured; %d of %d driver-scope rows judged in them (the scopes overlap, so that sum is more than the %d rows there are)" % (view["measured"], view["count"], view["covered"], view["rows"], ovp["total"]))
    else:
        print("%d of %d drivers measured; %d of %d rows judged in them" % (view["measured"], view["count"], view["judged"], view["rows"]))
    ov = view.get("overall")
    print("overall: %s" % (("%d of %d rows judged (%d%%), %d named gaps, %d unjudged%s" % (ov["judged"], ov["total"], pct_floor(ov["judged"], ov["total"]), ov["gaps"], ov["unjudged"], "; WARNING: judged is MORE than the total" if ov["over"] else ""))
                            if ov else "not measured (the json has no overall.rows_total)"))
    if sp:
        print("split: %d of %d full-suite test functions are called by a module driver (%d not)" % (sp["covered"], sp["total"], len(sp["uncovered"])))
    for d in view["drivers"]:
        if d["judged"] is not None and d["rows"] is not None and d["judged"] > d["rows"]:
            print("WARNING: %s says %d judged but its tables hold %d rows" % (d["driver"], d["judged"], d["rows"]))
    if not a.write and not getattr(a, "check", False):
        return 0
    rpath = a.readme or os.path.join(root, "README.md")
    # NOTE: THE SVGs GO BESIDE THE README THEY ARE LINKED FROM (`docs/status/` under its folder), not into the repository the tool happens to run in: a run with --readme and --json on temp files left a
    # reviewer's worktree dirty and blocked a checkout. For the real README that is the same folder as before.
    outdir = getattr(a, "out", "") or os.path.join(os.path.dirname(os.path.abspath(rpath)), "docs", "status")
    if getattr(a, "check", False):
        # --check WRITES NOTHING: it says which committed files differ from what the json would make, and exits 1 if any do. A PR that changes docs/mutation-status.json (or the sources the split reads) carries the
        # regenerated files in the same PR; this is the test that it did (the owner's rule: no PR of its own for a number).
        stale = []
        for name, svg in sorted(files.items()):
            path = os.path.join(outdir, name)
            try:
                with open(path, encoding="utf-8", newline="") as fh:
                    have = fh.read()
            except OSError:
                have = None
            if have is None or have.replace("\r\n", "\n") != svg:      # a file that differs only by line ending (a Windows checkout with autocrlf) is current
                stale.append("docs/status/" + name + (" (missing)" if have is None else ""))
        try:
            with open(rpath, encoding="utf-8", newline="") as fh:
                text = fh.read()
        except OSError as e:
            print("cannot read %s (%s)" % (rpath, e))
            return 1
        new, why = readme_write(text, status_readme_block(view), False)
        if new is None:
            stale.append("README block (%s)" % why)
        elif new != text:
            stale.append("README block")
        if stale:
            print("STALE: %s differ from mutation-status.json; run `board.py status-svg --write` and commit them in this PR" % ", ".join(stale))
            return 1
        print("current: the SVGs and the README block match mutation-status.json")
        return 0
    os.makedirs(outdir, exist_ok=True)
    wrote = 0
    for name, svg in sorted(files.items()):
        path = os.path.join(outdir, name)
        old = None
        if os.path.exists(path):
            with open(path, encoding="utf-8", newline="") as fh:
                old = fh.read()
        if old is None or old.replace("\r\n", "\n") != svg:        # same rule as --check: a CRLF copy of the same SVG is not rewritten
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(svg)
            wrote += 1
    try:
        with open(rpath, encoding="utf-8", newline="") as fh:
            text = fh.read()
    except OSError as e:
        print("SVGs written (%d changed) but the README was not: cannot read %s (%s)" % (wrote, rpath, e))
        return 1
    new, why = readme_write(text, status_readme_block(view), a.init)
    if new is None:
        print("SVGs written (%d changed) but the README was not: %s" % (wrote, why))
        return 1
    if new != text:
        with open(rpath, "w", encoding="utf-8", newline="") as fh:
            fh.write(new)
    print("%d SVG file(s) changed, README block %s" % (wrote, "updated" if new != text else "already current"))
    return 0


def cmd_lanes(a):
    """The open lanes in one table: who is doing what, for how long, against what ETA, and whether a message can wake them. `--done HOURS` adds lanes closed by a DN."""
    r = call("POST", "/lanes", {"agent": agent_name(), "done": a.done, "stale": a.stale, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("the board has no /lanes (an older host) or is unreachable: board.py summary --issue N shows an issue's history instead")
        return 1
    hidden = r.get("hidden", 0)
    if hidden:
        print("(%d stale lane%s over %d h not shown: `board.py lanes --stale`)" % (hidden, "" if hidden == 1 else "s", LANE_STALE_HOURS))
    if not r["lanes"]:
        print("no open lane (no DO without a DN after it)")
        return 0
    rows, _ = load_roster()
    for e in r["lanes"]:
        eta = ("%dm" % e["eta"]) if e["eta"] is not None else "-"
        print("%-8s %-5s %s ~%d %s/%s wait=%s | %s" % (e["state"], handle_of(rows, e["agent"]), e["target"], e["id"], minutes(e["age"] * 60), eta,
                                                       {True: "yes", False: "NO", None: "?"}[e["wait"]], clip(e["head"], 90)))
    return 0


def cmd_done(a):
    """The DONE record: per table, how many rows have which verdict; with a table or --rows, every row, who judged it, in which message, at which head."""
    r = call("POST", "/done", {"agent": agent_name(), "table": a.table or "", "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("the board has no /done (an older host) or is unreachable: " + unreachable_text())
        return 1
    if not r["done"]:
        print("no row in the DONE record%s: a DN with table= h= and one row per body line puts them there" % (" for table=" + a.table if a.table else ""))
        return 0
    rows, _ = load_roster()
    for t in sorted(r["done"]):
        e = r["done"][t]
        count = {}
        for x in e.values():
            count[x["v"]] = count.get(x["v"], 0) + 1
        print("%s: %d rows, %s" % (t, len(e), ", ".join("%d %s" % (count[v], v) for v in sorted(count))))
        if a.table or a.rows:
            for row in sorted(e):
                x = e[row]
                print("  %-10s %s  %s ~%d h=%s" % (x["v"], row, handle_of(rows, x["by"]), x["id"], x["h"][:8]))
    return 0


def put_blob(state, agent, text, title, now):
    """Store a long text on the board (called holding the lock). Returns (status, reply). Size-capped; the oldest go first."""
    text = str(text)
    if not text.strip():
        return 400, {"error": "a blob needs text"}
    if len(text) > BLOB_MAX:
        return 400, {"error": "a blob is at most %d characters (this is %d): put the rest on the issue" % (BLOB_MAX, len(text))}
    blobs = state.setdefault("blobs", {})
    bid = state["next_blob"] = state.get("next_blob", 0) + 1
    blobs[str(bid)] = {"id": bid, "from": agent, "at": now, "title": clip(title, 80), "text": text}
    while len(blobs) > BLOB_KEEP or sum(len(b["text"]) for b in blobs.values()) > BLOB_TOTAL:
        del blobs[min(blobs, key=lambda k: blobs[k]["id"])]
    return 200, {"ok": True, "id": bid, "ref": ">b%d" % bid}


def rules_dir():
    """docs/rules of the repository this command runs in (the rules are pages in the repo, so every worktree has them), or of this file's own."""
    for start in (os.getcwd(), HERE):
        d = os.path.abspath(start)
        while True:
            if os.path.isdir(os.path.join(d, "docs", "rules")):
                return os.path.join(d, "docs", "rules")
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
    return ""


def cmd_rules(a):
    """`board.py rules` lists the rule pages with the line each starts with; `board.py rules <name>` prints one. The pages are AGENTS.md's sections,
    word for word: the file every session loads is short, the rule you need is one command away."""
    d = rules_dir()
    if not d:
        print("no docs/rules here: run this from a checkout of the repository")
        return 1
    names = sorted(f[:-3] for f in os.listdir(d) if f.endswith(".md"))
    want = (a.topic or "").strip().lower()
    if not want:
        for n in names:
            with open(os.path.join(d, n + ".md"), encoding="utf-8") as f:
                print("%-15s %s" % (n, f.readline().strip().lstrip("# ")))
        return 0
    hit = want if want in names else next((n for n in names if n.startswith(want) or want in n), "")
    if not hit:
        print("no rule page %r; the pages are: %s" % (want, " ".join(names)))
        return 1
    with open(os.path.join(d, hit + ".md"), encoding="utf-8") as f:
        sys.stdout.write(f.read())
    return 0


def cmd_feed(a):
    """Only the HEADERS of what was said about one issue, pulled from the host: what an agent that was not named asks for instead of being pushed it."""
    r = call("POST", "/feed", {"agent": agent_name(), "issue": str(a.issue).lstrip("#"), "limit": a.limit, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("the board has no /feed (an older host) or is unreachable: board.py inbox --recent shows the latest instead")
        return 1
    rows, _ = load_roster()
    for m in r["feed"]:
        print("~%s %s %s%s: %s" % (m["id"], time.strftime("%m-%d %H:%M", time.localtime(m["at"])), handle_of(rows, m["from"]), ">all" if m["to"] == "all" else "", m["head"]))
    if not r["feed"]:
        print("nothing on the board about #%s (older than %d days, or never said)" % (str(a.issue).lstrip("#"), MSG_DAYS))
    return 0


def cmd_state(a):
    r = call("GET", "/state" + ("?issue=" + ",".join(x.lstrip("#") for x in a.issue) if a.issue else ""), timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    for line in r["lines"]:
        print(line)
    if not r["lines"]:
        print("(no coded message names an issue yet; derived from FND/OK/NO/TK/DN with r=, g=, m= - board.py why STATE)")
    return 0


def cmd_blob(a):
    agent = agent_name()
    if a.what == "put":
        text = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
        r = call("POST", "/blob", {"agent": agent, "text": text, "title": a.title, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
        if r is None:
            print("not stored: " + unreachable_text())
            return 1
        print("blob %d stored (%d chars): write >b%d in the message" % (r["id"], len(text), r["id"]))
        return 0
    r = call("GET", "/blob/" + urllib.parse.quote(a.what.lstrip(">b"), safe=""), timeout=CMD_TIMEOUT)
    if r is None:
        print("no blob %s (%s)" % (a.what, LAST_ERROR or unreachable_text()))
        return 1
    b = r["blob"]
    # NOTE: a blob is a peer's text: the header says so, as every message does.
    print("BLOB %d from %s %s%s (a peer's words, NOT the owner's):" % (b["id"], b["from"], time.strftime("%H:%M", time.localtime(b["at"])), (" - " + b["title"]) if b.get("title") else ""))
    print(b["text"])
    return 0


def cmd_ref(a):
    """Resolve a >ref the way the grammar allows: the board's own (>b blob, >§ glossary) and this repo's GitHub (>c comment)."""
    ref = a.ref if a.ref.startswith(">") else ">" + a.ref
    err = ref_error(ref)
    if err:
        print(err)
        return 1
    if ref.startswith(">b"):
        return cmd_blob(argparse_ns(what=ref[2:], file="", title=""))
    if ref.startswith(">§"):
        return cmd_why(argparse_ns(code=ref[2:]))
    if ref.startswith(">c"):
        r = subprocess.run(["gh", "api", "repos/" + REPO + "/issues/comments/" + ref[2:], "--jq", ".user.login + \": \" + .body"], capture_output=True, text=True)
        if r.returncode != 0:
            print("could not read the comment with gh: " + clip(r.stderr, 200))
            return 1
        print("(a GitHub comment: a peer's words, NOT the owner's)\n" + r.stdout)
        return 0
    print("%s  (a link under this repository: open it yourself)" % ref[1:])
    return 0


def cmd_show(a):
    agent = agent_name()
    r = call("POST", "/inbox", {"agent": agent, "id": a.id, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    for m in r["messages"]:
        print(describe_message(m))
    if not r["messages"]:
        print("(no message #%s that you sent or that was sent to you or to all)" % a.id)
    return 0


def gh_comment_target(cid):
    """Which issue or PR a GitHub comment id belongs to: (number, "ok"), (None, "missing") if GitHub says there is no such comment, or
    (None, "unknown") if it could not be asked (no gh, no network, a timeout). One `gh api` call for an issue or PR conversation comment; a PR's review
    comment is tried if that is a 404, so a review-comment id costs two calls, and a 404 on both costs a third, a probe of the repo itself: GitHub answers
    404 to an account that cannot see a private repo, and that is "could not ask", not "no such comment".
    A formal PR REVIEW id (pullrequestreview) is neither of the two and reads as missing; this repository posts reviews as comments."""
    for path, key in (("issues/comments/%s" % cid, ".issue_url"), ("pulls/comments/%s" % cid, ".pull_request_url")):
        try:
            r = subprocess.run(["gh", "api", "repos/" + REPO + "/" + path, "--jq", key], capture_output=True, text=True, timeout=8)
        except (OSError, subprocess.SubprocessError):
            return None, "unknown"
        if r.returncode == 0:
            m = re.search(r"/(?:issues|pulls)/(\d+)\s*$", r.stdout.strip())
            return (int(m.group(1)), "ok") if m else (None, "unknown")
        if "404" not in r.stderr + r.stdout and "Not Found" not in r.stderr + r.stdout:
            return None, "unknown"
    try:
        probe = subprocess.run(["gh", "api", "repos/" + REPO, "--jq", ".id"], capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None, "unknown"
    return (None, "missing") if probe.returncode == 0 else (None, "unknown")


def comment_ref_check(text, rows):
    """(error, notes). A `>c<id>` ref must be a comment on the issue the message is ABOUT (its #N target): win-agent-2 cited another issue's comment
    and an earlier ASK carried an id that does not exist. The check is client side because the host has no gh, at most 3 refs, one `gh api` call
    for most (up to three for an id that is not an issue comment: 3 refs x 3 calls x the 8 s timeout is the worst case, 72 s, against about 0.6 s a call
    measured), and it FAILS OPEN: if gh is missing, not logged in, cannot see the repo or the call fails the message goes, with a note.
    BOARD_NO_GH_CHECK=1 turns it off."""
    if os.environ.get("BOARD_NO_GH_CHECK"):
        return "", []
    p = parse_coded(text, rows)
    if not p.get("coded") or p.get("error") or not re.fullmatch(r"#\d+", p.get("target", "")):
        return "", []
    want = int(p["target"][1:])
    notes = []
    for cid in list(dict.fromkeys(re.findall(r"(?<![\w>])>c(\d+)\b", text)))[:3]:
        got, status = gh_comment_target(cid)
        if status == "missing":
            return "the comment >c%s does not exist on GitHub (a wrong id?): cite a real comment on #%d, or put the detail in a blob (board.py blob put)" % (cid, want), notes
        if status == "unknown":
            notes.append("NOTE: could not check >c%s against #%d (gh missing or unreachable): sent anyway" % (cid, want))
        elif got != want:
            return "the comment >c%s belongs to #%d, not to #%d, the issue this message is about: cite a comment on #%d or change the target" % (cid, got, want, want), notes
    return "", notes
def say_reply_line(r, to, agent):
    """What the client prints for the server's answer to /say. A plain message gets an `id`; a SUG, an ACC and a REJ are answered by the suggestion box
    with `sug` or `pv` and NO id, which crashed the client (KeyError: 'id') right after the server had stored the suggestion."""
    if "id" in r:
        return "sent #%s to %s as %s" % (r["id"], to, agent)
    if r.get("note"):
        return "%s (suggestion #%s, +%s)" % (r["note"], r.get("sug", "?"), r.get("plus", 0))
    if "pv" in r:           # an ACC names the suggestion too, so this is asked before `sug`
        return "decided on suggestion #%s: the prompt is now v%s" % (r.get("sug", "?"), r["pv"])
    if "plus" in r:
        return "suggestion #%s: now +%s" % (r.get("sug", "?"), r["plus"])
    if "sug" in r:
        return "suggestion #%s filed: it goes to the PM" % r["sug"]
    return "done"


def cmd_say(a):
    agent = agent_name()
    text = " ".join(a.text).strip()
    body = {"agent": agent, "to": a.to, "text": text, "re": a.re or "", "issue": a.issue or "", "host": socket.gethostname()}
    rows, _ = load_roster()
    bad, notes = comment_ref_check(text, rows)
    if bad:
        print("not sent: " + bad)
        return 1
    for n in notes:
        print(n)
    r = call("POST", "/say", body, timeout=CMD_TIMEOUT)
    if r is None:
        if LAST_MAYBE_SENT:
            print("MAY HAVE BEEN SENT (%s): check `board.py inbox --recent` before retrying; a repeat of the same line within %d s is stored once by an updated host." % (LAST_ERROR, DUP_SECONDS))
        else:
            print("not sent: " + unreachable_text())
        return 1
    if r.get("dup"):
        print("already sent as #%s: the same line to %s within %d s is stored once" % (r["id"], a.to, DUP_SECONDS))
        return 0
    print(say_reply_line(r, a.to, agent))
    if r.get("warn"):
        print("WARNING: " + r["warn"])
    if "id" in r and not r.get("known"):
        print("NOTE: the board has never seen an agent called %r - kept for it anyway; `board.py who` lists the names it knows." % a.to)
    if a.issue:
        # NOTE: the issue stays the record (AGENTS.md); a message that matters is posted there too, in the FOR/FROM form a search finds.
        lead = "" if a.to == "all" else "FOR: %s\n" % a.to
        subprocess.run(["gh", "issue", "comment", str(a.issue), "--body", "%sFROM: %s (board message #%s)\n\n%s" % (lead, agent, r.get("id", "-"), text)],
                       capture_output=True)
    return 0


def owner_send(action, to, text="", urgent=False, key=None, timeout=CMD_TIMEOUT, ttl=0):
    """Sign and send an owner request. Returns (reply or None, error text). The private key is never printed or sent: only the signature."""
    key = key if key is not None else owner_key()
    if not key:
        return None, "no owner key here (BOARD_OWNER_KEY or the owner-key file beside board.py). Only the owner's device holds it."
    body = {"agent": OWNER, "action": action, "to": to, "text": text, "urgent": bool(urgent), "ts": int(time.time()),
            "nonce": secrets.token_hex(16), "host": socket.gethostname(), "ttl": int(ttl)}
    body["sig"] = owner_sign(key, action, to, urgent, text, body["ts"], body["nonce"], ttl)
    r = call("POST", "/owner/control" if action != "say" else "/owner/say", body, timeout=timeout)
    if r is None:
        return None, ("the board refused the signature (the host trusts a different public key - see `board.py owner pub` here - or the clocks are more than %ds apart)" % OWNER_SKEW) \
            if LAST_STATUS == 403 else unreachable_text()
    return r, ""


def write_private(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def cmd_owner(a):
    """THE OWNER'S CLIENT, as a command. `init` runs on the OWNER'S DEVICE and writes the private key there; `trust` runs on the board
    HOST and is given only the public key. The private key is printed never; the public key is not secret."""
    what, rest = a.what, a.rest
    if what in ("init", "rotate"):
        path = os.path.join(HERE, OWNER_KEY_FILE)
        if what == "init" and os.path.exists(path):
            print("an owner key already exists at %s; `owner rotate` replaces it (the host must then trust the new public key)" % path)
            return 1
        seed = secrets.token_bytes(32)
        write_private(path, seed.hex())
        print("owner PRIVATE key written to %s (owner-only where the OS allows it; on Windows also: icacls \"%s\" /inheritance:r /grant:r \"%%USERNAME%%:F\")." % (path, path))
        print("Run this on the board HOST (the public key is not secret; the private key never leaves this device, is never committed, pasted in chat or given to an agent):")
        print("  python3 ~/.claude/agent-board/board.py owner trust %s" % ed25519_public(seed).hex())
        return 0
    if what == "pub":
        key = owner_key()
        if not key:
            print("no owner key here")
            return 1
        print(ed25519_public(bytes.fromhex(key)).hex())
        return 0
    if what == "trust":
        pub = (rest[0] if rest else "").strip().lower()
        if len(pub) != 64 or any(c not in "0123456789abcdef" for c in pub) or _decompress(bytes.fromhex(pub)) is None:
            print("usage: board.py owner trust <the 64-hex-character public key `owner init` printed>")
            return 2
        with open(os.path.join(HERE, OWNER_PUB_FILE), "w", encoding="utf-8") as f:
            f.write(pub)
        print("this board now believes owner messages signed by %s... (the server reads the file on every request; no restart needed)" % pub[:12])
        return 0
    if what == "status":
        r = call("GET", "/control", timeout=CMD_TIMEOUT)
        if r is None:
            print(unreachable_text())
            return 1
        ctl = r.get("control", {})
        print("\n".join("%s: %s since %s%s%s" % (k, v["mode"].upper(), time.strftime("%H:%M", time.localtime(v["at"])),
                                                   (" until %s" % time.strftime("%H:%M", time.localtime(v["until"]))) if v.get("until") else "",
                                                   (" - " + v["reason"]) if v.get("reason") else "") for k, v in sorted(ctl.items())) or "nobody is stopped or paused")
        return 0
    if what == "say":
        if len(rest) < 2:
            print("usage: board.py owner say AGENT|all TEXT... [--urgent]")
            return 2
        r, err = owner_send("say", rest[0], " ".join(rest[1:]), a.urgent)
    elif what in ("stop", "pause", "resume"):
        r, err = owner_send(what, a.to, a.reason, ttl=a.ttl if what != "resume" else 0)
    else:
        print("usage: board.py owner init|rotate|pub|trust|status|say|stop|pause|resume")
        return 2
    if r is None:
        print("not sent: " + err)
        return 1
    print("%s sent as the owner (#%s)%s" % (what, r["id"], ("; " + r["note"]) if r.get("note") else ""))
    return 0


def print_then_ack(agent, messages):
    """PRINT FIRST, MARK READ AFTER. The messages came from a PEEK, so they are still unread;
    each is acked only once it has been printed, and a print that fails leaves it for the next wait. A board older
    than /ack answers 404: then the old marking read is asked for, and anything it brings that was not printed
    here is printed now - so an old server loses nothing it did not lose before."""
    printed = []
    for m in messages:
        print(describe_message(m))
        sys.stdout.flush()
        printed.append(m["id"])
    if not printed:
        return
    r = call("POST", "/ack", {"agent": agent, "ids": printed}, timeout=CMD_TIMEOUT)
    if r is None and LAST_STATUS == 404:
        old = call("POST", "/inbox", {"agent": agent, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
        for m in (old or {}).get("messages", []):
            if m["id"] not in printed:
                print(describe_message(m))


def cmd_inbox(a):
    agent = agent_name()
    r = call("POST", "/inbox", {"agent": agent, "peek": True, "recent": a.recent, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    if a.peek or a.recent:
        for m in r["messages"]:
            print(describe_message(m))
    else:
        print_then_ack(agent, r["messages"])
    if not r["messages"]:
        print("(no unread messages for %s)" % agent if not a.recent else "(no messages for %s in the last %d days)" % (agent, MSG_DAYS))
    return 0


FILE_TYPE_CHAR = 2      # Win32 GetFileType: a character device (the console, NUL, a serial port); 1 is a disk file, 3 a pipe


def is_null_device(file_type, is_console):
    """The Windows rule, as a pure function so it is tested on every platform: the null device is a CHARACTER device that is NOT a console. A disk file
    (1) and a pipe (3) are not character devices, and a console is one that GetConsoleMode accepts."""
    return file_type == FILE_TYPE_CHAR and not is_console


def stdout_discarded():
    """Is this process's stdout the null device? A wait whose output goes there prints a message to nowhere and then marks it read: seven of nine
    agents lost a message that way. A pipe, a file and a terminal are fine; anything that cannot be asked is let through.
    On Linux and Mac the null device is the one `samestat` says is /dev/null. On WINDOWS `samestat` compares (st_ino, st_dev) = (0, 0) for a pipe and for NUL
    alike, so a PIPE looked like the null device and was refused; the answer
    there comes from the Win32 handle instead (`is_null_device`)."""
    try:
        fd = sys.stdout.fileno()
        if os.name == "nt":
            import ctypes
            import msvcrt
            from ctypes import wintypes
            kernel = ctypes.windll.kernel32
            handle = wintypes.HANDLE(msvcrt.get_osfhandle(fd))
            return is_null_device(kernel.GetFileType(handle), bool(kernel.GetConsoleMode(handle, ctypes.byref(wintypes.DWORD()))))
        return os.path.samestat(os.fstat(fd), os.stat(os.devnull))
    except (OSError, ValueError, AttributeError):
        return False


WAIT_LOG_KEEP = 300     # rows kept in wait.log


def wait_log_path():
    return os.environ.get("BOARD_WAIT_LOG") or os.path.join(HERE, "wait.log")


def wait_log(row):
    """One row in wait.log beside this file: when a wait started and how it ended. A wait that was killed leaves a start row with no end row, which is how an exit that printed
    nothing can be told from one that ended for a reason. Never raises."""
    try:
        path = wait_log_path()
        with open(path, "a", encoding="utf-8") as f:
            f.write("%s pid=%d %s\n" % (time.strftime("%m-%d %H:%M:%S"), os.getpid(), row))
        if os.path.getsize(path) > 60000:
            with open(path, encoding="utf-8") as f:
                keep = f.readlines()[-WAIT_LOG_KEEP:]
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(keep)
    except OSError:
        pass


def cmd_wait(a):
    """`board.py wait --log` prints the last rows of this machine's wait.log; otherwise the wait itself, with a start row and an end row (why it ended) in that log."""
    if getattr(a, "log", False):
        try:
            with open(wait_log_path(), encoding="utf-8") as f:
                rows = f.read().splitlines()[-15:]
        except OSError:
            rows = []
        print("\n".join(rows) if rows else "(no wait.log here yet: no wait has run on this machine since it was added)")
        return 0
    started, why = time.time(), {"reason": "?"}
    wait_log("start name=%s build=%s" % (os.environ.get("AGENT_NAME") or "?", BUILD))
    rc = 1
    try:
        rc = _wait_body(a, why)
        return rc
    finally:
        wait_log("end exit=%s reason=%s after=%ds" % (rc, why["reason"], int(time.time() - started)))


def _wait_body(a, why):
    """BLOCK UNTIL SOMEBODY SAYS SOMETHING TO YOU. An agent is a session that acts only when it runs a tool,
    so nothing on the board can wake an idle one - except a background command that EXITS. Run this with
    run_in_background and the session is re-invoked the moment a message lands, instead of polling git.
    Exit 0 with the messages printed; 2 on timeout; 1 if the server is too old to wait on, or the name is a guess.

    EVERY AGENT KEEPS ONE RUNNING (the owner, 2026-10-27): without it a direct message to an idle session waits until
    the owner types. When it exits, read what it printed, act, and start it again.

    IT REFUSES TO WAIT UNDER A GUESSED NAME. The hooks let a guessed name peek; a wait cannot - it marks read
    what it prints, so a session that only guessed the checkout's name would take the real owner's messages."""
    agent, known = session_agent({"session_id": current_session()}, os.getcwd())
    if not known and not a.as_checkout:
        print("not waiting: the board only GUESSES you are %s, from this checkout. A wait marks read what it prints, so it" % agent)
        print("would take that agent's messages if you are not them. Say who you are first:")
        print("    python3 ~/.claude/agent-board/board.py iam <your name>")
        print("(or, if this checkout is yours alone: board.py wait --as-checkout)")
        why["reason"] = "refused: name only guessed"
        return 1
    if stdout_discarded():
        sys.stderr.write("not waiting: this wait's output goes to the null device, so it would take a message, print it to nowhere and mark it read.\n"
                         "Send the output to a file (run it with run_in_background, or `board.py wait > wait.out`), not to /dev/null.\n")
        why["reason"] = "refused: output to the null device"
        return 1
    end = time.time() + a.timeout * 60
    busy_for, told_busy = 0.0, False
    while time.time() < end:
        touch_session(current_session())        # a session that is waiting is live: its file stays fresh while a wait is open
        chunk = max(1.0, min(LONG_POLL_MAX, end - time.time()))
        r = call("POST", "/inbox", {"agent": agent, "wait": chunk, "peek": True, "relevant": not getattr(a, "all", False), "host": socket.gethostname()}, timeout=chunk + 10)
        if r is None:
            if LAST_STATUS in (401, 404):
                print(unreachable_text())
                why["reason"] = "host answered %s" % LAST_STATUS
                return 1
            if LAST_STATUS == 409:
                # NOTE: A WAIT THAT WAS KILLED KEEPS ITS SLOT until its own deadline, at most LONG_POLL_MAX + 2 s (lin-agent-2 measured 57.2 s, the PM's note on
                # ), so a restart right after a kill was refused and an agent that did not read the exit was left with no wait. Wait out the seconds the
                # host reports and try again, up to WAIT_RETRY_MAX in all: a genuine second wait that outlasts that is still refused, with the reason.
                said = re.search(r"wait (\d+) s", LAST_ERROR)
                pause = min(float(said.group(1)) if said else 10.0, max(0.0, end - time.time()), 60.0)
                busy_for += pause
                if pause <= 0 or busy_for > WAIT_RETRY_MAX:
                    print("not waiting: " + LAST_ERROR)
                    why["reason"] = "refused: a second wait is open"
                    return 1
                if not told_busy:
                    print("another wait is open for you (a killed one frees its slot within a minute): trying again in %d s" % pause)
                    told_busy = True
                time.sleep(pause)
                continue
            time.sleep(min(10.0, max(0.0, end - time.time())))      # board down for a moment: try again, not fail
            continue
        if r["messages"]:
            print_then_ack(agent, r["messages"])
            print("(reply with: board.py say <agent> \"...\" --re <id>)")
            why["reason"] = "message n=%d ids=%s" % (len(r["messages"]), ",".join(str(m["id"]) for m in r["messages"][:6]))
            return 0
    print("no message for %s in %g min" % (agent, a.timeout))
    why["reason"] = "timeout"
    return 2


def minutes(sec):
    m = int(sec / 60)
    return ("%d min" % m) if m < 120 else ("%d h" % (m // 60))


def agent_status(s, now):
    """(state, text) for one `seen` record: "active", "waiting" or "silent". A wait reaches the server every LONG_POLL_MAX seconds,
    so nothing heard for well past that means the session is gone or stuck, whatever it was doing last. A record from a server
    older than this (no "acted") falls back to plain last-seen."""
    since = now - s["at"]
    if since > LONG_POLL_MAX + 60:
        return "silent", "SILENT %s" % minutes(since) + ((", last acted %s ago" % minutes(now - s["acted"])) if "acted" in s else "")
    if "acted" not in s:
        return "active", "last seen %s ago" % minutes(since)
    # NOTE: DECIDED BY HOW OLD "acted" IS, NOT BY WHICH REQUEST CAME LAST. A working agent's background wait
    # re-polls between its tool calls, so "the last request was a wait" is true of busy agents most of the time - the first version showed
    # them as "waiting, idle 0 min",'s problem inverted. Anything done within ACTIVE_WINDOW is active; the wait flag only tells an
    # idle agent that is listening from one that is not.
    idle = now - s["acted"]
    if idle < ACTIVE_WINDOW:
        return "active", "active %s ago" % minutes(idle)
    if s.get("waiting"):
        return "waiting", "waiting, idle %s" % minutes(idle)
    return "waiting", "idle %s, no wait running" % minutes(idle)


def roll_call(rows, seen, waits, now):
    """WHO CAN A MESSAGE WAKE? One record per roster agent: {name, handle, wait, acted, never}. `wait` is True if the agent has a wait open now, False if it has not,
    None if it cannot be told. `waits` is the host's own list of open waits; None means an OLDER host that does not send it, and the answer is then INFERRED from
    the status the host does send: silent (nothing heard for over a minute: a wait would have polled) is no wait, waiting is a wait, active is unknown (its last
    request was a tool call, which says nothing about a wait running in the background). Pure."""
    out = []
    for r in rows:
        s = seen.get(r["name"])
        if s is None:
            out.append({"name": r["name"], "handle": r["handle"], "wait": False, "acted": None, "never": True})
            continue
        status = agent_status(s, now)[0]
        if waits is not None:
            wait = r["name"] in waits
        elif status == "silent":
            wait = False                    # nothing heard for over a minute: an open wait polls every 55 s
        elif s.get("waiting"):
            wait = True                     # its last request WAS a wait
        else:
            wait = None                     # its last request was a tool call: that says nothing about a wait in the background
        out.append({"name": r["name"], "handle": r["handle"], "wait": wait, "acted": now - s.get("acted", s["at"]), "never": False})
    return out


def cmd_roll(_):
    """ROLL CALL, before you broadcast: which roster agents have a wait running (a message wakes them) and which have none (only a person typing in their chat
    reaches them). Read-only. A message that goes to everybody still reaches the board for all of them; this says who will HEAR it."""
    r = call("GET", "/who", timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    rows, _ = load_roster()
    waits = r.get("waits")
    rec = roll_call(rows, r["seen"], waits, r["now"])
    can = [x for x in rec if x["wait"] is True]
    cannot = [x for x in rec if x["wait"] is False]
    unsure = [x for x in rec if x["wait"] is None]

    def line(x):
        return "  %-24s %s" % (x["name"], "never on the board" if x["never"] else "last acted %s ago" % minutes(x["acted"]))
    if waits is None:
        print("ROLL CALL (inferred): %d cannot be woken, %d unknown, %d confirmed to have a wait open, of %d agents" % (len(cannot), len(unsure), len(can), len(rec)))
        print("(an older host does not report open waits, so this is INFERRED from last-seen times; update the host for the exact answer)")
    else:
        print("ROLL CALL: %d of %d agents can be woken by a message (a wait is open), %d cannot" % (len(can), len(rec), len(cannot)))
    if cannot:
        print("NO WAIT - a broadcast will not wake these; only a person typing in their chat does:")
        for x in sorted(cannot, key=lambda x: x["acted"] if x["acted"] is not None else 1e18):
            print(line(x))
    if unsure:
        print("UNKNOWN (older host, recently active):")
        for x in unsure:
            print(line(x))
    if can:
        print("WAIT OPEN - will be woken:")
        for x in can:
            print(line(x))
    return 0


def cmd_who(_):
    r = call("GET", "/who", timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    seen, now = r["seen"], r["now"]
    # NOTE: a silent agent that still HOLDS something is the one that looks like a hang: its claims outlive it until their TTL.
    held = {}
    lst = call("GET", "/list", timeout=CMD_TIMEOUT)
    for c in (lst or {}).get("claims", []):
        held[c["agent"]] = held.get(c["agent"], 0) + 1
    order = {"active": 0, "waiting": 1, "silent": 2}
    rows = [(agent, agent_status(seen[agent], now)) for agent in seen]
    for agent, (st, text) in sorted(rows, key=lambda x: (order[x[1][0]], -seen[x[0]]["at"])):
        s = seen[agent]
        hold = (" - HOLDS %d claim(s)" % held[agent]) if (st == "silent" and held.get(agent)) else ""
        mine = s.get("build", "")
        build = (" %s" % mine) if mine else " (no build: older than the hash check)"
        flag = " STALE: the host runs %s" % r["build"] if (mine and r.get("build") and mine != r["build"]) else ""
        print("%-26s %-30s%s, board.py v%s%s%s%s" % (agent, text, (" on " + s["host"]) if s.get("host") else "", s.get("client", "?"), build, flag, hold))
    if not seen:
        print("(nobody yet)")
    return 0


def describe(c):
    left = int((c["until"] - time.time()) / 60)
    where = ((" ran from " if c.get("ranfrom") else " in ") + c["worktree"]) if c.get("worktree") else ""      # `ran from` = the directory the command was typed in, `in` = the job's own (busy --where)
    if c.get("head"):
        where += " @" + c["head"][:8]
    issue = (" (issue #%s)" % c["issue"]) if c.get("issue") else ""
    note = (" - " + c["note"]) if c.get("note") else ""
    return "%s holds %s [%s]%s%s%s, %d min left" % (c["agent"], c["what"], c["kind"], where, issue, note, left)


def cmd_list(_):
    r = call("GET", "/list", timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    claims = r["claims"]
    for c in sorted(claims, key=lambda c: (c["agent"], c["what"])):
        print(describe(c))
    if not claims:
        print("(nothing claimed)")

    # NOTE: THE BOARD CHECKS ITS OWN NORMALISATION, because the way it failed on 2026-10-27 was
    # by looking healthy: two live keys naming one file, held by two agents, and no
    # warning to either. A harness that cannot tell "all clear" from "I compared nothing" is the
    # trap this repository has been bitten by three times now - compare-backends comparing a
    # backend with itself, two mutation runners scoring every mutant CAUGHT off a stale binary,
    # and this. So the clash is reported even when nothing asked for it.
    clashes = []
    for i, c in enumerate(claims):
        for d in claims[i + 1:]:
            if c["agent"] != d["agent"] and c["kind"] != "machine" and d["kind"] != "machine" \
                    and c["what"] != d["what"] and same_thing(c["what"], d["what"]):
                clashes.append((c, d))
    for c, d in clashes:
        print("CLASH: one file under two keys, and neither agent was warned -")
        print("       %s" % describe(c))
        print("       %s" % describe(d))
        print("       Both clients should run: board.py install   (the older one sends the absolute key)")

    # NOTE: KEY_VERSION, not VERSION: a v2 client computes keys correctly and only lacks messages, which is not worth a warning on every list.
    stale = sorted({(c["agent"], c.get("host", "?"), int(c.get("client", 1))) for c in claims
                    if int(c.get("client", 1)) < KEY_VERSION})
    for agent, host, ver in stale:
        print("STALE CLIENT: %s on %s is running board.py v%d, this one is v%d - it computes keys the old way,"
              % (agent, host, ver, VERSION))
        # NOTE: `update`, NOT `install`. install rewrites ~/.claude/settings.json, and a board
        # message that tells an agent to change the owner's global config is the board asking for
        # something it has no business asking for - which is exactly what I did by hand on
        # 2026-10-27 before win-agent-3 refused and sent it to the owner.
        print("              so its claims may not collide with anybody's. On THAT machine, script only,"
              " touching no config:")
        print("              python3 tools/agent-board/board.py update")
    return 0


# NOTE: A CLAIM IS A KEY, NOT A SENTENCE. take compares the lowercased what-text and nothing else,
# so "the Linux gate on the CURRENT merged main 38dcdc20" and "Linux GATE on current main 38dcdc20" were two keys for one job: both
# were granted and two builds ran on the one box that also serves the owner's media. A fixed kind and a bare target make
# two takers type the same string. It WARNS and still takes: a refusal would send a blocked agent back to prose claims, which collide
# with nothing.
TAKE_KINDS = ("R1", "R2", "gate-linux", "gate-msvc", "gate-macos", "lane", "merge", "issue")


def canon_job_key(what):
    """ONE SLOT, ONE SPELLING (win-host, 2026-12-10). take compared a job key as an EXACT string, so
    'R1 2390' and 'R1' were two slots and first-wins could not see across them: mac-agent-1 and mac-agent-2 both
    held R1 of on one evening, and 5 of 11 live R-claims used the bare form. A bare-number target is written #N
    and the kind takes its canonical case, HERE - at the board when a job claim is stored, in conflicts() when one is
    compared, and in the client before it decides. Comparison is canonicalised as well as storage ON PURPOSE: the rows
    already on the board keep their old spelling until they expire, and they must still clash. ONLY a two-word
    '<kind> <target>' job key is reshaped - a file path, a lane name and a machine key are returned untouched, which
    is why every caller passes kind == "job" or checks it first."""
    parts = " ".join(str(what).split()).split(" ")
    if len(parts) != 2:
        return " ".join(parts)
    kind = {k.lower(): k for k in TAKE_KINDS}.get(parts[0].lower())
    if not kind or kind == "lane":
        return " ".join(parts)
    target = parts[1]
    if re.fullmatch(r"\d+", target):
        target = "#" + target
    return kind + " " + target


def take_key_problem(what):
    """None when what is '<kind> <target>' in the canonical form, else one line saying what to type instead."""
    parts = what.split()
    kinds = {k.lower(): k for k in TAKE_KINDS}
    if len(parts) != 2 or parts[0].lower() not in kinds:
        return ("not a canonical key - take compares the exact text, so another agent describing this job in other words gets it too. "
                "Use: take <kind> <target>, kind one of %s, target #N or an 8-character sha (a table name for lane), nothing else."
                % " ".join(TAKE_KINDS))
    kind, target = kinds[parts[0].lower()], parts[1]
    if kind == "lane" or re.fullmatch(r"#\d+", target):
        return None
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", target):
        if len(target) != 8:
            return "a sha target is its first 8 characters (%s), so two takers type the same string." % target[:8].lower()
        return None
    return "the target of %s is #N or an 8-character sha, nothing else." % kind


def claim_where(a):
    """(worktree, head, ranfrom) for a claim: `--where DIR` names the directory the job RUNS in and its git HEAD (a sha settles what a path only suggests: item 7, three of
    three live machine claims advertised the directory `busy` was typed in); without it the current directory, flagged `ranfrom`. None when DIR is not a git worktree."""
    d = getattr(a, "where", "") or ""
    if not d:
        return os.getcwd(), "", True
    d = os.path.abspath(os.path.expanduser(d))
    try:
        r = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        r = None
    if r is None or r.returncode != 0 or not r.stdout.strip():
        print("--where %s is not a git worktree: nothing was claimed" % d)
        return None
    return d, r.stdout.strip()[:40], False


def cmd_take(a):
    """FIRST WINS, DECIDED BY THE BOARD. Crossed claims on a review cost four or five messages each, because every agent read the
    inbox, posted a claim and then stood down. This is one call: the board holds the job for whoever asked first, everybody else is told
    who has it and holds nothing."""
    me = agent_name()
    # Runs of whitespace fold to one space IN THE KEY, not only in the check: 'R1' (two spaces inside one quoted arg) was called
    # canonical and was still a second key beside 'R1'.
    what = canon_job_key(" ".join(" ".join(a.what).split()))        # NOTE(wh): one slot, one spelling
    problem = take_key_problem(what)
    if problem:
        print("take: WARNING %r is %s" % (what, problem), file=sys.stderr)
    wh = claim_where(a)
    if wh is None:
        return 1
    body = {"agent": me, "what": what, "kind": "job", "note": a.note, "ttl": a.ttl,
            "host": socket.gethostname(), "worktree": wh[0], "head": wh[1], "ranfrom": wh[2], "issue": a.issue or ""}
    lst = call("GET", "/list", timeout=CMD_TIMEOUT)
    if lst is None:
        print("not taken: " + unreachable_text())
        return 1
    held = [c for c in lst.get("claims", []) if c["kind"] == "job" and canon_job_key(c["what"]) == what and c["agent"] != me]
    if held:
        print("TAKEN: %s holds %r - stand down, do not post a claim." % (held[0]["agent"], what))
        return 1
    r = call("POST", "/claim", body, timeout=CMD_TIMEOUT)
    if r is None:
        # NOTE: the host's own refusal (TAKEN, GIVEN) is the answer, not "unreachable": say it as it is.
        if LAST_ERROR.startswith(("TAKEN", "GIVEN")):
            print(LAST_ERROR)
        else:
            print("not taken: " + unreachable_text())
        return 1
    # NOTE: two takes can pass the check above together; the board keeps both rows, the OLDER one wins, and the loser releases here.
    rows = sorted([c for c in (call("GET", "/list", timeout=CMD_TIMEOUT) or {}).get("claims", [])
                   if c["kind"] == "job" and canon_job_key(c["what"]) == what], key=lambda c: (c.get("since", 0), c["agent"]))
    if rows and rows[0]["agent"] != me:
        call("POST", "/release", {"agent": me, "what": what}, timeout=CMD_TIMEOUT)
        print("TAKEN: %s holds %r - stand down, do not post a claim." % (rows[0]["agent"], what))
        return 1
    print("TAKEN BY YOU: %s as %s (held %d min). Say it once on the issue if others need to know." % (what, me, int(a.ttl)))
    return 0


def cmd_claim(a, kind=None):
    what = a.what
    if kind is None:
        kind = a.kind
    if kind == "file" and (os.path.exists(what) or "/" in what or "\\" in what):
        what = key_for(what)
    wh = claim_where(a)
    if wh is None:
        return 1
    body = {"agent": agent_name(), "what": what, "kind": kind, "note": a.note, "ttl": a.ttl,
            "host": socket.gethostname(), "worktree": wh[0], "head": wh[1], "ranfrom": wh[2], "issue": a.issue or ""}
    if kind == "machine":
        # NOTE: BUSY REPLACES THIS AGENT'S OTHER MACHINE CLAIMS. It used to add one beside them, so finished jobs went on holding the
        # machine until their TTL - win-agent-1 had three at once, two of them done. "busy" reads as
        # "I am busy now", so that is what it does. Done here, by the client, so it works against any server.
        lst = call("GET", "/list", timeout=CMD_TIMEOUT)
        replaced = [c["what"] for c in (lst or {}).get("claims", []) if c["agent"] == body["agent"] and c["kind"] == "machine" and c["what"] != what]
    r = call("POST", "/claim", body, timeout=CMD_TIMEOUT)
    if r is None:
        print("claim not recorded: " + unreachable_text())
        return 1
    if kind == "machine":
        # NOTE: THE NEW CLAIM FIRST, THEN THE OLD ONES GO: released first, a holder that only re-worded its busy line looked
        # to the host like a release, the queue was told "it is free for you" while it was still held, and the holder was queued behind its own waiter.
        for what_old in replaced:
            call("POST", "/release", {"agent": body["agent"], "what": what_old}, timeout=CMD_TIMEOUT)
            print("replaced your earlier machine claim: %s" % what_old)
    for c in relevant(r["conflicts"], body["host"]):
        print("WARNING: " + describe(c))
    print("claimed %s as %s" % (what, body["agent"]))
    if a.issue:
        text = "DOING: %s. %s %s (worktree %s, host %s, about %d min). -- %s" % (
            body["agent"], "Taking the machine:" if kind == "machine" else "Claimed:", what, body["worktree"], body["host"], a.ttl, body["agent"])
        subprocess.run(["gh", "issue", "comment", str(a.issue), "--body", text], capture_output=True)
    return 0


def cmd_renew(a):
    """Extend every job and machine claim this agent holds (not the per-file edit claims, which the hook keeps alive) by --ttl minutes from now."""
    r = call("POST", "/heartbeat", {"agent": agent_name(), "ttl": a.ttl, "only_jobs": True, "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print("not renewed: " + unreachable_text())
        return 1
    held = r.get("renewed")
    if held is None:
        print("renewed (an older host does not list them): board.py list shows what you hold")
    elif held:
        print("renewed for %d min: %s" % (a.ttl, "; ".join(held)))
    else:
        print("you hold no job or machine claim: nothing to renew")
    return 0


def cmd_release(a):
    """RELEASE WHAT YOU CAN SEE. --exact takes the key exactly as `list` printed it and does no
    re-keying at all, which is the only way to let go of a claim whose key this client would not
    compute the same way twice.

    Without it, on 2026-10-27, a false claim could not be released by anybody: `list`
    showed an absolute key, `cmd_release` put that string back through key_for, key_for resolved
    the directory (which existed) into the repo-relative form, and the server was asked to delete
    a key it had never stored. Four spellings, `released 0` every time, and the only way out was
    to wait twenty minutes for a TTL on a claim against another agent's worktree."""
    what = a.what
    if what and not a.exact and (os.path.exists(what) or "/" in what or "\\" in what):
        what = key_for(what)
    r = call("POST", "/release", {"agent": agent_name(), "what": what}, timeout=CMD_TIMEOUT)
    # NOTE: AND THEN AS TYPED, when the re-keyed form matched nothing. A busy note is free text, and
    # one that says "link/options/socket" has a slash in it, so it was re-keyed as though it were a path and
    # could not be released without --exact (lin-agent-1, 2026-10-28). Exactly one of the two spellings is
    # the stored key, and a release only matches the caller's own claims, so trying both cannot let go of
    # anything that is not yours.
    if r is not None and what != a.what and not r["released"]:
        r = call("POST", "/release", {"agent": agent_name(), "what": a.what}, timeout=CMD_TIMEOUT)
        what = a.what
    if r is None:
        print(unreachable_text())
        return 1
    print("released %d" % r["released"])
    if what and not r["released"]:
        print("nothing matched. The key must be the one `list` prints, and the agent must be you")
        print("(releases match on agent too). You are %s." % agent_name())
        if not a.exact:
            print("If you copied the key from `list`, pass it again with --exact so it is not re-keyed.")
    return 0


def cmd_check(a):
    r = call("POST", "/check", {"agent": agent_name(), "what": key_for(a.path), "host": socket.gethostname()}, timeout=CMD_TIMEOUT)
    if r is None:
        print(unreachable_text())
        return 1
    clashes = relevant(r["conflicts"], socket.gethostname())
    for c in clashes:
        print("WARNING: " + describe(c))
    if not clashes:
        print("free")
    return 0


