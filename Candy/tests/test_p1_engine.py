"""Focused checks for the P1 engine and strip tools.

Run: .venv\\Scripts\\python.exe -m unittest discover -s Candy\\tests -v
"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import p1_engine as E  # noqa: E402
import p1_multicolour as M  # noqa: E402
import p1_single_strips as SINGLE  # noqa: E402
import p1_strips as S  # noqa: E402


def calm_board():
    """No equal neighbours anywhere; colour 5 is unused."""
    return np.array([[(c + 2 * r) % 5 for r in range(E.N)] for c in range(E.N)], dtype=np.int64)


class EngineMechanics(unittest.TestCase):
    def test_overlapping_lines_count_unique_cells(self):
        b = calm_board()
        for c, r in ((1, 3), (2, 3), (3, 3), (3, 1), (3, 2)):
            b[c, r] = 5
        mark = np.zeros((E.N, E.N), dtype=np.bool_)
        self.assertEqual(E.find_matches(b, mark), 5)

    def test_refill_follows_sdk_tumble(self):
        L = 10
        strips = np.tile(np.arange(L, dtype=np.int64) % 6, (E.N, 1))
        lens = np.full(E.N, L, dtype=np.int64)
        stops = np.full(E.N, 3, dtype=np.int64)
        b = np.array([[strips[c, (3 + r) % L] for r in range(E.N)] for c in range(E.N)], dtype=np.int64)
        mark = np.zeros((E.N, E.N), dtype=np.bool_)
        mark[0, 2:5] = True
        E.collapse(b, mark, strips, lens, stops, False)
        self.assertEqual(b[0].tolist(), [0, 1, 2, 3, 4, 2, 3])
        self.assertEqual(stops.tolist(), [0, 3, 3, 3, 3, 3, 3])
        self.assertEqual(b[1].tolist(), [strips[1, (3 + r) % L] for r in range(E.N)])

    def test_swap_legality(self):
        b = calm_board()
        b[0, 0], b[1, 0], b[3, 0] = 5, 5, 5
        self.assertTrue(E.is_legal(b, np.array([2, 0, 3, 0])))
        self.assertFalse(E.is_legal(b, np.array([0, 0, 1, 0])))  # same colour
        self.assertFalse(E.is_legal(b, np.array([5, 5, 6, 5])))  # creates nothing

    def test_award_and_cap(self):
        self.assertEqual(E.payout_hundredths(1), 0)
        self.assertEqual(E.payout_hundredths(2), 5)
        self.assertEqual(E.payout_hundredths(11), 50)
        self.assertEqual(E.payout_hundredths(10 ** 9), E.CAP_HUNDREDTHS)


class StripSets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cold = S.cold_strips(**S.COLD_PARAMS)
        cls.hot = S.hot_strips(**{**S.HOT_PARAMS, "L": 400})

    def test_cold_audit_catches_double_line(self):
        y, x, z = 2, 0, 4
        bad, _ = S.cold_column_audit([y, y, x, y, x, x, z, y, z, x, z, x])
        self.assertIn((0, 2), bad)  # swap rows 2/3 at stop 0 makes two lines: 6 cells, 2 chains

    def test_four_direction_strip_replay(self):
        strips, lens, _ = E.pack_sets([M.build_strips()])
        stops = np.array([627, 125, 280, 56, 177, 156, 116])
        board = np.array([col[(stop + np.arange(E.N)) % length]
                          for col, stop, length in zip(strips[0], stops, lens[0])])
        self.assertEqual(sum(E.is_legal(board, sw) for sw in E.SWAPS), 5)
        for move, expected in (((2, 3, 3, 3), 5), ((1, 2, 1, 3), 0)):
            for sw in (move, move[2:] + move[:2]):
                b = board.copy()
                self.assertTrue(E.is_legal(b, np.array(sw)))
                E.apply_swap(b, np.array(sw))
                if sw[0] != sw[2]:
                    self.assertTrue((b[:3, 3] == b[0, 3]).all())
                chains, _, _, flag = E.resolve(b, np.empty_like(b, dtype=np.bool_), strips[0], lens[0],
                                               stops.copy(), False, S.MAX_STEPS)
                self.assertEqual((E.payout_hundredths(chains), flag), (expected, 0))

    def test_cold_set_pays_zero_under_every_policy(self):
        self.assertTrue(S.prove_cold(self.cold)["proved"])
        pay, rmean, _, _, info = E.run([self.cold], seed=7, n_rounds=3000)
        self.assertEqual(int(np.abs(pay).sum()), 0)
        self.assertEqual(float(rmean.sum()), 0.0)
        self.assertTrue((info[:, 1] > 0).all())

    def test_set_weight_is_per_round_despite_redraws(self):
        _, _, _, _, info = E.run([self.hot, self.cold], [1, 1], seed=11, n_rounds=20000)
        self.assertGreater(info[info[:, 0] == 0, 3].max(), 0)
        self.assertAlmostEqual(float((info[:, 0] == 0).mean()), 0.5, delta=0.012)

    def test_split_hot_allows_only_vertical_swipes(self):
        self.assertTrue(S.palette_ok(self.hot))
        rng = np.random.default_rng(3)
        L = len(self.hot[0])
        vertical = 0
        for _ in range(300):
            stops = rng.integers(L, size=E.N)
            b = np.array([[self.hot[c][(stops[c] + r) % L] for r in range(E.N)] for c in range(E.N)], dtype=np.int64)
            for c in range(E.N):
                for r in range(E.N):
                    if c + 1 < E.N:
                        self.assertFalse(E.is_legal(b, np.array([c, r, c + 1, r])))
                    if r + 1 < E.N:
                        vertical += bool(E.is_legal(b, np.array([c, r, c, r + 1])))
        self.assertGreater(vertical, 0)

    def test_single_set_candidate_can_match_on_each_reel(self):
        strips = SINGLE.build_strips()
        self.assertEqual(len(strips), 7)
        self.assertTrue(S.palette_ok(strips))
        for strip in strips:
            self.assertTrue(any(strip[i] == strip[i + 1] == strip[i + 2]
                                for i in range(len(strip) - 2)))
        pay, rmean, _, _, info = E.run([strips], seed=20261209, n_rounds=20000)
        self.assertTrue((info[:, 0] == 0).all())
        self.assertFalse((info[:, 4] > 0).any())


if __name__ == "__main__":
    unittest.main()
