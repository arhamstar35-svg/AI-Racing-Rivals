"""
track.py - RaceTrack: centreline waypoints, checkpoints, on-track test, drawing.

The track is an ordered list of waypoints along its centreline plus a width.
A car is "on the road" when its distance from the centreline is less than half
the width, so no pixel-perfect collision is needed.
"""
import math

import numpy as np
import pygame

from settings import (GRASS, GRASS_DARK, ROAD, ROAD_LINE, KERB_RED, KERB_WHITE,
                      TRACK_WIDTH, WAYPOINT_SPACING, NUM_CHECKPOINTS)

# Hand-placed control points (clockwise on screen). A closed Catmull-Rom spline
# turns them into a smooth loop, which is then resampled into evenly spaced
# waypoints.
DEFAULT_CONTROL_POINTS = [
    (500, 120), (760, 115), (885, 205), (875, 320), (770, 390), (815, 500),
    (740, 600), (545, 605), (435, 545), (305, 600), (135, 565), (95, 440),
    (185, 350), (120, 245), (245, 140),
]


def wrap_angle(a):
    """Wrap an angle (or numpy array of angles) to the range [-pi, pi)."""
    return (a + np.pi) % (2 * np.pi) - np.pi


def catmull_rom_closed(points, samples_per_segment=24):
    P = np.asarray(points, dtype=float)
    n = len(P)
    t = np.linspace(0, 1, samples_per_segment, endpoint=False)[:, None]
    out = []
    for i in range(n):
        p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t
                          + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack(out)


def resample_closed(points, spacing):
    """Resample a closed polyline to (almost) equally spaced points."""
    closed = np.vstack([points, points[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]
    n = int(round(total / spacing))
    targets = np.linspace(0, total, n, endpoint=False)
    xs = np.interp(targets, cum, closed[:, 0])
    ys = np.interp(targets, cum, closed[:, 1])
    return np.column_stack([xs, ys]), total / n


def point_segment_distance(p, a, b):
    ab = b - a
    denom = float(ab @ ab)
    if denom < 1e-9:
        return float(np.linalg.norm(p - a))
    t = max(0.0, min(1.0, float((p - a) @ ab) / denom))
    return float(np.linalg.norm(p - (a + t * ab)))


class RaceTrack:
    def __init__(self, name="Speedway", control_points=None, width=TRACK_WIDTH,
                 spacing=WAYPOINT_SPACING, num_checkpoints=NUM_CHECKPOINTS):
        self.name = name
        pts = catmull_rom_closed(control_points or DEFAULT_CONTROL_POINTS)
        self.waypoints, self.spacing = resample_closed(pts, spacing)
        self.n = len(self.waypoints)
        self.width = width
        self.length = self.n * self.spacing

        nxt = np.roll(self.waypoints, -1, axis=0)
        d = nxt - self.waypoints
        self.headings = np.arctan2(d[:, 1], d[:, 0])

        # evenly spaced ordered checkpoints; checkpoint 0 is the start/finish line
        self.checkpoints = [int(i * self.n / num_checkpoints) for i in range(num_checkpoints)]
        self.sharpness = self._compute_sharpness()
        self._surface = None

    #  geometry
    def _compute_sharpness(self):
        """
        Corner sharpness (0 = straight, 1 = very tight) for every waypoint,
        looking ahead along the track. Used by the AI to choose corner speed.
        """
        kappa_ref = 1.0 / 70.0            # a corner of radius ~70 px counts as "1.0"
        sharp = np.zeros(self.n)
        for j in (3, 6, 9, 12, 15):
            dh = np.abs(wrap_angle(np.roll(self.headings, -j) - self.headings))
            kappa = dh / (j * self.spacing)
            sharp = np.maximum(sharp, kappa / kappa_ref)
        return np.clip(sharp, 0.0, 1.0)

    def nearest_index(self, pos):
        d = self.waypoints - pos
        return int(np.argmin(np.einsum("ij,ij->i", d, d)))

    def distance_to_centreline(self, pos):
        """Return (distance, nearest_waypoint_index)."""
        i = self.nearest_index(pos)
        n = self.n
        best = min(
            point_segment_distance(pos, self.waypoints[(i - 1) % n], self.waypoints[i]),
            point_segment_distance(pos, self.waypoints[i], self.waypoints[(i + 1) % n]),
        )
        return best, i

    def is_on_track(self, pos):
        dist, _ = self.distance_to_centreline(pos)
        return dist <= self.width / 2 + 2

    def start_grid(self, slot, lateral=20.0, index=2):
        """Starting position/angle just after the start line. slot: -1 or +1."""
        h = self.headings[index]
        normal = np.array([-math.sin(h), math.cos(h)])
        return self.waypoints[index] + normal * lateral * slot, float(h)

    def make_obstacles(self):
        """A few traffic cones placed on the road (used when obstacles are on)."""
        spots = [(0.10, -24), (0.28, 22), (0.46, -20), (0.64, 26), (0.82, -22)]
        cones = []
        for frac, off in spots:
            i = int(frac * self.n)
            h = self.headings[i]
            normal = np.array([-math.sin(h), math.cos(h)])
            cones.append(self.waypoints[i] + normal * off)
        return cones

    def min_corner_radius(self):
        """Smallest radius of curvature along the centreline (px)."""
        j = 3
        dh = np.abs(wrap_angle(np.roll(self.headings, -j) - self.headings))
        kappa = dh / (j * self.spacing)
        return 1.0 / max(float(kappa.max()), 1e-9)

    #  drawing
    def build_surface(self, size):
        surf = pygame.Surface(size)
        surf.fill(GRASS)
        rng = np.random.default_rng(7)
        for _ in range(700):
            x, y = int(rng.integers(0, size[0])), int(rng.integers(0, size[1]))
            pygame.draw.circle(surf, GRASS_DARK, (x, y), int(rng.integers(1, 4)))

        pts = [(float(x), float(y)) for x, y in self.waypoints]
        r = self.width / 2
        for i, p in enumerate(pts):                      # red/white kerbs
            pygame.draw.circle(surf, KERB_RED if (i // 2) % 2 else KERB_WHITE, p, r + 8)
        for p in pts:                                    # asphalt
            pygame.draw.circle(surf, ROAD, p, r)
        for i in range(0, self.n, 4):                    # dashed centre line
            a, b = pts[i], pts[(i + 1) % self.n]
            pygame.draw.line(surf, ROAD_LINE, a, b, 2)

        # chequered start/finish line across the road at waypoint 0
        h = self.headings[0]
        fwd = np.array([math.cos(h), math.sin(h)])
        nrm = np.array([-math.sin(h), math.cos(h)])
        base = self.waypoints[0]
        sq = 8
        count = int(self.width // sq)
        for k in range(count):
            for row in range(2):
                colour = (255, 255, 255) if (k + row) % 2 == 0 else (20, 20, 20)
                c = base + nrm * ((k - count / 2 + 0.5) * sq) + fwd * ((row - 0.5) * sq)
                corners = [c + fwd * dx + nrm * dy for dx, dy in
                           ((-sq / 2, -sq / 2), (sq / 2, -sq / 2), (sq / 2, sq / 2), (-sq / 2, sq / 2))]
                pygame.draw.polygon(surf, colour, [tuple(q) for q in corners])
        return surf

    def draw(self, screen):
        if self._surface is None or self._surface.get_size() != screen.get_size():
            self._surface = self.build_surface(screen.get_size())
        screen.blit(self._surface, (0, 0))
