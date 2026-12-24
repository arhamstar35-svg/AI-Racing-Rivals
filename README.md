# AI Racing Rivals: Human vs Computer

2D top-down racing game in Python/Pygame. You race one rule-based AI car over several
laps; every race is saved and analysed with NumPy, Pandas and Matplotlib.
Built from the *AI Racing Rivals* project proposal (Programming for AI, BAI-3B).

## Install and run
```bash
pip install -r requirements.txt     # Python 3.10+
python main.py
```

## Controls
| Action | Keys |
|---|---|
| Accelerate / brake (reverse) | Up / Down or W / S |
| Steer | Left / Right or A / D |
| Nitro | Space or Shift |
| Pause | Esc |
| Menu | Up/Down select, Left/Right change, Enter confirm |
| Results screen | Enter race again, S save charts, L leaderboard, M menu |
| FPS counter | F3 |

## Features (proposal objectives)
- Human vs AI race, 1-5 laps, 3-2-1 countdown, race timer, lap counter, position
- Car physics: acceleration, braking, friction, reverse, off-track slowdown
- Nitro with a limited energy bar, speedometer, car-to-car collision
- Ordered checkpoints (laps cannot be skipped by cutting across the grass)
- Rule-based AI: waypoint navigation, atan2 steering, curve-based speed control,
  collision avoidance (cars and optional traffic cones), reaction delay, steering noise
- Easy / Medium / Hard difficulty presets (`settings.py`)
- Menu, HUD, results screen, leaderboard (filter by difficulty), analytics screen
- Race history in JSON, speed logs and leaderboard in CSV
- Charts: speed vs time, lap-time comparison, fastest laps, win rate

## Project structure
| File | Class / purpose | Team role |
|---|---|---|
| `car.py` | `Car`, `PlayerCar`, `AICar` | Member 1 (mechanics), Member 2 (AI) |
| `track.py` | `RaceTrack` (waypoints, width, checkpoints, drawing) | shared |
| `race.py` | `Race` (state, timer, collisions, laps, winner, logging) | Member 1 |
| `records.py` | `RecordManager` (JSON/CSV, leaderboard, settings) | Member 3 |
| `analytics.py` | `Analytics` (Pandas + Matplotlib) | Member 3 |
| `ui.py`, `game.py` | HUD, screens, `Game` loop | Member 3 |
| `settings.py` | constants, physics, difficulty table | shared |
| `benchmark.py` | headless AI evaluation | Member 2 |
| `tests/test_game.py` | functional tests | all |

## Data files (created in `data/`)
`race_history.json`, `leaderboard.csv`, `speed_logs/<race_id>.csv`, `charts/*.png`, `settings.json`

## Evaluation (proposal section 6)
```bash
python -m unittest discover tests -v      # functional + data-correctness tests
python benchmark.py --races 20            # completion rate, lap time, off-track %, collisions
python analytics.py                       # save charts and print a summary table
```
Sample benchmark output (6 races per level, 2 laps): AI completion 100%, off-track 0%,
average lap time Easy 17.6 s > Medium 13.0 s > Hard 10.0 s, and Medium collisions
drop from about 33 to about 3 per race with avoidance on.

## Tuning
Edit `DIFFICULTY` in `settings.py` (max_speed, reaction_delay, steering_noise,
corner_brake, nitro_use, avoid_dist). Edit `DEFAULT_CONTROL_POINTS` in `track.py`
to reshape the track.

## Not included / next steps
No online multiplayer, no sound, one track. Optional extensions from the proposal
(ML steering model with scikit-learn, OpenCV webcam steering) are not implemented.
