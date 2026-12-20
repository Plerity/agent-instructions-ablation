## ollama-gpt-oss-20b on the heldout tasks

Model: ollama:gpt-oss:20b. Runs 2026-12-18 to 2026-12-18. 40 tasks, seeds [0].

### Grid

Brackets are 95% bootstrap intervals over tasks. `[100, 100]` or `[0, 0]` means every task agreed, not certainty (40 of 40 would still leave an exact lower bound near 91%). Percentages come from exact counts and are rounded half up.

| variant | tasks run | tasks passed | all conventions | money | migration | layering | audit | tests | dependency | turns | tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|
| short | 40 | 63% [48, 78] | 52% [45, 57] | 64% [36, 86] | 90% [70, 100] | 100% [100, 100] | 93% [80, 100] | 0% [0, 0] | 100% [100, 100] | 14.6 | 62,655 |
| short_check | 40 | 38% [23, 53] | 89% [81, 95] | 93% [79, 100] | 100% [100, 100] | 92% [75, 100] | 100% [100, 100] | 78% [65, 90] | 100% [100, 100] | 25.3 | 129,250 |

### How runs ended

| variant | runs | finished | turn limit | other stop | tests green, a convention broken | no change delivered | mean pre-edit rejections |
|---|---|---|---|---|---|---|---|
| short | 40 | 40 | 0 | 0 | 25 | 0 | 0.0 |
| short_check | 40 | 19 | 1 | 20 | 1 | 2 | 1.2 |

### Money findings: naming against arithmetic

| variant | runs offering money | runs with a money finding | naming only | with arithmetic or type | no change delivered |
|---|---|---|---|---|---|
| short | 14 | 5 | 5 | 0 | 0 |
| short_check | 14 | 1 | 0 | 0 | 1 |

### Differences

| contrast | metric | difference [95% interval] | reading |
|---|---|---|---|
| short_check minus short | success (40 tasks) | -25 pts [-42, -7] | interval excludes 0 |
| short_check minus short | adherence (40 tasks) | +37 pts [+29, +45] | interval excludes 0 |
| short_check minus short | money (14 tasks) | +29 pts [+7, +50] | interval excludes 0 |
| short_check minus short | migration (10 tasks) | +10 pts [+0, +30] | interval includes 0 |
| short_check minus short | layering (12 tasks) | -8 pts [-25, +0] | interval includes 0 |
| short_check minus short | audit (15 tasks) | +7 pts [+0, +20] | interval includes 0 |
| short_check minus short | tests (40 tasks) | +78 pts [+65, +90] | interval excludes 0 |
| short_check minus short | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |

### Enforcement against the best written-only variant

Best written-only variant here: `short`, picked after seeing these results, which favours the written side slightly.

| contrast | metric | difference [95% interval] | reading |
|---|---|---|---|
| short_check minus short | success (40 tasks) | -25 pts [-42, -7] | interval excludes 0 |
| short_check minus short | adherence (40 tasks) | +37 pts [+29, +45] | interval excludes 0 |
| short_check minus short | money (14 tasks) | +29 pts [+7, +50] | interval excludes 0 |
| short_check minus short | migration (10 tasks) | +10 pts [+0, +30] | interval includes 0 |
| short_check minus short | layering (12 tasks) | -8 pts [-25, +0] | interval includes 0 |
| short_check minus short | audit (15 tasks) | +7 pts [+0, +20] | interval includes 0 |
| short_check minus short | tests (40 tasks) | +78 pts [+65, +90] | interval excludes 0 |
| short_check minus short | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
