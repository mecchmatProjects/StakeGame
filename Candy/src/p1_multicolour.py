"""Rebuild the four-direction P1 research strips and run the fixed holdout.

From the repository root: .venv\\Scripts\\python.exe Candy\\src\\p1_multicolour.py
"""

import hashlib
import json
from itertools import groupby
from math import sqrt

import numpy as np
from numba import njit

import p1_engine as e
import p1_strips as s

VERSION = "p1_four_direction_v1"
SEEDS = (72631041, 72631042)
ROUNDS_PER_SEED = 2_000_000
AXIS_SEED, AXIS_DRAWS = 72631043, 100_000
PRECISION_SEED, RAW_DRAWS = 72631044, 2_000_000
POLICIES = ("RANDOM_PICK", "G_MAX", "G_MIN", "L_MAX", "L_MIN", "O_MAX", "O_MIN", "RANDOM_MEAN")
BAND = (0.92, 0.94)


def build_strips():
    # Each entry describes consecutive positions on a single circular strip.
    # No pattern, colour permutation or reel set is chosen at runtime.
    groups = "ORY ORY RYO ROY ORY YOR RYO ROY ROY YOR OYR ROY".split()
    gaps = "BPG BPG BGP GBP BPG BPG BPG BGP PGB BGP BPG BGP".split()
    counts = (36, 41, 38, 41, 36, 39, 35, 40, 37, 41, 36, 39,
              36, 41, 38, 42, 37, 39, 35, 40, 37, 41, 36, 39)
    first = "".join("".join(group[i % 3] * 3 for i in range(n)) + gap * 4
                    for n, group, gap in zip(counts, groups * 2, gaps * 2))
    motifs = (
        ("GBPGBPGBPGBPGBPGBP PGBGGPBPGPGGBPBBGB PBGPPGPPGPBBGGPPGG "
         "BGPPGPPGBPPBBGBPPB BPGBPGBPGBPGBPGBPG PGBPGBPGBPGBPGBPGB", (40, 150, 318), "ROY"),
        ("ROYYOYRRYROROOYORO YROOROYYOYRYRRORYR ROYOOROYROYOORYORO "
         "OYORYOYYRYYORYYORO RYYOYROOYRORYYOOYY YRYORYRRORRYORRYOY", (74, 228, 312), "GBP"),
        ("GBGPGBBPBBGPGGPBGP BPBBGBBGBBPBPGBBPG PBGPBGPBGPBGPBGPBG "
         "BGBPPGGPBPPGBPBBPB PBGPBGPBGPBGPBGPBG PBGPBGPBGPBGPBGPBG", (64, 204, 360), "ROY"),
        ("RRORRYRYOYORORYOOY ORYOYROYYOYYRROROY YOROOROYORRYOROOYO "
         "YRRORRORYOOROOYOYO ROYOOYOROYYROYOORO OYROYRRORRORYROYRR", (44, 282, 427), "GBP"),
        ("PGBPGBPGBPGBPGBPGB BPGBPGBPGBPGBPGBPG PBGPBGPBGPBGPBGPBG "
         "GPBGPBGPBGPBGPBGPB BPGBPGBPGBPGBPGBPG BPGBPGBPGBPGBPGBPG", (41, 258, 424), "ROY"),
    )
    reels = [first]
    for tiles, stops, colours in motifs:
        strip = list("".join(tile * 4 for tile in tiles.split()))
        for stop, colour in zip(stops, colours):
            strip[stop] = colour
        reels.append("".join(strip))
    sideways = "OGPGOP" * 12
    reels.append(sideways + "YRYOROYRYYOOYROYOY" * 2 + sideways
                 + "RORYBYRRYROYORYRYR" + "RORYOYRRYROYORYRYR" + sideways
                 + "RRYROYOORRYYROYORO" * 2 + sideways + "RORYOROOYOPRYOORYR" + "RORYOROOYOORYOORYR")
    return [[s.SYMBOLS.index(x) for x in reel] for reel in reels]


@njit
def axis_counts(strips, lens, weights, seed, draws):
    """Unconditioned draws; count orientations only on boards with legal swaps."""
    counts = np.zeros(7, np.int64)
    horizontal_by_boundary = np.zeros(e.N - 1, np.int64)
    vertical_by_column = np.zeros(e.N, np.int64)
    board = np.empty((e.N, e.N), np.int64)
    stops = np.empty(e.N, np.int64)
    for i in range(draws):
        e.draw_board(strips, lens, weights, seed, i, 0, board, stops)
        h = v = 0
        horizontal_line = False
        for sw in e.SWAPS:
            if not e.is_legal(board, sw):
                continue
            if sw[0] != sw[2]:
                h += 1
                horizontal_by_boundary[sw[0]] += 1
            else:
                v += 1
                vertical_by_column[sw[0]] += 1
            e.apply_swap(board, sw)
            for j in (0, 2):
                c, r = sw[j], sw[j + 1]
                for k in range(max(0, c - 2), min(c, e.N - 3) + 1):
                    if board[k, r] == board[k + 1, r] == board[k + 2, r]:
                        horizontal_line = True
            e.apply_swap(board, sw)
        if h + v:
            counts[0] += 1
            counts[1] += h > 0
            counts[2] += v > 0
            counts[3] += h > 0 and v > 0
            counts[4] += horizontal_line
            counts[5] += np.unique(board).size == 6
            counts[6] += h
    return counts, horizontal_by_boundary, vertical_by_column


def interval(total, squares, n):
    mean = total / n
    half = 1.96 * sqrt(max(0., (squares - total * mean) / ((n - 1) * n)))
    return {"mean": float(mean), "ci95": [float(mean - half), float(mean + half)]}


@njit
def first_stops(seed, start, n, length):
    return np.array([np.int64(e.rng_key(seed, start + i, 0, 0) % np.uint64(length)) for i in range(n)])


def oracle_precision_check(reels):
    """Post-stratify fresh raw draws by uniform reel-1 stop, then condition on legality.

    Estimate E[valid * payout] / P(valid), not the equally weighted average of
    conditional RTPs. The latter would overweight stops that rarely admit a move.
    """
    length = len(reels[0])
    draws = np.zeros(length)
    accepted = np.zeros(length)
    total = np.zeros((2, length))
    squares = np.zeros_like(total)
    for start in range(0, RAW_DRAWS, 50_000):
        n = min(50_000, RAW_DRAWS - start)
        p, _, _, _, info = e.run([reels], seed=PRECISION_SEED, start_round=start, n_rounds=n,
                                 max_redraws=0, max_steps=s.MAX_STEPS)
        if np.any(info[:, 4] == 2):
            raise RuntimeError("Unresolved cascade in oracle precision check")
        stop = first_stops(np.uint64(PRECISION_SEED), start, n, length)
        valid = info[:, 1] > 0
        draws += np.bincount(stop, minlength=length)
        accepted += np.bincount(stop[valid], minlength=length)
        for i, index in enumerate((e.P_OMIN, e.P_OMAX)):
            x = p[valid, index] / 100
            total[i] += np.bincount(stop[valid], weights=x, minlength=length)
            squares[i] += np.bincount(stop[valid], weights=x * x, minlength=length)
    if draws.min() < 2:
        raise RuntimeError("Insufficient independent raw draws per reel-1 stop")
    acceptance = (accepted / draws).mean()
    result = {}
    for name, sx, sx2 in zip(("O_MIN", "O_MAX"), total, squares):
        mean = (sx / draws).mean() / acceptance
        # Within each stop the ratio residual is valid * (payout - mean).
        ss = sx2 - 2 * mean * sx + mean**2 * accepted - (sx - mean * accepted)**2 / draws
        half = 1.96 * sqrt(np.sum(np.maximum(ss, 0) / (draws * (draws - 1)))) / (length * acceptance)
        result[name] = {"mean": float(mean), "ci95": [float(mean - half), float(mean + half)]}
    return {"seed": PRECISION_SEED, "raw_draws": RAW_DRAWS, "accepted_draws": int(accepted.sum()),
            "method": "Uniform reel-1 stop weights; ratio of acceptance-weighted awards to acceptance; "
                      "within-stop delta-method 95% normal intervals.", "estimates": result}


def validate(reels):
    keys = POLICIES + ("L_MAX_minus_RANDOM_PICK",)
    sums = np.zeros(len(keys))
    squares = np.zeros(len(keys))
    per_seed = {}
    counts = dict.fromkeys(("swipes", "one_swipe", "redraws", "different_legal_pays",
                            "different_visible_pays", "g_l_max_different_pay", "cap"), 0)
    for seed in SEEDS:
        total, sq = np.zeros(len(keys)), np.zeros(len(keys))
        for start in range(0, ROUNDS_PER_SEED, 50_000):
            n = min(50_000, ROUNDS_PER_SEED - start)
            pay, rmean, _, _, info = e.run([reels], seed=seed, n_rounds=n, start_round=start,
                                           max_steps=s.MAX_STEPS)
            if np.any(info[:, 4] >= 2):
                raise RuntimeError(f"Unresolved board/cascade in seed {seed}, chunk {start}")
            x = np.column_stack((pay, rmean, pay[:, e.P_LMAX] - pay[:, e.P_RANDOM])) / 100
            total += x.sum(axis=0)
            sq += (x * x).sum(axis=0)
            counts["swipes"] += int(info[:, 1].sum())
            counts["one_swipe"] += int((info[:, 1] == 1).sum())
            counts["redraws"] += int(info[:, 3].sum())
            counts["cap"] += int((info[:, 4] == 1).sum())
            counts["different_legal_pays"] += int((pay[:, e.P_OMIN] != pay[:, e.P_OMAX]).sum())
            counts["different_visible_pays"] += int((np.ptp(pay[:, :5], axis=1) > 0).sum())
            counts["g_l_max_different_pay"] += int((pay[:, e.P_GMAX] != pay[:, e.P_LMAX]).sum())
        per_seed[seed] = {k: interval(a, b, ROUNDS_PER_SEED) for k, a, b in zip(keys, total, sq)}
        sums += total
        squares += sq
    n = ROUNDS_PER_SEED * len(SEEDS)
    estimates = {k: interval(a, b, n) for k, a, b in zip(keys, sums, squares)}
    axes, horizontal, vertical = axis_counts(*e.pack_sets([reels]), np.uint64(AXIS_SEED), AXIS_DRAWS)
    lo, hi = BAND
    def inside(p):
        return lo <= p["ci95"][0] and p["ci95"][1] <= hi
    bench = tuple(p for p in POLICIES if not p.startswith("O_"))
    return {
        "version": VERSION, "rounds_per_seed": ROUNDS_PER_SEED, "paired_rounds": n,
        "per_seed": per_seed, "pooled": estimates, "target_band": BAND,
        "visible_benchmarks_pass": all(inside(block[p]) for block in [*per_seed.values(), estimates] for p in bench),
        "pooled_oracles_pass": all(inside(estimates[p]) for p in ("O_MIN", "O_MAX")),
        "counts": counts, "legal_swipes_mean": counts["swipes"] / n,
        "raw_board_rejection_rate": counts["redraws"] / (n + counts["redraws"]),
        "axis_audit": dict(zip(("accepted", "has_horizontal_swap", "has_vertical_swap", "has_both_axes",
                                "can_make_horizontal_line_at_moved_piece", "shows_all_six", "horizontal_swaps"),
                               axes.tolist()), seed=AXIS_SEED, raw_draws=AXIS_DRAWS,
                           horizontal_swaps_by_column_boundary=horizontal.tolist(),
                           vertical_swaps_by_column=vertical.tolist()),
        "colour_counts_per_reel_ROYGBP": [np.bincount(col, minlength=6).tolist() for col in reels],
        "max_cyclic_run_per_reel": [max(sum(1 for _ in g) for _, g in groupby(col + col)) for col in reels],
    }


def main():
    reels = build_strips()
    letters = ["".join(s.SYMBOLS[x] for x in col) for col in reels]
    report = validate(reels)
    report["independent_oracle_precision_check"] = oracle_precision_check(reels)
    report["strip_sha256_lf_joined_letters"] = hashlib.sha256("\n".join(letters).encode("ascii")).hexdigest()
    s.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (s.REPORT_DIR / f"{VERSION}_results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("visible_benchmarks_pass", "pooled_oracles_pass", "pooled",
                                            "counts", "axis_audit", "independent_oracle_precision_check")}, indent=2))
    if not report["visible_benchmarks_pass"]:
        raise SystemExit("Failed the visible-policy band; no strips exported.")
    s.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    text = [
        "Candy Swipe P1: four-direction swipe research candidate. One fixed strip per column.",
        "Use all seven on every round. Do not select or mix reel sets.",
        "Independent uniform starting stops. Read each window top to bottom, wrapping cyclically.",
        "No legal move: redraw all stops before the paid swipe. No other board rejection.",
        "Keep waiting matches until the swipe. Refill from above the stop; then check lines again.",
        "P1 only: union of lines 3+; floor(unique cleared cells/3) each step, sum C across steps.",
        "Pay min(49,999.95, max(0,C-1)/20) times base stake. No features or persistent boards.",
        "All six colours occur on each strip, but they are NOT equally frequent on each reel.",
        "Most waiting vertical triples come from the first reel; horizontal choices are not uniform.",
        "The first colour is stop 1. These are literal positions, not run-length abbreviations.",
        "",
        "VALIDATION (Monte Carlo estimates, not an exact 93.000% guarantee):",
        f"Two independent holdouts, {ROUNDS_PER_SEED:,} paired rounds per seed: {SEEDS}.",
        "Every visible benchmark CI fits 92%-94%, both per seed and pooled.",
        f"Mean legal swaps: {report['legal_swipes_mean']:.4f}; "
        f"raw-board rejection rate: {report['raw_board_rejection_rate']:.4%}.",
        f"Boards with two or more choices: {1-report['counts']['one_swipe']/report['paired_rounds']:.4%}.",
        f"Boards where legal choices pay differently: "
        f"{report['counts']['different_legal_pays']/report['paired_rounds']:.4%}.",
        "Pooled estimates and individual 95% confidence intervals:",
    ]
    for policy in POLICIES:
        value = report["pooled"][policy]
        text.append(f"{policy}: {value['mean']:.6%}; "
                    f"95% CI [{value['ci95'][0]:.6%}, {value['ci95'][1]:.6%}]")
    text.extend([
        "O_MIN/O_MAX are hidden-information bounds, not player policies.",
        "The ordinary pooled O_MAX interval crosses 94%; do not count it as a pass.",
        "A separate raw-board, reel-1-stop-stratified check is recorded in the results JSON.",
        "This candidate has not demonstrated equally frequent colours on every reel.",
        "It implements only the plain-line P1 subset, not the PDF's 4/5+/shape/special effects.",
        "",
    ])
    text.extend(f"Reel {c} - " + ", ".join(s.COLOUR_NAMES[x] for x in col) for c, col in enumerate(reels, 1))
    (s.CONFIG_DIR / f"{VERSION}.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    config = {"version": VERSION, "colour_key": dict(zip(s.SYMBOLS, s.COLOUR_NAMES)),
              "description": "One string per cyclic column, left to right; one letter per stop.",
              "reels": letters}
    (s.CONFIG_DIR / f"{VERSION}.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
