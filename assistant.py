from __future__ import annotations

import re
from dataclasses import dataclass

from .data import PLANET_ALIASES, THEME_ALIASES
from .simulation import SolarSystem


@dataclass(frozen=True)
class CommandResult:
    handled: bool
    message: str


class LocalAssistant:
    """Small local command model for English simulation commands."""

    TRAINING_SET = {
        "focus": ["show earth", "focus on mars", "zoom to neptune", "select jupiter"],
        "show_all": ["show all planets", "reset view", "show the solar system"],
        "speed_up": ["speed up time", "faster", "increase speed"],
        "slow_down": ["slow down time", "slower", "decrease speed"],
        "pause": ["pause simulation", "stop simulation", "pause"],
        "resume": ["resume simulation", "play simulation", "continue"],
        "show_orbits": ["show orbits", "enable orbits"],
        "hide_orbits": ["hide orbits", "disable orbits"],
        "info": ["tell me about jupiter", "info about earth", "describe mars"],
        "stop_body": ["stop mars", "freeze earth", "stop venus"],
        "resume_body": ["resume mars", "move earth", "start venus"],
        "theme": ["make mars icy", "turn neptune into a fire planet", "make earth forest"],
        "add_planet": ["add planet nova", "create an ice planet called artemis"],
        "shrink": ["shrink mars", "make earth smaller", "reduce jupiter volume"],
        "collision": ["collide mars with earth", "crash venus into jupiter"],
        "asteroid": ["send an asteroid to mars", "asteroid strike earth", "meteor shower on venus"],
        "sun_explosion": ["explode the sun", "make the sun explode"],
        "add_satellites": ["add satellites to earth", "create moons around mars"],
        "move_satellites": ["move earth satellites away", "push mars moons farther"],
        "satellite_collision": ["crash earth-moon-1 into mars", "collide moon with venus"],
    }

    def __init__(self) -> None:
        self.intent_tokens = self._train(self.TRAINING_SET)

    def execute(self, text: str, system: SolarSystem) -> CommandResult:
        command = text.strip()
        if not command:
            return CommandResult(False, "Type a command.")

        lowered = command.lower()
        direct = self._execute_direct_command(command, lowered, system)
        if direct is not None:
            return direct

        intent = self._predict_intent(lowered)
        theme = self._extract_theme(lowered)
        planets = self._extract_bodies(lowered, system)

        if intent == "add_planet":
            name = self._extract_new_planet_name(command)
            planet = system.add_planet(name, theme or "normal")
            return CommandResult(True, f"Created planet {planet.name}.")

        if intent == "collision" and len(planets) >= 2:
            mode = self._extract_collision_mode(lowered)
            source, target = planets[0], planets[1]
            if mode == "destroy" and " with " in lowered:
                source, target = planets[1], planets[0]
            if system.collide_bodies(source, target, mode):
                return CommandResult(True, f"{mode.title()} collision started: {source} -> {target}.")
            return CommandResult(False, "I could not start that collision.")

        if intent == "asteroid" and planets:
            count = self._extract_count(lowered, default=1)
            power = self._extract_asteroid_power(lowered)
            if "shower" in lowered or "rain" in lowered:
                count = max(count, 6)
                power = "shower"
            if system.asteroid_strike(planets[0], count=count, power=power):
                return CommandResult(True, f"Asteroid strike launched at {planets[0]} ({count} object(s), {power} power).")
            return CommandResult(False, f"I could not launch an asteroid at {planets[0]}.")

        if intent == "satellite_collision" and len(planets) >= 2:
            if system.collide_satellite(planets[0], planets[1]):
                return CommandResult(True, f"Satellite collision started: {planets[0]} -> {planets[1]}.")
            return CommandResult(False, "I could not crash that satellite.")

        if intent == "sun_explosion":
            system.explode_sun()
            return CommandResult(True, "The Sun is exploding. The system is unstable.")

        if intent == "add_satellites" and planets:
            count = self._extract_count(lowered, default=3)
            if system.add_satellites(planets[0], count):
                return CommandResult(True, f"Added {count} satellite(s) around {planets[0]}.")
            return CommandResult(False, f"I could not add satellites around {planets[0]}.")

        if intent == "move_satellites" and planets:
            if system.move_satellites_away(planets[0]):
                return CommandResult(True, f"Moved satellites farther from {planets[0]}.")
            return CommandResult(False, f"{planets[0]} has no satellites to move.")

        if intent == "shrink" and planets:
            if system.shrink_body(planets[0]):
                return CommandResult(True, f"{planets[0]} is smaller now.")
            return CommandResult(False, f"I could not shrink {planets[0]}.")

        if intent == "theme" and planets and theme:
            if system.set_body_theme(planets[0], theme):
                return CommandResult(True, f"{planets[0]} is now a {theme} planet.")
            return CommandResult(False, f"I could not change {planets[0]}.")

        if intent == "stop_body" and planets:
            if system.set_body_stopped(planets[0], True):
                return CommandResult(True, f"Stopped {planets[0]}.")
            return CommandResult(False, f"I could not stop {planets[0]}.")

        if intent == "resume_body" and planets:
            if system.set_body_stopped(planets[0], False):
                return CommandResult(True, f"Resumed {planets[0]}.")
            return CommandResult(False, f"I could not resume {planets[0]}.")

        if intent == "info" and planets:
            body = system.find_body(planets[0])
            if body:
                return CommandResult(True, body.info)
            return CommandResult(False, f"I do not have info for {planets[0]}.")

        if intent == "focus" and planets:
            if system.focus(planets[0]):
                return CommandResult(True, f"Focused on {system.focus_name}.")
            return CommandResult(False, f"I cannot find {planets[0]}.")

        if intent == "show_all":
            system.focus(None)
            return CommandResult(True, "Showing all planets.")

        if intent == "speed_up":
            system.time_scale = min(system.time_scale * 1.5, 500.0)
            return CommandResult(True, f"Time speed: {system.time_scale:.1f} days/sec.")

        if intent == "slow_down":
            system.time_scale = max(system.time_scale / 1.5, 0.25)
            return CommandResult(True, f"Time speed: {system.time_scale:.1f} days/sec.")

        if intent == "pause":
            return CommandResult(False, "Use the Play/Pause mouse button to pause the whole simulation.")

        if intent == "resume":
            return CommandResult(False, "Use the Play/Pause mouse button to resume the whole simulation.")

        if intent == "show_orbits":
            system.show_orbits = True
            return CommandResult(True, "Orbits are visible.")

        if intent == "hide_orbits":
            system.show_orbits = False
            return CommandResult(True, "Orbits are hidden.")

        return CommandResult(False, "I did not understand that command. Type help for examples.")

    def _execute_direct_command(self, command: str, lowered: str, system: SolarSystem) -> CommandResult | None:
        planets = self._extract_bodies(lowered, system)

        match = re.search(r"\bmove\s+(.+?)\s+to\s+(.+?)\s+orbit\b", lowered)
        if match:
            first = self._body_from_text(match.group(1), system)
            second = self._body_from_text(match.group(2), system)
            if first and second and system.move_to_orbit(first, second):
                return CommandResult(True, f"Moved {first} to {second}'s orbit.")
            return CommandResult(False, "I could not move that orbit.")

        match = re.search(r"\bswap\s+(.+?)\s+and\s+(.+?)\b", lowered)
        if match:
            first = self._body_from_text(match.group(1), system)
            second = self._body_from_text(match.group(2), system)
            if first and second and system.swap_orbits(first, second):
                return CommandResult(True, f"Swapped {first} and {second}.")
            return CommandResult(False, "I could not swap those bodies.")

        match = re.search(r"\bteleport\s+(.+?)\s+to\s+(.+?)\b", lowered)
        if match:
            first = self._body_from_text(match.group(1), system)
            second = self._body_from_text(match.group(2), system)
            if first and second and system.teleport_to_body(first, second):
                return CommandResult(True, f"Teleported {first} to {second}.")
            return CommandResult(False, "I could not teleport that body.")

        if "reverse all" in lowered and "orbit" in lowered:
            return CommandResult(system.reverse_orbit(None), "Reversed all planet orbits.")

        match = re.search(r"\breverse\s+(.+?)\s+orbit\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            if body and system.reverse_orbit(body):
                return CommandResult(True, f"Reversed {body}'s orbit.")
            return CommandResult(False, "I could not reverse that orbit.")

        if lowered.startswith("freeze ") and planets:
            if system.set_body_stopped(planets[0], True):
                return CommandResult(True, f"Froze {planets[0]} in place.")
            return CommandResult(False, f"I could not freeze {planets[0]}.")

        match = re.search(r"\bdouble\s+(.+?)\s+size\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            if body and system.resize_body(body, 2.0):
                return CommandResult(True, f"Doubled {body}'s size.")
            return CommandResult(False, "I could not resize that body.")

        match = re.search(r"\bturn\s+(.+?)\s+into\s+a\s+gas\s+giant\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            if body and system.turn_into_gas_giant(body):
                return CommandResult(True, f"Turned {body} into a gas giant.")
            return CommandResult(False, "I could not make that gas giant.")

        match = re.search(r"\bconvert\s+(.+?)\s+into\s+a\s+moon\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            if body and system.convert_to_moon(body):
                return CommandResult(True, f"Converted {body} into a moon.")
            return CommandResult(False, "I could not convert that body into a moon.")

        match = re.search(r"\bclone\s+(.+?)\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            clone = system.clone_body(body) if body else None
            if clone:
                return CommandResult(True, f"Cloned {body} as {clone.name}.")
            return CommandResult(False, "I could not clone that body.")

        if "black hole" in lowered:
            if "system center" in lowered or "at center" in lowered:
                hole = system.create_black_hole()
                return CommandResult(True, f"Created {hole.name}.")
            if "near" in lowered and planets:
                hole = system.create_black_hole(planets[-1])
                return CommandResult(True, f"Created {hole.name}.")

        if "spawn rogue planet" in lowered:
            planet = system.spawn_rogue_planet()
            return CommandResult(True, f"Spawned {planet.name}.")

        match = re.search(r"\beject\s+(.+?)\s+from\s+solar\s+system\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            if body and system.eject_body(body):
                return CommandResult(True, f"Ejected {body} from the Solar System.")
            return CommandResult(False, "I could not eject that body.")

        if "create second sun" in lowered:
            sun = system.create_second_sun()
            return CommandResult(True, f"Created {sun.name}.")

        if "create binary star system" in lowered:
            system.create_binary_star_system()
            return CommandResult(True, "Created a binary star system.")

        if "remove the sun" in lowered:
            if system.remove_body("Sun"):
                return CommandResult(True, "Removed the Sun.")
            return CommandResult(False, "The Sun is already gone.")

        if "supernova the sun" in lowered:
            system.transform_sun("supernova")
            return CommandResult(True, "Triggered a solar supernova.")

        if "red giant sun" in lowered:
            system.transform_sun("red_giant")
            return CommandResult(True, "Created a red giant Sun.")

        if "white dwarf sun" in lowered:
            system.transform_sun("white_dwarf")
            return CommandResult(True, "Created a white dwarf Sun.")

        if "random asteroid" in lowered or "random asteroids" in lowered:
            count_match = re.search(r"\b(\d+)\b", lowered)
            count = max(1, min(int(count_match.group(1)), 150)) if count_match else 25
            system.spawn_random_asteroids(count)
            return CommandResult(True, f"Spawned {count} random asteroids.")

        match = re.search(r"\badd\s+(?:(\d+)\s+)?moons?\s+to\s+(.+?)\b", lowered)
        if match:
            count = int(match.group(1) or "1")
            body = self._body_from_text(match.group(2), system)
            if body and system.add_moon(body, count):
                return CommandResult(True, f"Added {count} moon(s) to {body}.")
            return CommandResult(False, "I could not add moons there.")

        if "remove earth moon" in lowered:
            if system.remove_moon("Earth"):
                return CommandResult(True, "Removed Earth's moon.")
            return CommandResult(False, "Earth has no moon to remove.")

        match = re.search(r"\bcreate\s+ring\s+around\s+(.+?)\b", lowered)
        if match:
            body = self._body_from_text(match.group(1), system)
            if body and system.create_ring(body):
                return CommandResult(True, f"Created a ring around {body}.")
            return CommandResult(False, "I could not create that ring.")

        if "enlarge earth moon" in lowered:
            if system.resize_body("Moon", 1.6):
                return CommandResult(True, "Enlarged Earth's moon.")
            return CommandResult(False, "I could not enlarge Earth's moon.")

        if "move moon closer to earth" in lowered:
            if system.move_moon("Moon", -8):
                return CommandResult(True, "Moved the Moon closer to Earth.")
            return CommandResult(False, "I could not move the Moon.")

        if "move moon away from earth" in lowered:
            if system.move_moon("Moon", 10):
                return CommandResult(True, "Moved the Moon away from Earth.")
            return CommandResult(False, "I could not move the Moon.")

        return None

    def _predict_intent(self, text: str) -> str:
        if any(word in text for word in ("asteroid", "meteor", "meteoroid")):
            return "asteroid"
        if any(phrase in text for phrase in ("explode the sun", "sun explode", "supernova")):
            return "sun_explosion"
        if any(word in text for word in ("crash", "collide", "collision", "hit", "graze", "merge", "destroy", "shatter")):
            if any(word in text for word in ("moon", "satellite")):
                return "satellite_collision"
            return "collision"
        if any(phrase in text for phrase in ("add planet", "create planet", "new planet")):
            return "add_planet"
        if any(word in text for word in ("shrink", "smaller", "reduce")):
            return "shrink"
        if any(word in text for word in ("satellite", "satellites", "moon", "moons")):
            if any(word in text for word in ("away", "farther", "further", "push")):
                return "move_satellites"
            if any(word in text for word in ("add", "create", "spawn", "show", "appear")):
                return "add_satellites"

        tokens = set(self._tokenize(text))
        scores = {
            intent: len(tokens & signature) / max(len(tokens | signature), 1)
            for intent, signature in self.intent_tokens.items()
        }
        if self._extract_theme(text):
            scores["theme"] += 0.6
        if any(word in text for word in ("tell", "info", "describe", "about")):
            scores["info"] += 0.4
        if any(word in text for word in ("focus", "show", "select", "zoom")):
            scores["focus"] += 0.35
        if any(word in text for word in ("stop", "freeze")):
            scores["stop_body"] += 0.45
        if any(word in text for word in ("resume", "start", "move")):
            scores["resume_body"] += 0.45
        return max(scores, key=scores.get)

    def _train(self, dataset: dict[str, list[str]]) -> dict[str, set[str]]:
        return {intent: set().union(*(set(self._tokenize(item)) for item in examples)) for intent, examples in dataset.items()}

    def _extract_bodies(self, text: str, system: SolarSystem) -> list[str]:
        matches: list[str] = []
        spans: list[tuple[int, int]] = []
        known = {alias: canonical for alias, canonical in PLANET_ALIASES.items()}
        for body in system.all_bodies():
            known[body.name.lower()] = body.name
        candidates: list[tuple[int, int, str]] = []
        for alias, canonical in known.items():
            for match in re.finditer(rf"\b{re.escape(alias)}\b", text):
                candidates.append((match.start(), match.end(), canonical))
        candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))
        for start, end, canonical in candidates:
            span = (start, end)
            if any(max(span[0], used[0]) < min(span[1], used[1]) for used in spans):
                continue
            if canonical not in matches:
                matches.append(canonical)
                spans.append(span)
        return matches

    def _body_from_text(self, text: str, system: SolarSystem) -> str | None:
        bodies = self._extract_bodies(text.lower(), system)
        return bodies[0] if bodies else None

    def _extract_theme(self, text: str) -> str | None:
        english_themes = {
            "icy": "ice",
            "ice": "ice",
            "frozen": "ice",
            "fire": "fire",
            "fiery": "fire",
            "burning": "fire",
            "forest": "forest",
            "green": "forest",
            "desert": "desert",
            "sand": "desert",
            "normal": "normal",
        }
        for alias, theme in {**THEME_ALIASES, **english_themes}.items():
            if re.search(rf"\b{re.escape(alias)}\b", text):
                return theme
        return None

    def _extract_new_planet_name(self, text: str) -> str:
        patterns = [
            r"(?:called|named)\s+([a-zA-Z][\w -]{0,28})",
            r"(?:add|create|new)\s+(?:an?\s+)?(?:ice|icy|fire|fiery|forest|desert|normal)?\s*planet\s+([a-zA-Z][\w -]{0,28})",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return "Custom Planet"

    def _extract_count(self, text: str, default: int) -> int:
        match = re.search(r"\b(\d+)\b", text)
        if not match:
            return default
        return max(1, min(int(match.group(1)), 8))

    def _extract_collision_mode(self, text: str) -> str:
        if any(word in text for word in ("graze", "near miss", "side swipe")):
            return "graze"
        if any(word in text for word in ("merge", "combine", "absorb", "fusion")):
            return "merge"
        if any(word in text for word in ("destroy", "shatter", "obliterate", "break")):
            return "destroy"
        return "normal"

    def _extract_asteroid_power(self, text: str) -> str:
        if any(word in text for word in ("small", "tiny", "weak")):
            return "small"
        if any(word in text for word in ("large", "giant", "huge", "strong")):
            return "large"
        if any(word in text for word in ("shower", "rain", "many")):
            return "shower"
        return "normal"

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r"[a-z]+", text.lower())
