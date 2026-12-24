"""
game.py - Game: screen state machine and main loop.

States: menu, race, paused, results, leaderboard, analytics
"""
import sys

import pygame

from analytics import Analytics
from car import BotPlayer
from race import Race
from records import RecordManager
from settings import *
from track import RaceTrack
from ui import (Fonts, HUD, draw_menu, draw_pause, draw_results, draw_leaderboard,
                draw_analytics)

MENU_ITEMS = ["Start Race", "Select Difficulty", "Laps", "Obstacles", "Player Name",
              "Leaderboard", "Analytics", "Quit"]


class Game:
    def __init__(self, data_dir=DATA_DIR):
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = Fonts()
        self.hud = HUD(self.fonts)

        self.track = RaceTrack()
        self.records = RecordManager(data_dir)
        self.analytics = Analytics(self.records)
        self.settings = self.records.load_settings()
        if self.settings["difficulty"] not in DIFFICULTY:
            self.settings["difficulty"] = "Medium"
        if self.settings["laps"] not in LAP_OPTIONS:
            self.settings["laps"] = DEFAULT_LAPS

        self.state = "menu"
        self.selected = 0
        self.editing_name = False
        self.race = None
        self.last_record = None
        self.saved_note = ""
        self.lb_filter = 0                      # 0 = all, then each difficulty
        self.chart_page = 0
        self.chart_cache = {}
        self.show_fps = False
        self.running = True
        self._new_demo()

    # ------------------------------------------------------------ setup helpers
    def _new_demo(self):
        """Background demo: two AI cars lapping the track behind the menu."""
        self.demo = Race(self.track, "Medium", laps=999, countdown=0, seed=3, stop_at_first=False,
                         player_factory=lambda t, p, a: BotPlayer(t, p, a, "Hard", seed=5))

    def start_race(self):
        s = self.settings
        self.race = Race(self.track, s["difficulty"], s["laps"], s["player_name"] or "Player",
                         obstacles=s["obstacles"])
        self.saved_note = ""
        self.last_record = None
        self.state = "race"

    def finish_race(self):
        rec = self.race.make_record()
        self.records.save_race(rec, self.race.speed_log)
        self.last_record = rec
        self.saved_note = "Result saved to race history and leaderboard."
        self.chart_cache.clear()
        self.state = "results"

    # ------------------------------------------------------------ events
    def handle_event(self, e):
        if e.type == pygame.QUIT:
            self.running = False
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_F3:
                self.show_fps = not self.show_fps
            handler = getattr(self, f"_key_{self.state}", None)
            if handler:
                handler(e)

    def _menu_value(self, i):
        s = self.settings
        return [None, s["difficulty"], s["laps"], "On" if s["obstacles"] else "Off", s["player_name"],
                None, None, None][i]

    def _change(self, i, d):
        s = self.settings
        if i == 1:
            s["difficulty"] = DIFFICULTY_NAMES[(DIFFICULTY_NAMES.index(s["difficulty"]) + d) % len(DIFFICULTY_NAMES)]
        elif i == 2:
            s["laps"] = LAP_OPTIONS[(LAP_OPTIONS.index(s["laps"]) + d) % len(LAP_OPTIONS)]
        elif i == 3:
            s["obstacles"] = not s["obstacles"]
        self.records.save_settings(s)

    def _key_menu(self, e):
        s = self.settings
        if self.editing_name:
            if e.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                self.editing_name = False
                s["player_name"] = s["player_name"].strip() or "Player"
                self.records.save_settings(s)
            elif e.key == pygame.K_BACKSPACE:
                s["player_name"] = s["player_name"][:-1]
            elif e.unicode and e.unicode.isprintable() and len(s["player_name"]) < 12:
                s["player_name"] += e.unicode
            return
        if e.key == pygame.K_UP:
            self.selected = (self.selected - 1) % len(MENU_ITEMS)
        elif e.key == pygame.K_DOWN:
            self.selected = (self.selected + 1) % len(MENU_ITEMS)
        elif e.key == pygame.K_LEFT:
            self._change(self.selected, -1)
        elif e.key == pygame.K_RIGHT:
            self._change(self.selected, +1)
        elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
            i = self.selected
            if i == 0:
                self.start_race()
            elif i in (1, 2, 3):
                self._change(i, +1)
            elif i == 4:
                self.editing_name = True
            elif i == 5:
                self.state = "leaderboard"
            elif i == 6:
                self.open_analytics()
            elif i == 7:
                self.running = False

    def _key_race(self, e):
        if e.key == pygame.K_ESCAPE and self.race.state != "finished":
            self.state = "paused"

    def _key_paused(self, e):
        if e.key == pygame.K_ESCAPE:
            self.state = "race"
        elif e.key == pygame.K_r:
            self.start_race()
        elif e.key == pygame.K_m:
            self.state = "menu"

    def _key_results(self, e):
        if e.key in (pygame.K_RETURN, pygame.K_r):
            self.start_race()
        elif e.key in (pygame.K_m, pygame.K_ESCAPE):
            self.state = "menu"
        elif e.key == pygame.K_l:
            self.state = "leaderboard"
        elif e.key == pygame.K_s:
            paths = self.analytics.save_all(self.last_record["race_id"] if self.last_record else None)
            self.saved_note = f"Charts saved to {paths[0].parent}"

    def _key_leaderboard(self, e):
        if e.key == pygame.K_ESCAPE:
            self.state = "menu"
        elif e.key == pygame.K_TAB:
            self.lb_filter = (self.lb_filter + 1) % (len(DIFFICULTY_NAMES) + 1)

    def open_analytics(self):
        self.chart_page = 0
        self.chart_cache.clear()
        self.state = "analytics"

    def _key_analytics(self, e):
        n = len(self.analytics.all_charts())
        if e.key == pygame.K_ESCAPE:
            self.state = "menu"
        elif e.key == pygame.K_RIGHT:
            self.chart_page = (self.chart_page + 1) % n
        elif e.key == pygame.K_LEFT:
            self.chart_page = (self.chart_page - 1) % n
        elif e.key == pygame.K_s:
            self.analytics.save_all()

    # ------------------------------------------------------------ update / draw
    def update(self, dt):
        if self.state == "race":
            self.race.player.set_keys(pygame.key.get_pressed())
            self.race.update(dt)
            if self.race.state == "finished" and self.race.after_finish > 1.8:
                self.finish_race()
        elif self.state in ("menu", "leaderboard", "analytics", "results"):
            self.demo.update(dt)

    def _chart_surface(self):
        title, make = self.analytics.all_charts()[self.chart_page]
        if self.chart_page not in self.chart_cache:
            size = (WIDTH - 80, HEIGHT - 110)
            self.chart_cache[self.chart_page] = Analytics.figure_to_surface(make(), size)
        return title, self.chart_cache[self.chart_page]

    def draw(self):
        scr = self.screen
        self.track.draw(scr)
        if self.state in ("race", "paused"):
            for cone in self.race.obstacles:
                pygame.draw.circle(scr, CONE_COLOR, (int(cone[0]), int(cone[1])), CONE_RADIUS)
                pygame.draw.circle(scr, WHITE, (int(cone[0]), int(cone[1])), CONE_RADIUS - 4)
            self.race.ai.draw(scr)
            self.race.player.draw(scr)
            self.hud.draw(scr, self.race)
            if self.state == "paused":
                draw_pause(scr, self.fonts)
        else:
            for car in self.demo.cars:
                car.draw(scr)
            if self.state == "menu":
                items = [(label, self._menu_value(i)) for i, label in enumerate(MENU_ITEMS)]
                draw_menu(scr, self.fonts, items, self.selected, self.editing_name)
            elif self.state == "results":
                draw_results(scr, self.fonts, self.race, self.last_record, self.saved_note)
            elif self.state == "leaderboard":
                name = "All" if self.lb_filter == 0 else DIFFICULTY_NAMES[self.lb_filter - 1]
                board = self.records.leaderboard(None if self.lb_filter == 0 else name)
                draw_leaderboard(scr, self.fonts, board, name)
            elif self.state == "analytics":
                title, surf = self._chart_surface()
                draw_analytics(scr, self.fonts, title, surf, self.chart_page, len(self.analytics.all_charts()))
        if self.show_fps:
            txt = self.fonts.small.render(f"{self.clock.get_fps():.0f} FPS", True, (255, 255, 0))
            scr.blit(txt, (WIDTH // 2 - 20, 6))

    def run(self):
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()
        sys.exit()
