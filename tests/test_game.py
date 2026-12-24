"""Functional tests. Run from the project folder:  python -m unittest discover tests -v"""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

from analytics import Analytics
from car import BotPlayer, Controls, PlayerCar
from race import Race
from records import RecordManager
from track import RaceTrack


def bot(seed=1):
    return lambda t, p, a: BotPlayer(t, p, a, "Hard", seed=seed)


def run(race, limit=300):
    while race.state != "finished" and race.time < limit:
        race.update(1 / 60)
    return race


class TrackTests(unittest.TestCase):
    def setUp(self):
        self.track = RaceTrack()

    def test_centreline_on_track_and_far_point_off(self):
        self.assertTrue(all(self.track.is_on_track(p) for p in self.track.waypoints))
        self.assertFalse(self.track.is_on_track(np.array([500.0, 350.0])))

    def test_checkpoints_ordered(self):
        cps = self.track.checkpoints
        self.assertEqual(cps, sorted(cps))
        self.assertEqual(cps[0], 0)


class CarTests(unittest.TestCase):
    def setUp(self):
        self.track = RaceTrack()
        pos, ang = self.track.start_grid(1)
        self.car = PlayerCar(self.track, pos, ang)

    def test_accelerates_and_brakes(self):
        for _ in range(60):
            self.car.update(1 / 60, Controls(1, 0, 0, False))
        fast = self.car.speed
        self.assertGreater(fast, 100)
        for _ in range(60):
            self.car.update(1 / 60, Controls(0, 1, 0, False))
        self.assertLess(self.car.speed, fast)

    def test_nitro_uses_energy_and_boosts(self):
        self.track.is_on_track = lambda p: True          # ignore the road edge in this test
        for _ in range(120):
            self.car.update(1 / 60, Controls(1, 0, 0, False))
        normal_top = self.car.speed
        for _ in range(90):
            self.car.update(1 / 60, Controls(1, 0, 0, True))
        self.assertGreater(self.car.speed, normal_top)
        self.assertLess(self.car.nitro_energy, 100)

    def test_off_track_slows_car(self):
        self.car.pos = np.array([500.0, 350.0])
        for _ in range(240):
            self.car.update(1 / 60, Controls(1, 0, 0, False))
        self.assertLess(self.car.speed, self.car.max_speed * 0.5)
        self.assertGreater(self.car.off_track_time, 1.0)


class RaceTests(unittest.TestCase):
    def setUp(self):
        self.track = RaceTrack()

    def test_laps_counted_and_winner_found(self):
        race = run(Race(self.track, "Medium", 2, player_factory=bot(), countdown=0, seed=1,
                        stop_at_first=False))
        self.assertEqual(len(race.ai.lap_times), 2)
        self.assertIn(race.winner, ("Human", "AI"))
        self.assertEqual(race.ai.resets, 0)

    def test_cannot_skip_laps_by_cutting(self):
        race = Race(self.track, "Easy", 3, countdown=0)
        car = race.player
        car.pos = self.track.waypoints[1].copy()     # teleport around the start line
        for _ in range(30):
            car.update_checkpoints(1.0, 3)
            car.pos = self.track.waypoints[0].copy()
        self.assertEqual(car.lap, 0)

    def test_difficulty_ordering(self):
        times = {}
        for d in ("Easy", "Medium", "Hard"):
            race = run(Race(self.track, d, 1, player_factory=bot(), countdown=0, seed=2,
                            stop_at_first=False))
            times[d] = race.ai.lap_times[0]
        self.assertGreater(times["Easy"], times["Medium"])
        self.assertGreater(times["Medium"], times["Hard"])


class DataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.records = RecordManager(self.tmp)
        self.track = RaceTrack()

    def _race(self, seed):
        race = run(Race(self.track, "Medium", 1, "Tester", player_factory=bot(seed), countdown=0,
                        seed=seed, stop_at_first=False))
        return race

    def test_save_and_reload_match(self):
        race = self._race(1)
        rec = race.make_record()
        self.records.save_race(rec, race.speed_log)
        loaded = self.records.load_history()
        self.assertEqual(loaded[-1], rec)                       # 100% match
        self.assertTrue(self.records.speed_log_path(rec["race_id"]).exists())

    def test_leaderboard_sorted(self):
        for i, total in enumerate((30.0, 20.0, 25.0)):
            rec = {"race_id": f"r{i}", "timestamp": "2026-01-01T00:00:00", "player_name": f"P{i}",
                   "difficulty": "Easy", "laps": 1, "winner": "Human", "human_total_time": total,
                   "human_fastest_lap": total}
            self.records.save_race(rec)
        board = self.records.leaderboard()
        self.assertEqual([e["total_time"] for e in board], [20.0, 25.0, 30.0])
        self.assertTrue(self.records.leaderboard_file.exists())

    def test_analytics_with_and_without_data(self):
        an = Analytics(self.records)
        for _, make in an.all_charts():
            self.assertIsNotNone(make())                        # empty-data charts work
        race = self._race(2)
        self.records.save_race(race.make_record(), race.speed_log)
        for _, make in an.all_charts():
            self.assertIsNotNone(make())
        self.assertFalse(an.summary_table().empty)


if __name__ == "__main__":
    unittest.main()
