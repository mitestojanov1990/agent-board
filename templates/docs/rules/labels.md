## RULE: every PR carries labels that say who, how reviewed, how important, and what was checked

| label | meaning | who sets it |
|---|---|---|
| `agent:<name>` | the author, one per PR | the author |
| `R1` | one independent agent reviewed it and every finding is answered | the reviewer |
| `R2` | a second agent checked the first review and the code. A code PR needs it to merge | the second reviewer |
| `P0`..`P4` | P0 blocker, P1 user-visible, P2 tooling and tests, P3 features, P4 docs only (R1 is enough) | the author |
| `<os>:pass` / `<os>:fail` | build and tests ran on this head on that system | whoever ran it, with a comment |

The author is never a reviewer. A new push makes review and check labels stale, except a plain merge from main, which a reviewer re-approves in one line. Read a label back after setting it.
