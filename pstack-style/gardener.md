# Gardener loop

Samwise-style pass: every weed becomes a rule so it cannot grow back.

## When

Run after any agent correction, failed check, or eval miss.

## Steps

1. Name the mistake as a stable `pattern` string.
2. Log it:
   `python3 gardener.py log --pattern PATTERN --evidence TEXT`
3. On the first hit, fix the instance. Do not add prose.
4. On the second hit, `gardener.py` promotes automatically:
   - default: append a deterministic check to `promoted-checks.json`
   - `--kind rule`: append a judgment line to `promoted-rules.md` only when no check can decide it
5. Re-run `python3 checks.py`. The new check must fail on the past mistake and pass on the fixed packet.
6. If a logged pattern has `count >= 2` and `promoted` is false, `checks.py` fails. Run `python3 gardener.py promote`.

## Consistency

`mistakes-log.json` `count` must equal `occurrences.length`. A promoted check id must exist in `promoted-checks.json`. A promoted rule id must appear as `[rule-id]` in `promoted-rules.md`.
