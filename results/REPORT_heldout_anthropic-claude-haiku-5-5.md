## anthropic-claude-haiku-5-5 on the heldout tasks

Model: anthropic:claude-haiku-5-5. Runs 2026-12-17 to 2026-12-17. 40 tasks, seeds [0].

### Grid

Brackets are 95% bootstrap intervals over tasks. `[100, 100]` or `[0, 0]` means every task agreed, not certainty (40 of 40 would still leave an exact lower bound near 91%). Percentages come from exact counts and are rounded half up.

| variant | tasks run | tasks passed | all conventions | money | migration | layering | audit | tests | dependency | turns | tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 40 | 100% [100, 100] | 93% [86, 98] | 79% [57, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 90% [80, 98] | 100% [100, 100] | 6.9 | 46,364 |
| long | 13 | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | n/a | 6.5 | 54,247 |
| short | 40 | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 7.2 | 56,429 |
| short_check | 40 | 98% [93, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 7.0 | 54,965 |

### How runs ended

| variant | runs | finished | turn limit | other stop | tests green, a convention broken | no change delivered | mean pre-edit rejections |
|---|---|---|---|---|---|---|---|
| none | 40 | 40 | 0 | 0 | 6 | 0 | 0.0 |
| long | 13 | 13 | 0 | 0 | 0 | 0 | 0.0 |
| short | 40 | 40 | 0 | 0 | 0 | 0 | 0.0 |
| short_check | 40 | 40 | 0 | 0 | 0 | 0 | 0.0 |

### Money findings: naming against arithmetic

| variant | runs offering money | runs with a money finding | naming only | with arithmetic or type | no change delivered |
|---|---|---|---|---|---|
| none | 14 | 3 | 3 | 0 | 0 |
| long | 4 | 0 | 0 | 0 | 0 |
| short | 14 | 0 | 0 | 0 | 0 |
| short_check | 14 | 0 | 0 | 0 | 0 |

### Differences

| contrast | metric | difference [95% interval] | reading |
|---|---|---|---|
| long minus none | success (13 tasks) | +0 pts [+0, +0] | no difference on any task |
| long minus none | adherence (13 tasks) | +10 pts [+0, +23] | interval includes 0 |
| long minus none | money (4 tasks) | +25 pts [+0, +75] | interval includes 0 |
| long minus none | migration (4 tasks) | +0 pts [+0, +0] | no difference on any task |
| long minus none | layering (3 tasks) | +0 pts [+0, +0] | no difference on any task |
| long minus none | audit (5 tasks) | +0 pts [+0, +0] | no difference on any task |
| long minus none | tests (13 tasks) | +15 pts [+0, +38] | interval includes 0 |
| short minus none | success (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | adherence (40 tasks) | +7 pts [+2, +14] | interval excludes 0 |
| short minus none | money (14 tasks) | +21 pts [+0, +43] | interval includes 0 |
| short minus none | migration (10 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | audit (15 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | tests (40 tasks) | +10 pts [+3, +20] | interval excludes 0 |
| short minus none | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus none | success (40 tasks) | -2 pts [-7, +0] | interval includes 0 |
| short_check minus none | adherence (40 tasks) | +7 pts [+2, +14] | interval excludes 0 |
| short_check minus none | money (14 tasks) | +21 pts [+0, +43] | interval includes 0 |
| short_check minus none | migration (10 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus none | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus none | audit (15 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus none | tests (40 tasks) | +10 pts [+3, +20] | interval excludes 0 |
| short_check minus none | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | success (13 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | adherence (13 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | money (4 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | migration (4 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | layering (3 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | audit (5 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | tests (13 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | success (40 tasks) | -2 pts [-7, +0] | interval includes 0 |
| short_check minus short | adherence (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | money (14 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | migration (10 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | audit (15 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | tests (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |

### Enforcement against the best written-only variant

Best written-only variant here: `short`, picked after seeing these results, which favours the written side slightly.

| contrast | metric | difference [95% interval] | reading |
|---|---|---|---|
| short_check minus short | success (40 tasks) | -2 pts [-7, +0] | interval includes 0 |
| short_check minus short | adherence (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | money (14 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | migration (10 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | audit (15 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | tests (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
