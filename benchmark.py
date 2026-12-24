"""
benchmark.py - headless evaluation of the AI (no window needed).

For every difficulty it runs N races against a "bot human" (Hard-level driver
standing in for the player) with collision avoidance ON and OFF, then reports
the metrics from the proposal: AI completion rate, average lap time, off-track
time, collisions per race and the stand-in player's win rate.

    python benchmark.py            # 10 races per level
    python benchmark.py --races 20 --laps 2
"""
import argparse

import pandas as pd

from car import BotPlayer
from race import Race
from settings import DATA_DIR, DIFFICULTY_NAMES
from track import RaceTrack


def run_one(track, difficulty, seed, laps, avoidance, obstacles):
    race = Race(track, difficulty, laps, obstacles=obstacles, seed=seed, avoidance=avoidance,
                countdown=0, stop_at_first=False,
                player_factory=lambda t, p, a: BotPlayer(t, p, a, "Hard", seed=seed + 1000))
    while race.state != "finished" and race.time < 300:
        race.update(1 / 60)
    rec = race.make_record()
    return {
        "difficulty": difficulty, "avoidance": avoidance, "seed": seed,
        "ai_completed": race.ai.finished and rec["ai_resets"] == 0,
        "ai_avg_lap": sum(rec["ai_lap_times"]) / max(len(rec["ai_lap_times"]), 1),
        "ai_off_track_pct": rec["ai_off_track_pct"],
        "collisions": rec["ai_collisions"],
        "bot_won": rec["winner"] == "Human",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--races", type=int, default=10)
    ap.add_argument("--laps", type=int, default=2)
    ap.add_argument("--obstacles", action="store_true", help="include traffic cones")
    args = ap.parse_args()

    track = RaceTrack()
    rows = [run_one(track, d, s, args.laps, av, args.obstacles)
            for d in DIFFICULTY_NAMES for av in (True, False) for s in range(args.races)]
    df = pd.DataFrame(rows)
    table = df.groupby(["difficulty", "avoidance"]).agg(
        ai_completion_pct=("ai_completed", lambda x: 100 * x.mean()),
        avg_lap_s=("ai_avg_lap", "mean"),
        off_track_pct=("ai_off_track_pct", "mean"),
        collisions_per_race=("collisions", "mean"),
        bot_win_rate_pct=("bot_won", lambda x: 100 * x.mean()),
    ).round(2).reset_index()
    table["difficulty"] = pd.Categorical(table["difficulty"], DIFFICULTY_NAMES, ordered=True)
    table = table.sort_values(["difficulty", "avoidance"], ascending=[True, False])
    print(table.to_string(index=False))
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "benchmark_results.csv"
    table.to_csv(out, index=False)
    print("saved", out)


if __name__ == "__main__":
    main()
