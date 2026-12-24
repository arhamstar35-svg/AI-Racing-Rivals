"""
ui.py - drawing helpers, the in-race HUD and the non-race screens.
"""
import math

import pygame

from settings import *


class Fonts:
    def __init__(self):
        self.small = pygame.font.Font(None, 24)
        self.body = pygame.font.Font(None, 32)
        self.medium = pygame.font.Font(None, 44)
        self.big = pygame.font.Font(None, 68)
        self.title = pygame.font.Font(None, 90)
        self.huge = pygame.font.Font(None, 160)


def draw_text(surface, text, font, color, pos, anchor="topleft", shadow=True):
    img = font.render(str(text), True, color)
    rect = img.get_rect(**{anchor: pos})
    if shadow:
        surface.blit(font.render(str(text), True, (0, 0, 0)), rect.move(2, 2))
    surface.blit(img, rect)
    return rect


def format_time(seconds):
    if seconds is None:
        return "--:--.--"
    m = int(seconds // 60)
    return f"{m:02d}:{seconds - 60 * m:05.2f}"


def draw_panel(surface, rect, alpha=175, border=(90, 100, 135)):
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*PANEL, alpha), panel.get_rect(), border_radius=14)
    pygame.draw.rect(panel, (*border, 255), panel.get_rect(), 2, border_radius=14)
    surface.blit(panel, rect.topleft)


def dim(surface, alpha=150):
    shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, alpha))
    surface.blit(shade, (0, 0))


def ordinal(n):
    return {1: "1st", 2: "2nd"}.get(n, f"{n}th")


# ---------------------------------------------------------------- speedometer
def draw_speedometer(surface, center, radius, kmh, fonts, max_kmh=SPEEDO_MAX_KMH):
    cx, cy = center
    draw_panel(surface, pygame.Rect(cx - radius - 14, cy - radius - 14, 2 * radius + 28, 2 * radius + 28), 190)
    start, sweep = math.radians(135), math.radians(270)

    def pt(angle, r):
        return cx + r * math.cos(angle), cy + r * math.sin(angle)

    steps = 60
    arc = [pt(start + sweep * i / steps, radius) for i in range(steps + 1)]
    pygame.draw.lines(surface, (90, 100, 135), False, arc, 4)
    frac = max(0.0, min(1.0, kmh / max_kmh))
    filled = [pt(start + sweep * i / steps, radius) for i in range(int(steps * frac) + 1)]
    if len(filled) > 1:
        colour = (90, 220, 120) if frac < 0.6 else (255, 190, 60) if frac < 0.85 else (240, 70, 70)
        pygame.draw.lines(surface, colour, False, filled, 6)
    for v in range(0, max_kmh + 1, 50):
        a = start + sweep * v / max_kmh
        pygame.draw.line(surface, WHITE, pt(a, radius - 12), pt(a, radius - 3), 2)
        draw_text(surface, v, fonts.small, (200, 205, 220), pt(a, radius - 26), "center", False)
    needle = start + sweep * frac
    pygame.draw.line(surface, (255, 80, 80), (cx, cy), pt(needle, radius - 18), 4)
    pygame.draw.circle(surface, (230, 230, 240), (cx, cy), 7)
    draw_text(surface, f"{int(kmh)}", fonts.medium, WHITE, (cx, cy + radius * 0.45), "center")
    draw_text(surface, "km/h", fonts.small, (170, 175, 195), (cx, cy + radius * 0.45 + 24), "center", False)


# ---------------------------------------------------------------- HUD
class HUD:
    def __init__(self, fonts):
        self.f = fonts

    def draw(self, surface, race):
        f, p, a = self.f, race.player, race.ai

        # top-left: lap / timer / best lap
        draw_panel(surface, pygame.Rect(12, 12, 250, 100))
        draw_text(surface, f"LAP {min(p.lap + 1, race.laps)}/{race.laps}", f.medium, WHITE, (26, 20))
        draw_text(surface, format_time(race.time if race.state != "countdown" else 0), f.body, GOLD, (26, 58))
        best = min(p.lap_times) if p.lap_times else None
        draw_text(surface, f"BEST {format_time(best)}", f.small, (190, 195, 215), (26, 86))

        # top-right: AI info and position
        draw_panel(surface, pygame.Rect(WIDTH - 262, 12, 250, 100))
        draw_text(surface, f"AI ({race.difficulty})", f.body, AI_COLOR, (WIDTH - 248, 20))
        draw_text(surface, f"LAP {min(a.lap + 1, race.laps)}/{race.laps}", f.body, WHITE, (WIDTH - 248, 52))
        pos = race.position_of(p)
        draw_text(surface, f"POSITION {ordinal(pos)}", f.small, GOLD if pos == 1 else (230, 150, 150),
                  (WIDTH - 248, 84))

        # bottom-left: nitro bar
        draw_panel(surface, pygame.Rect(12, HEIGHT - 70, 270, 56))
        draw_text(surface, "NITRO", f.small, (190, 195, 215), (26, HEIGHT - 63))
        bar = pygame.Rect(26, HEIGHT - 40, 240, 16)
        pygame.draw.rect(surface, (40, 44, 60), bar, border_radius=6)
        fill = bar.copy()
        fill.width = int(bar.width * p.nitro_energy / 100)
        colour = (80, 220, 255) if p.nitro_active else (255, 150, 40)
        if fill.width > 0:
            pygame.draw.rect(surface, colour, fill, border_radius=6)

        draw_speedometer(surface, (WIDTH - 100, HEIGHT - 100), 70, p.speed_kmh, f)

        if race.state == "countdown":
            n = max(1, math.ceil(race.countdown_left))
            draw_text(surface, n, f.huge, GOLD, (WIDTH // 2, HEIGHT // 2), "center")
        elif race.state == "racing" and race.time < 0.8:
            draw_text(surface, "GO!", f.huge, (90, 240, 120), (WIDTH // 2, HEIGHT // 2), "center")
        elif race.state == "finished":
            text = "YOU WIN!" if race.winner == "Human" else "AI WINS!"
            draw_text(surface, text, f.title, GOLD, (WIDTH // 2, HEIGHT // 2), "center")


# ---------------------------------------------------------------- screens
def draw_menu(surface, fonts, items, selected, editing_name):
    dim(surface, 140)
    draw_text(surface, "AI RACING RIVALS", fonts.title, GOLD, (WIDTH // 2, 80), "center")
    draw_text(surface, "Human vs Computer", fonts.medium, WHITE, (WIDTH // 2, 135), "center")
    panel = pygame.Rect(WIDTH // 2 - 250, 190, 500, 40 + 52 * len(items))
    draw_panel(surface, panel, 200)
    for i, (label, value) in enumerate(items):
        y = panel.y + 40 + 52 * i
        active = i == selected
        colour = GOLD if active else WHITE
        if active:
            pygame.draw.rect(surface, (50, 58, 90), (panel.x + 14, y - 18, panel.width - 28, 42), border_radius=8)
        draw_text(surface, label, fonts.body, colour, (panel.x + 34, y), "midleft")
        if value is not None:
            shown = f"< {value} >" if label != "Player Name" else f"{value}{'_' if editing_name else ''}"
            draw_text(surface, shown, fonts.body, colour, (panel.right - 34, y), "midright")
    draw_text(surface, "UP/DOWN select   LEFT/RIGHT change   ENTER confirm",
              fonts.small, (200, 205, 220), (WIDTH // 2, HEIGHT - 50), "center")
    draw_text(surface, "Drive: Arrows/WASD   Nitro: SPACE/SHIFT   Pause: ESC",
              fonts.small, (200, 205, 220), (WIDTH // 2, HEIGHT - 26), "center")


def draw_pause(surface, fonts):
    dim(surface, 160)
    draw_text(surface, "PAUSED", fonts.big, GOLD, (WIDTH // 2, HEIGHT // 2 - 60), "center")
    draw_text(surface, "ESC resume    R restart    M main menu", fonts.body, WHITE,
              (WIDTH // 2, HEIGHT // 2 + 10), "center")


def draw_results(surface, fonts, race, record, saved_note=""):
    dim(surface, 190)
    won = race.winner == "Human"
    draw_text(surface, "YOU WIN!" if won else "AI WINS!", fonts.title,
              (90, 240, 120) if won else (240, 90, 90), (WIDTH // 2, 70), "center")
    panel = pygame.Rect(WIDTH // 2 - 330, 130, 660, 440)
    draw_panel(surface, panel, 215)
    x0 = panel.x + 40
    draw_text(surface, "LAP", fonts.body, (170, 175, 195), (x0, panel.y + 22))
    draw_text(surface, "YOU", fonts.body, HUMAN_COLOR, (x0 + 220, panel.y + 22), "topright")
    draw_text(surface, "AI", fonts.body, AI_COLOR, (x0 + 420, panel.y + 22), "topright")
    h, a = record["human_lap_times"], record["ai_lap_times"]
    fastest_h, fastest_a = record["human_fastest_lap"], record["ai_fastest_lap"]
    for i in range(race.laps):
        y = panel.y + 62 + 34 * i
        th = h[i] if i < len(h) else None
        ta = a[i] if i < len(a) else None
        draw_text(surface, i + 1, fonts.body, WHITE, (x0, y))
        draw_text(surface, format_time(th), fonts.body, GOLD if th and th == fastest_h else WHITE,
                  (x0 + 220, y), "topright")
        draw_text(surface, format_time(ta), fonts.body, GOLD if ta and ta == fastest_a else WHITE,
                  (x0 + 420, y), "topright")
    y = panel.y + 62 + 34 * race.laps + 14
    pygame.draw.line(surface, (90, 100, 135), (x0, y), (panel.right - 40, y), 2)
    draw_text(surface, "TOTAL", fonts.body, WHITE, (x0, y + 12))
    draw_text(surface, format_time(record["human_total_time"]) if record["human_total_time"] else "DNF",
              fonts.body, WHITE, (x0 + 220, y + 12), "topright")
    draw_text(surface, format_time(record["ai_total_time"]) if record["ai_total_time"] else "DNF",
              fonts.body, WHITE, (x0 + 420, y + 12), "topright")
    draw_text(surface, f"Fastest lap: you {format_time(fastest_h)}   AI {format_time(fastest_a)}",
              fonts.small, (200, 205, 220), (x0, y + 54))
    draw_text(surface, f"Collisions: you {record['human_collisions']}   AI {record['ai_collisions']}"
              f"      Off-track: you {record['human_off_track_pct']:.1f}%   AI {record['ai_off_track_pct']:.1f}%",
              fonts.small, (200, 205, 220), (x0, y + 80))
    if saved_note:
        draw_text(surface, saved_note, fonts.small, (120, 230, 150), (x0, y + 106))
    draw_text(surface, "ENTER race again   S save charts (PNG)   L leaderboard   M menu",
              fonts.body, WHITE, (WIDTH // 2, HEIGHT - 70), "center")


def draw_leaderboard(surface, fonts, board, filter_name):
    dim(surface, 190)
    draw_text(surface, "LEADERBOARD", fonts.title, GOLD, (WIDTH // 2, 60), "center")
    draw_text(surface, f"Difficulty: {filter_name}   (TAB to change)", fonts.body, WHITE,
              (WIDTH // 2, 115), "center")
    panel = pygame.Rect(60, 150, WIDTH - 120, 440)
    draw_panel(surface, panel, 215)
    cols = [("#", 20), ("PLAYER", 70), ("LEVEL", 300), ("LAPS", 410), ("TOTAL", 500), ("BEST LAP", 640), ("DATE", 780)]
    for name, dx in cols:
        draw_text(surface, name, fonts.small, (170, 175, 195), (panel.x + dx, panel.y + 18))
    if not board:
        draw_text(surface, "No winning races recorded yet - beat the AI to get on the board!",
                  fonts.body, WHITE, panel.center, "center")
    for i, e in enumerate(board):
        y = panel.y + 52 + 38 * i
        colour = GOLD if i == 0 else WHITE
        values = [e["rank"], e["player_name"], e["difficulty"], e["laps"], format_time(e["total_time"]),
                  format_time(e["fastest_lap"]), e["date"]]
        for (_, dx), v in zip(cols, values):
            draw_text(surface, v, fonts.body, colour, (panel.x + dx, y))
    draw_text(surface, "ESC back", fonts.body, WHITE, (WIDTH // 2, HEIGHT - 50), "center")


def draw_analytics(surface, fonts, title, chart_surface, page, total):
    dim(surface, 215)
    draw_text(surface, f"ANALYTICS - {title}  ({page + 1}/{total})", fonts.medium, GOLD,
              (WIDTH // 2, 40), "center")
    if chart_surface is not None:
        surface.blit(chart_surface, chart_surface.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 5)))
    draw_text(surface, "LEFT/RIGHT change chart   S save PNGs   ESC back", fonts.small, WHITE,
              (WIDTH // 2, HEIGHT - 22), "center")
