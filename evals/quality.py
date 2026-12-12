"""Run fixed offline probes. Only synthetic case IDs and decisions are emitted."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from selfdiff.errors import AppError
from selfdiff.sources.ingest import preview_upload

MID = "12345678-1234-1234-1234-123456789abc"
CID = "22222222-1234-1234-1234-123456789abc"
WHEN = "2026-02-01T00:00:00+00:00"
CASES = [
    ("single", True, None),
    ("duplicate", True, {}),
    ("equivalent-offset", True, {"timestamp": "2026-02-01T08:00:00+08:00"}),
    ("equivalent-zulu", True, {"timestamp": "2026-02-01T00:00:00Z"}),
    ("two-independent", True, {"message_id": CID}),
    ("version-conflict", False, {"version": 3}),
    ("content-conflict", False, {"text": "我没做过"}),
    ("conversation-conflict", False, {"conversation_id": MID}),
    ("actual-time-change", False, {"timestamp": "2026-02-01T00:00:01Z"}),
    ("missing-time", False, {"timestamp": None}),
]


def probe(change):
    item = dict(conversation_id=CID, message_id=MID, timestamp=WHEN, role="user", version=2, text=" 我先验证。 ")
    rows = [item] if change is None else [item, dict(item, **change)]
    data = json.dumps(dict(format="recallnest.selection.v1", messages=rows)).encode()
    try:
        result = preview_upload("recallnest", "selection.json", data)
    except AppError as exc:
        if exc.code != "format":
            raise
        return False
    if result.message_count != len({row["message_id"] for row in rows}):
        raise AssertionError("Unexpected distinct message count")
    first = result.conversations[0].messages[0]
    if (first.occurred_at, first.text, first.source_version) != (WHEN, item["text"], 2):
        raise AssertionError("Incorrect imported content")
    return True


def main():
    rows = []
    for name, expected, *args in CASES:
        row = dict(id=name, expected=expected)
        try:
            observed = probe(*args)
            if type(observed) is not bool:
                raise TypeError("Expected a binary decision")
            row["actual"] = observed
        except Exception as error:
            row.update(actual=None, error=type(error).__name__)
        rows.append(row)
    failures = [row["id"] for row in rows if row["actual"] != row["expected"]]
    print(json.dumps(dict(suite="selfdiff", version=1, cases=rows, failures=failures), indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
