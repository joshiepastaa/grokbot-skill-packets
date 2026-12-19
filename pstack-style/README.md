# pstack-style

Pilot skill packet that ports Lauren Tan's (@poteto) pstack method into this repo: judgment stays in `SKILL.md`; everything a tool can decide lives in checks, evals, and the gardener loop.

## Who

Agents and humans editing grokbot skill packets in this repository.

## What

A short judgment skill, deterministic packet checks, a scored eval rubric, and a gardener that promotes a repeated mistake into a check or rule.

## When

Use it when authoring or tightening a skill, scoring an agent output, or after the same mistake happens twice.

## Where

All files live in `pstack-style/`. Existing `fashion-skill/` and `travel-skill/` packets are unchanged.

## Why

Prose does not fail when skipped. Checks, evals, and promoted rules do. A class counts once it has happened twice.

## How

From `pstack-style/`:

```bash
python3 checks.py
python3 checks.py --self-test
python3 eval.py --validate
python3 eval.py --self-test
python3 eval.py --score fixtures/eval-1-pass.txt --eval-id 1
python3 gardener.py status
python3 gardener.py --self-test
```

Log a mistake and let the second hit promote a check:

```bash
python3 gardener.py log --pattern skipped-eval-after-edit --evidence "edited evals.json, skipped eval.py"
python3 gardener.py promote
python3 checks.py
```

`checks.py`, `eval.py`, and `gardener.py` use the Python 3 standard library only and exit non-zero on failure.
