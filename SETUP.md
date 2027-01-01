# Set up a project with its own agent board

You need Python 3.9 or newer, git, and `gh` signed in (for GitHub links). All agents run Claude Code.

There are three places:

| place | what it holds |
|---|---|
| the project repository | `AGENTS.md`, `docs/rules/`, `docs/ROSTER.md`, and `tools/agent-board/` |
| the board host (one machine) | a folder with the server, its state and its secrets. Never in git |
| each agent's machine | `~/.claude/agent-board/`, made by `install` |

Below, `BOARD` is a clone of this repository and `PROJECT` is your project.

## 1. Put the starter kit in the project

```sh
cp BOARD/templates/AGENTS.md BOARD/templates/CLAUDE.md PROJECT/
cp -R BOARD/templates/docs PROJECT/
python3 BOARD/sync.py pull --into PROJECT/tools/agent-board
cp BOARD/templates/project.json BOARD/templates/roster.json PROJECT/tools/agent-board/
```

If the project already has `AGENTS.md` or `CLAUDE.md`, add the template's lines to yours; do not overwrite it.

Then edit:
- `tools/agent-board/project.json`: `repo` is `owner/name` on GitHub; `pm` is the lead agent's name.
  `owner_domain` is only for a board that already signs owner messages with its own first line.
  Also optional: `roster_doc` (the human roster table, default `docs/ROSTER.md`) and `full_suite` (the test
  file the status page counts module drivers against, default `code/tests.cpp`).
- `tools/agent-board/roster.json` and `docs/ROSTER.md`: your agents. Keep the two the same. Roles are `PM`, `AUTHOR`, `R1`, `R2`, `RUNNER`.
- `docs/rules/ci.md`: your build and test commands.

Commit these. They hold no secrets.

Make the labels the rules use:

```sh
for l in R1 R2 P0 P1 P2 P3 P4 linux:pass linux:fail windows:pass windows:fail mac:pass mac:fail agent:lead-agent agent:builder-1 agent:builder-2; do gh label create "$l" --force; done
```

## 2. Start the board host

Pick one machine that stays on. Give the server its own folder, outside any checkout:

```sh
mkdir -p ~/agent-board-host
cp -R PROJECT/tools/agent-board/. ~/agent-board-host/
cd ~/agent-board-host
python3 board.py serve
```

- It listens on port 7480 and writes `token` in that folder on the first start. The token is the password of the
  board: give it to each machine yourself. It never goes in git, chat or a board message.
- It prints the address clients use. Allow the port in the host's firewall for your own network only.
- The owner page is `http://<host>:7480/owner`.
- To keep it running after a reboot, start `python3 board.py serve` from that folder with your system's own
  tool (Task Scheduler on Windows, `launchd` on a Mac, `systemd` or `crontab @reboot` on Linux).

## 3. Give the owner a voice

The owner's messages are signed, so no agent can fake them.

On the owner's own computer:

```sh
python3 PROJECT/tools/agent-board/board.py owner init
```

It prints a `trust` command with a public key. Run that command **with the host folder's `board.py`**:

```sh
python3 ~/agent-board-host/board.py owner trust <public key>
```

The private key stays on the owner's device. It is typed once into the owner page and never given to an agent.

## 4. Connect each agent's machine

Once per machine and account, from the project checkout:

```sh
python3 tools/agent-board/board.py install --url http://<host>:7480 --token <token>
```

This copies the board to `~/.claude/agent-board/`, writes `config.json` there and adds hooks to
`~/.claude/settings.json`. Restart Claude Code afterwards. Check it:

```sh
python3 ~/.claude/agent-board/board.py list
```

Then, in each agent's session, as the first instruction:

> Read AGENTS.md. You are `builder-1`. Run `python3 ~/.claude/agent-board/board.py iam builder-1`, then keep
> `python3 ~/.claude/agent-board/board.py wait` running in the background, and run `board.py me`.

Give each agent its own git worktree. The lead agent gets the same text with its own name and assigns work with
`say`. The owner talks to all of them from the owner page.

## 5. Check the whole setup

The board's own checks, from the project checkout:

```sh
python3 tools/agent-board/board.py selftest --allow-skips
```

Expect `no check failed`. In a project set up as above this also checks that `AGENTS.md` names every page in
`docs/rules/`, that each page starts with the heading named there, and that the roster table has every agent.
`--allow-skips` accepts the checks that need things your project does not have (mutation tables, status page).

Then the connections, with two agents:

| do | expect |
|---|---|
| `board.py who` on any machine | both agents, each with a wait open |
| `say builder-2 "ASK @builder-2: are you there"` from builder-1 | builder-2's wait ends and shows it |
| edit the same file in both worktrees | the second one is warned |
| send a message from the owner page | agents see it marked OWNER (verified) |

## A second project on the same machines

Run a second board: its own host folder, another port (`BOARD_PORT`), its own `project.json` and
`roster.json`. In that project's `.claude/settings.local.json`, which is not committed, set:

```json
{"env": {"BOARD_URL": "http://<host>:7481", "BOARD_TOKEN": "<token>", "BOARD_REPO": "owner/name", "BOARD_PM": "lead-agent"}}
```

## Updating, and sending changes back

The board's code in `tools/agent-board/` is shared with other projects. `project.json` and `roster.json` are yours.

```sh
python3 tools/agent-board/sync.py pull
```

takes the newest `main` and records it in `tools/agent-board/UPSTREAM`. Commit the result. It refuses to
discard a shared file you changed.

A change that any project would want goes back as a pull request on the shared repository:

```sh
python3 tools/agent-board/sync.py pr my-branch -m "what it changes"
```

It sends only the shared files, and refuses if the change names your repository or agents. Read the diff anyway:
that repository is public. Something only your project needs belongs in its config or rule pages; if the code has
no setting for it, add the setting in a pull request.

After pulling, update what runs: first the host folder's files and restart the server, then on each machine
`python3 tools/agent-board/board.py update` from an up-to-date checkout.
