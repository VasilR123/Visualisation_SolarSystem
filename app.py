from __future__ import annotations

import pygame

from .assistant import LocalAssistant
from .rendering import Renderer
from .simulation import SolarSystem


def main() -> None:
    pygame.init()
    renderer = Renderer()
    screen = pygame.display.set_mode((renderer.width, renderer.height), pygame.RESIZABLE)
    pygame.display.set_caption("Interactive Solar System Simulator")
    clock = pygame.time.Clock()
    system = SolarSystem()
    assistant = LocalAssistant()
    command_text = ""
    show_help = False
    fullscreen = False
    windowed_size = (renderer.width, renderer.height)

    def send_command() -> None:
        nonlocal command_text, show_help
        command = command_text.strip()
        if not command:
            return
        if command.lower() in ("help", "?"):
            show_help = True
            system.message = "Opened the temporary help panel."
        else:
            result = assistant.execute(command, system)
            system.message = result.message
        command_text = ""

    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if renderer.get_send_button_rect().collidepoint(event.pos):
                    send_command()
                elif renderer.get_pause_button_rect().collidepoint(event.pos):
                    system.paused = not system.paused
            elif event.type == pygame.MOUSEWHEEL:
                if event.y > 0:
                    renderer.zoom = min(renderer.zoom * 1.12, 8.0)
                elif event.y < 0:
                    renderer.zoom = max(renderer.zoom / 1.12, 0.25)
            elif event.type == pygame.VIDEORESIZE and not fullscreen:
                windowed_size = (max(900, event.w), max(620, event.h))
                renderer.resize(*windowed_size)
                screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if show_help:
                        show_help = False
                    else:
                        running = False
                elif event.key == pygame.K_RETURN:
                    if event.mod & pygame.KMOD_SHIFT:
                        command_text += "\n"
                    else:
                        send_command()
                elif event.key == pygame.K_BACKSPACE:
                    command_text = command_text[:-1]
                elif event.key == pygame.K_F1:
                    show_help = not show_help
                elif event.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    if fullscreen:
                        windowed_size = screen.get_size()
                        size = pygame.display.get_desktop_sizes()[0]
                        renderer.resize(*size)
                        screen = pygame.display.set_mode(size, pygame.FULLSCREEN)
                    else:
                        renderer.resize(*windowed_size)
                        screen = pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS):
                    renderer.zoom = min(renderer.zoom * 1.15, 8.0)
                elif event.key in (pygame.K_MINUS, pygame.K_UNDERSCORE):
                    renderer.zoom = max(renderer.zoom / 1.15, 0.25)
                elif event.key == pygame.K_o and event.mod & pygame.KMOD_CTRL:
                    system.show_orbits = not system.show_orbits
                elif event.unicode and event.unicode.isprintable():
                    if len(command_text) < 500:
                        command_text += event.unicode

        system.update(dt)
        renderer.draw(screen, system, command_text, show_help)
        pygame.display.flip()

    pygame.quit()
