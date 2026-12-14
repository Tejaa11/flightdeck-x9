"""Reproduce the five outputs and compare them with independent manual checks."""
import json
from indexer import ROOT
from rag import answer

QUESTIONS = json.loads((ROOT / "questions.json").read_text())
# Reference checks live outside the retrieval and generation modules.
EXPECTED = [
    (12, ["primary imu magnetometer calibration fault", "compass interference lockout", "err_imu_mag_07"]),
    (None, []),
    (29, ["3.45 volts per cell", "rth"]),
    (44, ["38 knots", "70 km/h", "19.5 m/s"]),
    (None, []),
]


def matches(i, result):
    page, facts = EXPECTED[i]
    if page is None:
        return result == {"answer": "[not found]", "sources": []}
    return result["sources"] == [page] and all(f in result["answer"].lower() for f in facts)


def run():
    for i, question in enumerate(QUESTIONS):
        result = answer(question)
        yield {"question": question, **result, "passed": matches(i, result)}


if __name__ == "__main__":
    rows = []
    for row in run():
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    (ROOT / "docs/results.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
    print(f"{sum(row['passed'] for row in rows)}/{len(rows)} passed")
    raise SystemExit(int(not all(row["passed"] for row in rows)))
