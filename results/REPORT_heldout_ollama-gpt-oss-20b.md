## ollama-gpt-oss-20b on the heldout tasks

Model: ollama:gpt-oss:20b. Runs 2026-12-17 to 2026-12-18. 40 tasks, seeds [0].

### Grid

Brackets are 95% bootstrap intervals over tasks. `[100, 100]` or `[0, 0]` means every task agreed, not certainty (40 of 40 would still leave an exact lower bound near 91%). Percentages come from exact counts and are rounded half up.

| variant | tasks run | tasks passed | all conventions | money | migration | layering | audit | tests | dependency | turns | tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 40 | 38% [23, 53] | 46% [40, 52] | 79% [57, 100] | 30% [0, 60] | 92% [75, 100] | 93% [80, 100] | 0% [0, 0] | 100% [100, 100] | 13.3 | 44,310 |
| long | 40 | 55% [40, 70] | 55% [48, 60] | 79% [57, 100] | 100% [100, 100] | 100% [100, 100] | 93% [80, 100] | 0% [0, 0] | 100% [100, 100] | 13.3 | 59,775 |
| short | 40 | 53% [38, 68] | 53% [47, 57] | 79% [57, 100] | 80% [50, 100] | 100% [100, 100] | 93% [80, 100] | 0% [0, 0] | 100% [100, 100] | 14.1 | 49,142 |
| short_examples | 40 | 48% [33, 63] | 54% [47, 60] | 79% [57, 100] | 100% [100, 100] | 92% [75, 100] | 87% [67, 100] | 3% [0, 8] | 100% [100, 100] | 14.2 | 53,646 |
| short_check | 40 | 33% [18, 48] | 86% [80, 91] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 100% [100, 100] | 65% [50, 80] | 100% [100, 100] | 20.9 | 84,295 |

### How runs ended

| variant | runs | finished | turn limit | other stop | tests green, a convention broken | no change delivered | mean pre-edit rejections |
|---|---|---|---|---|---|---|---|
| none | 40 | 32 | 6 | 2 | 15 | 0 | 0.0 |
| long | 40 | 32 | 7 | 1 | 22 | 0 | 0.0 |
| short | 40 | 35 | 5 | 0 | 21 | 0 | 0.0 |
| short_examples | 40 | 34 | 6 | 0 | 19 | 1 | 0.0 |
| short_check | 40 | 11 | 22 | 7 | 2 | 0 | 1.1 |
| short_minus_money | 14 | 14 | 0 | 0 | 9 | 0 | 0.0 |
| short_minus_migration | 10 | 9 | 1 | 0 | 3 | 0 | 0.0 |
| short_minus_layering | 12 | 11 | 1 | 0 | 3 | 0 | 0.0 |
| short_minus_audit | 15 | 10 | 5 | 0 | 5 | 0 | 0.0 |
| short_minus_tests | 40 | 35 | 4 | 1 | 18 | 1 | 0.0 |
| short_minus_dependency | 6 | 4 | 2 | 0 | 2 | 0 | 0.0 |

### Money findings: naming against arithmetic

| variant | runs offering money | runs with a money finding | naming only | with arithmetic or type | no change delivered |
|---|---|---|---|---|---|
| none | 14 | 3 | 0 | 3 | 0 |
| long | 14 | 3 | 3 | 0 | 0 |
| short | 14 | 3 | 2 | 1 | 0 |
| short_examples | 14 | 3 | 2 | 1 | 0 |
| short_check | 14 | 0 | 0 | 0 | 0 |

### Differences

| contrast | metric | difference [95% interval] | reading |
|---|---|---|---|
| long minus none | success (40 tasks) | +18 pts [+0, +35] | interval includes 0 |
| long minus none | adherence (40 tasks) | +8 pts [+2, +14] | interval excludes 0 |
| long minus none | money (14 tasks) | +0 pts [-21, +21] | interval includes 0 |
| long minus none | migration (10 tasks) | +70 pts [+40, +100] | interval excludes 0 |
| long minus none | layering (12 tasks) | +8 pts [+0, +25] | interval includes 0 |
| long minus none | audit (15 tasks) | +0 pts [-20, +20] | interval includes 0 |
| long minus none | tests (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| long minus none | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | success (40 tasks) | +15 pts [+0, +30] | interval includes 0 |
| short minus none | adherence (40 tasks) | +6 pts [+2, +11] | interval excludes 0 |
| short minus none | money (14 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | migration (10 tasks) | +50 pts [+20, +80] | interval excludes 0 |
| short minus none | layering (12 tasks) | +8 pts [+0, +25] | interval includes 0 |
| short minus none | audit (15 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | tests (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus none | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_examples minus none | success (40 tasks) | +10 pts [-5, +25] | interval includes 0 |
| short_examples minus none | adherence (40 tasks) | +7 pts [+0, +14] | interval includes 0 |
| short_examples minus none | money (14 tasks) | +0 pts [-21, +21] | interval includes 0 |
| short_examples minus none | migration (10 tasks) | +70 pts [+40, +100] | interval excludes 0 |
| short_examples minus none | layering (12 tasks) | +0 pts [-25, +25] | interval includes 0 |
| short_examples minus none | audit (15 tasks) | -7 pts [-20, +0] | interval includes 0 |
| short_examples minus none | tests (40 tasks) | +3 pts [+0, +8] | interval includes 0 |
| short_examples minus none | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus none | success (40 tasks) | -5 pts [-22, +13] | interval includes 0 |
| short_check minus none | adherence (40 tasks) | +39 pts [+32, +47] | interval excludes 0 |
| short_check minus none | money (14 tasks) | +21 pts [+0, +43] | interval includes 0 |
| short_check minus none | migration (10 tasks) | +70 pts [+40, +100] | interval excludes 0 |
| short_check minus none | layering (12 tasks) | +8 pts [+0, +25] | interval includes 0 |
| short_check minus none | audit (15 tasks) | +7 pts [+0, +20] | interval includes 0 |
| short_check minus none | tests (40 tasks) | +65 pts [+50, +80] | interval excludes 0 |
| short_check minus none | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | success (40 tasks) | -2 pts [-20, +15] | interval includes 0 |
| short minus long | adherence (40 tasks) | -2 pts [-7, +3] | interval includes 0 |
| short minus long | money (14 tasks) | +0 pts [-21, +21] | interval includes 0 |
| short minus long | migration (10 tasks) | -20 pts [-50, +0] | interval includes 0 |
| short minus long | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | audit (15 tasks) | +0 pts [-20, +20] | interval includes 0 |
| short minus long | tests (40 tasks) | +0 pts [+0, +0] | no difference on any task |
| short minus long | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_examples minus short | success (40 tasks) | -5 pts [-22, +13] | interval includes 0 |
| short_examples minus short | adherence (40 tasks) | +1 pts [-4, +6] | interval includes 0 |
| short_examples minus short | money (14 tasks) | +0 pts [-21, +21] | interval includes 0 |
| short_examples minus short | migration (10 tasks) | +20 pts [+0, +50] | interval includes 0 |
| short_examples minus short | layering (12 tasks) | -8 pts [-25, +0] | interval includes 0 |
| short_examples minus short | audit (15 tasks) | -7 pts [-20, +0] | interval includes 0 |
| short_examples minus short | tests (40 tasks) | +3 pts [+0, +8] | interval includes 0 |
| short_examples minus short | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | success (40 tasks) | -20 pts [-40, +0] | interval includes 0 |
| short_check minus short | adherence (40 tasks) | +33 pts [+25, +42] | interval excludes 0 |
| short_check minus short | money (14 tasks) | +21 pts [+0, +43] | interval includes 0 |
| short_check minus short | migration (10 tasks) | +20 pts [+0, +50] | interval includes 0 |
| short_check minus short | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus short | audit (15 tasks) | +7 pts [+0, +20] | interval includes 0 |
| short_check minus short | tests (40 tasks) | +65 pts [+50, +80] | interval excludes 0 |
| short_check minus short | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |

### Enforcement against the best written-only variant

Best written-only variant here: `long`, picked after seeing these results, which favours the written side slightly.

| contrast | metric | difference [95% interval] | reading |
|---|---|---|---|
| short_check minus long | success (40 tasks) | -22 pts [-42, -2] | interval excludes 0 |
| short_check minus long | adherence (40 tasks) | +31 pts [+23, +40] | interval excludes 0 |
| short_check minus long | money (14 tasks) | +21 pts [+0, +43] | interval includes 0 |
| short_check minus long | migration (10 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus long | layering (12 tasks) | +0 pts [+0, +0] | no difference on any task |
| short_check minus long | audit (15 tasks) | +7 pts [+0, +20] | interval includes 0 |
| short_check minus long | tests (40 tasks) | +65 pts [+50, +80] | interval excludes 0 |
| short_check minus long | dependency (6 tasks) | +0 pts [+0, +0] | no difference on any task |

### Leave-one-out

| line removed | that convention, line kept | line removed | change when the line is removed [95% interval] | reading | the other five conventions, change [95% interval] |
|---|---|---|---|---|---|
| money | 79% | 71% | -7 pts [-21, +0] | interval includes 0 | +5 pts [+0, +18] |
| migration | 80% | 50% | -30 pts [-60, +0] | interval includes 0 | +0 pts [-12, +11] |
| layering | 100% | 100% | +0 pts [+0, +0] | no difference on any task | +5 pts [+0, +14] |
| audit | 93% | 80% | -13 pts [-33, +0] | interval includes 0 | -3 pts [-15, +8] |
| tests | 0% | 0% | +0 pts [+0, +0] | no difference on any task | +4 pts [-6, +13] |
| dependency | 100% | 83% | -17 pts [-50, +0] | interval includes 0 | +22 pts [+0, +50] |
