"""Candy Swipe P1 engine: plain-line swipe/cascade on 7x7 column strips.

Reduced rule subset (P1 development slice, not the full game):
  * 6 colours, 7x7 board, board[c, r] with column c and row r (row 0 = top).
  * Column c shows strip[c][(stop_c + r) % L_c]; a fresh independent stop per
    column is drawn for each paid round (persistent boards are not modelled).
  * The starting board may already contain lines ("waiting matches").
  * Legal swap: two orthogonally adjacent cells of different colours such that,
    after swapping, at least one moved cell lies in a run of >= 3.
  * Boards with no legal swap are never offered: the stops are redrawn and the
    redraw count is reported (documented conditioning).
  * Every step clears the union of all horizontal/vertical runs >= 3 that are on
    the board (waiting matches break together with the swap's line in step 1).
    Plain lines only: a 4- or 5-run clears its own cells (no shape clears).
  * n_t = unique cleared cells, c_t = floor(n_t / 3), C = sum_t c_t.
  * Survivors fall; each column refills from the strip above its stop
    (stop -= removed), exactly like the Math SDK tumble_board.
  * Matches are checked only after fall + refill; only the cap ends a cascade.
  * Award per B = max(0, C - 1) / 20, held as integer hundredths 5 * (C - 1),
    capped at 4,999,995 hundredths (49,999.95 B).

Policies (all evaluated on the same board, so every comparison is paired):
  visible-information policies
    RANDOM   uniform over legal swaps (RANDOM_MEAN is its exact conditional mean)
    G_MAX    strongest visible first step: max n_1 (equivalently c_1 then n_1)
    G_MIN    weakest visible first step:   min n_1
    L_MAX    strongest visible look-ahead: refills treated as unknown blanks,
             max (C_vis, n_vis)
    L_MIN    weakest visible look-ahead:   min (C_vis, n_vis)
  hidden-information benchmarks (not player policies; strips must stay secret)
    O_MAX    best actual outcome over legal swaps
    O_MIN    worst actual outcome over legal swaps
  Ties always go to the first swap in canonical order (see SWAPS).
"""

import numpy as np
from numba import njit, prange

N = 7
N_COLOURS = 6
BLANK = -1
CAP_HUNDREDTHS = 4_999_995
CAP_CHAINS_MINUS_ONE = CAP_HUNDREDTHS // 5

POLICIES = ("RANDOM", "G_MAX", "G_MIN", "L_MAX", "L_MIN", "O_MAX", "O_MIN")
VISIBLE_POLICIES = ("RANDOM_MEAN", "G_MAX", "G_MIN", "L_MAX", "L_MIN")
P_RANDOM, P_GMAX, P_GMIN, P_LMAX, P_LMIN, P_OMAX, P_OMIN = range(7)


def canonical_swaps():
    """Canonical order: row-major by first cell; horizontal before vertical."""
    out = []
    for r in range(N):
        for c in range(N):
            if c < N - 1:
                out.append((c, r, c + 1, r))
            if r < N - 1:
                out.append((c, r, c, r + 1))
    return np.array(out, dtype=np.int64)


SWAPS = canonical_swaps()

_GOLDEN = np.uint64(0x9E3779B97F4A7C15)
_M1 = np.uint64(0xBF58476D1CE4E5B9)
_M2 = np.uint64(0x94D049BB133111EB)


@njit(cache=True, inline="always")
def splitmix64(x):
    z = x + _GOLDEN
    z = (z ^ (z >> np.uint64(30))) * _M1
    z = (z ^ (z >> np.uint64(27))) * _M2
    return z ^ (z >> np.uint64(31))


@njit(cache=True, inline="always")
def rng_key(seed, rnd, attempt, slot):
    h = splitmix64(np.uint64(seed))
    h = splitmix64(h ^ np.uint64(rnd))
    h = splitmix64(h ^ (np.uint64(attempt) << np.uint64(20)))
    return splitmix64(h ^ np.uint64(slot))


@njit(cache=True)
def find_matches(board, mark):
    """Mark every cell in a horizontal or vertical run >= 3; return the count."""
    for c in range(N):
        for r in range(N):
            mark[c, r] = False
    for r in range(N):
        c = 0
        while c < N:
            x = board[c, r]
            e = c + 1
            while e < N and board[e, r] == x:
                e += 1
            if x >= 0 and e - c >= 3:
                for k in range(c, e):
                    mark[k, r] = True
            c = e
    for c in range(N):
        r = 0
        while r < N:
            x = board[c, r]
            e = r + 1
            while e < N and board[c, e] == x:
                e += 1
            if x >= 0 and e - r >= 3:
                for k in range(r, e):
                    mark[c, k] = True
            r = e
    n = 0
    for c in range(N):
        for r in range(N):
            if mark[c, r]:
                n += 1
    return n


@njit(cache=True)
def collapse(board, mark, strips, lens, stops, blank_refill):
    """Remove marked cells, let survivors fall and refill from the strip above."""
    for c in range(N):
        w = N - 1
        for r in range(N - 1, -1, -1):
            if not mark[c, r]:
                board[c, w] = board[c, r]
                w -= 1
        e = w + 1
        if e > 0:
            if blank_refill:
                for i in range(e):
                    board[c, i] = BLANK
            else:
                L = lens[c]
                s = (stops[c] - e) % L
                stops[c] = s
                for i in range(e):
                    board[c, i] = strips[c, (s + i) % L]


@njit(cache=True)
def resolve(board, mark, strips, lens, stops, blank_refill, max_steps):
    """Run the cascade to completion. Returns (C, steps, pieces, flag).

    flag = 1 when the cap ended the round, 2 when max_steps was exceeded.
    """
    C = 0
    steps = 0
    pieces = 0
    while True:
        n = find_matches(board, mark)
        if n == 0:
            return C, steps, pieces, 0
        C += n // 3
        steps += 1
        pieces += n
        if C - 1 >= CAP_CHAINS_MINUS_ONE:
            return C, steps, pieces, 1
        if steps >= max_steps:
            return C, steps, pieces, 2
        collapse(board, mark, strips, lens, stops, blank_refill)


@njit(cache=True, inline="always")
def in_line(board, c, r):
    x = board[c, r]
    if x < 0:
        return False
    cnt = 1
    k = c - 1
    while k >= 0 and board[k, r] == x:
        cnt += 1
        k -= 1
    k = c + 1
    while k < N and board[k, r] == x:
        cnt += 1
        k += 1
    if cnt >= 3:
        return True
    cnt = 1
    k = r - 1
    while k >= 0 and board[c, k] == x:
        cnt += 1
        k -= 1
    k = r + 1
    while k < N and board[c, k] == x:
        cnt += 1
        k += 1
    return cnt >= 3


@njit(cache=True, inline="always")
def apply_swap(board, sw):
    c1, r1, c2, r2 = sw[0], sw[1], sw[2], sw[3]
    t = board[c1, r1]
    board[c1, r1] = board[c2, r2]
    board[c2, r2] = t


@njit(cache=True)
def is_legal(board, sw):
    c1, r1, c2, r2 = sw[0], sw[1], sw[2], sw[3]
    if board[c1, r1] == board[c2, r2]:
        return False
    apply_swap(board, sw)
    ok = in_line(board, c1, r1) or in_line(board, c2, r2)
    apply_swap(board, sw)
    return ok


@njit(cache=True)
def draw_board(strips, lens, set_cum, seed, rnd, attempt, board, stops):
    """Choose a strip set (weighted) and independent uniform stops.

    The set is fixed per round (attempt-independent key), so redraws for a
    board without a legal swap stay inside the chosen set and the set weights
    are exactly the per-round set probabilities.
    """
    n_sets = set_cum.shape[0]
    k = 0
    if n_sets > 1:
        u = rng_key(seed, rnd, 0, 99) % np.uint64(set_cum[n_sets - 1])
        while np.uint64(set_cum[k]) <= u:
            k += 1
    for c in range(N):
        L = lens[k, c]
        s = np.int64(rng_key(seed, rnd, attempt, c) % np.uint64(L))
        stops[c] = s
        for r in range(N):
            board[c, r] = strips[k, c, (s + r) % L]
    return k


@njit(cache=True)
def evaluate_round(board0, stops0, strips_k, lens_k, swaps, max_steps,
                   legal, n1, cvis, nvis, cact, steps_act, flag_act,
                   b, mark, st):
    """Evaluate every legal swap of one board. Returns the number of legal swaps."""
    nl = 0
    for s in range(swaps.shape[0]):
        sw = swaps[s]
        if not is_legal(board0, sw):
            continue
        legal[nl] = s
        b[:, :] = board0
        apply_swap(b, sw)
        n1[nl] = find_matches(b, mark)
        cv, _, pv, _ = resolve(b, mark, strips_k, lens_k, st, True, max_steps)
        cvis[nl] = cv
        nvis[nl] = pv
        b[:, :] = board0
        apply_swap(b, sw)
        st[:] = stops0
        ca, sa, _, fa = resolve(b, mark, strips_k, lens_k, st, False, max_steps)
        cact[nl] = ca
        steps_act[nl] = sa
        flag_act[nl] = fa
        nl += 1
    return nl


@njit(cache=True, inline="always")
def payout_hundredths(C):
    if C <= 1:
        return 0
    v = 5 * (C - 1)
    return v if v < CAP_HUNDREDTHS else CAP_HUNDREDTHS


@njit(cache=True)
def select(nl, key1, key2, maximise):
    best = 0
    for i in range(1, nl):
        if maximise:
            if key1[i] > key1[best] or (key1[i] == key1[best] and key2[i] > key2[best]):
                best = i
        else:
            if key1[i] < key1[best] or (key1[i] == key1[best] and key2[i] < key2[best]):
                best = i
    return best


@njit(cache=True, parallel=True)
def simulate(strips, lens, set_cum, swaps, seed, start_round, n_rounds, max_steps,
             max_redraws, chunk):
    """Simulate n_rounds paired rounds.

    Returns per-round arrays:
      pay[n, 7]      payout hundredths in POLICIES order
      rmean[n]       exact mean payout hundredths of RANDOM given the board
      cpol[n, 7]     total chains C for each policy
      steps[n, 7]    cascade steps for each policy
      info[n, 5]     strip set, legal swaps, waiting-match cells, redraws,
                     worst flag over legal swaps (1 cap, 2 runaway, 3 no legal)
    """
    pay = np.zeros((n_rounds, 7), dtype=np.int64)
    rmean = np.zeros(n_rounds, dtype=np.float64)
    cpol = np.zeros((n_rounds, 7), dtype=np.int64)
    steps = np.zeros((n_rounds, 7), dtype=np.int64)
    info = np.zeros((n_rounds, 5), dtype=np.int64)
    n_swaps = swaps.shape[0]
    n_chunks = (n_rounds + chunk - 1) // chunk
    for ch in prange(n_chunks):
        board0 = np.empty((N, N), dtype=np.int64)
        b = np.empty((N, N), dtype=np.int64)
        mark = np.empty((N, N), dtype=np.bool_)
        stops0 = np.empty(N, dtype=np.int64)
        st = np.empty(N, dtype=np.int64)
        legal = np.empty(n_swaps, dtype=np.int64)
        n1 = np.empty(n_swaps, dtype=np.int64)
        cvis = np.empty(n_swaps, dtype=np.int64)
        nvis = np.empty(n_swaps, dtype=np.int64)
        cact = np.empty(n_swaps, dtype=np.int64)
        sact = np.empty(n_swaps, dtype=np.int64)
        fact = np.empty(n_swaps, dtype=np.int64)
        pick = np.empty(7, dtype=np.int64)
        lo = ch * chunk
        hi = min(n_rounds, lo + chunk)
        for i in range(lo, hi):
            rnd = start_round + i
            attempt = 0
            k = 0
            nl = 0
            while True:
                k = draw_board(strips, lens, set_cum, seed, rnd, attempt, board0, stops0)
                nl = evaluate_round(board0, stops0, strips[k], lens[k], swaps, max_steps,
                                    legal, n1, cvis, nvis, cact, sact, fact, b, mark, st)
                if nl > 0 or attempt >= max_redraws:
                    break
                attempt += 1
            info[i, 0] = k
            info[i, 1] = nl
            info[i, 2] = find_matches(board0, mark)
            info[i, 3] = attempt
            if nl == 0:
                info[i, 4] = 3
                continue
            worst = 0
            tot = 0
            for j in range(nl):
                tot += payout_hundredths(cact[j])
                if fact[j] > worst:
                    worst = fact[j]
            info[i, 4] = worst
            rmean[i] = tot / nl
            pick[P_RANDOM] = np.int64(rng_key(seed, rnd, attempt, 1000) % np.uint64(nl))
            pick[P_GMAX] = select(nl, n1, n1, True)
            pick[P_GMIN] = select(nl, n1, n1, False)
            pick[P_LMAX] = select(nl, cvis, nvis, True)
            pick[P_LMIN] = select(nl, cvis, nvis, False)
            pick[P_OMAX] = select(nl, cact, cact, True)
            pick[P_OMIN] = select(nl, cact, cact, False)
            for p in range(7):
                j = pick[p]
                cpol[i, p] = cact[j]
                steps[i, p] = sact[j]
                pay[i, p] = payout_hundredths(cact[j])
    return pay, rmean, cpol, steps, info


def pack_sets(sets, weights=None):
    """Pack a list of strip sets (each a list of 7 int sequences) for simulate()."""
    n_sets = len(sets)
    lmax = max(len(col) for s in sets for col in s)
    strips = np.zeros((n_sets, N, lmax), dtype=np.int64)
    lens = np.zeros((n_sets, N), dtype=np.int64)
    for k, s in enumerate(sets):
        assert len(s) == N
        for c, col in enumerate(s):
            col = np.asarray(col, dtype=np.int64)
            assert col.min() >= 0 and col.max() < N_COLOURS and len(col) >= N
            strips[k, c, : len(col)] = col
            lens[k, c] = len(col)
    if weights is None:
        weights = [1] * n_sets
    set_cum = np.cumsum(np.asarray(weights, dtype=np.int64))
    return strips, lens, set_cum


def run(sets, weights=None, seed=1, n_rounds=100_000, start_round=0,
        max_steps=1_000_000, max_redraws=10_000, chunk=256):
    """Simulate paired rounds for one strip configuration (list of sets + weights)."""
    strips, lens, set_cum = pack_sets(sets, weights)
    return simulate(strips, lens, set_cum, SWAPS, np.uint64(seed), start_round, n_rounds,
                    max_steps, max_redraws, chunk)
