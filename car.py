"""
car.py - Car (base class), PlayerCar (keyboard) and AICar (rule-based driver).

Shared interface (agreed by all team members):
    car.pos (numpy x,y), car.angle, car.speed
    car.get_controls(race, dt) -> Controls
    car.update(dt, controls)
    car.draw(surface)
"""
import math
import random
from collections import namedtuple

import numpy as np
import pygame

from settings import *
from track import wrap_angle

Controls = namedtuple("Controls", "throttle brake steer nitro")
NO_CONTROLS = Controls(0.0, 0.0, 0.0, False)


# ====================================================================== Car
class Car:
    RADIUS = CAR_RADIUS

    def __init__(self, name, color, track, pos, angle, max_speed=CAR_MAX_SPEED):
        self.name = name
        self.color = color
        self.track = track
        self.pos = np.array(pos, dtype=float)
        self.angle = float(angle)
        self.speed = 0.0
        self.max_speed = max_speed

        self.nitro_energy = 100.0
        self.nitro_active = False

        self.cp_passed = 0            # checkpoints passed so far (laps = cp_passed // M)
        self.lap_times = []
        self.last_lap_mark = 0.0
        self.finished = False
        self.finish_time = None

        self.collisions = 0
        self.off_track_time = 0.0
        self.on_track = True
        self._sprite = None

    # ------------------------------------------------------------ properties
    @property
    def heading(self):
        return np.array([math.cos(self.angle), math.sin(self.angle)])

    @property
    def lap(self):
        return self.cp_passed // len(self.track.checkpoints)

    @property
    def speed_kmh(self):
        return abs(self.speed) * KMH_PER_PX

    # ------------------------------------------------------------ interface
    def get_controls(self, race, dt):
        return NO_CONTROLS

    def update(self, dt, controls):
        throttle, brake, steer, want_nitro = controls
        self.on_track = self.track.is_on_track(self.pos)
        if not self.on_track:
            self.off_track_time += dt

        # --- nitro: limited energy bar
        threshold = 0.0 if self.nitro_active else NITRO_MIN_START
        self.nitro_active = bool(want_nitro and throttle > 0 and self.nitro_energy > threshold)
        if self.nitro_active:
            self.nitro_energy = max(0.0, self.nitro_energy - NITRO_DRAIN * dt)
            if self.nitro_energy <= 0:
                self.nitro_active = False
        else:
            self.nitro_energy = min(100.0, self.nitro_energy + NITRO_REGEN * dt)

        # --- speed
        limit = self.max_speed
        accel = CAR_ACCEL
        if self.nitro_active:
            limit *= NITRO_SPEED_FACTOR
            accel *= NITRO_ACCEL_FACTOR
        if not self.on_track:
            limit *= OFFTRACK_SPEED_FACTOR

        if throttle > 0:
            self.speed += accel * throttle * dt
        if brake > 0:
            if self.speed > 5:
                self.speed = max(0.0, self.speed - CAR_BRAKE * brake * dt)
            else:
                self.speed -= CAR_ACCEL * 0.4 * brake * dt     # reverse gear
        self.speed -= self.speed * CAR_DRAG * dt               # friction / drag
        if not self.on_track:
            self.speed -= self.speed * OFFTRACK_EXTRA_DRAG * dt
        if self.speed > limit:
            self.speed = max(limit, self.speed - 450.0 * dt)
        self.speed = max(self.speed, -REVERSE_MAX)

        # --- steering (needs some speed to turn; reversed when reversing)
        direction = 1.0 if self.speed >= 0 else -1.0
        turn = steer * CAR_TURN_RATE * min(1.0, abs(self.speed) / 90.0) * direction
        self.angle = float(wrap_angle(self.angle + turn * dt))

        self.pos = self.pos + self.heading * self.speed * dt

    def update_checkpoints(self, race_time, laps_target):
        """Ordered checkpoints: laps can't be skipped by cutting across the grass."""
        cps = self.track.checkpoints
        target = self.track.waypoints[cps[(self.cp_passed + 1) % len(cps)]]
        if np.hypot(*(self.pos - target)) < self.track.width * 0.8:
            self.cp_passed += 1
            if self.cp_passed % len(cps) == 0:               # crossed the finish line
                self.lap_times.append(race_time - self.last_lap_mark)
                self.last_lap_mark = race_time
                if self.lap >= laps_target and not self.finished:
                    self.finished = True
                    self.finish_time = race_time

    def progress(self):
        """Continuous race progress (in checkpoints) used for race positions."""
        cps = self.track.checkpoints
        m = len(cps)
        prev_pt = self.track.waypoints[cps[self.cp_passed % m]]
        next_pt = self.track.waypoints[cps[(self.cp_passed + 1) % m]]
        seg = max(float(np.hypot(*(next_pt - prev_pt))), 1.0)
        frac = 1.0 - float(np.hypot(*(next_pt - self.pos))) / seg
        return self.cp_passed + min(max(frac, 0.0), 0.99)

    def respawn_on_track(self):
        i = self.track.nearest_index(self.pos)
        self.pos = self.track.waypoints[i].copy()
        self.angle = float(self.track.headings[i])
        self.speed = 0.0

    # ------------------------------------------------------------ drawing
    def _make_sprite(self):
        L, W = CAR_LENGTH, CAR_WIDTH
        s = pygame.Surface((L + 6, W + 6), pygame.SRCALPHA)
        ox, oy = 3, 3
        for wx in (6, L - 15):
            for wy in (-2, W - 3):
                pygame.draw.rect(s, (20, 20, 20), (ox + wx, oy + wy, 10, 5), border_radius=2)
        pygame.draw.rect(s, self.color, (ox, oy, L, W), border_radius=7)
        light = tuple(min(255, c + 60) for c in self.color)
        pygame.draw.rect(s, light, (ox + 4, oy + W // 2 - 2, int(L * 0.4), 4))
        pygame.draw.rect(s, (200, 230, 255), (ox + int(L * 0.55), oy + 3, int(L * 0.2), W - 6), border_radius=3)
        pygame.draw.rect(s, (255, 245, 180), (ox + L - 4, oy + 2, 3, 4))
        pygame.draw.rect(s, (255, 245, 180), (ox + L - 4, oy + W - 6, 3, 4))
        return s

    def draw(self, surface):
        if self._sprite is None:
            self._sprite = self._make_sprite()
        if self.nitro_active:
            back = self.pos - self.heading * (CAR_LENGTH / 2)
            perp = np.array([-math.sin(self.angle), math.cos(self.angle)])
            tip = back - self.heading * 22
            pygame.draw.polygon(surface, (255, 150, 30), [tuple(back + perp * 6), tuple(tip), tuple(back - perp * 6)])
            tip2 = back - self.heading * 12
            pygame.draw.polygon(surface, (255, 235, 120), [tuple(back + perp * 3), tuple(tip2), tuple(back - perp * 3)])
        rotated = pygame.transform.rotate(self._sprite, -math.degrees(self.angle))
        surface.blit(rotated, rotated.get_rect(center=(self.pos[0], self.pos[1])))


# ================================================================ PlayerCar
class PlayerCar(Car):
    def __init__(self, track, pos, angle):
        super().__init__("Human", HUMAN_COLOR, track, pos, angle)
        self.keys = None

    def set_keys(self, keys):
        self.keys = keys

    def get_controls(self, race, dt):
        k = self.keys
        if k is None:
            return NO_CONTROLS
        up = k[pygame.K_UP] or k[pygame.K_w]
        down = k[pygame.K_DOWN] or k[pygame.K_s]
        left = k[pygame.K_LEFT] or k[pygame.K_a]
        right = k[pygame.K_RIGHT] or k[pygame.K_d]
        nitro = k[pygame.K_SPACE] or k[pygame.K_LSHIFT] or k[pygame.K_RSHIFT]
        return Controls(1.0 if up else 0.0, 1.0 if down else 0.0,
                        float(bool(right)) - float(bool(left)), bool(nitro))


# ===================================================================== AICar
class AICar(Car):
    """
    Rule-based driver:
      1. waypoint navigation   - head for the next waypoint, switch when close
      2. steering              - atan2 angle difference scaled to [-1, 1] (+ noise)
      3. speed control         - target speed drops with corner sharpness
      4. collision avoidance   - sidestep + lift off for cars/cones ahead
      5. difficulty presets    - top speed, reaction delay, noise, braking, nitro
    """

    def __init__(self, track, pos, angle, difficulty="Medium", seed=None,
                 avoidance=True, name="AI", color=AI_COLOR):
        self.difficulty = difficulty
        self.params = DIFFICULTY[difficulty]
        super().__init__(name, color, track, pos, angle, max_speed=self.params["max_speed"])
        self.rng = random.Random(seed)
        self.avoidance_enabled = avoidance
        self.target_idx = (track.nearest_index(self.pos) + 3) % track.n
        self.controls = NO_CONTROLS
        self.decision_timer = 0.0
        self.nitro_hold = 0.0
        self._straight = False
        self.stuck_timer = 0.0
        self.resets = 0

    def get_controls(self, race, dt):
        # stuck recovery: if the car stops for too long, put it back on the road
        if race.time > 2.0 and abs(self.speed) < 12.0:
            self.stuck_timer += dt
            if self.stuck_timer > 1.5:
                self.respawn_on_track()
                self.target_idx = (self.track.nearest_index(self.pos) + 3) % self.track.n
                self.resets += 1
                self.stuck_timer = 0.0
        else:
            self.stuck_timer = 0.0

        self.nitro_hold -= dt
        self.decision_timer -= dt
        if self.decision_timer <= 0:                       # reaction delay
            self.controls = self._decide(race)
            self.decision_timer = self.params["reaction_delay"]
        return self.controls._replace(nitro=self.nitro_hold > 0 and self._straight)

    # ------------------------------------------------------------ decisions
    def _decide(self, race):
        track, p = self.track, self.params
        wps = track.waypoints

        # 1. waypoint navigation
        if np.hypot(*(wps[self.target_idx] - self.pos)) > 220:      # lost -> re-aim
            self.target_idx = (track.nearest_index(self.pos) + 4) % track.n
        switch_dist = 38.0 + 0.12 * abs(self.speed)
        for _ in range(6):
            if np.hypot(*(wps[self.target_idx] - self.pos)) < switch_dist:
                self.target_idx = (self.target_idx + 1) % track.n
            else:
                break

        # 2. steering
        d = wps[self.target_idx] - self.pos
        diff = float(wrap_angle(math.atan2(d[1], d[0]) - self.angle))
        steer = max(-1.0, min(1.0, diff * 2.2)) + self.rng.gauss(0.0, p["steering_noise"])

        # 3. speed control from corner sharpness
        sharp = max(float(track.sharpness[self.target_idx]), min(1.0, abs(diff) / 0.9))
        self._straight = sharp < 0.25
        target_speed = max(0.35 * self.max_speed, self.max_speed * (1.0 - p["corner_brake"] * sharp))
        err = target_speed - self.speed
        if err > 8:
            throttle, brake = 1.0, 0.0
        elif err < -12:
            throttle, brake = 0.0, min(1.0, -err / 50.0)
        else:
            throttle, brake = 0.35, 0.0

        # 4. collision avoidance (cars and cones ahead)
        if self.avoidance_enabled:
            heading = self.heading
            perp = np.array([-heading[1], heading[0]])
            for hz_pos, hz_r in race.hazards_for(self):
                rel = hz_pos - self.pos
                fwd, lat = float(rel @ heading), float(rel @ perp)
                if 0 < fwd < p["avoid_dist"] and abs(lat) < self.RADIUS + hz_r + 12:
                    side = 1.0 if abs(lat) < 2 else (-1.0 if lat > 0 else 1.0)
                    steer += side * 0.9 * (1.0 - fwd / p["avoid_dist"])
                    throttle *= 0.7
                    if fwd < p["avoid_dist"] * 0.45:
                        brake = max(brake, 0.25)

        # nitro on straights, depending on difficulty
        if (p["nitro_use"] > 0 and self._straight and self.nitro_energy > 50 and self.nitro_hold <= 0
                and self.rng.random() < p["nitro_use"] * 0.6 * p["reaction_delay"]):
            self.nitro_hold = self.rng.uniform(0.8, 1.6)

        return Controls(throttle, brake, max(-1.0, min(1.0, steer)), False)


class BotPlayer(AICar):
    """An AI driver standing in for the human (benchmarks and the menu demo)."""

    def __init__(self, track, pos, angle, difficulty="Hard", seed=None):
        super().__init__(track, pos, angle, difficulty, seed, name="Human", color=HUMAN_COLOR)
