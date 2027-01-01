## RULE: a PR with unanswered review findings is not merged

A green build says the code builds. It does not say the findings were dealt with.

1. Before merging, read every review and comment on the PR.
2. Each finding needs an answer on the PR: a fixing commit, a reason it is not a bug, or a linked issue. Silence is not an answer.
3. Only the named merger merges, and only on a current head with a green gate.

Nits (wording, naming, formatting) are listed and do not block. Wrong behaviour, a crash, a lost check, a test that cannot fail, or a security or data problem is not a nit.
