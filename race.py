"""
race.py - Race: race state, timer, collisions, lap logic, winner detection, logging.

The Race has no dependency on a display, so it can run headless (benchmarks and
unit tests) as well as inside the pygame game loop.
"""
from datetime import datetime

import numpy as np

from car import PlayerCar, AICar, Controls
from settings import *


class Race:
    def __init__(self, track, difficulty="Medium", laps=DEFAULT_LAPS, player_name="Player",
                 obstacles=False,player_factory = None, seed=None, avoidance=True,
                 stop_at_first=True, countdown=COUNTDOWN_SECONDS):
        self.track = track
        self.difficulty = difficulty
        self.laps = laps
        self.player_name = player_factory or player_name
        self.stop_at_first = stop_at_first
        self.obstacles = track.make_obstacles() if obstacles else []
        self.has_obstacles = bool(obstacles)

        p_pos, p_ang = track.start_grid(+1)
        a_pos, a_ang = track.start_grid(-1)
        factory =PlayerCar
        self.player = factory(track, p_pos, p_ang)
        self.ai = AICar(track, a_pos, a_ang, difficulty, seed=seed, avoidance=avoidance)
        self.cars = [self.player, self.ai]

        self.state = "countdown" if countdown > 0 else "racing"
        self.countdown_left = float(countdown)
        self.time = 0.0
        self.after_finish = 0.0
        self.finish_order = []
        self.winner = None
        self.speed_log = []
        self._log_timer = 0.0
        self._car_contact = False
        self._cone_contact = set()
        self.started_at = datetime.now()

    #  helpers
    def hazards_for(self, car):
        """Other cars and cones as (position, radius) pairs, for AI avoidance."""
        other = self.ai if car is self.player else self.player
        out = [(other.pos, other.RADIUS)]
        out += [(c, CONE_RADIUS) for c in self.obstacles]
        return out

    def position_of(self, car):
        other = self.ai if car is self.player else self.player
        return 1 if car.progress() >= other.progress() else 2

    #  update
    def update(self, dt):
        if self.state == "countdown":
            self.countdown_left -= dt
            if self.countdown_left <= 0:
                self.state = "racing"
                self.time = 0.0
            return

        if self.state == "finished":                  # cars coast after the flag
            self.after_finish += dt
            for car in self.cars:
                car.update(dt, Controls(0.0, 0.6, 0.0, False))
            return

        self.time += dt
        for car in self.cars:
            if car.finished:
                car.update(dt, Controls(0.0, 0.6, 0.0, False))
            else:
                car.update(dt, car.get_controls(self, dt))
        self._handle_collisions()
        for car in self.cars:
            if not car.finished:
                car.update_checkpoints(self.time, self.laps)
                if car.finished:
                    self.finish_order.append(car)

        self._log_timer += dt
        if self._log_timer >= LOG_INTERVAL:
            self._log_timer = 0.0
            self._log_row()

        if self.finish_order:
            if self.winner is None:
                self.winner = "Human" if self.finish_order[0] is self.player else "AI"
            if self.stop_at_first or all(c.finished for c in self.cars):
                self.state = "finished"
                self._log_row()

    def _log_row(self):
        p, a = self.player, self.ai
        self.speed_log.append({
            "time": round(self.time, 2),
            "human_speed_kmh": round(p.speed_kmh, 1), "ai_speed_kmh": round(a.speed_kmh, 1),
            "human_lap": min(p.lap + 1, self.laps), "ai_lap": min(a.lap + 1, self.laps),
            "human_x": round(float(p.pos[0]), 1), "human_y": round(float(p.pos[1]), 1),
            "ai_x": round(float(a.pos[0]), 1), "ai_y": round(float(a.pos[1]), 1),
            "human_on_track": int(p.on_track), "ai_on_track": int(a.on_track),
        })

    def _handle_collisions(self):
        a, b = self.player, self.ai
        delta = b.pos - a.pos
        dist = float(np.hypot(*delta))
        min_d = a.RADIUS + b.RADIUS
        if dist < min_d:
            normal = delta / dist if dist > 1e-6 else np.array([1.0, 0.0])
            push = (min_d - dist) / 2 + 0.5
            a.pos = a.pos - normal * push
            b.pos = b.pos + normal * push
            if not self._car_contact:
                a.collisions += 1
                b.collisions += 1
                a.speed *= 0.8
                b.speed *= 0.8
                self._car_contact = True
        else:
            self._car_contact = False

        for car in self.cars:
            for k, cone in enumerate(self.obstacles):
                delta = car.pos - cone
                dist = float(np.hypot(*delta))
                min_d = car.RADIUS + CONE_RADIUS
                key = (car.name, k)
                if dist < min_d:
                    normal = delta / dist if dist > 1e-6 else np.array([1.0, 0.0])
                    car.pos = cone + normal * min_d
                    if key not in self._cone_contact:
                        self._cone_contact.add(key)
                        car.collisions += 1
                        car.speed *= 0.55
                else:
                    self._cone_contact.discard(key)

    #  results
    def _car_stats(self, car, prefix, log_col):
        speeds = np.array([row[log_col] for row in self.speed_log]) if self.speed_log else np.array([0.0])
        duration = max(self.time, 1e-6)
        out = {
            f"{prefix}_total_time": round(car.finish_time, 3) if car.finished else None,
            f"{prefix}_lap_times": [round(t, 3) for t in car.lap_times],
            f"{prefix}_fastest_lap": round(min(car.lap_times), 3) if car.lap_times else None,
            f"{prefix}_collisions": car.collisions,
            f"{prefix}_off_track_pct": round(100.0 * car.off_track_time / duration, 2),
            f"{prefix}_avg_speed_kmh": round(float(np.mean(speeds)), 1),
            f"{prefix}_max_speed_kmh": round(float(np.max(speeds)), 1),
        }
        return out

    def make_record(self):
        stamp = self.started_at
        record = {
            "race_id": stamp.strftime("%Y%m%d_%H%M%S"),
            "timestamp": stamp.isoformat(timespec="seconds"),
            "player_name": self.player_name,
            "difficulty": self.difficulty,
            "laps": self.laps,
            "track": self.track.name,
            "obstacles": self.has_obstacles,
            "winner": self.winner,
            "race_duration": round(self.time, 3),
        }
        record.update(self._car_stats(self.player, "human", "human_speed_kmh"))
        record.update(self._car_stats(self.ai, "ai", "ai_speed_kmh"))
        record["ai_resets"] = getattr(self.ai, "resets", 0)
        return record
