#!/usr/bin/env python3
"""Log repeated agent mistakes and promote a check or rule on the second hit."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

PACKET_DIR = Path(__file__).resolve().parent
LOG_NAME = "mistakes-log.json"
CHECKS_NAME = "promoted-checks.json"
RULES_NAME = "promoted-rules.md"
PROMOTE_AFTER = 2


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def slug(pattern: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", pattern.lower()).strip("-")
    return value or "mistake"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load_log(packet: Path) -> dict:
    path = packet / LOG_NAME
    if not path.is_file():
        return {"promote_after": PROMOTE_AFTER, "entries": []}
    data = load_json(path)
    data.setdefault("promote_after", PROMOTE_AFTER)
    data.setdefault("entries", [])
    return data


def find_entry(log: dict, pattern: str) -> dict | None:
    for entry in log["entries"]:
        if entry.get("pattern") == pattern:
            return entry
    return None


def ensure_rule_file(packet: Path) -> Path:
    path = packet / RULES_NAME
    if not path.is_file():
        path.write_text(
            "# Promoted judgment rules\n\nRules land here only when a check cannot encode the call.\n",
            encoding="utf-8",
        )
    return path


def promote_entry(packet: Path, entry: dict, kind: str, regex: str | None) -> dict:
    pattern = entry["pattern"]
    ident = slug(pattern)
    if kind == "check":
        checks_path = packet / CHECKS_NAME
        data = load_json(checks_path) if checks_path.is_file() else {"checks": []}
        check_id = f"ban-{ident}"
        existing = {item.get("id") for item in data.get("checks", [])}
        if check_id not in existing:
            pattern_re = regex or rf"(?i){re.escape(pattern)}"
            data.setdefault("checks", []).append(
                {
                    "id": check_id,
                    "kind": "skill_md_regex",
                    "pattern": pattern_re,
                    "message": (
                        f"SKILL.md matches promoted check {check_id}. "
                        "Remove the repeated mistake; do not add prose."
                    ),
                }
            )
            dump_json(checks_path, data)
        entry["promoted"] = True
        entry["promotion"] = {
            "kind": "check",
            "target": CHECKS_NAME,
            "check_id": check_id,
        }
        return entry["promotion"]

    rules_path = ensure_rule_file(packet)
    rule_id = f"rule-{ident}"
    text = rules_path.read_text(encoding="utf-8")
    marker = f"[{rule_id}]"
    if marker not in text:
        line = f"- {marker} {pattern}: encode the judgment call; do not repeat the mistake.\n"
        if not text.endswith("\n"):
            text += "\n"
        if "(none yet)" in text:
            text = text.replace("- (none yet)\n", "")
        rules_path.write_text(text + line, encoding="utf-8")
    entry["promoted"] = True
    entry["promotion"] = {
        "kind": "rule",
        "target": RULES_NAME,
        "rule_id": rule_id,
    }
    return entry["promotion"]


def log_mistake(
    packet: Path,
    pattern: str,
    evidence: str,
    source: str,
    kind: str,
    regex: str | None,
) -> dict:
    log = load_log(packet)
    entry = find_entry(log, pattern)
    occurrence = {"at": utc_now(), "evidence": evidence, "source": source}
    if entry is None:
        entry = {
            "id": f"m-{slug(pattern)}",
            "pattern": pattern,
            "count": 0,
            "occurrences": [],
            "promoted": False,
        }
        log["entries"].append(entry)
    entry["occurrences"].append(occurrence)
    entry["count"] = len(entry["occurrences"])
    promotion = None
    if entry["count"] >= int(log.get("promote_after", PROMOTE_AFTER)) and not entry.get(
        "promoted"
    ):
        promotion = promote_entry(packet, entry, kind, regex)
    dump_json(packet / LOG_NAME, log)
    return {"entry": entry, "promotion": promotion}


def promote_pending(packet: Path, kind: str, regex: str | None) -> list[dict]:
    log = load_log(packet)
    promoted = []
    threshold = int(log.get("promote_after", PROMOTE_AFTER))
    for entry in log["entries"]:
        if int(entry.get("count", 0)) >= threshold and not entry.get("promoted"):
            promotion = promote_entry(packet, entry, kind, regex)
            promoted.append({"pattern": entry["pattern"], "promotion": promotion})
    dump_json(packet / LOG_NAME, log)
    return promoted


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        packet = Path(tmp) / "packet"
        shutil.copytree(PACKET_DIR, packet)
        first = log_mistake(
            packet,
            pattern="skipped-eval-after-edit",
            evidence="edited evals.json and did not run eval.py",
            source="self-test",
            kind="check",
            regex=None,
        )
        if first["promotion"] is not None:
            print("SELF-TEST FAIL: first occurrence must not promote")
            return 1
        second = log_mistake(
            packet,
            pattern="skipped-eval-after-edit",
            evidence="skipped eval.py again",
            source="self-test",
            kind="check",
            regex=None,
        )
        if not second["promotion"]:
            print("SELF-TEST FAIL: second occurrence must promote")
            return 1
        checks = load_json(packet / CHECKS_NAME)
        ids = {item["id"] for item in checks["checks"]}
        if "ban-skipped-eval-after-edit" not in ids:
            print("SELF-TEST FAIL: promoted check missing")
            return 1
        log = load_json(packet / LOG_NAME)
        entry = find_entry(log, "skipped-eval-after-edit")
        if not entry or not entry.get("promoted"):
            print("SELF-TEST FAIL: log entry not marked promoted")
            return 1
    print("SELF-TEST PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gardener loop for skill packets")
    parser.add_argument("--packet", type=Path, default=PACKET_DIR)
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="cmd")

    log_p = sub.add_parser("log", help="Record one occurrence of a mistake pattern")
    log_p.add_argument("--pattern", required=True)
    log_p.add_argument("--evidence", required=True)
    log_p.add_argument("--source", default="agent")
    log_p.add_argument("--kind", choices=("check", "rule"), default="check")
    log_p.add_argument("--regex", default=None, help="Optional SKILL.md regex for a check")

    promo_p = sub.add_parser("promote", help="Promote any pattern that already hit twice")
    promo_p.add_argument("--kind", choices=("check", "rule"), default="check")
    promo_p.add_argument("--regex", default=None)

    sub.add_parser("status", help="Print the mistakes log")

    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    packet = args.packet.resolve()
    if args.cmd == "log":
        result = log_mistake(
            packet,
            pattern=args.pattern,
            evidence=args.evidence,
            source=args.source,
            kind=args.kind,
            regex=args.regex,
        )
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "promote":
        promoted = promote_pending(packet, args.kind, args.regex)
        print(json.dumps({"promoted": promoted}, indent=2))
        return 0
    if args.cmd == "status":
        print(json.dumps(load_log(packet), indent=2))
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
