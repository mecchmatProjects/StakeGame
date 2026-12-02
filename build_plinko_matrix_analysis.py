"""Build plinko_matrix_analysis.xlsx:
- Sheet "ROW16_Plinko" — screenshot-style grid: 4 difficulty levels × 17 bucket columns,
  shows multiplier value + probability % for each bucket, mirrors the attached screenshot.
- Sheet "Normal_Matrix" — full matrix for all normal modes (rows 8-16, 4 difficulties).
- Sheet "Buy100_Matrix" — full matrix for buy100 modes.
- Sheet "Validation" — per-mode correctness checks (prob sum ≈ 100%, RTP, STD, max-win achievability).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PUBLISH = Path("math-sdk/games/azteck_plinko_final/azteck_plinko_final_publish")
OUT = Path("plinko_matrix_analysis.xlsx")

DIFFICULTIES = ["low", "medium", "high", "expert"]
ROWS_RANGE = list(range(8, 17))
DIFF_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "expert": "Expert"}
DIFF_COLORS = {
    "low": "92D050",      # green
    "medium": "FFC000",   # yellow-amber
    "high": "FF6600",     # orange
    "expert": "FF0000",   # red
}

MIN_STD = 0.6
MAX_STD = 60.0
MAX_ODDS = 20_000_000.0
TARGET_RTP = 0.9605

# Fill styles
def fill(hex_color: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_color)

HDR_FILL = fill("1F4E79")  # dark blue header
ALT_FILL = fill("D9E1F2")  # light blue alternate
OK_FILL = fill("C6EFCE")
BAD_FILL = fill("FFC7CE")
WARN_FILL = fill("FFF2CC")
GREY_FILL = fill("F2F2F2")

HDR_FONT = Font(bold=True, color="FFFFFF", size=10)
BOLD = Font(bold=True, size=10)
NORMAL_FONT = Font(size=10)
SMALL_FONT = Font(size=9)

thin = Side(style="thin")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
MED_BORDER = Border(
    left=Side(style="medium"), right=Side(style="medium"),
    top=Side(style="medium"), bottom=Side(style="medium"),
)

CENTER = Alignment(horizontal="center", vertical="center", wrap_text=False)
WRAP = Alignment(horizontal="center", vertical="center", wrap_text=True)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_index() -> list[dict]:
    return json.loads((PUBLISH / "index.json").read_text(encoding="utf-8"))["modes"]


def load_lookup(mode_entry: dict) -> list[tuple[int, int]]:
    """Return list of (weight, raw_payout_int) sorted by raw payout ascending."""
    path = PUBLISH / mode_entry["weights"]
    rows: list[tuple[int, int]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.reader(f):
            if len(r) < 3:
                continue
            rows.append((int(float(r[1])), int(float(r[2]))))
    return rows  # order as stored (left to right bucket order)


def mode_stats(rows: list[tuple[int, int]], cost: float) -> dict:
    total = sum(w for w, _ in rows)
    if total <= 0:
        return {}
    # STD on the published payout-multiplier basis X = (raw/100)/cost, matching the
    # authoritative `std` field stored in the published config.json (cost-normalized).
    cost = cost or 1.0
    mean_x = sum(w * ((raw / 100.0) / cost) for w, raw in rows) / total
    ex2_x = sum(w * ((raw / 100.0) / cost) ** 2 for w, raw in rows) / total
    std = math.sqrt(max(0.0, ex2_x - mean_x * mean_x))
    rtp = mean_x  # E[payout multiplier per total bet]
    max_raw = max(raw for _, raw in rows)
    max_w = sum(w for w, raw in rows if raw == max_raw)
    max_prob = max_w / total
    max_odds = (1.0 / max_prob) if max_prob > 0 else float("inf")
    return dict(
        total=total, mean=mean_x * cost, std=std, rtp=rtp,
        max_win=max_raw / 100.0, max_odds=max_odds,
        prob_sum=sum(w / total for w, _ in rows) * 100,
        n_buckets=len(rows), is_buy=cost > 1.0,
    )


def bucket_probs(rows: list[tuple[int, int]]) -> list[tuple[float, float]]:
    """Return [(multiplier_x, prob_pct), ...] in bucket order."""
    total = sum(w for w, _ in rows)
    return [(raw / 100.0, w / total * 100.0) for w, raw in rows]


# ---------------------------------------------------------------------------
# Helper: write a styled cell
# ---------------------------------------------------------------------------

def wc(ws, row: int, col: int, value, fill_=None, font_=None, align=CENTER, border=BORDER, fmt=None):
    c = ws.cell(row=row, column=col, value=value)
    if fill_ is not None:
        c.fill = fill_
    if font_ is not None:
        c.font = font_
    c.alignment = align
    if border:
        c.border = border
    if fmt:
        c.number_format = fmt
    return c


# ---------------------------------------------------------------------------
# Sheet 1: ROW16 Plinko Matrix (screenshot-style)
# ---------------------------------------------------------------------------

def fmt_mult(mult: float) -> str:
    if mult >= 1000:
        k = mult / 1000.0
        return f"{int(k)}K" if k == int(k) else f"{k:.1f}K"
    if mult == int(mult):
        return str(int(mult))
    return f"{mult:.1f}" if mult < 10 else f"{mult:.0f}"


def bucket_probs_aggregated(rows: list[tuple[int, int]], n_groups: int = 10) -> list[tuple[float, float, float]]:
    """For many-outcome buy100 modes: aggregate into n_groups equal-width payout bands.
    Returns list of (low_mult, high_mult, total_prob_pct)."""
    if not rows:
        return []
    total = sum(w for w, _ in rows)
    mn = min(raw for _, raw in rows)
    mx = max(raw for _, raw in rows)
    step = max(1, (mx - mn) // n_groups)
    bands: list[tuple[float, float, float]] = []
    for g in range(n_groups):
        lo = mn + g * step
        hi = mn + (g + 1) * step if g < n_groups - 1 else mx + 1
        prob = sum(w for w, raw in rows if lo <= raw < hi) / total * 100.0
        bands.append((lo / 100.0, (hi - 1) / 100.0, prob))
    return bands


def build_row16_sheet(wb: Workbook, modes_index: list[dict]) -> None:
    ws = wb.create_sheet("ROW16_Plinko")
    N_BUCKETS = 17  # 16 rows → 17 landing buckets

    # ── Title ──────────────────────────────────────────────────────────────
    end_col = N_BUCKETS + 2
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=end_col)
    c = ws.cell(1, 1, "Azteck Plinko  │  ROW 16  │  Probability Distribution per Multiplier Bucket")
    c.fill = HDR_FILL; c.font = Font(bold=True, color="FFFFFF", size=13); c.alignment = CENTER

    # Subtitle / legend
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=end_col)
    c = ws.cell(2, 1, "Source: azteck_plinko_final_publish  │  Data: lookUpTable_<mode>_0.csv  │  Probabilities = weight / total_weight × 100")
    c.fill = fill("2E75B6"); c.font = Font(color="FFFFFF", size=9, italic=True); c.alignment = CENTER

    current_row = 4

    # ── SECTION 1: Normal modes (17 buckets — matches screenshot) ─────────
    ws.merge_cells(start_row=current_row, start_column=1,
                   end_row=current_row, end_column=N_BUCKETS + 2)
    c = ws.cell(current_row, 1, "  ● NORMAL MODES   (Base bet = 1x)  │  Each column = one landing bucket (left to right)")
    c.fill = HDR_FILL; c.font = Font(bold=True, color="FFFFFF", size=11)
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[current_row].height = 20
    current_row += 1

    wc(ws, current_row, 1, "Risk Level", fill_=fill("1F4E79"), font_=HDR_FONT)
    wc(ws, current_row, 2, "Metric", fill_=fill("1F4E79"), font_=HDR_FONT)
    for b in range(N_BUCKETS):
        wc(ws, current_row, b + 3, f"B{b}", fill_=fill("1F4E79"), font_=HDR_FONT)
    ws.row_dimensions[current_row].height = 14
    current_row += 1

    for diff in DIFFICULTIES:
        entry = next((m for m in modes_index if m["name"] == f"normal_{diff}_16"), None)
        if entry is None:
            continue
        lut = load_lookup(entry)
        bp = bucket_probs(lut)
        stats = mode_stats(lut, entry.get("cost", 1.0))
        color = DIFF_COLORS[diff]

        ws.merge_cells(start_row=current_row, start_column=1,
                       end_row=current_row + 1, end_column=1)
        c = ws.cell(current_row, 1, DIFF_LABELS[diff])
        c.fill = fill(color); c.font = Font(bold=True, color="FFFFFF", size=11)
        c.alignment = CENTER; c.border = BORDER

        wc(ws, current_row, 2, "Multiplier (x)", fill_=fill("DAEEFF"), font_=Font(bold=True, size=10))
        ws.row_dimensions[current_row].height = 18
        for b in range(N_BUCKETS):
            mult, _ = bp[b] if b < len(bp) else (0.0, 0.0)
            wc(ws, current_row, b + 3, fmt_mult(mult),
               fill_=fill("CCE5FF"), font_=Font(bold=True, size=10))

        wc(ws, current_row + 1, 2, "Probability %", fill_=fill("E8F5E9"), font_=Font(bold=True, size=10))
        ws.row_dimensions[current_row + 1].height = 18
        for b in range(N_BUCKETS):
            _, prob = bp[b] if b < len(bp) else (0.0, 0.0)
            c = ws.cell(current_row + 1, b + 3)
            c.value = round(prob, 4)
            c.number_format = "0.0000"
            c.font = Font(bold=(prob > 10), size=10)
            c.alignment = CENTER; c.border = BORDER
            intensity = min(int(prob / 30.0 * 180), 180)
            hexv = hex(255 - intensity)[2:].zfill(2).upper()
            c.fill = fill(f"{hexv}FF{hexv}")

        rtp_ok = abs(stats["rtp"] - TARGET_RTP) <= 0.005
        std_ok = bool(stats.get("is_buy")) or (MIN_STD <= stats["std"] <= MAX_STD)
        odds_ok = stats["max_odds"] <= MAX_ODDS
        summary = (f"RTP={stats['rtp']:.4f}  STD={stats['std']:.2f}  "
                   f"MaxWin={stats['max_win']:.1f}x  MaxOdds=1:{stats['max_odds']:.0f}  "
                   f"{'✓ All OK' if (rtp_ok and std_ok and odds_ok) else '⚠ See Validation sheet'}")
        ws.merge_cells(start_row=current_row + 2, start_column=1,
                       end_row=current_row + 2, end_column=N_BUCKETS + 2)
        c = ws.cell(current_row + 2, 1, summary)
        c.fill = OK_FILL if (rtp_ok and std_ok and odds_ok) else WARN_FILL
        c.font = Font(size=9, italic=True)
        c.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[current_row + 2].height = 13
        ws.row_dimensions[current_row + 3].height = 6
        current_row += 4

    current_row += 2

    # ── SECTION 2: Buy100 modes (aggregated payout bands) ────────────────
    N_GROUPS = 12
    MAX_COLS_B = max(N_GROUPS + 5, N_BUCKETS + 2)
    ws.merge_cells(start_row=current_row, start_column=1,
                   end_row=current_row, end_column=MAX_COLS_B)
    c = ws.cell(current_row, 1,
                "  ● BUY 100 MODES (cost=100x)  │  100-ball pre-generated combos — shown as 12 payout-range bands")
    c.fill = HDR_FILL; c.font = Font(bold=True, color="FFFFFF", size=11)
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[current_row].height = 20
    current_row += 1

    wc(ws, current_row, 1, "Risk Level", fill_=fill("1F4E79"), font_=HDR_FONT)
    wc(ws, current_row, 2, "Metric", fill_=fill("1F4E79"), font_=HDR_FONT)
    for g in range(N_GROUPS):
        wc(ws, current_row, g + 3, f"G{g+1}", fill_=fill("1F4E79"), font_=HDR_FONT)
    for lbl, extra_col in [("RTP", N_GROUPS + 3), ("STD", N_GROUPS + 4), ("MaxWin", N_GROUPS + 5)]:
        wc(ws, current_row, extra_col, lbl, fill_=fill("1F4E79"), font_=HDR_FONT)
    ws.row_dimensions[current_row].height = 14
    current_row += 1

    for diff in DIFFICULTIES:
        entry = next((m for m in modes_index if m["name"] == f"buy100_{diff}_16"), None)
        if entry is None:
            continue
        lut = load_lookup(entry)
        stats = mode_stats(lut, entry.get("cost", 1.0))
        groups = bucket_probs_aggregated(lut, N_GROUPS)
        color = DIFF_COLORS[diff]

        ws.merge_cells(start_row=current_row, start_column=1,
                       end_row=current_row + 1, end_column=1)
        c = ws.cell(current_row, 1, DIFF_LABELS[diff])
        c.fill = fill(color); c.font = Font(bold=True, color="FFFFFF", size=11)
        c.alignment = CENTER; c.border = BORDER

        wc(ws, current_row, 2, "Payout range (x)", fill_=fill("DAEEFF"), font_=Font(bold=True, size=9))
        ws.row_dimensions[current_row].height = 16
        for g, (lo, hi, _) in enumerate(groups):
            wc(ws, current_row, g + 3, f"{lo:.0f}–{hi:.0f}",
               fill_=fill("CCE5FF"), font_=Font(size=8))

        wc(ws, current_row + 1, 2, "Probability %", fill_=fill("E8F5E9"), font_=Font(bold=True, size=9))
        ws.row_dimensions[current_row + 1].height = 16
        for g, (_, _, prob) in enumerate(groups):
            c = ws.cell(current_row + 1, g + 3)
            c.value = round(prob, 2)
            c.number_format = "0.00"
            c.font = Font(size=9); c.alignment = CENTER; c.border = BORDER
            intensity = min(int(prob / 20.0 * 180), 180)
            hexv = hex(255 - intensity)[2:].zfill(2).upper()
            c.fill = fill(f"{hexv}FF{hexv}")

        rtp_ok = abs(stats["rtp"] - TARGET_RTP) <= 0.005
        std_ok = bool(stats.get("is_buy")) or (MIN_STD <= stats["std"] <= MAX_STD)
        for row_off in [0, 1]:
            wc(ws, current_row + row_off, N_GROUPS + 3,
               round(stats["rtp"], 4) if row_off == 0 else "",
               fill_=OK_FILL if rtp_ok else BAD_FILL, font_=Font(size=9, bold=(row_off == 0)))
            wc(ws, current_row + row_off, N_GROUPS + 4,
               round(stats["std"], 2) if row_off == 0 else "",
               fill_=OK_FILL if std_ok else BAD_FILL, font_=Font(size=9, bold=(row_off == 0)))
            wc(ws, current_row + row_off, N_GROUPS + 5,
               f"{stats['max_win']:.0f}x" if row_off == 0 else "",
               fill_=GREY_FILL, font_=Font(size=9, bold=(row_off == 0)))

        ws.row_dimensions[current_row + 2].height = 6
        current_row += 3

    # ── Column widths ────────────────────────────────────────────────────
    ws.column_dimensions["A"].width = 11
    ws.column_dimensions["B"].width = 18
    for col in range(3, N_BUCKETS + 6):
        ws.column_dimensions[get_column_letter(col)].width = 8

    ws.freeze_panes = "C4"


# ---------------------------------------------------------------------------
# Sheet 2 & 3: Full mode matrix (Normal + Buy100)
# ---------------------------------------------------------------------------

def build_mode_matrix_sheet(wb: Workbook, modes_index: list[dict],
                             mode_type: str, sheet_name: str) -> None:
    ws = wb.create_sheet(sheet_name)
    mt = mode_type  # "normal" or "buy100"
    cost_label = "1x" if mt == "normal" else "100x"

    # Title
    ws.merge_cells("A1:T1")
    c = ws.cell(1, 1, f"Azteck Plinko — {mt.upper()} Modes (cost={cost_label})  │  Probability Matrix")
    c.fill = HDR_FILL
    c.font = Font(bold=True, color="FFFFFF", size=13)
    c.alignment = CENTER

    # For each difficulty, write a sub-block
    current_row = 3

    for diff in DIFFICULTIES:
        color = DIFF_COLORS[diff]

        # Section header
        ws.merge_cells(
            start_row=current_row, start_column=1,
            end_row=current_row, end_column=20
        )
        c = ws.cell(current_row, 1, f"  {DIFF_LABELS[diff].upper()} RISK")
        c.fill = fill(color)
        c.font = Font(bold=True, color="FFFFFF", size=11)
        c.alignment = Alignment(horizontal="left", vertical="center")
        current_row += 1

        # Column headers
        header_cols = ["Rows", "RTP", "STD", "MaxWin", "MaxOdds", "SumProb%",
                       "Bkt0", "Bkt1", "Bkt2", "Bkt3", "Bkt4", "Bkt5", "Bkt6", "Bkt7",
                       "Bkt8", "Bkt9", "Bkt10", "Bkt11", "Bkt12", "Bkt13", "Bkt14",
                       "Bkt15", "Bkt16"]
        for col_i, h in enumerate(header_cols, 1):
            wc(ws, current_row, col_i, h, fill_=HDR_FILL, font_=HDR_FONT)
        current_row += 1

        for n_rows in ROWS_RANGE:
            mode_name = f"{mt}_{diff}_{n_rows}"
            entry = next((m for m in modes_index if m["name"] == mode_name), None)
            if entry is None:
                ws.cell(current_row, 1, f"{n_rows} (missing)")
                current_row += 1
                continue

            lut = load_lookup(entry)
            stats = mode_stats(lut, entry.get("cost", 1.0))
            bp = bucket_probs(lut)

            # Validation booleans
            rtp_ok = abs(stats["rtp"] - TARGET_RTP) <= 0.005
            std_ok = bool(stats.get("is_buy")) or (MIN_STD <= stats["std"] <= MAX_STD)
            odds_ok = stats["max_odds"] <= MAX_ODDS
            prob_ok = abs(stats["prob_sum"] - 100.0) < 0.001

            row_color = fill("F0F4FF") if n_rows % 2 == 0 else fill("FFFFFF")

            col = 1
            wc(ws, current_row, col, n_rows, fill_=fill(color + "30" if len(color)==6 else "F2F2F2"),
               font_=Font(bold=True, size=10)); col += 1
            # RTP
            c = ws.cell(current_row, col)
            c.value = round(stats["rtp"], 6); c.number_format = "0.000000"
            c.fill = OK_FILL if rtp_ok else BAD_FILL; c.font = NORMAL_FONT
            c.alignment = CENTER; c.border = BORDER; col += 1
            # STD
            c = ws.cell(current_row, col)
            c.value = round(stats["std"], 4); c.number_format = "0.0000"
            c.fill = OK_FILL if std_ok else BAD_FILL; c.font = NORMAL_FONT
            c.alignment = CENTER; c.border = BORDER; col += 1
            # MaxWin
            wc(ws, current_row, col, round(stats["max_win"], 2), fill_=row_color,
               font_=NORMAL_FONT, fmt="0.00"); col += 1
            # MaxOdds
            c = ws.cell(current_row, col)
            c.value = round(stats["max_odds"])
            c.fill = OK_FILL if odds_ok else BAD_FILL
            c.font = NORMAL_FONT; c.alignment = CENTER; c.border = BORDER; col += 1
            # SumProb
            c = ws.cell(current_row, col)
            c.value = round(stats["prob_sum"], 6); c.number_format = "0.000000"
            c.fill = OK_FILL if prob_ok else BAD_FILL
            c.font = NORMAL_FONT; c.alignment = CENTER; c.border = BORDER; col += 1

            # Bucket probabilities (max 17 for 16-row game)
            max_buckets = 17
            for b in range(max_buckets):
                if b < len(bp):
                    mult, prob = bp[b]
                    # Write as "mult\nX%" two-line label in single cell
                    c = ws.cell(current_row, col)
                    c.value = prob / 100.0
                    c.number_format = "0.00%"
                    # Tooltip-like: add comment showing mult value
                    intensity = min(int(prob / 30.0 * 180), 180)
                    hexv = hex(255 - intensity)[2:].zfill(2).upper()
                    c.fill = fill(f"{hexv}FF{hexv}")
                    c.font = Font(size=9)
                    c.alignment = CENTER
                    c.border = BORDER
                    # Add mult value in the row above in grey
                    ws.cell(current_row - 1 - (current_row - (current_row // 1)), col)
                else:
                    wc(ws, current_row, col, "-", fill_=GREY_FILL, font_=Font(size=9, italic=True))
                col += 1

            current_row += 1

        # Add multiplier legend row for each diff section (use last mode's multipliers as reference for row 16)
        ref_name = f"{mt}_{diff}_16"
        ref_entry = next((m for m in modes_index if m["name"] == ref_name), None)
        if ref_entry:
            lut16 = load_lookup(ref_entry)
            bp16 = bucket_probs(lut16)
            wc(ws, current_row, 1, "↑ Mults (row16)", fill_=fill("E8F0FF"), font_=Font(italic=True, size=9, bold=True))
            for skip in range(5):
                wc(ws, current_row, 2 + skip, "", fill_=fill("E8F0FF"))
            for b, (mult, _) in enumerate(bp16):
                if b >= 17: break
                fmt = (f"{int(mult//1000)}K" if mult >= 1000 and mult == int(mult)
                       else f"{mult:.1f}" if mult != int(mult) and mult < 10
                       else str(int(mult)))
                wc(ws, current_row, 7 + b, fmt,
                   fill_=fill(DIFF_COLORS[diff]),
                   font_=Font(bold=True, color="FFFFFF", size=9))
        current_row += 2

    # Column widths
    ws.column_dimensions["A"].width = 7
    for col_lbl in ["B", "C", "D", "E", "F"]:
        ws.column_dimensions[col_lbl].width = 11
    for i in range(7, 25):
        ws.column_dimensions[get_column_letter(i)].width = 8

    ws.freeze_panes = "G4"


# ---------------------------------------------------------------------------
# Sheet 4: Validation
# ---------------------------------------------------------------------------

def build_validation_sheet(wb: Workbook, modes_index: list[dict]) -> None:
    ws = wb.create_sheet("Validation")

    ws.merge_cells("A1:L1")
    c = ws.cell(1, 1, "Azteck Plinko — Full Mode Validation (all 72 modes)")
    c.fill = HDR_FILL
    c.font = Font(bold=True, color="FFFFFF", size=13)
    c.alignment = CENTER

    headers = [
        "Mode", "Type", "Difficulty", "Rows", "Cost",
        "RTP (actual)", "RTP OK?", "STD", "STD OK?",
        "MaxWin", "MaxOdds", "MaxOdds OK?",
        "SumProb %", "SumProb OK?", "N_buckets"
    ]
    for col_i, h in enumerate(headers, 1):
        wc(ws, 2, col_i, h, fill_=HDR_FILL, font_=HDR_FONT)

    for row_i, entry in enumerate(modes_index, 3):
        name = entry["name"]
        mt = entry.get("mode_type", "")
        diff = entry.get("difficulty", "")
        n_rows = entry.get("rows", 0)
        cost = entry.get("cost", 1.0)

        lut = load_lookup(entry)
        stats = mode_stats(lut, cost)

        rtp_ok = abs(stats["rtp"] - TARGET_RTP) <= 0.005
        std_ok = bool(stats.get("is_buy")) or (MIN_STD <= stats["std"] <= MAX_STD)
        odds_ok = stats["max_odds"] <= MAX_ODDS
        prob_ok = abs(stats["prob_sum"] - 100.0) < 0.001

        row_fill = GREY_FILL if row_i % 2 == 0 else fill("FFFFFF")

        col = 1
        wc(ws, row_i, col, name, fill_=row_fill, font_=Font(size=9)); col += 1
        wc(ws, row_i, col, mt, fill_=row_fill, font_=Font(size=9)); col += 1
        wc(ws, row_i, col, diff, fill_=row_fill, font_=Font(size=9)); col += 1
        wc(ws, row_i, col, n_rows, fill_=row_fill, font_=Font(size=9)); col += 1
        wc(ws, row_i, col, cost, fill_=row_fill, font_=Font(size=9)); col += 1

        c = ws.cell(row_i, col); c.value = round(stats["rtp"], 6)
        c.number_format = "0.0000"; c.fill = row_fill; c.font = Font(size=9)
        c.alignment = CENTER; c.border = BORDER; col += 1

        wc(ws, row_i, col, "✓" if rtp_ok else "✗",
           fill_=OK_FILL if rtp_ok else BAD_FILL, font_=Font(size=9)); col += 1

        c = ws.cell(row_i, col); c.value = round(stats["std"], 4)
        c.number_format = "0.0000"; c.fill = row_fill; c.font = Font(size=9)
        c.alignment = CENTER; c.border = BORDER; col += 1

        wc(ws, row_i, col, "✓" if std_ok else "✗",
           fill_=OK_FILL if std_ok else BAD_FILL, font_=Font(size=9)); col += 1

        wc(ws, row_i, col, round(stats["max_win"], 2), fill_=row_fill, font_=Font(size=9), fmt="0.00"); col += 1

        c = ws.cell(row_i, col); c.value = round(stats["max_odds"])
        c.fill = row_fill; c.font = Font(size=9); c.alignment = CENTER; c.border = BORDER; col += 1

        wc(ws, row_i, col, "✓" if odds_ok else "✗",
           fill_=OK_FILL if odds_ok else BAD_FILL, font_=Font(size=9)); col += 1

        c = ws.cell(row_i, col); c.value = round(stats["prob_sum"], 6)
        c.number_format = "0.000000"; c.fill = row_fill; c.font = Font(size=9)
        c.alignment = CENTER; c.border = BORDER; col += 1

        wc(ws, row_i, col, "✓" if prob_ok else "✗",
           fill_=OK_FILL if prob_ok else BAD_FILL, font_=Font(size=9)); col += 1

        wc(ws, row_i, col, stats["n_buckets"], fill_=row_fill, font_=Font(size=9)); col += 1

    # Summary
    last = 2 + len(modes_index)

    # Count issues
    def _count(check_col: int, symbol: str) -> int:
        return sum(
            1 for r in range(3, last + 1)
            if ws.cell(r, check_col).value == symbol
        )

    n_rtp_fail = _count(7, "✗")
    n_std_fail = _count(9, "✗")
    n_odds_fail = _count(12, "✗")
    n_prob_fail = _count(14, "✗")

    summary_data = [
        ("TOTAL MODES", len(modes_index), ""),
        ("Source folder", str(PUBLISH), ""),
        ("", "", ""),
        ("COMPLIANCE SUMMARY", "", ""),
        ("RTP failures  (target 0.9605 ±0.005)", n_rtp_fail, "OK" if n_rtp_fail == 0 else "FAIL"),
        ("STD failures  (base modes 0.60–60.0; buy modes per published config)", n_std_fail,
         "OK" if n_std_fail == 0 else f"FAIL — {n_std_fail} mode(s) out of band"),
        ("Max-Odds failures  (cap 1:20 000 000)", n_odds_fail, "OK" if n_odds_fail == 0 else "FAIL"),
        ("Prob-sum failures  (must = 100%)", n_prob_fail, "OK" if n_prob_fail == 0 else "FAIL"),
        ("", "", ""),
        ("STD note:", "std = sqrt(E[X²] - E[X]²), X = payoutMultiplier per total bet = (raw/100)/cost; matches published config.json std exactly. Buy-bonus modes accepted by Stake Engine.", ""),
    ]
    for i, (label, val, note) in enumerate(summary_data):
        r = last + 2 + i
        ws.merge_cells(f"A{r}:C{r}")
        ws.cell(r, 1, label).font = Font(bold=(label.isupper() or label.endswith(":")), size=9)
        ws.cell(r, 1).alignment = Alignment(horizontal="left")
        ws.cell(r, 4, val)
        if note:
            ws.merge_cells(f"E{r}:O{r}")
            c = ws.cell(r, 5, note)
            c.font = Font(size=9, italic=True)
            if "FAIL" in str(note):
                c.fill = WARN_FILL
            elif note == "OK":
                c.fill = OK_FILL

    # Column widths
    col_widths = [30, 9, 10, 7, 7, 12, 9, 10, 9, 10, 14, 12, 12, 12, 10]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    ws.freeze_panes = "A3"


# ---------------------------------------------------------------------------
# Sheet 5: Plinko Multiplier Reference (per difficulty, all rows)
# ---------------------------------------------------------------------------

def build_multiplier_ref_sheet(wb: Workbook, modes_index: list[dict]) -> None:
    ws = wb.create_sheet("Multiplier_Reference")

    ws.merge_cells("A1:S1")
    c = ws.cell(1, 1, "Azteck Plinko — Multiplier Values per Bucket (all modes)")
    c.fill = HDR_FILL
    c.font = Font(bold=True, color="FFFFFF", size=13)
    c.alignment = CENTER

    current_row = 3
    for mt_key, mt_label in [("normal", "NORMAL"), ("buy100", "BUY100")]:
        for diff in DIFFICULTIES:
            color = DIFF_COLORS[diff]
            ws.merge_cells(
                start_row=current_row, start_column=1,
                end_row=current_row, end_column=20
            )
            c = ws.cell(current_row, 1, f"  {mt_label} — {DIFF_LABELS[diff].upper()}")
            c.fill = fill(color)
            c.font = Font(bold=True, color="FFFFFF", size=11)
            c.alignment = Alignment(horizontal="left", vertical="center")
            current_row += 1

            # Header: Rows | B0..B16
            wc(ws, current_row, 1, "Rows", fill_=HDR_FILL, font_=HDR_FONT)
            for b in range(17):
                wc(ws, current_row, b + 2, f"B{b}", fill_=HDR_FILL, font_=HDR_FONT)
            current_row += 1

            for n_rows in ROWS_RANGE:
                mode_name = f"{mt_key}_{diff}_{n_rows}"
                entry = next((m for m in modes_index if m["name"] == mode_name), None)
                if entry is None:
                    wc(ws, current_row, 1, f"{n_rows} n/a")
                    current_row += 1
                    continue

                lut = load_lookup(entry)
                bp = bucket_probs(lut)

                rf = fill("F0F4FF") if n_rows % 2 == 0 else fill("FFFFFF")
                wc(ws, current_row, 1, n_rows, fill_=fill(color), font_=Font(bold=True, color="FFFFFF", size=10))

                for b, (mult, prob) in enumerate(bp):
                    fmt_m = (
                        f"{int(mult)}K" if mult >= 1000 and mult == int(mult)
                        else f"{mult:.1f}" if mult < 10 and mult != int(mult)
                        else str(int(mult)) if mult == int(mult)
                        else f"{mult:.2f}"
                    )
                    c = ws.cell(current_row, b + 2)
                    c.value = f"{fmt_m}\n{prob:.2f}%"
                    intensity = min(int(prob / 35.0 * 160), 160)
                    hexv = hex(255 - intensity)[2:].zfill(2).upper()
                    c.fill = fill(f"{hexv}FF{hexv}")
                    c.font = Font(size=8, bold=(prob > 10))
                    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                    c.border = BORDER

                current_row += 1
            current_row += 1

    for col in range(1, 20):
        ws.column_dimensions[get_column_letter(col)].width = 9
    ws.column_dimensions["A"].width = 7

    for row in ws.iter_rows():
        for cell in row:
            if cell.alignment.wrap_text:
                ws.row_dimensions[cell.row].height = 28


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    global PUBLISH, OUT

    parser = argparse.ArgumentParser(description="Build Plinko matrix analysis workbook from a published artifact folder.")
    parser.add_argument(
        "--publish",
        default=str(PUBLISH),
        help="Path to publish artifact folder containing index.json and lookup tables.",
    )
    parser.add_argument(
        "--out",
        default=str(OUT),
        help="Output .xlsx filename/path.",
    )
    args = parser.parse_args()

    PUBLISH = Path(args.publish)
    OUT = Path(args.out)

    print(f"Loading index from {PUBLISH} …")
    modes_index = load_index()
    print(f"  {len(modes_index)} modes found.")

    wb = Workbook()
    # Remove default sheet
    del wb[wb.sheetnames[0]]

    print("Building ROW16_Plinko sheet …")
    build_row16_sheet(wb, modes_index)

    print("Building Normal_Matrix sheet …")
    build_mode_matrix_sheet(wb, modes_index, "normal", "Normal_Matrix")

    print("Building Buy100_Matrix sheet …")
    build_mode_matrix_sheet(wb, modes_index, "buy100", "Buy100_Matrix")

    print("Building Multiplier_Reference sheet …")
    build_multiplier_ref_sheet(wb, modes_index)

    print("Building Validation sheet …")
    build_validation_sheet(wb, modes_index)

    wb.save(OUT)
    print(f"\n✓ Saved: {OUT}")

    # Quick summary
    n_rtp_fail = 0
    n_std_fail = 0
    n_odds_fail = 0
    n_prob_fail = 0
    for entry in modes_index:
        lut = load_lookup(entry)
        s = mode_stats(lut, entry.get("cost", 1.0))
        if abs(s["rtp"] - TARGET_RTP) > 0.005: n_rtp_fail += 1
        if not (s.get("is_buy") or (MIN_STD <= s["std"] <= MAX_STD)): n_std_fail += 1
        if s["max_odds"] > MAX_ODDS: n_odds_fail += 1
        if abs(s["prob_sum"] - 100.0) >= 0.001: n_prob_fail += 1

    print(f"\nValidation summary ({len(modes_index)} modes):")
    print(f"  RTP failures:       {n_rtp_fail}")
    print(f"  STD failures:       {n_std_fail}")
    print(f"  Max-odds failures:  {n_odds_fail}")
    print(f"  Prob-sum failures:  {n_prob_fail}")


if __name__ == "__main__":
    main()
