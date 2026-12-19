#!/usr/bin/env python3
"""Deterministic skill-packet checks. Stdlib only. Exit 1 on any violation."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

PACKET_DIR = Path(__file__).resolve().parent
FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
HEADING_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
EM_DASH_RE = re.compile(r"[\u2013\u2014]")


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"missing file: {path.name}")
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path.name}: {exc}") from exc


def count_words(text: str) -> int:
    return len(text.split())


def count_tokens(text: str) -> int:
    return len(TOKEN_RE.findall(text))


def parse_frontmatter(text: str) -> dict[str, str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}
    data: dict[str, str] = {}
    for raw in match.group(1).splitlines():
        if ":" not in raw:
            continue
        key, value = raw.split(":", 1)
        data[key.strip()] = value.strip().strip("\"'")
    return data


def check_skill_md(packet: Path, rules: dict, violations: list[str]) -> None:
    path = packet / "SKILL.md"
    if not path.is_file():
        violations.append("SKILL.md is missing")
        return
    text = path.read_text(encoding="utf-8")
    cfg = rules["skill_md"]
    lines = text.splitlines()
    words = count_words(text)
    tokens = count_tokens(text)
    if len(lines) > cfg["max_lines"]:
        violations.append(
            f"SKILL.md has {len(lines)} lines; max is {cfg['max_lines']}"
        )
    if words > cfg["max_words"]:
        violations.append(f"SKILL.md has {words} words; max is {cfg['max_words']}")
    if tokens > cfg["max_tokens"]:
        violations.append(
            f"SKILL.md has {tokens} tokens; max is {cfg['max_tokens']}"
        )

    fm = parse_frontmatter(text)
    if not fm:
        violations.append("SKILL.md is missing YAML frontmatter delimited by ---")
    for key in cfg["required_frontmatter"]:
        if not fm.get(key):
            violations.append(f"SKILL.md frontmatter missing {key}")

    headings = {h.strip() for h in HEADING_RE.findall(text)}
    for heading in cfg["required_headings"]:
        if heading not in headings:
            violations.append(f"SKILL.md missing required heading: ## {heading}")

    for pointer in cfg["required_pointers"]:
        if pointer not in text:
            violations.append(f"SKILL.md missing pointer to {pointer}")

    lowered = text.lower()
    for pattern in cfg["banned_patterns"]:
        if pattern.lower() in lowered:
            violations.append(f"SKILL.md contains banned filler: {pattern!r}")

    if cfg.get("ban_em_dash") and EM_DASH_RE.search(text):
        violations.append("SKILL.md contains an em dash or en dash")


def check_evals(packet: Path, rules: dict, violations: list[str]) -> None:
    path = packet / "evals.json"
    if not path.is_file():
        violations.append("evals.json is missing")
        return
    try:
        data = load_json(path)
    except ValueError as exc:
        violations.append(str(exc))
        return
    if not isinstance(data, dict):
        violations.append("evals.json must be an object")
        return

    cfg = rules["evals"]
    for key in cfg["required_top_level"]:
        if key not in data:
            violations.append(f"evals.json missing top-level key: {key}")

    rubric = data.get("rubric")
    if not isinstance(rubric, dict):
        violations.append("evals.json rubric must be an object")
        return
    weights = rubric.get("weights")
    if not isinstance(weights, dict) or not weights:
        violations.append("evals.json rubric.weights must be a non-empty object")
        return
    try:
        weight_values = [float(v) for v in weights.values()]
    except (TypeError, ValueError):
        violations.append("evals.json rubric.weights values must be numbers")
        return
    if any(v <= 0 for v in weight_values):
        violations.append("evals.json rubric.weights values must be > 0")
    total = sum(weight_values)
    if abs(total - float(cfg["weight_sum"])) > float(cfg["weight_tolerance"]):
        violations.append(
            f"evals.json rubric.weights sum to {total}; expected {cfg['weight_sum']}"
        )

    threshold = rubric.get("pass_threshold")
    try:
        threshold_f = float(threshold)
    except (TypeError, ValueError):
        violations.append("evals.json rubric.pass_threshold must be a number")
        threshold_f = None
    if threshold_f is not None and not (
        cfg["pass_threshold_min"] <= threshold_f <= cfg["pass_threshold_max"]
    ):
        violations.append(
            "evals.json rubric.pass_threshold must be between "
            f"{cfg['pass_threshold_min']} and {cfg['pass_threshold_max']}"
        )

    evals = data.get("evals")
    if not isinstance(evals, list):
        violations.append("evals.json evals must be a list")
        return
    if len(evals) < cfg["min_evals"]:
        violations.append(
            f"evals.json has {len(evals)} evals; min is {cfg['min_evals']}"
        )

    seen_ids: set[int] = set()
    criteria: set[str] = set()
    for i, item in enumerate(evals):
        prefix = f"evals.json evals[{i}]"
        if not isinstance(item, dict):
            violations.append(f"{prefix} must be an object")
            continue
        for field in cfg["required_eval_fields"]:
            if field not in item:
                violations.append(f"{prefix} missing {field}")
        eval_id = item.get("id")
        if not isinstance(eval_id, int):
            violations.append(f"{prefix} id must be an integer")
        elif eval_id in seen_ids:
            violations.append(f"{prefix} duplicate id {eval_id}")
        else:
            seen_ids.add(eval_id)
        assertions = item.get("assertions")
        if not isinstance(assertions, list) or not assertions:
            violations.append(f"{prefix} assertions must be a non-empty list")
        elif not all(isinstance(a, str) and a.strip() for a in assertions):
            violations.append(f"{prefix} assertions must be non-empty strings")
        for field in ("must_include", "must_not_include"):
            value = item.get(field)
            if field in item and (
                not isinstance(value, list)
                or not all(isinstance(x, str) and x.strip() for x in value)
            ):
                violations.append(f"{prefix} {field} must be a list of strings")
        criterion = item.get("criterion")
        if isinstance(criterion, str) and criterion:
            criteria.add(criterion)
        elif "criterion" in item:
            violations.append(f"{prefix} criterion must be a non-empty string")

    weight_keys = set(weights)
    if criteria and criteria != weight_keys:
        missing = sorted(weight_keys - criteria)
        extra = sorted(criteria - weight_keys)
        if missing:
            violations.append(
                "evals.json rubric.weights keys missing matching eval criterion: "
                + ", ".join(missing)
            )
        if extra:
            violations.append(
                "evals.json eval criterion missing matching rubric weight: "
                + ", ".join(extra)
            )


def check_promoted_checks(packet: Path, skill_text: str, violations: list[str]) -> None:
    path = packet / "promoted-checks.json"
    if not path.is_file():
        violations.append("promoted-checks.json is missing")
        return
    try:
        data = load_json(path)
    except ValueError as exc:
        violations.append(str(exc))
        return
    checks = data.get("checks") if isinstance(data, dict) else None
    if not isinstance(checks, list):
        violations.append("promoted-checks.json checks must be a list")
        return
    seen: set[str] = set()
    for i, item in enumerate(checks):
        prefix = f"promoted-checks.json checks[{i}]"
        if not isinstance(item, dict):
            violations.append(f"{prefix} must be an object")
            continue
        check_id = item.get("id")
        if not isinstance(check_id, str) or not check_id:
            violations.append(f"{prefix} id must be a non-empty string")
        elif check_id in seen:
            violations.append(f"{prefix} duplicate id {check_id}")
        else:
            seen.add(check_id)
        kind = item.get("kind")
        if kind != "skill_md_regex":
            violations.append(f"{prefix} kind must be skill_md_regex")
            continue
        pattern = item.get("pattern")
        message = item.get("message")
        if not isinstance(pattern, str) or not pattern:
            violations.append(f"{prefix} pattern must be a non-empty string")
            continue
        if not isinstance(message, str) or not message:
            violations.append(f"{prefix} message must be a non-empty string")
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            violations.append(f"{prefix} invalid regex: {exc}")
            continue
        if skill_text and compiled.search(skill_text):
            violations.append(message or f"promoted check {check_id} failed")


def check_gardener(packet: Path, rules: dict, violations: list[str]) -> None:
    log_path = packet / "mistakes-log.json"
    if not log_path.is_file():
        violations.append("mistakes-log.json is missing")
        return
    try:
        log = load_json(log_path)
    except ValueError as exc:
        violations.append(str(exc))
        return
    if not isinstance(log, dict):
        violations.append("mistakes-log.json must be an object")
        return
    promote_after = rules["gardener"]["promote_after"]
    if log.get("promote_after") != promote_after:
        violations.append(
            f"mistakes-log.json promote_after must be {promote_after}"
        )
    entries = log.get("entries")
    if not isinstance(entries, list):
        violations.append("mistakes-log.json entries must be a list")
        return

    promoted_ids: set[str] = set()
    promoted_path = packet / "promoted-checks.json"
    if promoted_path.is_file():
        try:
            promoted = load_json(promoted_path)
            for item in promoted.get("checks", []):
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    promoted_ids.add(item["id"])
        except ValueError:
            pass

    rules_text = ""
    rules_path = packet / "promoted-rules.md"
    if rules_path.is_file():
        rules_text = rules_path.read_text(encoding="utf-8")
    else:
        violations.append("promoted-rules.md is missing")

    seen_patterns: set[str] = set()
    for i, entry in enumerate(entries):
        prefix = f"mistakes-log.json entries[{i}]"
        if not isinstance(entry, dict):
            violations.append(f"{prefix} must be an object")
            continue
        pattern = entry.get("pattern")
        if not isinstance(pattern, str) or not pattern:
            violations.append(f"{prefix} pattern must be a non-empty string")
        elif pattern in seen_patterns:
            violations.append(f"{prefix} duplicate pattern {pattern}")
        else:
            seen_patterns.add(pattern)
        occurrences = entry.get("occurrences")
        if not isinstance(occurrences, list):
            violations.append(f"{prefix} occurrences must be a list")
            continue
        count = entry.get("count")
        if count != len(occurrences):
            violations.append(
                f"{prefix} count {count} does not match {len(occurrences)} occurrences"
            )
        for j, occ in enumerate(occurrences):
            if not isinstance(occ, dict):
                violations.append(f"{prefix} occurrences[{j}] must be an object")
                continue
            for field in ("at", "evidence", "source"):
                if not occ.get(field):
                    violations.append(f"{prefix} occurrences[{j}] missing {field}")
        promoted = bool(entry.get("promoted"))
        if isinstance(count, int) and count >= promote_after and not promoted:
            violations.append(
                f"{prefix} pattern {pattern!r} occurred {count} times and is not promoted"
            )
        if promoted:
            promotion = entry.get("promotion")
            if not isinstance(promotion, dict):
                violations.append(f"{prefix} promoted entry missing promotion object")
                continue
            kind = promotion.get("kind")
            target = promotion.get("target")
            if kind == "check":
                check_id = promotion.get("check_id")
                if target != "promoted-checks.json":
                    violations.append(
                        f"{prefix} check promotion target must be promoted-checks.json"
                    )
                if check_id not in promoted_ids:
                    violations.append(
                        f"{prefix} promoted check_id {check_id!r} not in promoted-checks.json"
                    )
            elif kind == "rule":
                rule_id = promotion.get("rule_id")
                if target != "promoted-rules.md":
                    violations.append(
                        f"{prefix} rule promotion target must be promoted-rules.md"
                    )
                if not rule_id or f"[{rule_id}]" not in rules_text:
                    violations.append(
                        f"{prefix} promoted rule_id {rule_id!r} not in promoted-rules.md"
                    )
            else:
                violations.append(f"{prefix} promotion.kind must be check or rule")


def run_checks(packet: Path) -> list[str]:
    violations: list[str] = []
    rules_path = packet / "rules.json"
    try:
        rules = load_json(rules_path)
    except ValueError as exc:
        return [str(exc)]
    if not isinstance(rules, dict):
        return ["rules.json must be an object"]

    check_skill_md(packet, rules, violations)
    skill_text = ""
    skill_path = packet / "SKILL.md"
    if skill_path.is_file():
        skill_text = skill_path.read_text(encoding="utf-8")
    check_evals(packet, rules, violations)
    check_promoted_checks(packet, skill_text, violations)
    check_gardener(packet, rules, violations)
    return violations


def write_bad_packet(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "rules.json").write_text(
        (PACKET_DIR / "rules.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (dest / "SKILL.md").write_text(
        "# no frontmatter\n\nIt's important to note this skill is bloated.\n",
        encoding="utf-8",
    )
    (dest / "evals.json").write_text(
        json.dumps(
            {
                "skill_name": "bad",
                "rubric": {"pass_threshold": 0.8, "weights": {"a": 0.2}},
                "evals": [],
            }
        ),
        encoding="utf-8",
    )
    (dest / "promoted-checks.json").write_text('{"checks": []}\n', encoding="utf-8")
    (dest / "promoted-rules.md").write_text("# Promoted judgment rules\n", encoding="utf-8")
    (dest / "mistakes-log.json").write_text(
        json.dumps(
            {
                "promote_after": 2,
                "entries": [
                    {
                        "id": "m-repeat",
                        "pattern": "repeat-without-promotion",
                        "count": 2,
                        "occurrences": [
                            {
                                "at": "2026-12-19T00:00:00Z",
                                "evidence": "first",
                                "source": "self-test",
                            },
                            {
                                "at": "2026-12-19T00:00:01Z",
                                "evidence": "second",
                                "source": "self-test",
                            },
                        ],
                        "promoted": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def self_test() -> int:
    good = run_checks(PACKET_DIR)
    if good:
        print("SELF-TEST FAIL: packet checks should pass")
        for item in good:
            print(f"  - {item}")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "bad-packet"
        write_bad_packet(bad)
        bad_violations = run_checks(bad)
        if not bad_violations:
            print("SELF-TEST FAIL: bad packet should produce violations")
            return 1
        print(f"SELF-TEST: bad packet produced {len(bad_violations)} violation(s)")
    print("SELF-TEST PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a pstack-style skill packet")
    parser.add_argument(
        "--packet",
        type=Path,
        default=PACKET_DIR,
        help="Packet directory (default: this folder)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Pass the real packet and fail a generated bad packet",
    )
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    packet = args.packet.resolve()
    violations = run_checks(packet)
    if violations:
        print(f"FAIL {packet}")
        for item in violations:
            print(f"  - {item}")
        return 1
    print(f"PASS {packet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
