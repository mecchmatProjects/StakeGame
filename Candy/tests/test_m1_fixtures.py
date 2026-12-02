"""Client-side checks for the frozen review vectors. No game or generator imports."""

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "output" / "fixtures"


def load_lines(name):
    return [json.loads(line) for line in (PACK / name).read_text(encoding="utf-8").splitlines()]


def mix(x):
    mask = (1 << 64) - 1
    z = (x + 0x9E3779B97F4A7C15) & mask
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & mask
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
    return z ^ (z >> 31)


def matches(board):
    spots = set()
    for y, row in enumerate(board):
        for x, token in enumerate(row):
            for dx, dy in ((1, 0), (0, 1)):
                three = [(x + k * dx, y + k * dy) for k in range(3)]
                if all(c < 7 and r < 7 and board[r][c][0] == token[0] for c, r in three):
                    spots.update(three)
    return spots


class ClientReplay(unittest.TestCase):
    def test_seed_to_settlement(self):
        reels = json.loads((ROOT / "configs" / "p1_strips" / "p1_four_direction_v1.json").read_text())["reels"]
        inputs = {v["id"]: v for v in load_lines("m1.jsonl")}
        expected = load_lines("m1_expected.jsonl")
        self.assertEqual(len(expected), len({v["id"] for v in expected}))
        self.assertEqual(inputs.keys(), {v["id"] for v in expected})
        for v in expected:
            with self.subTest(id=v["id"]):
                req = inputs[v["id"]]
                self.assertEqual(req, {k: v[k] for k in req})
                stops = [mix(mix(mix(mix(req["seed"]) ^ req["round"]) ^ (req["attempt"] << 20)) ^ c)
                         % len(reel) for c, reel in enumerate(reels)]
                self.assertEqual(stops, v["initial_stops"])
                mark = req["multiplier_stop"]

                def piece(c, position):
                    p = position % len(reels[c])
                    suffix = f"*{mark['value']}" if (c, p) == (mark["column"], mark["stop"]) else ""
                    return reels[c][p] + suffix

                board = [[piece(c, stops[c] + r) for c in range(7)] for r in range(7)]
                self.assertEqual(board, v["initial_board"])
                (x, y), (a, b) = req["swap_xy"]
                self.assertEqual(abs(x-a) + abs(y-b), 1)
                self.assertNotEqual(board[y][x][0], board[b][a][0])
                board[y][x], board[b][a] = board[b][a], board[y][x]
                accepted = bool({(x,y), (a,b)} & matches(board))
                self.assertEqual(accepted, v["accepted"])
                if not accepted:
                    board[y][x], board[b][a] = board[b][a], board[y][x]
                    self.assertEqual(v["steps"], [])
                self.assertEqual(board, v["after_swap"])
                chains = multiplier_sum = 0
                for step in v["steps"]:
                    self.assertEqual(board, step["before"])
                    self.assertEqual(stops, step["stops_before"])
                    broken = sorted(matches(board), key=lambda p: p[::-1])
                    self.assertEqual(list(map(list, broken)), step["cleared_xy"])
                    self.assertEqual(len(broken), step["unique_broken"])
                    collected = [{"xy": [c, r], "value": int(board[r][c].split("*")[1])}
                                 for c, r in broken if "*" in board[r][c]]
                    self.assertEqual(collected, step["collected"])
                    chains += len(broken) // 3
                    multiplier_sum += sum(i["value"] for i in collected)
                    self.assertEqual((len(broken)//3, chains, multiplier_sum, multiplier_sum or 1),
                                     (step["step_chains"], step["C"], step["collected_sum"], step["M"]))
                    refills = []
                    fallen = [["."] * 7 for _ in range(7)]
                    for c in range(7):
                        survivors = [board[r][c] for r in range(7) if (c, r) not in broken]
                        missing = 7 - len(survivors)
                        stops[c] = (stops[c] - missing) % len(reels[c])
                        for r, token in enumerate(survivors, missing):
                            fallen[r][c] = token
                        for r in range(missing):
                            stop = (stops[c] + r) % len(reels[c])
                            refills.append({"xy": [c,r], "stop": stop, "piece": piece(c, stop)})
                    self.assertEqual(fallen, step["after_fall"])
                    self.assertEqual(refills, step["refills"])
                    self.assertEqual(stops, step["stops_after"])
                    board = fallen
                    for item in refills:
                        c, r = item["xy"]
                        board[r][c] = item["piece"]
                    self.assertEqual(board, step["after_refill"])
                if accepted:
                    self.assertFalse(matches(board))
                self.assertEqual(board, v["final_board"])
                self.assertEqual(stops, v["final_stops"])
                stake = req["base_stake_krw"]
                debit = stake if accepted else 0
                gross = min(999999, max(0, chains * (multiplier_sum or 1) - 1)) * stake // 20
                self.assertEqual((chains, multiplier_sum or 1, debit, gross, gross-debit),
                                 (v["C"], v["M"], v["debit_krw"], v["gross_award_krw"], v["net_change_krw"]))

    def test_requested_paths_at_both_limits(self):
        vectors = {v["id"]: v for v in load_lines("m1_expected.jsonl")}
        self.assertEqual(len(vectors), 8)
        for stake, opening, refill in ((200, 10, 50), (200000, 10000, 50000)):
            for case, accepted, counts, award in (
                ("reject", False, [], 0), ("zero", True, [3], 0),
                ("opening", True, [6], opening), ("refill2", True, [3,3,3], refill)
            ):
                v = vectors[f"M1-{case}-{stake}"]
                self.assertEqual((v["accepted"], [s["unique_broken"] for s in v["steps"]], v["gross_award_krw"]),
                                 (accepted, counts, award))
            steps = vectors[f"M1-refill2-{stake}"]["steps"]
            self.assertEqual([s["collected_sum"] for s in steps], [0, 0, 2])
            self.assertEqual([p["xy"] for p in steps[1]["refills"] if p["piece"] == "O*2"], [[0, 1]])
            self.assertEqual(steps[2]["collected"], [{"xy": [0,1], "value": 2}])
