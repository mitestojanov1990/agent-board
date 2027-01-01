## RULE: a branch and a PR say which issue, which agent, and what

1. Branch: `<agent>/<issue>-<short-slug>`. One issue per branch; no issue yet, open one.
2. PR title: `#<issue> <agent>: <what>`.
3. Commit messages and PR bodies start with `FROM: <agent>`: every agent pushes as the same git user.
4. The PR body has `Closes #<issue>` when it finishes the issue, `Refs #<issue>` when it is one slice.
