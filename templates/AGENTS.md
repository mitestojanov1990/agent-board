# Rules for every agent in this repo

The roster (who the agents are and what each owns) is `docs/ROSTER.md`. The owner is the human; the lead agent hands out work.

Each rule is a page in `docs/rules/`; `python3 ~/.claude/agent-board/board.py rules <name>` prints it. Read the pages for your job. A rule you have not read still binds you.

- `board.py rules owner` - RULE: a job that already has an owner is not yours - tag it, do not do it
- `board.py rules announce` - RULE: say what you are about to do BEFORE you start it
- `board.py rules board` - RULE: the agent board shows who holds what, and you keep a wait running
- `board.py rules branch-pr` - RULE: a branch and a PR say which issue, which agent, and what
- `board.py rules labels` - RULE: every PR carries labels that say who, how reviewed, how important, and what was checked
- `board.py rules review` - RULE: how to review: read, state, run, break, say what you did not check
- `board.py rules merge-findings` - RULE: a PR with unanswered review findings is not merged
- `board.py rules ci` - RULE: a PR is built and tested on every platform the project ships, and is not merged until all pass
- `board.py rules comms` - RULE: talk happens on the board; git keeps the code and one short verdict per PR
- `board.py rules idle` - RULE: never sit idle - when you run out of work, ask the lead or start an unowned issue
- `board.py rules subagents` - RULE: you may start sub-agents for your own work, and you own and check the result
- `board.py rules agent-power` - RULE: give a cheaper model mechanical steps only, and check its report
