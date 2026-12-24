"""
analytics.py - Pandas/NumPy analysis and Matplotlib charts of Human vs AI performance.

Charts are built with matplotlib's object API (no pyplot) and the Agg backend,
so they can be drawn inside the pygame window or saved as PNG files.

Command line:  python analytics.py [--race RACE_ID]   -> saves PNGs in data/charts
"""
import argparse

import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from records import RecordManager
from settings import HUMAN_COLOR, AI_COLOR, DIFFICULTY_NAMES

HUMAN_C = "#e63946"
AI_C = "#4895ef"
BG = "#10131c"
FG = "#e8eaf0"
GRID = "#2c3245"


def _new_figure(title, size=(9.4, 5.4)):
    fig = Figure(figsize=size, dpi=100, facecolor=BG)
    ax = fig.subplots()
    ax.set_facecolor("#171b28")
    ax.set_title(title, color=FG, fontsize=15, pad=12)
    ax.tick_params(colors=FG)
    for side in ax.spines.values():
        side.set_color(GRID)
    ax.grid(True, color=GRID, linewidth=0.7, alpha=0.8)
    ax.xaxis.label.set_color(FG)
    ax.yaxis.label.set_color(FG)
    return fig, ax


def _style_legend(ax):
    leg = ax.legend(facecolor="#171b28", edgecolor=GRID)
    for text in leg.get_texts():
        text.set_color(FG)


class Analytics:
    def __init__(self, records=None):
        self.records = records or RecordManager()

    # ------------------------------------------------------------ data
    def history_df(self):
        return pd.DataFrame(self.records.load_history())

    def lap_dataframe(self):
        """Long table: one row per lap per driver."""
        rows = []
        for r in self.records.load_history():
            for who in ("human", "ai"):
                for i, t in enumerate(r.get(f"{who}_lap_times", []), start=1):
                    rows.append({"race_id": r["race_id"], "difficulty": r["difficulty"],
                                 "driver": "Human" if who == "human" else "AI",
                                 "lap": i, "lap_time": t})
        return pd.DataFrame(rows, columns=["race_id", "difficulty", "driver", "lap", "lap_time"])

    def summary_table(self):
        """Per-difficulty summary: races, human win rate, mean lap times, collisions."""
        df = self.history_df()
        if df.empty:
            return pd.DataFrame()
        laps = self.lap_dataframe()
        rows = []
        for diff in DIFFICULTY_NAMES:
            sub = df[df["difficulty"] == diff]
            if sub.empty:
                continue
            lp = laps[laps["difficulty"] == diff]
            rows.append({
                "difficulty": diff,
                "races": len(sub),
                "human_win_rate_%": round(100.0 * float(np.mean(sub["winner"] == "Human")), 1),
                "avg_human_lap_s": round(float(lp[lp.driver == "Human"].lap_time.mean()), 2),
                "avg_ai_lap_s": round(float(lp[lp.driver == "AI"].lap_time.mean()), 2),
                "avg_human_collisions": round(float(sub["human_collisions"].mean()), 2),
                "avg_ai_off_track_%": round(float(sub["ai_off_track_pct"].mean()), 2),
            })
        return pd.DataFrame(rows)

    # ------------------------------------------------------------ charts
    def empty_figure(self, message="No race data yet - play a race first!", title=""):
        fig, ax = _new_figure(title)
        ax.grid(False)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.text(0.5, 0.5, message, color=FG, ha="center", va="center", fontsize=16,
                transform=ax.transAxes)
        return fig

    def _pick_race(self, race_id):
        return race_id or self.records.latest_race_id()

    def chart_speed_vs_time(self, race_id=None):
        race_id = self._pick_race(race_id)
        title = "Speed vs Time (Human vs AI)"
        path = self.records.speed_log_path(race_id) if race_id else None
        if not path or not path.exists():
            return self.empty_figure(title=title)
        df = pd.read_csv(path)
        fig, ax = _new_figure(f"{title} - race {race_id}")
        ax.plot(df["time"], df["human_speed_kmh"], color=HUMAN_C, label="Human", linewidth=2)
        ax.plot(df["time"], df["ai_speed_kmh"], color=AI_C, label="AI", linewidth=2)
        ax.set_xlabel("Race time (s)")
        ax.set_ylabel("Speed (km/h)")
        _style_legend(ax)
        return fig

    def chart_lap_times(self, race_id=None):
        race_id = self._pick_race(race_id)
        title = "Lap-Time Comparison"
        laps = self.lap_dataframe()
        laps = laps[laps["race_id"] == race_id] if race_id else laps
        if laps.empty:
            return self.empty_figure(title=title)
        fig, ax = _new_figure(f"{title} - race {race_id}")
        n = int(laps["lap"].max())
        x = np.arange(1, n + 1)
        width = 0.38
        for k, (who, colour) in enumerate((("Human", HUMAN_C), ("AI", AI_C))):
            sub = laps[laps.driver == who].set_index("lap")["lap_time"]
            vals = [sub.get(i, np.nan) for i in x]
            bars = ax.bar(x + (k - 0.5) * width, vals, width, color=colour, label=who)
            for b, v in zip(bars, vals):
                if not np.isnan(v):
                    ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.1f}", ha="center",
                            va="bottom", color=FG, fontsize=9)
        ax.set_xticks(x)
        ax.set_xlim(0.4, n + 0.6)
        ax.set_xlabel("Lap")
        ax.set_ylabel("Lap time (s)")
        _style_legend(ax)
        return fig

    def chart_fastest_laps(self):
        title = "Fastest Lap by Difficulty"
        laps = self.lap_dataframe()
        if laps.empty:
            return self.empty_figure(title=title)
        fig, ax = _new_figure(title)
        diffs = [d for d in DIFFICULTY_NAMES if d in set(laps["difficulty"])]
        x = np.arange(len(diffs))
        width = 0.38
        for k, (who, colour) in enumerate((("Human", HUMAN_C), ("AI", AI_C))):
            vals = [laps[(laps.difficulty == d) & (laps.driver == who)]["lap_time"].min() for d in diffs]
            vals = [float(v) if not pd.isna(v) else 0.0 for v in vals]
            bars = ax.bar(x + (k - 0.5) * width, vals, width, color=colour, label=who)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.2f}", ha="center", va="bottom",
                        color=FG, fontsize=9)
        ax.set_xticks(x)
        ax.set_xticklabels(diffs)
        ax.set_ylabel("Fastest lap (s)")
        _style_legend(ax)
        return fig

    def chart_win_rate(self):
        title = "Human Win Rate by Difficulty"
        df = self.history_df()
        if df.empty:
            return self.empty_figure(title=title)
        fig, ax = _new_figure(title)
        diffs = [d for d in DIFFICULTY_NAMES if d in set(df["difficulty"])]
        rates, counts = [], []
        for d in diffs:
            sub = df[df["difficulty"] == d]
            rates.append(100.0 * float(np.mean(sub["winner"] == "Human")))
            counts.append(len(sub))
        bars = ax.bar(diffs, rates, color=["#5cb85c", "#f0ad4e", "#d9534f"][:len(diffs)])
        for b, r, c in zip(bars, rates, counts):
            ax.text(b.get_x() + b.get_width() / 2, r + 1, f"{r:.0f}%  ({c} races)", ha="center",
                    color=FG, fontsize=11)
        ax.set_ylim(0, 115)
        ax.set_ylabel("Human wins (%)")
        return fig

    def all_charts(self, race_id=None):
        return [
            ("Speed vs Time", lambda: self.chart_speed_vs_time(race_id)),
            ("Lap-time comparison", lambda: self.chart_lap_times(race_id)),
            ("Fastest laps", self.chart_fastest_laps),
            ("Win rate", self.chart_win_rate),
        ]

    def save_all(self, race_id=None):
        paths = []
        for title, make in self.all_charts(race_id):
            fig = make()
            path = self.records.chart_dir / (title.lower().replace(" ", "_").replace("-", "_") + ".png")
            fig.savefig(path, facecolor=fig.get_facecolor())
            paths.append(path)
        table = self.summary_table()
        if not table.empty:
            table.to_csv(self.records.chart_dir / "summary.csv", index=False)
        return paths

    # ------------------------------------------------------------ pygame bridge
    @staticmethod
    def figure_to_surface(fig, size):
        """Render a matplotlib Figure into a pygame Surface of the given pixel size."""
        import pygame
        dpi = 100
        fig.set_dpi(dpi)
        fig.set_size_inches(size[0] / dpi, size[1] / dpi)
        canvas = FigureCanvasAgg(fig)
        canvas.draw()
        w, h = canvas.get_width_height()
        data = np.asarray(canvas.buffer_rgba()).tobytes()
        return pygame.image.frombuffer(data, (w, h), "RGBA").convert_alpha() \
            if pygame.display.get_surface() else pygame.image.frombuffer(data, (w, h), "RGBA")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create AI Racing Rivals charts")
    parser.add_argument("--race", help="race id to chart (default: latest)")
    args = parser.parse_args()
    an = Analytics()
    for p in an.save_all(args.race):
        print("saved", p)
    summary = an.summary_table()
    print(summary.to_string(index=False) if not summary.empty else "No race data yet.")
