
import csv
import json
import os
from pathlib import Path

from settings import DATA_DIR

DEFAULT_SETTINGS = {"player_name": "Player", "difficulty": "Medium", "laps": 3, "obstacles": False}


class RecordManager:
    def __init__(self, data_dir=DATA_DIR):
        self.data_dir = Path(data_dir)
        self.history_file = self.data_dir / "race_history.json"
        self.leaderboard_file = self.data_dir / "leaderboard.csv"
        self.settings_file = self.data_dir / "settings.json"
        self.log_dir = self.data_dir / "speed_logs"
        self.chart_dir = self.data_dir / "charts"
        for d in (self.data_dir, self.log_dir, self.chart_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ json helpers
    def _write_json(self, path, obj):
        tmp = Path(str(path) + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)
        os.replace(tmp, path)                      # atomic: never leaves a half-written file

    def _read_json(self, path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return default

    # ------------------------------------------------------------ races
    def load_history(self):
        data = self._read_json(self.history_file, [])
        return data if isinstance(data, list) else []

    def speed_log_path(self, race_id):
        return self.log_dir / f"{race_id}.csv"

    def save_race(self, record, speed_log=None):
        history = self.load_history()
        history = [r for r in history if r.get("race_id") != record["race_id"]]
        history.append(record)
        self._write_json(self.history_file, history)
        if speed_log:
            with open(self.speed_log_path(record["race_id"]), "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(speed_log[0].keys()))
                writer.writeheader()
                writer.writerows(speed_log)
        self.export_leaderboard_csv()

    def latest_race_id(self):
        history = self.load_history()
        return history[-1]["race_id"] if history else None

    # ------------------------------------------------------------ leaderboard
    def leaderboard(self, difficulty=None, top=10):
        """Human wins sorted by total race time (fastest first)."""
        wins = [r for r in self.load_history()
                if r.get("winner") == "Human" and r.get("human_total_time") is not None
                and (difficulty is None or r.get("difficulty") == difficulty)]
        wins.sort(key=lambda r: r["human_total_time"])
        board = []
        for rank, r in enumerate(wins[:top], start=1):
            board.append({
                "rank": rank, "player_name": r["player_name"], "difficulty": r["difficulty"],
                "laps": r["laps"], "total_time": r["human_total_time"],
                "fastest_lap": r.get("human_fastest_lap"), "date": r["timestamp"][:10],
            })
        return board

    def export_leaderboard_csv(self):
        board = self.leaderboard(top=100)
        fields = ["rank", "player_name", "difficulty", "laps", "total_time", "fastest_lap", "date"]
        with open(self.leaderboard_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(board)

    # ------------------------------------------------------------ settings
    def load_settings(self):
        data = self._read_json(self.settings_file, {})
        merged = dict(DEFAULT_SETTINGS)
        if isinstance(data, dict):
            merged.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
        return merged

    def save_settings(self, settings):
        self._write_json(self.settings_file, settings)
