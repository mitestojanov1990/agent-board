## RULE: how to review: read, state, run, break, say what you did not check

1. Read the whole diff, then the places outside it that the change touches: callers, tests, generated files, deploy order.
2. State first: head commit, whether the PR is mergeable, how far behind main, who else has an open PR on the same files.
3. Run what your machine can run, on the exact head, in a clean worktree. A number someone else claims is not proof.
4. Break it: change the new guard by hand and check a test fails. Include one harmless change that must still pass.
5. Say: `OK|FND #N h=SHA r=R1|R2`, one line per finding with file and line, and always what you did NOT verify.

Not the author, and not both R1 and R2.
