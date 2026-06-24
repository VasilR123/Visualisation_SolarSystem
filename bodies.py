from __future__ import annotations

from dataclasses import asdict, dataclass, field
from math import cos, sin, tau


THEME_COLORS = {
    "normal": (180, 180, 180),
    "ice": (150, 220, 255),
    "fire": (255, 90, 35),
    "forest": (70, 170, 90),
    "desert": (218, 154, 74),
    "gas": (218, 170, 120),
    "black_hole": (8, 8, 14),
    "star": (255, 220, 110),
    "white_dwarf": (220, 240, 255),
    "red_giant": (255, 90, 45),
}


@dataclass
class Body:
    name: str
    radius: float
    color: tuple[int, int, int]
    orbit_radius: float = 0.0
    orbit_period_days: float = 1.0
    angle: float = 0.0
    info: str = ""
    parent: str | None = None
    stopped: bool = False
    theme: str = "normal"
    inclination: float = 0.0
    orbit_direction: int = 1
    fixed_position: tuple[float, float, float] | None = None
    has_ring: bool = False
    satellites: list["Body"] = field(default_factory=list)

    def advance(self, days: float) -> None:
        if self.orbit_radius > 0 and not self.stopped:
            self.angle = (self.angle + self.orbit_direction * tau * days / self.orbit_period_days) % tau
        for satellite in self.satellites:
            satellite.advance(days)

    def position(self, parent_pos: tuple[float, float] = (0.0, 0.0)) -> tuple[float, float]:
        pos = self.position3d((parent_pos[0], parent_pos[1], 0.0))
        return (pos[0], pos[1])

    def position3d(self, parent_pos: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> tuple[float, float, float]:
        if self.fixed_position is not None:
            return self.fixed_position
        if self.orbit_radius <= 0:
            return parent_pos
        x = cos(self.angle) * self.orbit_radius
        flat_y = sin(self.angle) * self.orbit_radius
        y = flat_y * cos(self.inclination)
        z = flat_y * sin(self.inclination)
        return (
            parent_pos[0] + x,
            parent_pos[1] + y,
            parent_pos[2] + z,
        )

    def set_theme(self, theme: str) -> None:
        if theme not in THEME_COLORS:
            raise ValueError(f"Unknown planet theme: {theme}")
        self.theme = theme
        if theme != "normal":
            self.color = THEME_COLORS[theme]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["satellites"] = [satellite.to_dict() for satellite in self.satellites]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Body":
        satellites = [cls.from_dict(item) for item in data.get("satellites", [])]
        body = cls(
            name=data["name"],
            radius=data["radius"],
            color=tuple(data["color"]),
            orbit_radius=data.get("orbit_radius", 0.0),
            orbit_period_days=data.get("orbit_period_days", 1.0),
            angle=data.get("angle", 0.0),
            info=data.get("info", ""),
            parent=data.get("parent"),
            stopped=data.get("stopped", False),
            theme=data.get("theme", "normal"),
            inclination=data.get("inclination", 0.0),
            orbit_direction=data.get("orbit_direction", 1),
            fixed_position=tuple(data["fixed_position"]) if data.get("fixed_position") else None,
            has_ring=data.get("has_ring", False),
            satellites=satellites,
        )
        return body
