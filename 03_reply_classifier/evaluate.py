"""Score classify.py against test_replies.json. Calls the API, so each run costs money.

Usage: python evaluate.py
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from classify import EFFORT, MODEL, classify

FIELDS = ["category", "suppress", "suppress_reason", "follow_up_date",
          "referral_contact", "next_action", "needs_review"]
PRICE_IN, PRICE_OUT = 4.00, 20.00  # USD per million tokens for MODEL


def normal(value):
    """Ignore capitalization in contact details."""
    if isinstance(value, dict):
        return {k: v.lower() if v else v for k, v in value.items()}
    return value


def is_match(field, case, result):
    expected = case[f"expected_{field}"]
    if field == "category" and expected is None:
        return True  # too ambiguous to have one right label; a person decides
    return normal(result[field]) == normal(expected)


def main():
    cases = json.loads((Path(__file__).parent / "test_replies.json").read_text("utf-8"))
    client = anthropic.Anthropic(timeout=60)
    usage = []

    def run(case):
        try:
            return classify(case["reply"], case["received_at"], client, usage)
        except anthropic.APIError as error:
            return {"error": f"{type(error).__name__}: {error}"}

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, cases))

    errors = [(c, r) for c, r in zip(cases, results) if "error" in r]
    for case, result in errors:
        print(f"{case['id']} API ERROR {result['error']}")

    correct = dict.fromkeys(FIELDS, 0)
    all_right = 0
    for case, result in zip(cases, results):
        misses = [f for f in FIELDS
                  if "error" in result or not is_match(f, case, result)]
        for field in FIELDS:
            correct[field] += field not in misses
        all_right += not misses
        if "error" not in result:
            for field in misses:
                print(f"{case['id']} {field}: expected {case[f'expected_{field}']!r}, got {result[field]!r}")

    total = len(cases)
    print("\nLowest confidence:")
    scored = [(r["confidence"], c) for c, r in zip(cases, results) if r.get("confidence") is not None]
    for confidence, case in sorted(scored, key=lambda pair: pair[0])[:6]:
        print(f"  {confidence:.2f} {case['id']} {case['reply'][:60]!r}")

    print(f"\n{MODEL}, effort {EFFORT}")
    for field in FIELDS:
        print(f"  {field:<17} {correct[field]}/{total}")
    print(f"  {'all fields':<17} {all_right}/{total}")
    tokens_in, tokens_out = (sum(column) for column in zip(*usage)) if usage else (0, 0)
    cost = (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1_000_000
    print(f"  {len(usage)} API calls, {tokens_in} in / {tokens_out} out tokens, about ${cost:.3f}")
    sys.exit(all_right != total)


if __name__ == "__main__":
    main()
