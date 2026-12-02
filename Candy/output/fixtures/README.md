# M1 first playable data — `m1-rc1` (client review only)

**Play without setup:** open [play_m1.html](play_m1.html) in a browser, choose the local [m1_expected.jsonl](m1_expected.jsonl) when prompted, select a case and press **Try recorded swipe**, then **Next**. Previous rewinds playback without charging another bet. No network, wallet, live server or installation is required. This plays the recorded input, not arbitrary swaps. A client with its own renderer can consume the JSONL records directly.

**For the client developer:** [m1.jsonl](m1.jsonl) contains one request per line; match the same `id` in [m1_expected.jsonl](m1_expected.jsonl). Each stake is a separate replay of the same deal. Coordinates `xy` are zero-based `[column,row]`, top-left `[0,0]`. All boards are **rows** top to bottom, columns left to right. `R O Y G B P` mean red, orange, yellow, green, blue, purple; `O*2` is an orange candy carrying ×2; `.` is an empty space between falling and refilling.

| Fixture stem | Seed | Swipe `[column,row]` | Cleared candies by step | Debit at min / max B | Gross award at min / max B |
|---|---:|---|---|---|---|
| M1-reject | 18 | [0,0] → [1,0] | none (different colours; creates no match) | 0 / 0 | 0 / 0 KRW |
| M1-zero | 18 | [3,0] → [3,1] | 3 | 200 / 200,000 | 0 / 0 KRW |
| M1-opening | 65 | [3,1] → [4,1] | 6 | 200 / 200,000 | 10 / 10,000 KRW |
| M1-refill2 | 42 | [0,2] → [0,3] | 3, 3, 3 | 200 / 200,000 | 50 / 50,000 KRW |

`M1-reject` and `M1-zero` intentionally start on the same board. The former changes nothing; the latter charges the wager even though it pays nothing. The two positive awards are **gross, below cost**. In the opening case there are two disjoint triples immediately after swapping; no further match is needed. In the last case the orange ×2 enters at `[0,1]` on refill **2**, is still worth **zero collected** then, and is credited exactly once on clear **3**.

### Playback contract

1. Load the seven [fixed four-direction reel strings](../../configs/p1_strips/p1_four_direction_v1.json). The **only fixture overlay**, shared by all cases, marks zero-based reel 0, stop 2040 with ×2. It does not change the colour. This is a deterministic test marker, not a production spawn rate. No special, shuffle, magic, meter advance, Ice or free move occurs; `feature_state_throughout` is invariant across all frames.
2. The seed addresses raw draw `(round=0, attempt=0)` with the existing [P1 RNG](../../src/p1_engine.py). For column `c`, `stop = mix(mix(mix(mix(seed) XOR round) XOR (attempt << 20)) XOR c) mod reel_length` where `mix` is SplitMix64 including its leading golden-ratio increment (unsigned 64-bit). Row `r` is `(stop+r) mod length`. Initial cursors are included for language-independent debugging; no redraw occurs on these four paths. All have a legal offer. Seeds/stops are QA-only, not an instruction to expose hidden information in production.
3. Use `initial_board`, `swap_xy`, `accepted`, `after_swap`. Rejection leaves cursors/board unchanged; otherwise debit `B` exactly once. For each `steps` entry show `before`, remove `cleared_xy`, then show `after_fall` with empty cells. Read `refills` (destination, strip position, piece) and show `after_refill` before the next scan. Each new column stop is `(old_stop - holes) mod length`. `final_board` and `final_stops` are explicit, even on rejection. Steps only contain disjoint exact triples; these vectors cannot test a 4/5/shape/special implementation.
4. Count `floor(unique broken / 3)` separately per step. `C` is running chains; `collected_sum` starts at zero; `M` is the sum or 1 if empty. For a paid Standard root the test settlement is `floor(min(B × 49999.95, B × max(0, C × M − 1) / 20))` in whole KRW. The last case pays `(3 × 2 − 1)/20 = 0.25 B`, **not** a multiplier on the second refill itself. The JSON contains integer hundredths before clipping, gross after clipping/rounding, debit, and net. No example reaches the cap.

### Verify

From the repository root, compare all inputs, expected boards and the [content manifest](m1_manifest.json) to a fresh regeneration (read-only by default):

```powershell
.\.venv\Scripts\python.exe Candy\src\m1_fixtures.py
```

Independent check, **standard library only** (Python 3.10+; no NumPy, Numba or engine imports):

```powershell
python -m unittest discover -s Candy\tests -p test_m1_fixtures.py -v
```

The [generator](../../src/m1_fixtures.py) reuses the P1 mechanics; tested environment Python 3.13.14, NumPy 2.4.6, Numba 0.68.1. Use `--write` only when intentionally regenerating artifacts, not to silence a failed check. The [independent checker](../../tests/test_m1_fixtures.py) reconstructs the deals, swaps, matches, falls, strip refills, collection and settlement from the exported inputs and compares the stored boards and amounts. Neither test runs the client's server or certifies v59.

### Gate

[Matrix](../catalog/coverage_matrix.csv) · [Recommended rulings and decision record](../catalog/candy_swipe_rag_packet.md). Review only as requested. Return `version`, `id`, first differing step/field and expected vs actual. M1 closure needs written agreement on outstanding rulings/precision and any reference departures, client reproduction and an authorized tagged source revision. The manifest identifies candidate content, not a signed Git tag. The historical strip RTP reports are unmodified; no feature-inclusive RTP is claimed here.
