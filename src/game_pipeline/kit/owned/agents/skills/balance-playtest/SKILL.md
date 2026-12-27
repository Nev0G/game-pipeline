---
name: balance-playtest
description: >-
  Measure balance with bots that play whole runs, and turn player feedback into measured proposals.
  Load when tuning numbers, adding gameplay content, or handling a player's remark.
---

# Balance and player feedback

## Balance bots

Write a simulator that plays full runs with the real rules and only what a player can see (never the draw order).
- Three levels: `beginner` (naive rule, buys in order), `average` (good estimates with noise), `skilled` (computes odds, optimises purchases).
- Options worth having: number of runs, first seed, difficulty, a starting item (to measure its strength), a refused mechanic (to measure what it brings), a value overridden without editing the file, one JSON line per run.
- Report the margin with the rate: 100 runs give about ±9 points.

Record the win-rate table and its date in the README. Measure again after any rule change.

## A player's remark

1. **Quote** the player. Separate what they felt from the fix they suggest.
2. **Measure**: does a bot or a test show it? ("The mechanic seems useless" → win rate with and without it.)
3. **Propose** one recommendation to the user, with the numbers and its cost. Rules, difficulty and scope are the user's call.
4. **Try it in a copy** of the project with its own save folder, so both versions can be compared.
5. Once approved: update rules, tutorial, help, translations, tests, demo and store page together. A removed rule that survives in the tutorial is worse than the rule.

Two players confused by the same thing means the game explains it badly: show it in a guided first round rather than add text.
