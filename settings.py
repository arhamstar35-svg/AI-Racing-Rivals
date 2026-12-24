
from pathlib import Path

#  window
WIDTH, HEIGHT = 1000, 700
FPS = 60
TITLE = "AI Racing Rivals: Human vs Computer"

#  race rules
LAP_OPTIONS = [1, 2, 3, 5]
DEFAULT_LAPS = 3
COUNTDOWN_SECONDS = 3.0
LOG_INTERVAL = 0.1          # seconds between speed/position log rows

#  files
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

#  colours
GRASS = (46, 125, 50)
GRASS_DARK = (38, 108, 42)
ROAD = (62, 64, 70)
ROAD_LINE = (235, 235, 235)
KERB_RED = (200, 40, 40)
KERB_WHITE = (240, 240, 240)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
HUMAN_COLOR = (230, 57, 70)
AI_COLOR = (72, 149, 239)
GOLD = (255, 205, 60)
CONE_COLOR = (255, 130, 20)
PANEL = (15, 18, 28)

#  car physics
CAR_MAX_SPEED = 340.0       # px/s (player top speed without nitro)
CAR_ACCEL = 240.0           # px/s^2
CAR_BRAKE = 520.0           # px/s^2
CAR_DRAG = 0.45             # 1/s, natural slowdown
CAR_TURN_RATE = 2.9         # rad/s at full steering lock
REVERSE_MAX = 80.0
OFFTRACK_SPEED_FACTOR = 0.45
OFFTRACK_EXTRA_DRAG = 1.2

NITRO_SPEED_FACTOR = 1.35
NITRO_ACCEL_FACTOR = 1.9
NITRO_DRAIN = 38.0          # energy units per second while active
NITRO_REGEN = 9.0           # energy units per second while idle
NITRO_MIN_START = 12.0      # minimum energy needed to start a boost

KMH_PER_PX = 0.6            # px/s -> km/h conversion used by the HUD
SPEEDO_MAX_KMH = 300

CAR_LENGTH, CAR_WIDTH, CAR_RADIUS = 38, 20, 11
CONE_RADIUS = 8

#  track
TRACK_WIDTH = 96
WAYPOINT_SPACING = 20
NUM_CHECKPOINTS = 16


DIFFICULTY = {
    "Easy": dict(max_speed=250.0, reaction_delay=0.20, steering_noise=0.20,
                 corner_brake=0.65, nitro_use=0.0, avoid_dist=60.0),
    "Medium": dict(max_speed=280.0, reaction_delay=0.11, steering_noise=0.07,
                   corner_brake=0.55, nitro_use=0.25, avoid_dist=85.0),
    "Hard": dict(max_speed=325.0, reaction_delay=0.04, steering_noise=0.02,
                 corner_brake=0.40, nitro_use=0.60, avoid_dist=110.0),
}
DIFFICULTY_NAMES = list(DIFFICULTY)
