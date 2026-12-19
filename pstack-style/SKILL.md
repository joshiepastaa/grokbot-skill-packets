---
name: pstack-style
description: Judgment-only pstack packet for grokbot skill work. Use when authoring, scoring, or correcting a skill packet. Deterministic work lives in checks.py, eval.py, and gardener.py.
---

# pstack-style

Judgment only. If a tool can decide it, run the tool.

## Judgment

- Restate the goal and a fail-able done check before work.
- Put each rule in the highest layer that holds: shape, then check or lint, then test, then prose.
- A finish condition is a command that can fail. A duration is not a finish condition.
- Prove against the real artifact. A confident reply with no command output is a fail.
- Same mistake twice: log it, then run gardener.py. Do not add another paragraph.
- Keep this file to judgment. Delete any line a check can enforce.
- Leave fashion-skill/ and travel-skill/ unchanged unless the user names them.

## Pointers

- Checks: `python3 checks.py`
- Evals: `evals.json`, `python3 eval.py --validate`, `python3 eval.py --score OUTPUT --eval-id N`
- Gardener: `gardener.md`, `python3 gardener.py log`, `python3 gardener.py promote`
