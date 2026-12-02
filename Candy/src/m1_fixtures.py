"""Reproduce the four Standard review vectors, not a general feature simulator."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import p1_engine as engine


ROOT = Path(__file__).resolve().parents[1]
REELS = ROOT / "configs" / "p1_strips" / "p1_four_direction_v1.json"
OUTPUT = ROOT / "output" / "fixtures"
VERSION = "m1-rc1"
COLOURS = "ROYGBP"
MARK_COLUMN, MARK_STOP, MARK_VALUE = 0, 2040, 2
CASES = (
    ("M1-reject", 18, (0, 0, 1, 0)),
    ("M1-zero", 18, (3, 0, 3, 1)),
    ("M1-opening", 65, (3, 1, 4, 1)),
    ("M1-refill2", 42, (0, 2, 0, 3)),
)


def rows(board: np.ndarray, values: np.ndarray, mask: np.ndarray | None = None) -> list[list[str]]:
    return [
        ["." if mask is not None and mask[c, r] else
         COLOURS[board[c, r]] + (f"*{values[c, r]}" if values[c, r] else "")
         for c in range(engine.N)]
        for r in range(engine.N)
    ]


def trace(case: dict, strips: np.ndarray, lengths: np.ndarray, weights: np.ndarray,
          value_strips: np.ndarray) -> dict:
    board = np.empty((engine.N, engine.N), dtype=np.int64)
    stops = np.empty(engine.N, dtype=np.int64)
    engine.draw_board(strips, lengths, weights, case["seed"], case["round"], case["attempt"], board, stops)
    values = np.array([value_strips[c, (s + np.arange(engine.N)) % lengths[0, c]]
                       for c, s in enumerate(stops)])
    swap = np.array(case["swap_xy"]).ravel()
    initial = rows(board, values)
    initial_stops = stops.tolist()
    accepted = bool(engine.is_legal(board, swap))
    if accepted:
        engine.apply_swap(board, swap)
        engine.apply_swap(values, swap)
    after_swap = rows(board, values)
    steps = []
    chains = value_sum = 0
    mask = np.empty_like(board, dtype=np.bool_)
    while accepted and (n := engine.find_matches(board, mask)):
        # Fail rather than produce a P1 plain-line trace where PDF shape effects could differ.
        triples = 0
        for c, r in np.argwhere(mask):
            for dx, dy in ((1, 0), (0, 1)):
                if c + 2*dx < engine.N and r + 2*dy < engine.N:
                    triples += int(board[c, r] == board[c+dx, r+dy] == board[c+2*dx, r+2*dy])
        if 3 * triples != n or len(steps) >= 3:
            raise ValueError(f"{case['id']}: outside the frozen exact-triple fixture paths")
        before = rows(board, values)
        cleared = [[c, r] for r in range(engine.N) for c in range(engine.N) if mask[c, r]]
        collected = [{"xy": [c, r], "value": int(values[c, r])} for c, r in cleared if values[c, r]]
        chains += n // 3
        value_sum += sum(item["value"] for item in collected)
        holes = mask.sum(axis=1)
        previous = stops.copy()
        engine.collapse(values, mask, value_strips, lengths[0], stops.copy(), False)
        engine.collapse(board, mask, strips[0], lengths[0], stops, False)
        after = rows(board, values)
        empty_top = np.arange(engine.N) < holes[:, None]
        refills = [{"xy": [c, r], "stop": int((stops[c] + r) % lengths[0, c]), "piece": after[r][c]}
                   for c in range(engine.N) for r in range(holes[c])]
        steps.append({"index": len(steps) + 1, "before": before, "cleared_xy": cleared,
                      "after_fall": rows(board, values, empty_top), "refills": refills, "after_refill": after,
                      "stops_before": previous.tolist(), "stops_after": stops.tolist(),
                      "unique_broken": n, "step_chains": n // 3, "collected": collected,
                      "C": chains, "collected_sum": value_sum, "M": value_sum or 1})

    stake = case["base_stake_krw"]
    debit = stake if accepted else 0
    # Both terms are integer hundredths of KRW until the single final floor.
    raw = stake * 5 * max(0, chains * (value_sum or 1) - 1)
    cap = stake * engine.CAP_HUNDREDTHS
    award = min(raw, cap) // 100
    return {**case, "initial_board": initial, "initial_stops": initial_stops,
            "accepted": accepted, "after_swap": after_swap, "steps": steps,
            "end_reason": "stable" if accepted else "rejected_no_match",
            "final_board": rows(board, values), "final_stops": stops.tolist(),
            "feature_state_throughout": {"specials": [], "magic_meter": 0, "ice": None, "free_moves": 0},
            "C": chains, "M": value_sum or 1, "debit_krw": debit,
            "gross_hundredths_krw_before_cap": raw, "cap_applied": raw > cap,
            "gross_award_krw": award, "net_change_krw": award - debit}


def artifacts() -> dict[str, str]:
    config = json.loads(REELS.read_text(encoding="utf-8"))
    reels = config["reels"]
    fingerprint = hashlib.sha256("\n".join(reels).encode("ascii")).hexdigest()
    if fingerprint != "e0974d9f40a72d3e34f37d28d38a452f1ca1573dbd3ad16d361bd44c6c90bbfd":
        raise ValueError("Four-direction reel strings differ from the frozen review profile")
    strips, lengths, weights = engine.pack_sets([[[COLOURS.index(x) for x in col] for col in reels]])
    values = np.zeros_like(strips[0])
    values[MARK_COLUMN, MARK_STOP] = MARK_VALUE
    inputs = []
    expected = []
    for name, seed, (c, r, x, y) in CASES:
        for stake in (200, 200_000):
            case = {"version": VERSION, "id": f"{name}-{stake}", "scenario": name,
                    "mode": "Standard", "base_stake_krw": stake, "seed": seed,
                    "round": 0, "attempt": 0, "swap_xy": [[c, r], [x, y]],
                    "reel_version": config["version"], "reels_sha256": fingerprint,
                    "multiplier_stop": {"column": MARK_COLUMN, "stop": MARK_STOP, "value": MARK_VALUE}}
            inputs.append(case)
            expected.append(trace(case, strips, lengths, weights, values))
    result = {filename: "".join(json.dumps(obj, separators=(",", ":")) + "\n" for obj in records)
              for filename, records in (("m1.jsonl", inputs), ("m1_expected.jsonl", expected))}
    hash_sources = [REELS, ROOT / "src" / "p1_engine.py", Path(__file__).resolve(),
                    ROOT / "tests" / "test_m1_fixtures.py", OUTPUT / "play_m1.html",
                    ROOT / "output" / "catalog" / "coverage_matrix.csv",
                    ROOT / "output" / "catalog" / "candy_swipe_rag_packet.md"]
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(
        p.read_text(encoding="utf-8").encode("utf-8")).hexdigest() for p in hash_sources}
    hashes.update({f"output/fixtures/{name}": hashlib.sha256(text.encode()).hexdigest()
                   for name, text in result.items()})
    result["m1_manifest.json"] = json.dumps({
        "version": VERSION, "status": "review_candidate_no_rule_approval", "git_tag": None,
        "hash_convention": "UTF-8 text normalized to LF; paths relative to Candy",
        "sha256": hashes}, indent=2) + "\n"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the two JSONL files and manifest")
    args = parser.parse_args()
    if args.write:
        OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, text in artifacts().items():
        path = OUTPUT / name
        if args.write:
            path.write_text(text, encoding="utf-8", newline="\n")
        elif path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"FAIL: {path} differs from regenerated {VERSION} data")
        print(f"{name}: SHA-256 (LF) {hashlib.sha256(text.encode()).hexdigest()}")


if __name__ == "__main__":
    main()
