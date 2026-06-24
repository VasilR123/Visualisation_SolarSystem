from __future__ import annotations

from math import cos, sin, tau

import pygame

from .simulation import SolarSystem


HELP_LINES = [
    "show earth / focus on mars",
    "show all planets",
    "speed up time / slow down time",
    "stop mars / resume mars",
    "move earth to mars orbit / swap earth and mars",
    "teleport venus to jupiter",
    "reverse earth orbit / reverse all planet orbits",
    "freeze mercury in place / double mars size",
    "turn earth into a gas giant / convert mars into a moon",
    "clone earth / spawn rogue planet / eject mars from solar system",
    "create black hole near saturn / create black hole at system center",
    "create second sun / create binary star system / remove the sun",
    "supernova the sun / create red giant sun / create white dwarf sun",
    "spawn 100 random asteroids",
    "add moon to mars / remove earth moon",
    "create ring around earth / add 5 moons to venus",
    "enlarge earth moon / move moon closer to earth / move moon away from earth",
    "show orbits / hide orbits",
    "tell me about jupiter",
    "make mars icy / turn neptune into a fire planet",
    "add planet Nova / create an ice planet called Artemis",
    "shrink mars / reduce jupiter volume",
    "collide mars with earth / crash venus into jupiter",
    "graze mars with earth / merge venus with jupiter / destroy mars with earth",
    "send asteroid to mars / large asteroid strike earth",
    "meteor shower on venus",
    "explode the sun",
    "Ctrl+O: orbits, F11: fullscreen, Shift+Enter: newline, Esc: close",
]


class Renderer:
    def __init__(self, width: int = 1366, height: int = 850) -> None:
        self.width = width
        self.height = height
        self.scene_height = height - 190
        self.zoom = 1.35
        self.camera = (0.0, 0.0, 0.0)
        self.camera_distance = 820.0
        self.font: pygame.font.Font | None = None
        self.small_font: pygame.font.Font | None = None
        self.title_font: pygame.font.Font | None = None

    def setup_fonts(self) -> None:
        self.font = pygame.font.SysFont("segoeui", 18)
        self.small_font = pygame.font.SysFont("segoeui", 14)
        self.title_font = pygame.font.SysFont("segoeui", 24, bold=True)

    def resize(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

    def draw(
        self,
        surface: pygame.Surface,
        system: SolarSystem,
        command_text: str,
        show_help: bool = False,
        chat_collapsed: bool = False,
    ) -> None:
        if self.font is None:
            self.setup_fonts()
        self.width, self.height = surface.get_size()
        self.scene_height = max(360, self.height - self._command_bar_height())
        self._update_camera(system)
        surface.fill((8, 10, 18))
        self._draw_star_field(surface)
        positions = system.body_positions_3d()

        if system.show_orbits:
            self._draw_orbits(surface, system, positions)

        draw_items = []
        for body in system.bodies:
            draw_items.append((positions[body.name][2], body, positions[body.name], body.name == system.focus_name))
            self._collect_satellite_draw_items(body, positions, system.focus_name, draw_items)
        for _, body, position, selected in sorted(draw_items, key=lambda item: item[0]):
            self._draw_body(surface, body, position, selected=selected)

        self._draw_effects(surface, system.effects)

        if show_help:
            self._draw_help(surface)

        self._draw_top_controls(surface, system)
        self._draw_command_bar(surface, system, command_text)

    def world_to_screen(self, pos: tuple[float, ...]) -> tuple[int, int]:
        x, y, _depth, scale = self.project(pos)
        return (x, y)

    def project(self, pos: tuple[float, ...]) -> tuple[int, int, float, float]:
        z = pos[2] if len(pos) > 2 else 0.0
        rel_x = pos[0] - self.camera[0]
        rel_y = pos[1] - self.camera[1]
        rel_z = z - self.camera[2]
        perspective = self.camera_distance / max(180.0, self.camera_distance + rel_z)
        return (
            int(self.width / 2 + rel_x * self.zoom * perspective),
            int(self.scene_height / 2 + rel_y * self.zoom * perspective),
            rel_z,
            perspective,
        )

    def _update_camera(self, system: SolarSystem) -> None:
        if system.focus_name:
            self.camera = system.body_positions_3d().get(system.focus_name, (0.0, 0.0, 0.0))
        else:
            self.camera = (0.0, 0.0, 0.0)

    def _draw_star_field(self, surface: pygame.Surface) -> None:
        star_count = max(120, (self.width * self.scene_height) // 9000)
        for index in range(star_count):
            x = (index * 97) % self.width
            y = (index * 53) % self.scene_height
            shade = 55 + (index * 17) % 130
            surface.set_at((x, y), (shade, shade, shade + 20))

    def _draw_orbits(self, surface: pygame.Surface, system: SolarSystem, positions: dict[str, tuple[float, float, float]]) -> None:
        orbit_color = (55, 65, 88)
        for body in system.bodies:
            if body.orbit_radius > 0:
                self._draw_orbit_path(surface, (0.0, 0.0, 0.0), body.orbit_radius, body.inclination, orbit_color)
            self._draw_satellite_orbits(surface, body, positions)

    def _draw_satellite_orbits(self, surface: pygame.Surface, parent, positions: dict[str, tuple[float, float, float]]) -> None:
        for satellite in parent.satellites:
            self._draw_orbit_path(surface, positions[parent.name], satellite.orbit_radius, satellite.inclination, (65, 75, 95))
            self._draw_satellite_orbits(surface, satellite, positions)

    def _collect_satellite_draw_items(self, parent, positions: dict[str, tuple[float, float, float]], focus_name: str | None, draw_items: list) -> None:
        for satellite in parent.satellites:
            draw_items.append((positions[satellite.name][2], satellite, positions[satellite.name], satellite.name == focus_name))
            self._collect_satellite_draw_items(satellite, positions, focus_name, draw_items)

    def _draw_orbit_path(self, surface: pygame.Surface, center: tuple[float, float, float], radius: float, inclination: float, color: tuple[int, int, int]) -> None:
        points: list[tuple[int, int]] = []
        for step in range(97):
            angle = tau * step / 96
            flat_y = sin(angle) * radius
            point = (
                center[0] + cos(angle) * radius,
                center[1] + flat_y * cos(inclination),
                center[2] + flat_y * sin(inclination),
            )
            points.append(self.world_to_screen(point))
        if len(points) > 1:
            pygame.draw.aalines(surface, color, True, points)

    def _draw_body(self, surface: pygame.Surface, body, position: tuple[float, float, float], selected: bool = False) -> None:
        screen_x, screen_y, _depth, perspective = self.project(position)
        screen = (screen_x, screen_y)
        radius = max(2, int(body.radius * self.zoom * perspective))
        if selected:
            pygame.draw.circle(surface, (112, 184, 255), screen, radius + 9, 2)
        if body.theme == "black_hole":
            self._draw_black_hole(surface, screen, radius)
            if self.small_font:
                label = self.small_font.render(body.name, True, (225, 230, 240))
                surface.blit(label, (screen[0] + radius + 4, screen[1] - 8))
            return
        self._draw_glow(surface, screen, radius, body.color)
        self._draw_gradient_disc(surface, screen, radius, body.color)
        self._draw_planet_details(surface, body, screen, radius)

        if body.name == "Saturn" or body.has_ring:
            ring_rect = pygame.Rect(0, 0, radius * 4, max(4, radius))
            ring_rect.center = screen
            pygame.draw.ellipse(surface, (222, 202, 148), ring_rect, 2)
            inner_ring = ring_rect.inflate(-radius, -max(2, radius // 2))
            pygame.draw.ellipse(surface, (118, 104, 84), inner_ring, 1)

        if body.theme == "ice":
            pygame.draw.arc(surface, (235, 255, 255), pygame.Rect(screen[0] - radius, screen[1] - radius // 2, radius * 2, radius), 0.1, 2.8, 2)
        elif body.theme == "fire":
            pygame.draw.circle(surface, (255, 200, 80), (screen[0] - radius // 3, screen[1] - radius // 4), max(2, radius // 4))
            pygame.draw.circle(surface, (255, 80, 40), (screen[0] + radius // 4, screen[1] + radius // 5), max(2, radius // 5))
        elif body.theme in ("star", "red_giant", "white_dwarf"):
            pygame.draw.circle(surface, (255, 245, 180), screen, max(2, radius // 3), 1)

        if self.small_font:
            label = self.small_font.render(body.name + (" [stop]" if body.stopped else ""), True, (225, 230, 240))
            surface.blit(label, (screen[0] + radius + 4, screen[1] - 8))

    def _draw_black_hole(self, surface: pygame.Surface, screen: tuple[int, int], radius: int) -> None:
        pygame.draw.circle(surface, (116, 80, 220), screen, radius + 12, 2)
        pygame.draw.ellipse(surface, (195, 120, 255), pygame.Rect(screen[0] - radius * 2, screen[1] - radius // 2, radius * 4, radius), 2)
        pygame.draw.circle(surface, (2, 2, 7), screen, radius)
        pygame.draw.circle(surface, (25, 25, 38), screen, radius, 1)

    def _draw_glow(self, surface: pygame.Surface, screen: tuple[int, int], radius: int, color: tuple[int, int, int]) -> None:
        glow = pygame.Surface((radius * 5, radius * 5), pygame.SRCALPHA)
        center = (glow.get_width() // 2, glow.get_height() // 2)
        for step in range(3, 0, -1):
            pygame.draw.circle(glow, (*color, 18 * step), center, radius + step * 5)
        surface.blit(glow, glow.get_rect(center=screen))

    def _draw_gradient_disc(self, surface: pygame.Surface, screen: tuple[int, int], radius: int, color: tuple[int, int, int]) -> None:
        for current in range(radius, 0, -1):
            ratio = current / max(radius, 1)
            shaded = self._mix_color(self._shade_color(color, 0.55 + ratio * 0.45), (255, 255, 255), (1 - ratio) * 0.18)
            offset = int((1 - ratio) * radius * 0.28)
            pygame.draw.circle(surface, shaded, (screen[0] - offset, screen[1] - offset), current)
        pygame.draw.circle(surface, self._shade_color(color, 0.55), screen, radius, 1)
        pygame.draw.circle(surface, (255, 255, 255), (screen[0] - radius // 3, screen[1] - radius // 3), max(1, radius // 4), 1)

    def _draw_planet_details(self, surface: pygame.Surface, body, screen: tuple[int, int], radius: int) -> None:
        if radius < 5:
            return
        if body.name == "Earth" or body.theme == "forest":
            pygame.draw.circle(surface, (64, 180, 116), (screen[0] - radius // 4, screen[1]), max(2, radius // 3))
            pygame.draw.circle(surface, (46, 145, 98), (screen[0] + radius // 4, screen[1] - radius // 5), max(2, radius // 4))
            pygame.draw.arc(surface, (215, 245, 255), pygame.Rect(screen[0] - radius, screen[1] - radius // 2, radius * 2, radius), 0.2, 2.5, 1)
        elif body.name == "Mars":
            pygame.draw.circle(surface, (118, 45, 36), (screen[0] + radius // 4, screen[1] - radius // 5), max(2, radius // 4))
            pygame.draw.circle(surface, (238, 190, 150), (screen[0] - radius // 3, screen[1] + radius // 4), max(1, radius // 6))
        elif body.name == "Jupiter":
            for offset in (-radius // 2, 0, radius // 2):
                pygame.draw.line(surface, (245, 214, 174), (screen[0] - radius + 2, screen[1] + offset), (screen[0] + radius - 2, screen[1] + offset), 2)
            pygame.draw.circle(surface, (185, 75, 55), (screen[0] + radius // 3, screen[1] + radius // 5), max(2, radius // 5))
        elif body.name in ("Uranus", "Neptune") or body.theme == "ice":
            pygame.draw.arc(surface, (220, 250, 255), pygame.Rect(screen[0] - radius, screen[1] - radius // 3, radius * 2, radius), 0.0, 3.1, 2)
        elif body.theme == "desert":
            for offset in (-radius // 3, radius // 4):
                pygame.draw.arc(surface, (244, 205, 132), pygame.Rect(screen[0] - radius, screen[1] + offset - radius // 3, radius * 2, radius), 0.1, 3.0, 1)

    def _draw_effects(self, surface: pygame.Surface, effects: list[dict]) -> None:
        for effect in effects:
            age = effect.get("age", 0.0)
            life = max(effect.get("life", 1.0), 0.01)
            progress = min(age / life, 1.0)
            if effect.get("type") == "explosion":
                center = self.world_to_screen(effect.get("center", (0.0, 0.0)))
                mode = effect.get("mode", "normal")
                color = {"graze": (120, 210, 255), "merge": (190, 130, 255), "destroy": (255, 70, 50)}.get(mode, (255, 120, 60))
                self._draw_explosion(surface, center, progress, color, 56 if mode != "destroy" else 82)
            elif effect.get("type") == "asteroid_explosion":
                if progress < 0:
                    continue
                center = self.world_to_screen(effect.get("center", (0.0, 0.0)))
                max_radius = 44 if effect.get("power") != "large" else 70
                if effect.get("power") == "shower":
                    max_radius = 52
                self._draw_explosion(surface, center, progress, (255, 142, 72), max_radius)
            elif effect.get("type") == "sun_explosion":
                center = self.world_to_screen(effect.get("center", (0.0, 0.0)))
                radius = int(40 + progress * 260)
                pygame.draw.circle(surface, (255, 100, 45), center, radius, 3)
                pygame.draw.circle(surface, (255, 220, 90), center, max(12, radius // 4), 2)

    def _draw_explosion(self, surface: pygame.Surface, center: tuple[int, int], progress: float, color: tuple[int, int, int], max_radius: int) -> None:
        radius = int(10 + progress * max_radius)
        alpha = max(0, int(210 * (1 - progress)))
        blast = pygame.Surface((max_radius * 3, max_radius * 3), pygame.SRCALPHA)
        local_center = (blast.get_width() // 2, blast.get_height() // 2)
        pygame.draw.circle(blast, (*color, alpha), local_center, radius)
        pygame.draw.circle(blast, (255, 235, 150, alpha), local_center, max(3, radius // 3))
        pygame.draw.circle(blast, (255, 255, 255, max(0, alpha - 80)), local_center, max(2, radius // 6))
        surface.blit(blast, blast.get_rect(center=center))

    def _draw_command_bar(
        self,
        surface: pygame.Surface,
        system: SolarSystem,
        command_text: str,
    ) -> None:
        assert self.font is not None
        assert self.small_font is not None
        panel = pygame.Rect(0, self.height - self._command_bar_height(), self.width, self._command_bar_height())
        pygame.draw.rect(surface, (9, 12, 22), panel)
        pygame.draw.line(surface, (48, 62, 92), (0, panel.top), (self.width, panel.top), 1)

        status = f"3D view | Zoom {self.zoom:.2f} | Time {system.time_scale:.1f} days/sec | {'Pause' if system.paused else 'Play'}"
        if system.focus_name:
            status += f" | Focus {system.focus_name}"
        surface.blit(self.small_font.render(status, True, (168, 184, 212)), (18, panel.top + 8))

        input_box = self.get_input_rect()
        send_button = self.get_send_button_rect()
        pygame.draw.rect(surface, (15, 20, 34), input_box, border_radius=12)
        pygame.draw.rect(surface, (74, 93, 135), input_box, 1, border_radius=12)
        pygame.draw.rect(surface, (76, 132, 255), send_button, border_radius=11)
        send_label = self.font.render("Send", True, (255, 255, 255))
        surface.blit(send_label, send_label.get_rect(center=send_button.center))

        if command_text:
            lines = command_text.splitlines() or [""]
            color = (245, 248, 255)
        else:
            lines = ["Type a command..."]
            color = (132, 146, 168)
        visible_lines = lines[-3:]
        for index, line in enumerate(visible_lines):
            rendered = self._trim_text(line, self.font, input_box.width - 28)
            surface.blit(self.font.render(rendered, True, color), (input_box.x + 14, input_box.y + 10 + index * 23))

    def _draw_help(self, surface: pygame.Surface) -> None:
        assert self.font is not None
        assert self.title_font is not None
        overlay = pygame.Surface((self.width, self.scene_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 130))
        surface.blit(overlay, (0, 0))

        width = min(620, self.width - 48)
        height = min(520, self.scene_height - 48)
        panel = pygame.Rect((self.width - width) // 2, max(24, (self.scene_height - height) // 2), width, height)
        pygame.draw.rect(surface, (18, 24, 38), panel, border_radius=8)
        pygame.draw.rect(surface, (83, 111, 160), panel, 1, border_radius=8)
        surface.blit(self.title_font.render("Commands", True, (245, 248, 255)), (panel.x + 24, panel.y + 20))

        y = panel.y + 62
        for line in HELP_LINES:
            surface.blit(self.small_font.render(line, True, (220, 230, 245)), (panel.x + 28, y))
            y += 19

    def _draw_top_controls(self, surface: pygame.Surface, system: SolarSystem) -> None:
        assert self.font is not None
        label = "Play" if system.paused else "Pause"
        self._draw_small_button(surface, self.get_pause_button_rect(), label)

    def _draw_small_button(self, surface: pygame.Surface, rect: pygame.Rect, label: str) -> None:
        assert self.small_font is not None
        pygame.draw.rect(surface, (35, 48, 72), rect, border_radius=7)
        pygame.draw.rect(surface, (82, 105, 150), rect, 1, border_radius=7)
        text = self.small_font.render(label, True, (235, 242, 255))
        surface.blit(text, text.get_rect(center=rect.center))

    def _command_bar_height(self) -> int:
        return 150

    def _input_height(self) -> int:
        return 94

    def get_input_rect(self) -> pygame.Rect:
        send_width = 94
        return pygame.Rect(18, self.height - self._input_height() - 12, self.width - send_width - 42, self._input_height())

    def get_send_button_rect(self) -> pygame.Rect:
        return pygame.Rect(self.width - 106, self.height - 62, 88, 46)

    def get_pause_button_rect(self) -> pygame.Rect:
        return pygame.Rect(self.width - 98, 14, 78, 32)

    def _wrap_text(self, text: str, font: pygame.font.Font, max_width: int) -> list[str]:
        words = text.split()
        if not words:
            return [""]
        lines: list[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines

    def _trim_text(self, text: str, font: pygame.font.Font, max_width: int) -> str:
        if font.size(text)[0] <= max_width:
            return text
        trimmed = text
        while trimmed and font.size(trimmed + "...")[0] > max_width:
            trimmed = trimmed[:-1]
        return trimmed + "..."

    def _shade_color(self, color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
        return tuple(max(0, min(255, int(channel * factor))) for channel in color)

    def _mix_color(self, first: tuple[int, int, int], second: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
        return tuple(int(first[index] * (1 - amount) + second[index] * amount) for index in range(3))
