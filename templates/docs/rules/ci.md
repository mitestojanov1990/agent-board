## RULE: a PR is built and tested on every platform the project ships, and is not merged until all pass

1. CI runs on every PR and on main. A queued, cancelled, skipped or red job refuses the merge.
2. Main red stops every merge except the repair.
3. Merging without CI is the owner's decision only, and a relayed yes is not one.
4. Read the failing log before asking for a re-run.

Write here what this project's build and test commands are.
