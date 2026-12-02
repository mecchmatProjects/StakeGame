"""Generate and validate the P1 single-set, seven-reel strip candidate.

Run from the repository root:
    .venv\\Scripts\\python.exe Candy\\src\\p1_single_strips.py

Historical rejected candidate: disjoint palettes remove horizontal gameplay.
Use p1_multicolour.py for the newer four-direction research candidate.
"""

import json

import numpy as np

import p1_strips as s

LENGTH = 1200
SEED = 18
VALIDATION_SEED = 20261210
ROUNDS = 2_000_000
TARGET = (0.92, 0.94)


def build_strips():
    """Create exactly one fixed cyclic strip for each column."""
    rng = np.random.default_rng(SEED)
    strips = []
    for c in range(s.N):
        palette = s.PALETTES[c % 2]
        col = []
        while len(col) < LENGTH:
            colour = s._other(rng, col[-1] if col else -1, palette)
            col.extend([colour] * int(rng.integers(50, 56)))
            start = (palette.index(col[-1]) + int(rng.integers(1, 3))) % 3
            length = int(rng.integers(200, 211))
            col.extend(palette[(start + i) % 3] for i in range(length))
        strips.append(s._fix_wrap(col[:LENGTH], palette))
    for c, pos in ((0, 1081), (3, 1085), (4, 558), (5, 821)):
        strips[c][pos] = strips[c][(pos + 1) % LENGTH]
    return strips


def main():
    strips = build_strips()
    sim = s.simulate([strips], None, VALIDATION_SEED, ROUNDS)
    result = s.summarise(sim)
    policies = {
        p: s.policy_stat(result, p)
        for p in s.BENCH + s.ORACLES
    }
    if result["flags"]["runaway"] or result["flags"]["no_legal"]:
        raise RuntimeError(f"Incomplete rounds: {result['flags']}")
    if not all(TARGET[0] <= p["ci95"][0] <= p["ci95"][1] <= TARGET[1]
               for p in policies.values()):
        raise RuntimeError(f"One or more policy confidence intervals miss the target band: {policies}")

    s.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = s.CONFIG_DIR / "p1_reels_single_093.csv"
    text_path = s.CONFIG_DIR / "p1_reels_single_093.txt"
    json_path = s.CONFIG_DIR / "p1_reels_single_093_results.json"
    diff = s.paired_difference(sim["X"][:, s.VIS.index("L_MAX")], sim["R"])
    data = {
        "rounds": ROUNDS,
        "seed": VALIDATION_SEED,
        "target_band": TARGET,
        "policies": policies,
        "strongest_minus_random_pick": diff,
        "legal_swaps_mean": result["legal_swaps_mean"],
        "redraw_rate": result["redraw_rate"],
        "flags": result["flags"],
    }
    s.write_csv(csv_path, strips)
    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    lines = [
        "REJECTED FOR FOUR-DIRECTION GAMEPLAY - HISTORICAL EXPERIMENT ONLY.",
        "CANDY SWIPE P1: ONE FIXED STRIP PER COLUMN",
        "Research candidate; not a full-game or Stake Engine integration.",
        "Exactly seven cyclic strips; no reel-set selection or set weights.",
        f"Each reel has {LENGTH} positions; position 1 is the first colour listed.",
        "CSV: rows are positions and columns are reels, without a header.",
        "CSV letters: R=Red, O=Orange, Y=Yellow, G=Green, B=Blue, P=Purple.",
        "Draw one independent uniform stop per strip per round; show that stop",
        "and the next six positions from top to bottom, wrapping at the end.",
        "If the board has no legal swipe, redraw all seven stops.",
        "After a clear, survivors fall and the refill comes from positions above",
        "the previous stop; check for matches only after refill.",
        "Model: 3+ line clears; chains per step = floor(unique cleared cells/3);",
        "payout = bet/20 * max(0, total chains - 1), capped at 49,999.95 bets.",
        "No specials, bonuses, mode switching, persistent boards or KRW rounding.",
        "",
        "IMPORTANT: adjacent columns have disjoint colour palettes. Horizontal",
        "matches and horizontal legal swipes are impossible in this candidate.",
        f"On accepted boards there are {result['legal_swaps_mean']:.4f} legal",
        f"swipes on average; {result['redraw_rate']:.2%} of initial boards",
        "have no legal swipe and are redrawn. This is not a normal gameplay design.",
        "",
        f"Validation: {ROUNDS:,} paired rounds, seed {VALIDATION_SEED}.",
        "The 95% confidence intervals below must fit within 92%-94%.",
    ]
    for name in s.BENCH + s.ORACLES:
        p = policies[name]
        label = " (hidden-information oracle)" if name in s.ORACLES else ""
        lines.append(f"{name}{label}: {p['rtp']:.6%}, "
                     f"95% CI [{p['ci95'][0]:.6%}, {p['ci95'][1]:.6%}]")
    lines.extend([
        "",
        f"Paired L_MAX minus RANDOM_PICK: {diff['mean']:.6%}, "
        f"95% CI [{diff['ci95'][0]:.6%}, {diff['ci95'][1]:.6%}].",
        "These are Monte Carlo estimates, not exact or certified RTPs.",
        "",
        "EXACT STRIPS (positions in order, comma-separated):",
    ])
    for c, strip in enumerate(strips):
        lines.append(f"Reel {c + 1} - " + ", ".join(s.COLOUR_NAMES[x] for x in strip))
    text_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"RTP-only check passed, but gameplay is rejected: wrote {text_path}, {csv_path}, and {json_path}")
    for name, result in policies.items():
        print(f"{name}: {result['rtp']:.6%} {result['ci95']}")


if __name__ == "__main__":
    main()
