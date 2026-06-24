from __future__ import annotations

from copy import deepcopy
from math import cos, radians, sin

from .bodies import Body
from .data import PLANET_ALIASES, create_default_bodies


class SolarSystem:
    def __init__(self, bodies: list[Body] | None = None) -> None:
        self.bodies = bodies or create_default_bodies()
        self.time_scale = 15.0
        self.paused = False
        self.show_orbits = True
        self.focus_name: str | None = None
        self.message = "Ready. Type help to see commands."
        self.effects: list[dict] = []

    def update(self, dt_seconds: float) -> None:
        if self.paused:
            return
        days = dt_seconds * self.time_scale
        for body in self.bodies:
            body.advance(days)
        self.effects = [effect for effect in self.effects if self._tick_effect(effect, dt_seconds)]

    def all_bodies(self) -> list[Body]:
        result: list[Body] = []
        def collect(body: Body) -> None:
            result.append(body)
            for satellite in body.satellites:
                collect(satellite)

        for body in self.bodies:
            collect(body)
        return result

    def find_body(self, name: str) -> Body | None:
        normalized = name.strip().lower()
        canonical = PLANET_ALIASES.get(normalized, name)
        for body in self.all_bodies():
            if body.name.lower() == canonical.lower():
                return body
        return None

    def body_positions(self) -> dict[str, tuple[float, float]]:
        positions: dict[str, tuple[float, float]] = {}
        def collect(body: Body, parent_pos: tuple[float, float, float]) -> None:
            pos3 = body.position3d(parent_pos)
            positions[body.name] = (pos3[0], pos3[1])
            for satellite in body.satellites:
                collect(satellite, pos3)

        for body in self.bodies:
            collect(body, (0.0, 0.0, 0.0))
        return positions

    def body_positions_3d(self) -> dict[str, tuple[float, float, float]]:
        positions: dict[str, tuple[float, float, float]] = {}
        def collect(body: Body, parent_pos: tuple[float, float, float]) -> None:
            pos = body.position3d(parent_pos)
            positions[body.name] = pos
            for satellite in body.satellites:
                collect(satellite, pos)

        for body in self.bodies:
            collect(body, (0.0, 0.0, 0.0))
        return positions

    def focus(self, name: str | None) -> bool:
        if name is None:
            self.focus_name = None
            return True
        body = self.find_body(name)
        if body is None:
            return False
        self.focus_name = body.name
        return True

    def set_body_stopped(self, name: str, stopped: bool) -> bool:
        body = self.find_body(name)
        if body is None or body.name == "Sun":
            return False
        body.stopped = stopped
        return True

    def set_body_theme(self, name: str, theme: str) -> bool:
        body = self.find_body(name)
        if body is None or body.name == "Sun":
            return False
        body.set_theme(theme)
        return True

    def move_to_orbit(self, body_name: str, target_name: str) -> bool:
        body = self.find_body(body_name)
        target = self.find_body(target_name)
        if body is None or target is None or body.name == "Sun":
            return False
        body.orbit_radius = target.orbit_radius
        body.orbit_period_days = target.orbit_period_days
        body.inclination = target.inclination
        body.fixed_position = None
        return True

    def swap_orbits(self, first_name: str, second_name: str) -> bool:
        first = self.find_body(first_name)
        second = self.find_body(second_name)
        if first is None or second is None:
            return False
        attrs = ("orbit_radius", "orbit_period_days", "angle", "inclination", "orbit_direction", "fixed_position")
        values = {attr: getattr(first, attr) for attr in attrs}
        for attr in attrs:
            setattr(first, attr, getattr(second, attr))
            setattr(second, attr, values[attr])
        return True

    def teleport_to_body(self, body_name: str, target_name: str) -> bool:
        body = self.find_body(body_name)
        target = self.find_body(target_name)
        if body is None or target is None or body.name == target.name:
            return False
        target_pos = self.body_positions_3d().get(target.name, (0.0, 0.0, 0.0))
        body.fixed_position = (target_pos[0] + target.radius * 3, target_pos[1], target_pos[2])
        body.stopped = True
        self.focus_name = body.name
        return True

    def reverse_orbit(self, name: str | None = None) -> bool:
        targets = [body for body in self.all_bodies() if body.orbit_radius > 0] if name is None else [self.find_body(name)]
        changed = False
        for body in targets:
            if body is not None and body.orbit_radius > 0:
                body.orbit_direction *= -1
                changed = True
        return changed

    def resize_body(self, name: str, factor: float) -> bool:
        body = self.find_body(name)
        if body is None:
            return False
        body.radius = max(1.5, min(80, body.radius * factor))
        return True

    def turn_into_gas_giant(self, name: str) -> bool:
        body = self.find_body(name)
        if body is None or body.name == "Sun":
            return False
        body.radius = max(body.radius * 2.2, 18)
        body.set_theme("gas")
        body.has_ring = True
        return True

    def convert_to_moon(self, body_name: str, parent_name: str = "Earth") -> bool:
        body = self.find_body(body_name)
        parent = self.find_body(parent_name)
        if body is None or parent is None or body.name == parent.name or body.name == "Sun":
            return False
        self._remove_body_reference(body.name)
        body.parent = parent.name
        body.orbit_radius = parent.radius * 3.4 + 18
        body.orbit_period_days = 32
        body.fixed_position = None
        body.radius = max(2.5, body.radius * 0.55)
        parent.satellites.append(body)
        return True

    def clone_body(self, name: str) -> Body | None:
        body = self.find_body(name)
        if body is None:
            return None
        clone = deepcopy(body)
        clone.name = self._unique_name(f"{body.name} Clone")
        clone.satellites = []
        clone.orbit_radius = body.orbit_radius + 18
        clone.angle = body.angle + radians(14)
        clone.fixed_position = None
        clone.parent = None
        self.bodies.append(clone)
        self.focus_name = clone.name
        return clone

    def create_black_hole(self, near_name: str | None = None) -> Body:
        if near_name:
            target = self.find_body(near_name)
            position = self.body_positions_3d().get(target.name, (0.0, 0.0, 0.0)) if target else (70.0, 0.0, 0.0)
            fixed = (position[0] + 35, position[1] - 10, position[2])
            name = f"Black Hole near {target.name}" if target else "Black Hole"
        else:
            fixed = (0.0, 0.0, 0.0)
            name = "Central Black Hole"
        hole = Body(self._unique_name(name), 14, (5, 5, 12), info="A user-created black hole.", theme="black_hole", fixed_position=fixed)
        self.bodies.append(hole)
        self.focus_name = hole.name
        return hole

    def spawn_rogue_planet(self) -> Body:
        planet = Body(
            self._unique_name("Rogue Planet"),
            10,
            (95, 170, 210),
            info="A rogue planet passing through the system.",
            theme="ice",
            fixed_position=(-420.0, -150.0, 80.0),
        )
        self.bodies.append(planet)
        self.focus_name = planet.name
        return planet

    def eject_body(self, name: str) -> bool:
        body = self.find_body(name)
        if body is None or body.name == "Sun":
            return False
        body.fixed_position = (620.0, -260.0, 160.0)
        body.orbit_radius = 0
        body.stopped = True
        body.parent = None
        self.focus_name = body.name
        return True

    def create_second_sun(self) -> Body:
        sun = Body(self._unique_name("Second Sun"), 16, (255, 190, 85), orbit_radius=42, orbit_period_days=90, angle=radians(180), info="A second user-created star.", theme="star")
        self.bodies.append(sun)
        return sun

    def create_binary_star_system(self) -> bool:
        sun = self.find_body("Sun")
        if sun is None:
            sun = Body("Sun", 18, (255, 204, 64), info="A restored star.", theme="star")
            self.bodies.insert(0, sun)
        sun.orbit_radius = 34
        sun.orbit_period_days = 90
        sun.angle = 0
        sun.theme = "star"
        second = self.create_second_sun()
        second.orbit_radius = 34
        second.angle = radians(180)
        return True

    def remove_body(self, name: str) -> bool:
        return self._remove_body_reference(name)

    def transform_sun(self, form: str) -> bool:
        sun = self.find_body("Sun")
        if sun is None:
            sun = Body("Sun", 18, (255, 204, 64), info="A restored star.", theme="star")
            self.bodies.insert(0, sun)
        if form == "supernova":
            sun.radius = 30
            sun.set_theme("fire")
            self.effects.append({"type": "sun_explosion", "center": self.body_positions_3d().get(sun.name, (0.0, 0.0, 0.0)), "age": 0.0, "life": 2.2})
        elif form == "red_giant":
            sun.radius = 44
            sun.set_theme("red_giant")
        elif form == "white_dwarf":
            sun.radius = 9
            sun.set_theme("white_dwarf")
        return True

    def spawn_random_asteroids(self, count: int) -> None:
        for index in range(min(max(count, 1), 150)):
            angle = radians((index * 137) % 360)
            distance = 120 + (index * 29) % 420
            asteroid = Body(
                self._unique_name(f"Asteroid {index + 1}"),
                1.2 + (index % 4) * 0.35,
                (120, 112, 102),
                orbit_radius=distance,
                orbit_period_days=220 + index * 3,
                angle=angle,
                inclination=radians(-18 + (index % 9) * 4),
                info="A spawned asteroid.",
            )
            self.bodies.append(asteroid)

    def add_moon(self, planet_name: str, count: int = 1) -> bool:
        return self.add_satellites(planet_name, count)

    def remove_moon(self, planet_name: str) -> bool:
        planet = self.find_body(planet_name)
        if planet is None or not planet.satellites:
            return False
        planet.satellites.pop(0)
        return True

    def create_ring(self, name: str) -> bool:
        body = self.find_body(name)
        if body is None:
            return False
        body.has_ring = True
        return True

    def move_moon(self, moon_name: str, amount: float) -> bool:
        moon = self.find_body(moon_name)
        if moon is None or moon.parent is None:
            return False
        moon.orbit_radius = max(8, moon.orbit_radius + amount)
        return True

    def add_planet(self, name: str, theme: str = "normal") -> Body:
        custom_count = max(0, len([body for body in self.bodies if body.orbit_radius > 325]))
        orbit_radius = 350 + custom_count * 24
        planet = Body(
            name=self._unique_name(name),
            radius=9,
            color=(180, 180, 180),
            orbit_radius=orbit_radius,
            orbit_period_days=max(120, orbit_radius * 22),
            angle=radians((len(self.bodies) * 41) % 360),
            info=f"{name} is a custom planet created by the user.",
        )
        planet.set_theme(theme)
        self.bodies.append(planet)
        self.focus_name = planet.name
        return planet

    def shrink_body(self, name: str, factor: float = 0.7) -> bool:
        body = self.find_body(name)
        if body is None or body.name == "Sun":
            return False
        body.radius = max(2, body.radius * factor)
        return True

    def collide_bodies(self, first_name: str, second_name: str, mode: str = "normal") -> bool:
        first = self.find_body(first_name)
        second = self.find_body(second_name)
        if first is None or second is None or first.name == second.name:
            return False
        first_pos = self.body_positions().get(first.name, (0.0, 0.0))
        second_pos = self.body_positions().get(second.name, (0.0, 0.0))
        center = ((first_pos[0] + second_pos[0]) / 2, (first_pos[1] + second_pos[1]) / 2)
        self.effects.append({"type": "explosion", "center": center, "mode": mode, "age": 0.0, "life": 1.0})
        if second.name != "Sun":
            if mode == "graze":
                second.radius = max(2, second.radius * 0.92)
            elif mode == "merge":
                second.radius = min(32, (second.radius**2 + first.radius**2) ** 0.5)
            elif mode == "destroy":
                second.radius = max(1.5, second.radius * 0.45)
                second.stopped = True
            else:
                second.radius = max(2, second.radius * 0.78)
            if mode != "graze":
                second.set_theme("fire")
        if first.name != "Sun" and mode != "merge":
            first.stopped = True
        return True

    def asteroid_strike(self, target_name: str, count: int = 1, power: str = "normal") -> bool:
        target = self.find_body(target_name)
        if target is None:
            return False
        target_pos = self.body_positions().get(target.name, (0.0, 0.0))
        damage = {"small": 0.93, "normal": 0.84, "large": 0.68, "shower": 0.58}.get(power, 0.84)
        for index in range(max(1, min(count, 12))):
            angle = radians(35 + index * 47)
            start = (target_pos[0] + cos(angle) * 230, target_pos[1] + sin(angle) * 230)
            self.effects.append(
                {
                    "type": "asteroid_explosion",
                    "from": start,
                    "to": target_pos,
                    "center": target_pos,
                    "power": power,
                    "age": index * -0.04,
                    "life": 0.85 + index * 0.03,
                }
            )
        if target.name != "Sun":
            target.radius = max(1.5, target.radius * damage)
            if power in ("large", "shower"):
                target.set_theme("fire")
        return True

    def explode_sun(self) -> bool:
        sun = self.find_body("Sun")
        if sun is None:
            return False
        sun.set_theme("fire")
        self.effects.append({"type": "sun_explosion", "center": (0.0, 0.0), "age": 0.0, "life": 2.2})
        self.time_scale = max(self.time_scale, 45.0)
        return True

    def add_satellites(self, planet_name: str, count: int = 3) -> bool:
        planet = self.find_body(planet_name)
        if planet is None or planet.name == "Sun":
            return False
        for index in range(max(1, min(count, 8))):
            satellite = Body(
                name=self._unique_name(f"{planet.name}-Moon-{index + 1}"),
                radius=2.5,
                color=(205, 210, 218),
                orbit_radius=planet.radius * 2.7 + 12 + index * 8,
                orbit_period_days=18 + index * 9,
                angle=radians(index * 360 / max(count, 1)),
                parent=planet.name,
                info=f"A custom satellite orbiting {planet.name}.",
            )
            planet.satellites.append(satellite)
        return True

    def move_satellites_away(self, planet_name: str, amount: float = 18.0) -> bool:
        planet = self.find_body(planet_name)
        if planet is None or not planet.satellites:
            return False
        for satellite in planet.satellites:
            satellite.orbit_radius += amount
        return True

    def collide_satellite(self, satellite_name: str, target_name: str) -> bool:
        satellite = self.find_body(satellite_name)
        target = self.find_body(target_name)
        if satellite is None or target is None or satellite.name == target.name:
            return False
        positions = self.body_positions()
        self.effects.append(
            {
                "type": "explosion",
                "center": positions.get(target.name, (0.0, 0.0)),
                "mode": "normal",
                "age": 0.0,
                "life": 0.9,
            }
        )
        if target.name != "Sun":
            target.radius = max(2, target.radius * 0.85)
            target.set_theme("fire")
        return True

    def _unique_name(self, name: str) -> str:
        cleaned = "".join(char for char in name.strip() if char.isalnum() or char in ("-", "_", " ")).strip()
        base = cleaned or "Custom Planet"
        existing = {body.name.lower() for body in self.all_bodies()}
        if base.lower() not in existing:
            return base
        index = 2
        while f"{base} {index}".lower() in existing:
            index += 1
        return f"{base} {index}"

    def _remove_body_reference(self, name: str) -> bool:
        lowered = name.lower()
        def remove_from_satellites(body: Body) -> bool:
            for sat_index, satellite in enumerate(list(body.satellites)):
                if satellite.name.lower() == lowered:
                    del body.satellites[sat_index]
                    if self.focus_name == satellite.name:
                        self.focus_name = None
                    return True
                if remove_from_satellites(satellite):
                    return True
            return False

        for index, body in enumerate(list(self.bodies)):
            if body.name.lower() == lowered:
                del self.bodies[index]
                if self.focus_name == body.name:
                    self.focus_name = None
                return True
            if remove_from_satellites(body):
                return True
        return False

    def _tick_effect(self, effect: dict, dt_seconds: float) -> bool:
        effect["age"] = effect.get("age", 0.0) + dt_seconds
        return effect["age"] < effect.get("life", 1.0)
