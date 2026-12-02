"""Candy Swipe P1 strip sets: generation, proof, calibration and verification.

Run from the repository root with the shared venv:
    .venv\\Scripts\\python.exe Candy\\src\\p1_strips.py all          # full run (1M rounds)
    .venv\\Scripts\\python.exe Candy\\src\\p1_strips.py all --quick  # smoke run

Design v2 (explained in Candy/output/reports/p1_strip_feasibility.md):
  HOT set   (reel set A) palette-split fuel/calm-zone strips: even reels use
            R/Y/B, odd reels O/G/P. Long same-colour fuel runs give deep
            vertical cascades that are queued before the swipe. No horizontal
            line can ever form, so the swipe is always vertical inside one reel
            and barely changes the cascades of the other six reels: every
            visible policy earns within about 0.6% of the best one. (v1 used
            6 colours on every reel; its 3.3% spread cannot fit a 92-94% band.)
  COLD set  (reel set B) palette-split strips with runs of at most 2. Every
            legal swap is vertical, clears one 3-5 line and nothing follows
            (C = 1, award 0). prove_cold() checks every stop and swap.
  MIXTURE   each round draws HOT with weight w and COLD with weight W - w.
            For every policy p, RTP_p = (w / W) * R_hot(p) exactly, so
            w = T / mid * W with mid = (best + worst visible HOT RTP) / 2 puts
            the band centre on T = 0.93. The PDF award B/20 * max(0, C - 1) is
            unchanged.
  BAND      every visible benchmark policy (RANDOM_MEAN, RANDOM_PICK, G_MAX,
            G_MIN, L_MAX, L_MIN) must have its 95% CI inside [0.92, 0.94], both
            from the HOT calibration scaled by w / W and from an independent
            run of the mixed game. Oracle policies (hidden refills) are reported
            as non-player bounds.
  OUTPUT    configs/p1_strips/p1_reels_rtp093_v2.txt gives the exact reels as
            "Reel 1 - Red, ..." lines, the set weights and the band results.
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p1_engine as E  # noqa: E402

N = E.N
N_COLOURS = E.N_COLOURS
SYMBOLS = "ROYGBP"
COLOUR_NAMES = ("Red", "Orange", "Yellow", "Green", "Blue", "Purple")
PALETTES = ((0, 2, 4), (1, 3, 5))
W_TOTAL = 1_000_000
TARGET = 0.93
BAND_LO, BAND_HI = 0.92, 0.94
MAX_STEPS = 5_000
VERSION = "p1_strips_v2"
TAG = "v2"

HOT_PARAMS = dict(L=800, lmin=16, lmax=28, mf=3, cmin=12, cmax=16, p2=0.3, seed=5, split=True)
COLD_PARAMS = dict(L=120, p_pair=0.5, seed=1)
SEEDS = dict(calibrate=20260501, frontier=20260502, mix=20260503)
TARGETS = (0.50, 0.60, 0.70, 0.80, 0.90, TARGET)
MIX_CHECK_TARGETS = (TARGET,)
SET_LABELS = {"HOT": "A", "COLD": "B"}

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "configs" / "p1_strips"
REPORT_DIR = ROOT / "output" / "reports"
EXCEL_DIR = ROOT / "output" / "excel"

VIS = E.VISIBLE_POLICIES
STEP_COL = {"RANDOM_MEAN": E.P_RANDOM, "G_MAX": E.P_GMAX, "G_MIN": E.P_GMIN,
            "L_MAX": E.P_LMAX, "L_MIN": E.P_LMIN}


# --------------------------------------------------------------------------- strips

def _other(rng, prev, palette=tuple(range(N_COLOURS))):
    choices = [c for c in palette if c != prev]
    return int(choices[int(rng.integers(len(choices)))])


def _fix_wrap(s, palette=tuple(range(N_COLOURS))):
    while s[0] == s[-1]:
        s[-1] = palette[(palette.index(s[-1]) + 1) % len(palette)]
    return s


def zone_column(rng, L, lmin, lmax, mf, cmin, cmax, p2, palette=tuple(range(N_COLOURS))):
    """Fuel zone (geometric number of runs, mean mf, lengths lmin..lmax) then a
    calm zone (cmin..cmax cells of runs of 1-2); repeat; cut to exactly L."""
    s = []
    while len(s) < L:
        for _ in range(int(rng.geometric(1.0 / mf))):
            s += [_other(rng, s[-1] if s else -1, palette)] * int(rng.integers(lmin, lmax + 1))
        m = int(rng.integers(cmin, cmax + 1))
        calm = []
        while len(calm) < m:
            c = _other(rng, calm[-1] if calm else s[-1], palette)
            calm += [c] * (2 if rng.random() < p2 and len(calm) + 2 <= m else 1)
        s += calm
    return _fix_wrap(s[:L], palette)


def hot_strips(L, lmin, lmax, mf, cmin, cmax, p2, seed, split=False):
    """Zone strips; split=True restricts reel c to PALETTES[c % 2] (v2 HOT),
    split=False uses all 6 colours on every reel (v1 HOT, same RNG sequence)."""
    rng = np.random.default_rng(seed)
    return [zone_column(rng, L, lmin, lmax, mf, cmin, cmax, p2,
                        PALETTES[c % 2] if split else tuple(range(N_COLOURS))) for c in range(N)]


def markov_strips(L, q, seed):
    """Sticky strips: repeat the previous colour with probability q, otherwise a
    different colour uniformly (q = 1/6 is i.i.d. uniform)."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(N):
        s = [int(rng.integers(N_COLOURS))]
        while len(s) < L:
            s.append(s[-1] if rng.random() < q else _other(rng, s[-1]))
        out.append(_fix_wrap(s))
    return out


def _marked(v):
    """Cells of a 1-D column that lie in a run of >= 3."""
    m = [False] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[j + 1] == v[i]:
            j += 1
        if j - i + 1 >= 3:
            for t in range(i, j + 1):
                m[t] = True
        i = j + 1
    return m


def cold_column_audit(s):
    """Exhaustive audit of one palette-split column strip.

    Returns (violations, legal_by_stop). A violation is a cyclic run of 3
    (stop, -1) or a legal vertical swap (stop, r) whose first clear has >= 6
    cells or whose collapsed column (refill + survivors) contains a new run.
    """
    L = len(s)
    bad = [(i, -1) for i in range(L) if s[i] == s[(i + 1) % L] == s[(i + 2) % L]]
    legal = [0] * L
    for stop in range(L):
        w = [s[(stop + r) % L] for r in range(N)]
        for r in range(N - 1):
            if w[r] == w[r + 1]:
                continue
            v = list(w)
            v[r], v[r + 1] = v[r + 1], v[r]
            m = _marked(v)
            n1 = sum(m)
            if n1 == 0:
                continue
            legal[stop] += 1
            if n1 >= 6:
                bad.append((stop, r))
                continue
            col = [s[(stop - n1 + i) % L] for i in range(n1)] + [v[i] for i in range(N) if not m[i]]
            if any(_marked(col)):
                bad.append((stop, r))
    return bad, legal


def cold_column(rng, L, palette, p_pair, max_iter=200_000):
    s = []
    while len(s) < L:
        s += [_other(rng, s[-1] if s else -1, palette)] * (2 if rng.random() < p_pair else 1)
    s = _fix_wrap(s[:L], palette)
    for _ in range(max_iter):
        bad, _ = cold_column_audit(s)
        if not bad:
            return s
        stop, _r = bad[int(rng.integers(len(bad)))]
        pos = (stop + int(rng.integers(-5, N))) % L
        s[pos] = _other(rng, s[pos], palette)
    raise RuntimeError("cold column repair did not converge")


def cold_strips(L, p_pair, seed):
    rng = np.random.default_rng(seed)
    return [cold_column(rng, L, PALETTES[c % 2], p_pair) for c in range(N)]


def prove_cold(strips):
    """Exhaustive proof that every legal swap on every COLD board pays 0.

    Argument: column c only holds colours of PALETTES[c % 2] and neighbouring
    columns use the disjoint palette, so no horizontal run can exist and a
    horizontal swap never puts a moved piece next to two equal pieces (not
    legal). Every legal swap is vertical inside one column; the audit checks
    every stop of that column, every such swap, its first clear and the
    collapsed column. Cyclic runs <= 2 mean the starting board has no lines.
    """
    out = {"palette_ok": True, "violations": 0, "p_column_has_legal": [], "stops": []}
    for c, s in enumerate(strips):
        if set(s) - set(PALETTES[c % 2]):
            out["palette_ok"] = False
        bad, legal = cold_column_audit(s)
        out["violations"] += len(bad)
        out["p_column_has_legal"].append(float(np.mean(np.asarray(legal) > 0)))
        out["stops"].append(len(s))
    out["p_board_no_legal"] = float(np.prod([1 - p for p in out["p_column_has_legal"]]))
    out["proved"] = out["palette_ok"] and out["violations"] == 0
    return out


# ---------------------------------------------------------------------- simulation

def simulate(sets, weights, seed, n_rounds, chunk_rounds=250_000):
    """Run the engine in chunks; keep the per-round arrays the statistics need."""
    keep = {k: [] for k in ("X", "R", "O", "steps", "cmax", "info")}
    for start in range(0, n_rounds, chunk_rounds):
        n = min(chunk_rounds, n_rounds - start)
        pay, rmean, cpol, steps, info = E.run(sets, weights, seed=seed, n_rounds=n,
                                              start_round=start, max_steps=MAX_STEPS)
        keep["X"].append(np.column_stack([rmean, pay[:, 1:5]]) / 100.0)
        keep["R"].append(pay[:, E.P_RANDOM] / 100.0)
        keep["O"].append(pay[:, 5:7] / 100.0)
        keep["steps"].append(steps[:, [STEP_COL[p] for p in VIS]])
        keep["cmax"].append(cpol.max(axis=1))
        keep["info"].append(info)
    return {k: np.concatenate(v) for k, v in keep.items()}


def _ci(x):
    m, h = x.mean(), 1.96 * x.std(ddof=1) / np.sqrt(len(x))
    return float(m), [float(m - h), float(m + h)]


def _rtp(x):
    m, ci = _ci(x)
    return {"rtp": m, "ci95": ci}


def paired_difference(xa, xb):
    """RTP difference a - b measured on the same rounds (same boards, same refills).

    The CI uses the SD of the per-round difference; unpaired_ci_half is what two
    independent samples of the same size would give, shown for comparison.
    """
    d = xa - xb
    mean, ci = _ci(d)
    n = len(d)
    unpaired = 1.96 * np.sqrt((xa.var(ddof=1) + xb.var(ddof=1)) / n)
    return {"mean": mean, "ci95": ci, "sd": float(d.std(ddof=1)), "unpaired_ci_half": float(unpaired),
            "share_rounds_differ": float((d != 0).mean())}


def summarise(sim, best=None):
    """Statistics per visible policy; best defaults to the highest measured RTP."""
    X, R, O, info = sim["X"], sim["R"], sim["O"], sim["info"]
    n = X.shape[0]
    mu = X.mean(axis=0)
    se = X.std(axis=0, ddof=1) / np.sqrt(n)
    ib = VIS.index(best) if best else int(np.argmax(mu))
    iw = int(np.argmin(mu))
    xb, xw = X[:, ib], X[:, iw]
    r = mu[iw] / mu[ib]
    cov = np.cov(xw, xb)
    r_se = np.sqrt((cov[0, 0] + r * r * cov[1, 1] - 2 * r * cov[0, 1]) / n) / mu[ib]
    st = sim["steps"][:, ib]
    pct = [50, 90, 99, 99.9, 99.99]
    return {
        "rounds": n,
        "policies": {p: {"rtp": float(mu[i]), "ci95": [float(mu[i] - 1.96 * se[i]), float(mu[i] + 1.96 * se[i])],
                         "hit_rate": float((X[:, i] > 0).mean()), "e_x2": float((X[:, i] ** 2).mean()),
                         "sd": float(X[:, i].std(ddof=1))}
                     for i, p in enumerate(VIS)},
        "best": VIS[ib], "worst": VIS[iw],
        "ratio_worst_best": float(r), "ratio_ci95": [float(r - 1.96 * r_se), float(r + 1.96 * r_se)],
        "ratio_random_best": float(mu[0] / mu[ib]),
        "oracle_max_over_best": float(O[:, 0].mean() / mu[ib]),
        "oracle_min_over_best": float(O[:, 1].mean() / mu[ib]),
        "oracle_rtp": {"O_MAX": _rtp(O[:, 0]), "O_MIN": _rtp(O[:, 1])},
        "random_pick": _rtp(R),
        "diff_best_minus": {**{p: paired_difference(xb, X[:, i]) for i, p in enumerate(VIS) if i != ib},
                            "RANDOM_PICK": paired_difference(xb, R)},
        "payout_percentiles_best": {str(p): float(np.percentile(xb, p)) for p in pct},
        "payout_max": float(X.max()), "chains_max": int(sim["cmax"].max()),
        "steps_best": {"mean": float(st.mean()), **{f"p{p}": float(np.percentile(st, p)) for p in (50, 90, 99)},
                       "max": int(st.max())},
        "legal_swaps_mean": float(info[:, 1].mean()),
        "waiting_cells_mean": float(info[:, 2].mean()),
        "redraw_rate": float((info[:, 3] > 0).mean()), "redraws_max": int(info[:, 3].max()),
        "flags": {"cap": int((info[:, 4] == 1).sum()), "runaway": int((info[:, 4] == 2).sum()),
                  "no_legal": int((info[:, 4] == 3).sum())},
    }


BENCH = VIS + ("RANDOM_PICK",)
ORACLES = ("O_MAX", "O_MIN")


def policy_stat(s, p):
    """RTP and 95% CI of any policy name from a summarise() result."""
    if p in VIS:
        return s["policies"][p]
    if p == "RANDOM_PICK":
        return s["random_pick"]
    return s["oracle_rtp"][p]


def band_for(T):
    """Band for target T: [0.92, 0.94] at T = 0.93, scaled proportionally for other T."""
    return T * BAND_LO / TARGET, T * BAND_HI / TARGET


def target_table(cal):
    """w_hot puts the centre of the visible-policy range, (best + worst) / 2, on T."""
    best = cal["policies"][cal["best"]]["rtp"]
    worst = cal["policies"][cal["worst"]]["rtp"]
    mid = (best + worst) / 2
    rows = []
    for T in TARGETS:
        w = int(round(T / mid * W_TOTAL))
        share = w / W_TOTAL
        lo, hi = band_for(T)
        pol = {p: share * policy_stat(cal, p)["rtp"] for p in BENCH + ORACLES}
        ci = {p: [share * x for x in policy_stat(cal, p)["ci95"]] for p in BENCH + ORACLES}
        e2 = share * cal["policies"][cal["best"]]["e_x2"]
        rows.append({"target": T, "w_hot": w, "w_cold": W_TOTAL - w, "hot_mid": mid, "band": [lo, hi],
                     "rtp_max": max(pol[p] for p in VIS), "rtp_worst": min(pol[p] for p in VIS),
                     "ratio": cal["ratio_worst_best"], "policies": pol, "ci95": ci,
                     "inside": {p: lo <= ci[p][0] and ci[p][1] <= hi for p in BENCH + ORACLES},
                     "band_pass": all(lo <= ci[p][0] and ci[p][1] <= hi for p in BENCH),
                     "hit_rate_best": share * cal["policies"][cal["best"]]["hit_rate"],
                     "sd_best": float(np.sqrt(e2 - (share * best) ** 2))})
    return rows


def mix_check(hot, cold, rows, n_rounds, best):
    """Independent run of the mixed game; the band is checked on its own CIs."""
    out = []
    for i, row in enumerate(r for r in rows if r["target"] in MIX_CHECK_TARGETS):
        seed = SEEDS["mix"] + i
        sim = simulate([hot, cold], [row["w_hot"], row["w_cold"]], seed, n_rounds)
        cold_mask = sim["info"][:, 0] == 1
        cold_pay = float(np.abs(sim["X"][cold_mask]).sum() + np.abs(sim["R"][cold_mask]).sum() +
                         np.abs(sim["O"][cold_mask]).sum())
        s = summarise(sim, best)
        lo, hi = row["band"]
        checks = {}
        for p in BENCH + ORACLES:
            v = policy_stat(s, p)
            c_lo, c_hi = v["ci95"]
            checks[p] = {"expected": row["policies"][p], "measured": v["rtp"], "ci95": [c_lo, c_hi],
                         "expected_inside_ci": c_lo <= row["policies"][p] <= c_hi,
                         "ci_inside_band": lo <= c_lo and c_hi <= hi}
        out.append({"target": row["target"], "seed": seed, "rounds": n_rounds, "band": [lo, hi],
                    "hot_share": float((~cold_mask).mean()), "cold_rounds": int(cold_mask.sum()),
                    "cold_total_payout_all_policies": cold_pay, "checks": checks,
                    "band_pass": all(checks[p]["ci_inside_band"] for p in BENCH),
                    "expected_inside_ci_all": all(c["expected_inside_ci"] for c in checks.values()),
                    "ratio_worst_best": s["ratio_worst_best"], "ratio_ci95": s["ratio_ci95"],
                    "hit_rate_best": s["policies"][s["best"]]["hit_rate"],
                    "sd_best": s["policies"][s["best"]]["sd"],
                    "best": s["best"], "worst": s["worst"], "diff_best_minus": s["diff_best_minus"]})
    return out


FRONTIER = (
    ("i.i.d. uniform, L=100", lambda: markov_strips(100, 1 / 6, 3)),
    ("sticky q=0.5, L=100", lambda: markov_strips(100, 0.5, 3)),
    ("zones f6-9 mf2 calm16-22, L=600", lambda: hot_strips(600, 6, 9, 2, 16, 22, 0.3, 5)),
    ("zones f10-18 mf6 calm12-16, L=800", lambda: hot_strips(800, 10, 18, 6, 12, 16, 0.3, 5)),
    ("v1 HOT: 6-colour zones f16-28 mf3 calm12-16, L=800", lambda: hot_strips(**{**HOT_PARAMS, "split": False})),
    ("6-colour zones f32-56 mf3 calm12-16, L=1200", lambda: hot_strips(1200, 32, 56, 3, 12, 16, 0.3, 5)),
    ("v2 HOT: palette-split zones f16-28 mf3 calm12-16, L=800", lambda: hot_strips(**HOT_PARAMS)),
    ("palette-split zones f32-56 mf3 calm12-16, L=1200", lambda: hot_strips(1200, 32, 56, 3, 12, 16, 0.3, 5, True)),
)


def frontier(n_rounds):
    out = []
    for name, make in FRONTIER:
        s = summarise(simulate([make()], None, SEEDS["frontier"], n_rounds))
        b, w = s["policies"][s["best"]]["rtp"], s["policies"][s["worst"]]["rtp"]
        omax, omin = s["oracle_rtp"]["O_MAX"]["rtp"], s["oracle_rtp"]["O_MIN"]["rtp"]
        out.append({"design": name, "rounds": n_rounds, "rtp_best": b, "rtp_worst": w,
                    "ratio": s["ratio_worst_best"], "ratio_random_best": s["ratio_random_best"],
                    "ratio_oracle": omin / omax, "fits_band": s["ratio_worst_best"] >= BAND_LO / BAND_HI,
                    "steps_mean": s["steps_best"]["mean"], "legal_swaps_mean": s["legal_swaps_mean"],
                    "chains_minus_one_best": b * 20, "gap_chains": (b - w) * 20,
                    "hit_rate_at_target": TARGET / ((b + w) / 2) * s["policies"][s["best"]]["hit_rate"]})
    return out


# ------------------------------------------------------------------------- writers

def write_csv(path, strips):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        for i in range(len(strips[0])):
            w.writerow([SYMBOLS[s[i]] for s in strips])


def fmt(x, d=4):
    return f"{x:.{d}f}"


def palette_ok(strips):
    """True when reel c only holds colours of PALETTES[c % 2] (no horizontal line can form)."""
    return all(set(s) <= set(PALETTES[c % 2]) for c, s in enumerate(strips))


def names(col):
    return [COLOUR_NAMES[x] for x in col]


DESC = {
    "L_MAX": "strongest visible look-ahead (best visible strategy)",
    "G_MAX": "biggest first clear",
    "RANDOM_MEAN": "random legal swipe, exact average over the board",
    "RANDOM_PICK": "random legal swipe, one actual pick per round",
    "G_MIN": "smallest first clear",
    "L_MIN": "weakest visible look-ahead (worst visible strategy)",
    "O_MAX": "best actual result - needs the hidden refills, not a player",
    "O_MIN": "worst actual result - needs the hidden refills, not a player",
}
ORDER = ("L_MAX", "G_MAX", "RANDOM_MEAN", "RANDOM_PICK", "G_MIN", "L_MIN", "O_MAX", "O_MIN")


def main_rows(res):
    row = next(r for r in res["targets"] if r["target"] == TARGET)
    m = next(x for x in res["mix_check"] if x["target"] == TARGET)
    return row, m


def write_report(path, res):
    cal, rows, fr, proof = res["calibration"], res["targets"], res["frontier"], res["cold_proof"]
    row, m = main_rows(res)
    P = cal["policies"]
    need = BAND_LO / BAND_HI
    L = []
    a = L.append
    a(f"# Candy Swipe P1 strips: RTP {TARGET:.1%} with a {BAND_LO:.1%}-{BAND_HI:.1%} band ({VERSION})\n")
    a("Generated by `Candy/src/p1_strips.py all`; every number below comes from that run. "
      "Exact reels for the developer: `configs/p1_strips/p1_reels_rtp093_v2.txt`.\n")
    a("## Result\n")
    a(f"* **Band check: {'PASS' if res['band_pass'] else 'FAIL'}.** Requirement: every benchmark policy (RANDOM as "
      f"exact mean and as one actual pick per round, G_MAX, G_MIN, L_MAX, L_MIN) has its 95% CI inside "
      f"[{BAND_LO:.2f}, {BAND_HI:.2f}]. HOT calibration scaled by the exact set share: "
      f"{'PASS' if row['band_pass'] else 'FAIL'}; independent run of the mixed game ({m['rounds']:,} rounds): "
      f"{'PASS' if m['band_pass'] else 'FAIL'}.")
    a(f"* RTP {TARGET:.3f} is the centre of the visible-policy range: w_A = round({TARGET} / {fmt(row['hot_mid'])} x "
      f"{W_TOTAL:,}) = {row['w_hot']:,} for reel set A (HOT), w_B = {row['w_cold']:,} for reel set B (COLD). "
      f"Best visible {cal['best']} {fmt(row['policies'][cal['best']])}, worst visible {cal['worst']} "
      f"{fmt(row['policies'][cal['worst']])}, random {fmt(row['policies']['RANDOM_MEAN'])}.")
    a(f"* Worst/best visible = {fmt(cal['ratio_worst_best'])} (95% CI {fmt(cal['ratio_ci95'][0])}-"
      f"{fmt(cal['ratio_ci95'][1])}); a band of {BAND_LO:.2f}-{BAND_HI:.2f} needs at least {fmt(need)}. "
      f"The v1 6-colour HOT set gave 0.9668 and could not fit.")
    a(f"* COLD proof: {'PASSED' if proof['proved'] else 'FAILED'} ({proof['violations']} violations over "
      f"{sum(proof['stops'])} reel positions); every legal swipe on a set-B board pays 0. "
      f"HOT palette split: {'OK' if res['hot_palette_ok'] else 'BROKEN'}.\n")
    a("## What changed from v1 and why\n")
    a("The award is unchanged (B/20 x max(0, C-1)). A mixture with a zero-paying set multiplies every policy's RTP "
      "by the same share, so it can move the RTP but never narrows the spread between policies: the spread is a "
      "property of the HOT set alone. v1 HOT used all 6 colours on every reel; a swipe could start horizontal lines "
      "that reshaped several reels, and the best and worst visible policies stayed about 3.3 chains apart "
      "(ratio 0.967). v2 HOT keeps the same zone generator and seed but gives each reel only its palette "
      "(even reels Red/Yellow/Blue, odd reels Orange/Green/Purple), as the COLD set already did. Horizontal lines "
      "become impossible, every legal swipe is vertical inside one reel, and the long cascades queued in the other "
      "six reels run the same whatever the player does. The spread falls to about half a chain.\n")
    a("| Design | Best RTP | Worst RTP | Worst/best | Fits 2-pt band | Oracle min/max | Random/best | "
      "Gap (chains) | Legal swipes | Mean steps | Hit rate at 93% |")
    a("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|")
    for r in fr:
        a(f"| {r['design']} | {fmt(r['rtp_best'])} | {fmt(r['rtp_worst'])} | {fmt(r['ratio'])} | "
          f"{'yes' if r['fits_band'] else 'no'} | {fmt(r['ratio_oracle'])} | {fmt(r['ratio_random_best'])} | "
          f"{r['gap_chains']:.2f} | {r['legal_swaps_mean']:.2f} | {r['steps_mean']:.1f} | "
          f"{fmt(r['hit_rate_at_target']) if r['hit_rate_at_target'] <= 1 else 'cannot reach'} |")
    a(f"\n{fr[0]['rounds']:,} rounds per design, seed {SEEDS['frontier']}. 'Fits 2-pt band' means worst/best >= "
      f"{fmt(need)}. 'Cannot reach' means the design pays less than {TARGET:.2f} even on every round. The deeper "
      "palette-split row also puts the hidden-information oracles inside the band, "
      "at the cost of a lower hit rate and higher volatility; it is an option, not the delivered design.\n")
    a(f"## Band check at T = {TARGET:.2f} (band {BAND_LO:.2f}-{BAND_HI:.2f})\n")
    a(f"Calibration-scaled: HOT calibration ({cal['rounds']:,} rounds, seed {SEEDS['calibrate']}) x exact share "
      f"{row['w_hot']:,}/{W_TOTAL:,}; valid because the set is drawn with exactly that probability and set B is "
      f"proved to pay 0. Mixed game: independent run, seed {m['seed']}, {m['rounds']:,} rounds, set A drawn in "
      f"{fmt(m['hot_share'])} of rounds, set-B rounds paid {m['cold_total_payout_all_policies']:.2f}.\n")
    a("| Policy | Role | Scaled RTP | 95% CI | In band | Mixed-game RTP | 95% CI | In band | Scaled value inside mixed CI |")
    a("|---|---|---:|---|---|---:|---|---|---|")
    for p in ORDER:
        c = m["checks"][p]
        role = "benchmark" if p in BENCH else "oracle, not a player"
        a(f"| {p} | {role} | {fmt(row['policies'][p])} | {fmt(row['ci95'][p][0])}-{fmt(row['ci95'][p][1])} | "
          f"{'yes' if row['inside'][p] else 'NO'} | {fmt(c['measured'])} | {fmt(c['ci95'][0])}-{fmt(c['ci95'][1])} | "
          f"{'yes' if c['ci_inside_band'] else 'NO'} | {'yes' if c['expected_inside_ci'] else 'NO'} |")
    a("\nOnly benchmark rows decide PASS/FAIL. The oracle rows bound what any strategy could reach, including one "
      "that knew the hidden reels; that is why the reels must stay secret.\n")
    a("## Reel sets\n")
    a(f"* Reel set A (HOT) `configs/p1_strips/p1_reels_A_{TAG}.csv`: 7 reels x {HOT_PARAMS['L']} positions. Fuel zones "
      f"of on average {HOT_PARAMS['mf']} same-colour runs of {HOT_PARAMS['lmin']}-{HOT_PARAMS['lmax']} pieces, "
      f"separated by calm zones of {HOT_PARAMS['cmin']}-{HOT_PARAMS['cmax']} pieces in runs of 1-2; even reels "
      f"(1, 3, 5, 7) use Red/Yellow/Blue, odd reels (2, 4, 6) Orange/Green/Purple (generator seed {HOT_PARAMS['seed']}).")
    a(f"* Reel set B (COLD) `configs/p1_strips/p1_reels_B_{TAG}.csv`: 7 reels x {COLD_PARAMS['L']} positions, same "
      f"palettes, runs of at most 2, repaired until the exhaustive audit passes (seed {COLD_PARAMS['seed']}). "
      f"P(no legal swipe on a set-B board) = {fmt(proof['p_board_no_legal'], 6)}.")
    a(f"* CSV rows are positions (row 1 = position 1), columns are reels 1-7, letters "
      f"{', '.join(f'{c}={n}' for c, n in zip(SYMBOLS, COLOUR_NAMES))}. Metadata: `configs/p1_strips/p1_strips_{TAG}.json`. "
      f"The v1 files (`*_v1.*`) are superseded.\n")
    a(f"## HOT calibration ({cal['rounds']:,} paired rounds, seed {SEEDS['calibrate']})\n")
    a("| Policy | RTP | 95% CI | Hit rate | SD |")
    a("|---|---:|---|---:|---:|")
    for p in VIS:
        v = P[p]
        a(f"| {p} | {fmt(v['rtp'])} | {fmt(v['ci95'][0])}-{fmt(v['ci95'][1])} | {fmt(v['hit_rate'])} | {fmt(v['sd'])} |")
    for p in ("RANDOM_PICK",) + ORACLES:
        v = policy_stat(cal, p)
        a(f"| {p} | {fmt(v['rtp'])} | {fmt(v['ci95'][0])}-{fmt(v['ci95'][1])} | | |")
    s = cal["steps_best"]
    a(f"\nCascade steps ({cal['best']}): mean {s['mean']:.1f}, median {s['p50']:.0f}, p90 {s['p90']:.0f}, p99 {s['p99']:.0f}, "
      f"max {s['max']}. Most chains in a round: {cal['chains_max']}; largest payout {cal['payout_max']:.2f} B. "
      f"Waiting-line cells on the starting board: {cal['waiting_cells_mean']:.1f} of 49. Legal swipes per board: "
      f"{cal['legal_swaps_mean']:.2f}. Boards redrawn for no legal swipe: {fmt(cal['redraw_rate'])} "
      f"(max {cal['redraws_max']} redraws). Cap hits {cal['flags']['cap']}, step-limit hits {cal['flags']['runaway']}.\n")
    a("Payout percentiles of a set-A round (best policy, x bet): " +
      ", ".join(f"p{k} {v:.2f}" for k, v in cal["payout_percentiles_best"].items()) + ".\n")
    a(f"## Other targets (same reels, only the weights change; W = {W_TOTAL:,})\n")
    a("| Target T | w_A (HOT) | w_B (COLD) | Best | Worst | Random | Band T x [92/93, 94/93] | Pass | Hit rate | SD per round |")
    a("|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for r in rows:
        a(f"| {r['target']:.2f} | {r['w_hot']:,} | {r['w_cold']:,} | {fmt(r['rtp_max'])} | {fmt(r['rtp_worst'])} | "
          f"{fmt(r['policies']['RANDOM_MEAN'])} | {fmt(r['band'][0])}-{fmt(r['band'][1])} | "
          f"{'PASS' if r['band_pass'] else 'FAIL'} | {fmt(r['hit_rate_best'])} | {fmt(r['sd_best'], 3)} |")
    a("\nw_A = round(T / centre x W), centre = (best + worst visible HOT RTP) / 2. Values are calibration-scaled.\n")
    a(f"## Paired policy differences ({cal['best']} minus each policy)\n")
    a("Every policy is scored on the same rounds (same board, same hidden refills), so the difference is taken round "
      "by round and its CI uses the SD of that per-round difference. The '+/-' column is the CI half-width two "
      "separate samples of the same size would give.\n")
    a("| Run | Policy | Best minus policy | 95% CI (paired) | +/- if separate samples | Rounds where pays differ |")
    a("|---|---|---:|---|---:|---:|")
    for name, diffs in ((f"HOT, seed {SEEDS['calibrate']}", cal["diff_best_minus"]),
                        (f"Mixed game T={m['target']:.2f}, seed {m['seed']}", m["diff_best_minus"])):
        for p, d in diffs.items():
            a(f"| {name} | {p} | {fmt(d['mean'], 5)} | {fmt(d['ci95'][0], 5)} to {fmt(d['ci95'][1], 5)} | "
              f"{fmt(d['unpaired_ci_half'], 5)} | {fmt(d['share_rounds_differ'])} |")
    a("\n## Assumptions and limits\n")
    for t in (
        "P1 slice only: plain 3+ lines, each run clears its own cells, no specials, no shape clears, no features. "
        "P1 has one paid mode; feature and buy modes (P2+) must pass the same band check with their own weights.",
        "RTP 93.0% means the centre of the visible-policy range; random play sits at "
        f"{fmt(row['policies']['RANDOM_MEAN'])}. If the owner prefers 'random play = 93.0%', only w_A changes.",
        "Fresh independent stops each round; the board is revealed after the stake is committed. Set-A boards are "
        "visibly loaded and always pay, set-B boards never pay. If the player could see the board before choosing "
        "the stake, this would allow stake sizing; decision D02/D03 is needed before production.",
        "A board without a legal swipe is redrawn inside the same reel set (set weights are per round).",
        "Benchmark policies: RANDOM (exact mean and one actual pick), G_MAX/G_MIN (largest/smallest first clear), "
        "L_MAX/L_MIN (look-ahead with unknown refills); ties go to the first swap in canonical order. Any other "
        "policy that uses only the screen is expected between them, but is guaranteed only between the oracle rows.",
        f"Set-A boards offer on average {cal['legal_swaps_mean']:.2f} legal swipes: the palette split that makes "
        "the RTP independent of play also limits choice. This is the price of a 2-point band in P1.",
        "Shape clears, specials and features (P2+) change chain counts and must be re-checked; the method (narrow "
        "HOT spread, proven zero-paying set, one weight) carries over.",
    ):
        a(f"* {t}")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def run_lengths(col, sep=""):
    """Run-length tokens of one strip, e.g. 'R18' or with sep=' x ' and names 'Red x 18'."""
    out, i = [], 0
    while i < len(col):
        j = i
        while j + 1 < len(col) and col[j + 1] == col[i]:
            j += 1
        out.append(f"{COLOUR_NAMES[col[i]]}{sep}{j - i + 1}" if sep else f"{SYMBOLS[col[i]]}{j - i + 1}")
        i = j + 1
    return out


def _wrapped(label, tokens, width=100):
    lines, cur = [], label
    for t in tokens:
        if len(cur) + len(t) + 1 > width:
            lines.append(cur)
            cur = " " * len(label)
        cur += " " + t
    lines.append(cur)
    return lines


def reel_line(c, col):
    return f"Reel {c + 1} - " + ", ".join(names(col))


def parse_reel_text(path):
    """Read the 'Reel n - Colour, ...' lines back: {set letter: [7 lists of colour indices]}."""
    out, cur = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("REEL SET "):
            cur = line.split()[2]
            out[cur] = []
        elif cur and line.startswith("Reel ") and " - " in line:
            out[cur].append([COLOUR_NAMES.index(x) for x in line.split(" - ", 1)[1].split(", ")])
            if len(out[cur]) == N:
                cur = None
    return out


def write_reel_text(path, res, hot, cold):
    """Developer listing: exact reels as 'Reel n - Colour, ...', weights, usage and band results."""
    cal = res["calibration"]
    row, m = main_rows(res)
    best = cal["best"]
    sets = (("A", "HOT", hot, row["w_hot"]), ("B", "COLD", cold, row["w_cold"]))
    L = []
    a = L.append
    rule = "=" * 100
    a(f"CANDY SWIPE P1 - EXACT REEL STRIPS FOR RTP {TARGET:.1%}")
    a(f"Band {BAND_LO:.1%}-{BAND_HI:.1%} for every benchmark strategy: {'PASS' if res['band_pass'] else 'FAIL'}")
    a(f"Version {VERSION}. Generated by Candy/src/p1_strips.py all - do not edit by hand.")
    a(f"Machine-readable copies: p1_reels_A_{TAG}.csv and p1_reels_B_{TAG}.csv (row = position, column = reel; "
      f"letters {', '.join(f'{c}={n}' for c, n in zip(SYMBOLS, COLOUR_NAMES))}).")
    a("")
    a(rule)
    a("1. HOW THE GAME USES THE REELS IN ONE PAID ROUND")
    a(rule)
    for i, t in enumerate((
        f"Pick the reel set for the round: reel set A with weight {row['w_hot']:,}, reel set B with weight "
        f"{row['w_cold']:,} (total {W_TOTAL:,}; P(A) = {row['w_hot'] / W_TOTAL:.6f}). The set is kept for the "
        "whole round.",
        f"For each reel draw a stop position s uniformly from 1..L (set A: L = {len(hot[0])}, set B: "
        f"L = {len(cold[0])}). Every reel is drawn independently.",
        "The reel shows positions s, s+1, ..., s+6 from the top row down; after position L the reel continues at "
        "position 1.",
        "If the board has no legal swipe, draw new stops in the same reel set.",
        "Refill: when e pieces leave a reel, the surviving pieces of that reel fall to the bottom in their order, "
        "the reel's stop moves up by e (s becomes s - e; below 1 it wraps to L) and the e empty top cells show "
        "positions s .. s+e-1 of the new s. A swipe itself does not move any stop.",
        "The player sees only the board, after the stake is committed; reels, stops and the chosen set stay hidden.",
    ), start=1):
        L.extend(_wrapped(f"{i}.", t.split(" ")))
    a("")
    for k, (letter, design, strips, w) in enumerate(sets, start=2):
        a(rule)
        a(f"{k}. REEL SET {letter} - weight {w:,} of {W_TOTAL:,}, {len(strips[0])} positions per reel")
        a(rule)
        a(f"REEL SET {letter}")
        for c, col in enumerate(strips):
            a(reel_line(c, col))
        a("")
        note = ("long single-colour runs that set up deep vertical cascades; every set-A round pays."
                if design == "HOT" else
                "runs of at most 2; proved exhaustively that every legal swipe pays 0.")
        L.extend(_wrapped("Additional information:", f"set {letter} is the '{design}' design - {note} "
                          "Even reels (1, 3, 5, 7) use only Red, Yellow, Blue; odd reels (2, 4, 6) only Orange, "
                          "Green, Purple.".split(" ")))
        a("")
    a(rule)
    a(f"4. WHAT THIS CONFIGURATION RETURNS (target {TARGET:.3f}, band {BAND_LO:.3f}-{BAND_HI:.3f})")
    a(rule)
    a(f"Scaled: HOT calibration ({cal['rounds']:,} rounds, seed {SEEDS['calibrate']}) x exact share "
      f"{row['w_hot']:,} / {W_TOTAL:,} (set B is proved to pay 0).")
    a(f"Measured: independent run of the mixed game ({m['rounds']:,} rounds, seed {m['seed']}; set A drawn in "
      f"{fmt(m['hot_share'])} of rounds, set-B rounds paid {m['cold_total_payout_all_policies']:.2f}).")
    a("")
    a(f"{'Strategy':<12} {'Description':<60} {'Scaled':>7}  {'95% CI':<13} {'Measured':>8}  {'95% CI':<13} {'In band':<7}")
    for p in ORDER:
        c = m["checks"][p]
        ok = row["inside"][p] and c["ci_inside_band"]
        tag = ("yes" if ok else "NO") if p in BENCH else ("yes" if ok else "no") + " *"
        a(f"{p:<12} {DESC[p]:<60} {row['policies'][p]:>7.4f}  {row['ci95'][p][0]:.4f}-{row['ci95'][p][1]:.4f} "
          f"{c['measured']:>8.4f}  {c['ci95'][0]:.4f}-{c['ci95'][1]:.4f} {tag:<7}")
    a("")
    L.extend(_wrapped("Note:", "Benchmark strategies are the first six rows; all must be 'yes' (scaled and measured "
                      "CI inside the band). * Oracle rows need the hidden reels and stops, so no player can follow "
                      "them; they bound every possible strategy and show why the reels must stay secret.".split(" ")))
    a(f"RTP {TARGET:.1%} = centre of the visible-strategy range ({cal['worst']} to {best}).")
    a("")
    a(f"Paired differences on the same {m['rounds']:,} rounds ({best} minus each strategy, in units of bet B):")
    a(f"{'Strategy':<12} {'Difference':>10}  {'95% CI (paired)':<21} {'+/- if separate samples':>24} "
      f"{'Rounds where pays differ':>24}")
    for p, d in m["diff_best_minus"].items():
        a(f"{p:<12} {d['mean']:>10.5f}  {d['ci95'][0]:.5f} to {d['ci95'][1]:.5f}   {d['unpaired_ci_half']:>24.5f} "
          f"{d['share_rounds_differ']:>24.4f}")
    a("")
    a(f"Hit rate (best strategy) {fmt(m['hit_rate_best'])}; SD per round {fmt(m['sd_best'], 3)} B; largest set-A "
      f"payout in calibration {cal['payout_max']:.2f} B.")
    a("")
    a(rule)
    a("5. RULES COVERED (P1 slice: swipes and chains only)")
    a(rule)
    for t in (
        "7x7 board, 6 colours: Red, Orange, Yellow, Green, Blue, Purple.",
        "One legal swipe = one paid round of bet B. A swipe swaps two neighbouring pieces of different colours and is "
        "legal only if a moved piece ends up in a line of 3 or more.",
        "Each step clears every line of 3+ on the board at once (lines already waiting on the board break together "
        "with the swipe's line). Pieces fall, each reel refills, and only then are lines checked again. Only the "
        "max-win cap stops a cascade.",
        "Chains in a step c = floor(cleared cells / 3); C = sum over all steps of the round.",
        "Award = B/20 x max(0, C - 1): the first chain pays nothing, every further chain pays 0.05 B. "
        "Cap 49,999.95 B.",
    ):
        L.extend(_wrapped("-", t.split(" ")))
    a("")
    a(rule)
    a("6. CHECKING AID - THE SAME REELS AS RUNS (colour x run length, from position 1 downwards)")
    a(rule)
    for letter, _design, strips, _w in sets:
        a(f"Reel set {letter}:")
        for c, col in enumerate(strips):
            L.extend(_wrapped(f"  Reel {c + 1} -", [t + "," for t in run_lengths(col, " x ")[:-1]] +
                              run_lengths(col, " x ")[-1:], width=110))
        a("")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def write_workbook(path, res, hot, cold):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    cal, fr = res["calibration"], res["frontier"]
    _, m = main_rows(res)
    wb = Workbook()
    ws = wb.active
    ws.title = "Inputs"
    bold = Font(bold=True)
    ws.append(["Candy Swipe P1 reel-set mixture", VERSION])
    ws.append(["Weight total W", W_TOTAL])
    ws.append(["Target RTP (centre of visible range)", TARGET])
    ws.append(["Band low at target", BAND_LO])
    ws.append(["Band high at target", BAND_HI])
    ws.append([])
    ws.append(["HOT policy", "RTP", "CI low", "CI high", "Hit rate", "E[X^2]", "Role"])
    for c in ws[7]:
        c.font = bold
    first = 8
    for p in VIS:
        v = cal["policies"][p]
        ws.append([p, v["rtp"], v["ci95"][0], v["ci95"][1], v["hit_rate"], v["e_x2"], "benchmark"])
    for p in ("RANDOM_PICK",) + ORACLES:
        v = policy_stat(cal, p)
        ws.append([p, v["rtp"], v["ci95"][0], v["ci95"][1], None, None,
                   "benchmark" if p in BENCH else "oracle, not a player"])
    last_vis, last_bench = first + len(VIS) - 1, first + len(BENCH) - 1
    ws.append([])
    ws.append(["Best visible HOT RTP", f"=MAX(B{first}:B{last_vis})"])
    best_row = ws.max_row
    ws.append(["Worst visible HOT RTP", f"=MIN(B{first}:B{last_vis})"])
    ws.append(["Centre", f"=(B{best_row}+B{best_row + 1})/2"])
    mid_row = ws.max_row
    ws.append(["Largest payout (x bet)", cal["payout_max"]])
    ws.column_dimensions["A"].width = 36

    wt = wb.create_sheet("Targets")
    head = ["Target T", "w_A (HOT)", "w_B (COLD)", "A share"] + [f"RTP {p}" for p in BENCH] + \
           ["Worst/best", "Band low", "Band high", "Min CI low", "Max CI high", "Pass", "Hit rate (best)",
            "SD per round (best)"]
    wt.append(head)
    for c in wt[1]:
        c.font = bold
    ib = VIS.index(cal["best"])
    for i, T in enumerate(TARGETS, start=2):
        r = [T, f"=ROUND(A{i}/Inputs!$B${mid_row}*Inputs!$B$2,0)", f"=Inputs!$B$2-B{i}", f"=B{i}/Inputs!$B$2"]
        r += [f"=$D{i}*Inputs!$B${first + k}" for k in range(len(BENCH))]
        r += [f"=MIN(E{i}:I{i})/MAX(E{i}:I{i})", f"=A{i}*Inputs!$B$4/Inputs!$B$3", f"=A{i}*Inputs!$B$5/Inputs!$B$3",
              f"=D{i}*MIN(Inputs!$C${first}:$C${last_bench})", f"=D{i}*MAX(Inputs!$D${first}:$D${last_bench})",
              f'=IF(AND(N{i}>=L{i},O{i}<=M{i}),"PASS","FAIL")', f"=D{i}*Inputs!$E${first + ib}",
              f"=SQRT(D{i}*Inputs!$F${first + ib}-({'EFGHI'[ib]}{i})^2)"]
        wt.append(r)

    for letter, design, strips in (("A", "HOT", hot), ("B", "COLD", cold)):
        s = wb.create_sheet(f"Reel set {letter}")
        s.append(["Position"] + [f"Reel {c + 1}" for c in range(N)] + [f"design: {design}"])
        for i in range(len(strips[0])):
            s.append([i + 1] + [COLOUR_NAMES[col[i]] for col in strips])

    wv = wb.create_sheet("Validation")
    wv.append(["Simulation outputs (values, not formulas)"])
    wv.append(["HOT rounds", cal["rounds"], "seed", SEEDS["calibrate"]])
    wv.append(["Worst/best visible", cal["ratio_worst_best"], "CI",
               f"{cal['ratio_ci95'][0]:.4f}-{cal['ratio_ci95'][1]:.4f}", "needed", BAND_LO / BAND_HI])
    wv.append(["COLD proof", "PASSED" if res["cold_proof"]["proved"] else "FAILED",
               "violations", res["cold_proof"]["violations"]])
    wv.append(["Band check (overall)", "PASS" if res["band_pass"] else "FAIL"])
    wv.append([])
    wv.append([f"Mixed game T={m['target']}", "seed", m["seed"], "rounds", m["rounds"], "A share", m["hot_share"],
               "set-B payout", m["cold_total_payout_all_policies"]])
    wv.append(["Policy", "Role", "Measured", "CI low", "CI high", "Band low", "Band high", "CI in band",
               "Scaled value inside CI"])
    for p in ORDER:
        c = m["checks"][p]
        wv.append([p, "benchmark" if p in BENCH else "oracle", c["measured"], c["ci95"][0], c["ci95"][1],
                   m["band"][0], m["band"][1], c["ci_inside_band"], c["expected_inside_ci"]])
    wv.append([])
    wv.append(["Frontier design", "rounds", "RTP best", "RTP worst", "worst/best", "fits band", "oracle min/max",
               "random/best", "gap chains", "legal swipes", "steps"])
    for r in fr:
        wv.append([r["design"], r["rounds"], r["rtp_best"], r["rtp_worst"], r["ratio"], r["fits_band"],
                   r["ratio_oracle"], r["ratio_random_best"], r["gap_chains"], r["legal_swaps_mean"], r["steps_mean"]])
    try:
        wb.save(path)
    except PermissionError:
        print(f"WARNING: {path} is locked (open in Excel?) - workbook not written", flush=True)


# ---------------------------------------------------------------------------- main

def write_outputs(res, hot, cold):
    """Write CSVs, metadata, results JSON, report, reel text and workbook from a results dict."""
    sfx = "_quick" if res["quick"] else ""
    row, _ = main_rows(res)
    for d in (CONFIG_DIR, REPORT_DIR, EXCEL_DIR):
        d.mkdir(parents=True, exist_ok=True)
    files = {"A": f"p1_reels_A_{TAG}{sfx}.csv", "B": f"p1_reels_B_{TAG}{sfx}.csv"}
    write_csv(CONFIG_DIR / files["A"], hot)
    write_csv(CONFIG_DIR / files["B"], cold)
    meta = {k: res[k] for k in ("version", "hot_params", "cold_params", "seeds", "weight_total", "target", "band",
                                "symbols", "colour_names", "palettes", "quick")}
    meta["positions"] = "CSV row i (1-based) = reel position i; window shows positions s..s+6 top to bottom"
    meta["reel_sets"] = {
        "A": {"file": files["A"], "design": "HOT", "weight": row["w_hot"], "positions": len(hot[0])},
        "B": {"file": files["B"], "design": "COLD", "weight": row["w_cold"], "positions": len(cold[0])},
    }
    meta["weights_by_target"] = [{"target": r["target"], "A": r["w_hot"], "B": r["w_cold"]} for r in res["targets"]]
    meta["hot_rtp_centre"] = row["hot_mid"]
    meta["band_pass"] = res["band_pass"]
    (CONFIG_DIR / f"p1_strips_{TAG}{sfx}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (REPORT_DIR / f"p1_strip_results_{TAG}{sfx}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    write_report(REPORT_DIR / f"p1_strip_feasibility{sfx}.md", res)
    write_reel_text(CONFIG_DIR / f"p1_reels_rtp{round(TARGET * 100):03d}_{TAG}{sfx}.txt", res, hot, cold)
    write_workbook(EXCEL_DIR / f"candy_p1_strips_{TAG}{sfx}.xlsx", res, hot, cold)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["all", "write"],
                    help="all = simulate and write; write = rewrite outputs from the saved results JSON")
    ap.add_argument("--quick", action="store_true", help="small sample sizes for a smoke run")
    args = ap.parse_args(argv)
    n_cal, n_mix, n_front = (50_000, 50_000, 20_000) if args.quick else (1_000_000, 2_000_000, 200_000)
    t0 = time.time()

    hot = hot_strips(**HOT_PARAMS)
    cold = cold_strips(**COLD_PARAMS)
    if args.command == "write":
        sfx = "_quick" if args.quick else ""
        res = json.loads((REPORT_DIR / f"p1_strip_results_{TAG}{sfx}.json").read_text(encoding="utf-8"))
        write_outputs(res, hot, cold)
        print(f"outputs rewritten from saved results; band {'PASS' if res['band_pass'] else 'FAIL'}", flush=True)
        return
    proof = prove_cold(cold)
    print(f"cold proof: {proof['proved']} violations={proof['violations']} "
          f"P(no legal)={proof['p_board_no_legal']:.6f}; hot palette ok: {palette_ok(hot)}", flush=True)
    if not proof["proved"] or not palette_ok(hot):
        raise SystemExit("strip sets failed the palette/zero-pay audit")

    cal = summarise(simulate([hot], None, SEEDS["calibrate"], n_cal))
    print(f"calibration: best {cal['best']} {cal['policies'][cal['best']]['rtp']:.4f} worst {cal['worst']} "
          f"{cal['policies'][cal['worst']]['rtp']:.4f} ratio {cal['ratio_worst_best']:.4f} CI {cal['ratio_ci95']}",
          flush=True)
    rows = target_table(cal)
    mix = mix_check(hot, cold, rows, n_mix, cal["best"])
    for m in mix:
        print(f"mix T={m['target']}: rounds {m['rounds']:,} set-B payout {m['cold_total_payout_all_policies']} "
              f"band {m['band_pass']} expected-inside-CI {m['expected_inside_ci_all']}", flush=True)
    fr = frontier(n_front)

    row = next(r for r in rows if r["target"] == TARGET)
    band_pass = row["band_pass"] and all(m["band_pass"] for m in mix)
    res = {"version": VERSION, "hot_params": HOT_PARAMS, "cold_params": COLD_PARAMS, "seeds": SEEDS,
           "weight_total": W_TOTAL, "target": TARGET, "band": [BAND_LO, BAND_HI], "symbols": SYMBOLS,
           "colour_names": COLOUR_NAMES, "palettes": PALETTES, "benchmark_policies": BENCH, "oracles": ORACLES,
           "cold_proof": proof, "hot_palette_ok": palette_ok(hot), "calibration": cal, "targets": rows,
           "mix_check": mix, "frontier": fr, "band_pass": band_pass, "quick": args.quick}
    write_outputs(res, hot, cold)
    print(f"BAND CHECK {TARGET:.3f} in [{BAND_LO}, {BAND_HI}]: {'PASS' if band_pass else 'FAIL'}; "
          f"done in {time.time() - t0:.1f}s", flush=True)
    if not band_pass and not args.quick:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
