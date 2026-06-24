from __future__ import annotations

from math import radians

from .bodies import Body


PLANET_ALIASES = {
    "sun": "Sun",
    "mercury": "Mercury",
    "venus": "Venus",
    "earth": "Earth",
    "moon": "Moon",
    "mars": "Mars",
    "jupiter": "Jupiter",
    "saturn": "Saturn",
    "uranus": "Uranus",
    "neptune": "Neptune",
}

THEME_ALIASES = {
    "ice": "ice",
    "icy": "ice",
    "frozen": "ice",
    "fire": "fire",
    "fiery": "fire",
    "burning": "fire",
    "forest": "forest",
    "green": "forest",
    "desert": "desert",
    "sandy": "desert",
    "normal": "normal",
}


def create_default_bodies() -> list[Body]:
    moon = Body(
        name="Moon",
        radius=3,
        color=(210, 210, 200),
        orbit_radius=20,
        orbit_period_days=27.3,
        angle=radians(80),
        parent="Earth",
        inclination=radians(18),
        info="The Moon is Earth's natural satellite and orbits Earth in about 27.3 days.",
    )
    return [
        Body("Sun", 18, (255, 204, 64), info="The Sun is the star at the center of the Solar System."),
        Body("Mercury", 4, (170, 150, 130), 45, 88, radians(20), "Mercury is the closest planet to the Sun.", inclination=radians(-7)),
        Body("Venus", 7, (224, 178, 92), 70, 225, radians(110), "Venus has a thick atmosphere and extreme surface temperatures.", inclination=radians(5)),
        Body("Earth", 8, (80, 140, 240), 100, 365.25, radians(210), "Earth is our home planet and has liquid water on its surface.", inclination=radians(-12), satellites=[moon]),
        Body("Mars", 6, (210, 80, 55), 135, 687, radians(280), "Mars is the red planet, with canyons, volcanoes, and polar caps.", inclination=radians(10)),
        Body("Jupiter", 15, (218, 170, 120), 185, 4333, radians(40), "Jupiter is the largest planet and a gas giant.", inclination=radians(-4)),
        Body("Saturn", 13, (230, 205, 140), 235, 10759, radians(150), "Saturn is famous for its bright ring system.", inclination=radians(14), has_ring=True),
        Body("Uranus", 10, (130, 220, 220), 280, 30687, radians(250), "Uranus is an ice giant with an unusually tilted axis.", inclination=radians(-16)),
        Body("Neptune", 10, (70, 110, 230), 325, 60190, radians(320), "Neptune is a distant ice giant with powerful winds.", inclination=radians(8)),
    ]
