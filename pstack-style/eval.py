#!/usr/bin/env python3
"""Validate evals.json and score skill outputs against the rubric. Stdlib only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PACKET_DIR = Path(__file__).resolve().parent
EVALS_PATH = PACKET_DIR / "evals.json"
FIXTURES_PATH = PACKET_DIR / "fixtures" / "scores.json"


def load_evals() -> dict:
    data = json.loads(EVALS_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("evals.json must be an object")
    return data


def validate(data: dict) -> list[str]:
    errors: list[str] = []
    rubric = data.get("rubric")
    if not isinstance(rubric, dict):
        return ["rubric must be an object"]
    weights = rubric.get("weights")
    if not isinstance(weights, dict) or not weights:
        return ["rubric.weights must be a non-empty object"]
    try:
        total = sum(float(v) for v in weights.values())
    except (TypeError, ValueError):
        return ["rubric.weights values must be numbers"]
    if abs(total - 1.0) > 0.001:
        errors.append(f"rubric.weights sum to {total}; expected 1.0")
    evals = data.get("evals")
    if not isinstance(evals, list) or not evals:
        errors.append("evals must be a non-empty list")
        return errors
    criteria = []
    for item in evals:
        if not isinstance(item, dict):
            errors.append("each eval must be an object")
            continue
        for field in (
            "id",
            "prompt",
            "expected_output",
            "assertions",
            "criterion",
            "must_include",
            "must_not_include",
        ):
            if field not in item:
                errors.append(f"eval {item.get('id')} missing {field}")
        if item.get("criterion"):
            criteria.append(item["criterion"])
    if set(criteria) != set(weights):
        errors.append("eval criterion set must match rubric.weights keys")
    return errors


def find_eval(data: dict, eval_id: int) -> dict:
    for item in data["evals"]:
        if item.get("id") == eval_id:
            return item
    raise KeyError(f"no eval with id {eval_id}")


def score_output(item: dict, output: str) -> dict:
    text = output.lower()
    hits = []
    misses = []
    for needle in item.get("must_include", []):
        if needle.lower() in text:
            hits.append(f"include:{needle}")
        else:
            misses.append(f"missing:{needle}")
    for needle in item.get("must_not_include", []):
        if needle.lower() in text:
            misses.append(f"forbidden:{needle}")
        else:
            hits.append(f"absent:{needle}")
    total = len(hits) + len(misses)
    score = (len(hits) / total) if total else 0.0
    return {
        "eval_id": item["id"],
        "criterion": item["criterion"],
        "score": round(score, 4),
        "hits": hits,
        "misses": misses,
    }


def weighted_total(data: dict, per_eval: list[dict]) -> float:
    weights = data["rubric"]["weights"]
    by_criterion = {row["criterion"]: row["score"] for row in per_eval}
    total = 0.0
    for criterion, weight in weights.items():
        total += float(weight) * float(by_criterion.get(criterion, 0.0))
    return round(total, 4)


def run_fixtures(data: dict) -> tuple[int, dict]:
    fixtures = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    threshold = float(data["rubric"]["pass_threshold"])
    report = {"threshold": threshold, "cases": []}
    failed = 0
    for case in fixtures["cases"]:
        item = find_eval(data, int(case["eval_id"]))
        output = (PACKET_DIR / case["path"]).read_text(encoding="utf-8")
        scored = score_output(item, output)
        expect_pass = case["expect"] == "pass"
        actual_pass = scored["score"] >= threshold
        ok = actual_pass is expect_pass
        if not ok:
            failed += 1
        report["cases"].append(
            {
                "path": case["path"],
                "eval_id": case["eval_id"],
                "expect": case["expect"],
                "score": scored["score"],
                "ok": ok,
                "misses": scored["misses"],
            }
        )
    report["failed"] = failed
    return (1 if failed else 0), report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and score pstack-style evals")
    parser.add_argument("--validate", action="store_true", help="Validate evals.json")
    parser.add_argument("--score", type=Path, help="Score an output file")
    parser.add_argument("--eval-id", type=int, help="Eval id for --score")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Score fixture outputs and require pass/fail matches",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON")
    args = parser.parse_args(argv)

    try:
        data = load_evals()
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"FAIL {exc}")
        return 1

    errors = validate(data)
    if args.validate or not (args.score or args.self_test):
        if errors:
            print("FAIL evals.json")
            for item in errors:
                print(f"  - {item}")
            return 1
        if args.validate or not (args.score or args.self_test):
            print("PASS evals.json")
            if not (args.score or args.self_test):
                return 0

    if errors:
        print("FAIL evals.json")
        for item in errors:
            print(f"  - {item}")
        return 1

    if args.score:
        if args.eval_id is None:
            print("FAIL --score requires --eval-id")
            return 1
        item = find_eval(data, args.eval_id)
        output = args.score.read_text(encoding="utf-8")
        scored = score_output(item, output)
        threshold = float(data["rubric"]["pass_threshold"])
        scored["pass"] = scored["score"] >= threshold
        scored["threshold"] = threshold
        if args.json:
            print(json.dumps(scored, indent=2))
        else:
            status = "PASS" if scored["pass"] else "FAIL"
            print(
                f"{status} eval {scored['eval_id']} score={scored['score']} "
                f"threshold={threshold}"
            )
            for miss in scored["misses"]:
                print(f"  - {miss}")
        return 0 if scored["pass"] else 1

    if args.self_test:
        code, report = run_fixtures(data)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            for case in report["cases"]:
                status = "OK" if case["ok"] else "BAD"
                print(
                    f"{status} {case['path']} eval={case['eval_id']} "
                    f"expect={case['expect']} score={case['score']}"
                )
            print("SELF-TEST PASS" if code == 0 else "SELF-TEST FAIL")
        return code

    return 0


if __name__ == "__main__":
    sys.exit(main())
