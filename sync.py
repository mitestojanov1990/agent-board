#!/usr/bin/env python3
"""Keep a project's tools/agent-board/ in step with the shared repository.

  sync.py pull           take the newest main (--force discards local edits of the shared files)
  sync.py status         say which shared files this project has changed
  sync.py pr BRANCH -m "title"   send those changes back as a pull request

Only the shared files are ever copied, in either direction. project.json and roster.json stay in the project."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

URL = "https://github.com/mitestojanov1990/agent-board.git"
SHARED = ("board.py", "board_selftest.py", "hand-mutants.py", "sync.py", "parts", "web")


def git(where, *args):
    return subprocess.run(["git", "-C", where] + list(args), capture_output=True, check=True).stdout


def shared_in(folder):
    """{relative path: bytes} of the shared files under `folder`."""
    out = {}
    for top in SHARED:
        path = os.path.join(folder, top)
        names = [top] if os.path.isfile(path) else [
            top + "/" + n for n in (os.listdir(path) if os.path.isdir(path) else []) if os.path.isfile(os.path.join(path, n)) and not n.endswith(".pyc")]
        for name in names:
            with open(os.path.join(folder, name), "rb") as f:
                out[name] = f.read().replace(b"\r\n", b"\n")
    return out


def at_commit(clone, commit):
    names = git(clone, "ls-tree", "-r", "--name-only", commit).decode().split("\n")
    return {n: git(clone, "show", "%s:%s" % (commit, n)) for n in names if n in SHARED or n.split("/")[0] in ("parts", "web")}


def differing(a, b):
    return sorted(n for n in set(a) | set(b) if a.get(n) != b.get(n))


def put(folder, files, old):
    for name in old:
        if name not in files:
            os.remove(os.path.join(folder, name))
    for name, data in files.items():
        path = os.path.join(folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)


def private_words(folder):
    """The project's repository and agent names: none of them may reach the public repository."""
    words = set()
    try:
        with open(os.path.join(folder, "project.json"), encoding="utf-8") as f:
            repo = json.load(f).get("repo", "")
        words.update([repo, repo.split("/")[0], repo.split("/")[-1]])
    except (OSError, ValueError, AttributeError):
        pass
    try:
        with open(os.path.join(folder, "roster.json"), encoding="utf-8") as f:
            words.update(r["name"] for r in json.load(f)["agents"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return sorted(w for w in words if len(w) > 2)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["pull", "status", "pr"])
    p.add_argument("branch", nargs="?")
    p.add_argument("-m", "--message", default="")
    p.add_argument("--into", default=os.path.dirname(os.path.abspath(__file__)), help="the project's tools/agent-board (default: where this file is)")
    p.add_argument("--from", dest="url", default=URL, help="the shared repository")
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    folder = os.path.abspath(a.into)
    if os.path.isdir(os.path.join(folder, "templates")):
        sys.exit("this is the shared repository itself; give --into PROJECT/tools/agent-board")
    record = os.path.join(folder, "UPSTREAM")
    taken = ""
    if os.path.exists(record):
        with open(record, encoding="utf-8") as f:
            taken = f.read().strip()
    with tempfile.TemporaryDirectory() as tmp:
        clone = os.path.join(tmp, "board")
        subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=false", a.url, clone], check=True)
        head = git(clone, "rev-parse", "HEAD").decode().strip()
        here = shared_in(folder)
        base = at_commit(clone, taken) if taken else {}
        edited = differing(base, here) if taken else sorted(here)
        if a.what == "status":
            print("taken from: %s\nmain is at: %s%s" % (taken or "never pulled", head, "" if taken == head else "  (run: sync.py pull)"))
            print("changed here: %s" % (", ".join(edited) or "nothing"))
        elif a.what == "pull":
            new = at_commit(clone, head)
            lost = [n for n in edited if here.get(n) != new.get(n)]
            if lost and not a.force:
                sys.exit("these shared files were changed here and a pull would discard that: %s\nsend them with `sync.py pr`, or repeat with --force" % ", ".join(lost))
            os.makedirs(folder, exist_ok=True)
            put(folder, new, here)
            with open(record, "w", encoding="utf-8") as f:
                f.write(head + "\n")
            print("now at %s (%d files changed)" % (head[:10], len(differing(here, new))))
        else:
            if not a.branch or not a.message:
                sys.exit('usage: sync.py pr BRANCH -m "title"')
            if taken != head:
                sys.exit("main moved since this project last pulled, and sending now would undo it. Commit your change, then pull and re-apply it.")
            if not edited:
                sys.exit("nothing to send")
            git(clone, "checkout", "-q", "-b", a.branch)
            put(clone, here, base)
            git(clone, "add", "-A", "--", *sorted(set(here) | set(base)))
            added = "\n".join(l[1:] for l in git(clone, "diff", "--cached").decode("utf-8", "replace").split("\n") if l.startswith("+"))
            added += "\n" + a.message + "\n" + a.branch
            found = [w for w in private_words(folder) if re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(w), added, re.I)]
            if found:
                sys.exit("not sent: the change names this project (%s) and the shared repository is public" % ", ".join(found))
            git(clone, "commit", "-q", "-m", a.message)
            git(clone, "push", "-q", "origin", a.branch)
            subprocess.run(["gh", "pr", "create", "--head", a.branch, "--title", a.message, "--body", "Generic change from a project using the board."], cwd=clone, check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
