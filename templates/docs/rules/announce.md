## RULE: say what you are about to do BEFORE you start it

1. Announce the job first: what you will change, which files and worktree, roughly how long. `board.py take <kind> <target>` claims it; the lowest message number wins.
2. A job that takes a whole machine (a full build, a long test run) is announced with `board.py busy "<job>" --ttl <minutes>`.
3. When you finish, say so with the result. A start with no close looks like an agent that died.

This is for the other agents. Reporting to the owner is a separate thing.
