"""Pygame user-interface and drawing components."""

import itertools
import math
import random

import pygame

from .entities import Ball
from .person import HEAD_RADIUS, MAX_LIFT_MASS, Person, State

Color = tuple[int, int, int]


class Button:
    """A small, self-contained toolbar button."""

    def __init__(self, x: int, y: int, width: int, height: int, text: str, color: Color) -> None:
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self._pressed = False
        self._font = pygame.font.SysFont("Segoe UI", 16, bold=True)

    def draw(self, surface: pygame.Surface) -> None:
        hovered = self.rect.collidepoint(pygame.mouse.get_pos())
        main = tuple(min(255, channel + 24) for channel in self.color) if hovered else self.color
        shadow = tuple(max(0, channel - 55) for channel in self.color)
        draw_rect = self.rect.move(0, 2 if self._pressed else 0)
        pygame.draw.rect(surface, shadow, self.rect.move(0, 3), border_radius=8)
        pygame.draw.rect(surface, main, draw_rect, border_radius=8)
        pygame.draw.rect(surface, (255, 255, 255), draw_rect, width=1, border_radius=8)
        label = self._font.render(self.text, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=draw_rect.center))

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return True only for a complete click within the button."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._pressed = self.rect.collidepoint(event.pos)
            return False
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            clicked = self._pressed and self.rect.collidepoint(event.pos)
            self._pressed = False
            return clicked
        return False


def draw_background(surface: pygame.Surface) -> None:
    """Draw a subtle grid without making the simulation area distracting."""
    surface.fill((13, 18, 30))
    grid_color = (24, 33, 50)
    for x in range(0, surface.get_width(), 40):
        pygame.draw.line(surface, grid_color, (x, 0), (x, surface.get_height()))
    for y in range(0, surface.get_height(), 40):
        pygame.draw.line(surface, grid_color, (0, y), (surface.get_width(), y))


def draw_toolbar(surface: pygame.Surface, buttons: list[Button]) -> None:
    pygame.draw.rect(surface, (25, 34, 52), (0, 0, surface.get_width(), 76))
    pygame.draw.line(surface, (70, 88, 116), (0, 76), (surface.get_width(), 76))
    for button in buttons:
        button.draw(surface)


def draw_status(surface: pygame.Surface, font: pygame.font.Font, ball_count: int, fps: float, paused: bool, people_count: int = 0, selected: int = 0, selected_auto: bool = False) -> None:
    state = "PAUSED" if paused else "RUNNING"
    state_color = (255, 205, 80) if paused else (105, 230, 155)
    text = f"{state} | {ball_count} balls"
    if people_count:
        mode = "auto" if selected_auto else "manual"
        text += f" | P{selected + 1}/{people_count} {mode}"
    status = font.render(text, True, state_color)
    surface.blit(status, (460, 28))
    fps_text = font.render(f"{fps:4.0f} FPS", True, (220, 230, 245))
    surface.blit(fps_text, fps_text.get_rect(topright=(surface.get_width() - 24, 28)))


def draw_pause_overlay(surface: pygame.Surface, font: pygame.font.Font) -> None:
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((4, 8, 18, 125))
    surface.blit(overlay, (0, 0))
    message = font.render("PAUSED", True, (255, 255, 255))
    surface.blit(message, message.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2)))


def draw_controls_overlay(surface: pygame.Surface, title_font: pygame.font.Font, body_font: pygame.font.Font, onboarding: bool) -> None:
    """Draw the onboarding/help panel without affecting simulation state."""
    dimmer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    dimmer.fill((4, 8, 18, 175))
    surface.blit(dimmer, (0, 0))
    panel = pygame.Rect(0, 0, 520, 360)
    panel.center = (surface.get_width() // 2, surface.get_height() // 2)
    pygame.draw.rect(surface, (28, 40, 62), panel, border_radius=16)
    pygame.draw.rect(surface, (116, 147, 195), panel, width=2, border_radius=16)
    title = "Welcome to Physics Engine" if onboarding else "Controls"
    title_surface = title_font.render(title, True, (245, 249, 255))
    surface.blit(title_surface, title_surface.get_rect(center=(panel.centerx, panel.y + 43)))

    rows = [
        ("Add a ball / person", "B / P, or the buttons"),
        ("Move a person", "A / D walk, W jump, S duck"),
        ("Throw", "F (Q: auto-throw on / off)"),
        ("Switch person", "Left / Right arrow"),
        ("Throw a ball yourself", "Click, drag and release it"),
        ("Edit a ball", "Right-click it"),
        ("Pause / Reset / Clear", "Space / R / C"),
    ]
    for index, (action, keys) in enumerate(rows):
        y = panel.y + 80 + index * 30
        surface.blit(body_font.render(action, True, (150, 170, 205)), (panel.x + 36, y))
        surface.blit(body_font.render(keys, True, (235, 242, 252)), (panel.x + 232, y))

    footer = "Click anywhere to begin" if onboarding else "Click ? again to close"
    footer_surface = body_font.render(footer, True, (130, 220, 175))
    surface.blit(footer_surface, footer_surface.get_rect(center=(panel.centerx, panel.bottom - 33)))


def draw_ball(surface: pygame.Surface, ball: Ball) -> None:
    center = (round(ball.x), round(ball.y))
    radius = round(ball.radius)
    pygame.draw.circle(surface, (3, 7, 14), (center[0] + 3, center[1] + 4), radius)
    pygame.draw.circle(surface, ball.color, center, radius)
    pygame.draw.circle(surface, (225, 235, 255), center, radius, width=1)
    pygame.draw.circle(surface, (255, 255, 255), (center[0] - radius // 3, center[1] - radius // 3), max(2, radius // 4))


# ---------------------------------------------------------------- person
INK = (240, 234, 220)  # chalky off-white ink that reads on the dark grid
BOIL_RATE = 8  # how many times per second the hand-drawn lines re-wobble


def person_font() -> pygame.font.Font:
    """A handwritten font for the slapstick annotations (with safe fallbacks)."""
    return pygame.font.SysFont("inkfree,segoeprint,comicsansms", 22, bold=True)


class _Pen:
    """Draws wobbly hand-drawn strokes whose wobble 'boils' a few times a second."""

    def __init__(self, surface: pygame.Surface, seed: int) -> None:
        self.surface = surface
        self.seed = seed
        self.count = 0

    def _rng(self) -> random.Random:
        self.count += 1
        return random.Random(self.seed * 7919 + self.count * 104729)

    def stroke(self, points: list[tuple[float, float]], width: int = 3, jitter: float = 1.1) -> None:
        rng = self._rng()
        phase, freq = rng.uniform(0, 6.3), rng.uniform(0.07, 0.12)
        out: list[tuple[float, float]] = []
        travelled = 0.0
        for (x0, y0), (x1, y1) in itertools.pairwise(points):
            length = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(length / 5))
            nx, ny = (-(y1 - y0) / length, (x1 - x0) / length) if length else (0.0, 0.0)
            for i in range(steps):
                t = i / steps
                off = jitter * math.sin((travelled + length * t) * freq + phase)
                out.append((x0 + (x1 - x0) * t + nx * off, y0 + (y1 - y0) * t + ny * off))
            travelled += length
        out.append(points[-1])
        if len(out) > 1:
            pygame.draw.lines(self.surface, INK, False, out, width)
        for x, y in out[:: max(1, len(out) // 6)] + [out[-1]]:
            pygame.draw.circle(self.surface, INK, (round(x), round(y)), max(1, width // 2))

    def loop(self, cx: float, cy: float, radius: float, width: int = 3) -> None:
        """A circle drawn in one go, overshooting so the ends overlap."""
        rng = self._rng()
        start = rng.uniform(0, 6.3)
        drift = rng.uniform(0.94, 1.06)
        pts = []
        for i in range(29):
            t = i / 28
            angle = start + t * (2 * math.pi + 0.5)
            r = radius * (drift + (1 - drift) * t)
            pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        self.stroke(pts, width, jitter=0.4)

    def star(self, cx: float, cy: float, size: float, spin: float) -> None:
        pts = []
        for i in range(11):
            angle = spin + i * math.pi / 5 - math.pi / 2
            r = size if i % 2 == 0 else size * 0.45
            pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        self.stroke(pts, 2, jitter=0.3)

    def burst(self, cx: float, cy: float, inner: float, outer: float, rays: int = 7) -> None:
        for i in range(rays):
            angle = i * 2 * math.pi / rays + 0.3
            c, s = math.cos(angle), math.sin(angle)
            self.stroke([(cx + inner * c, cy + inner * s), (cx + outer * c, cy + outer * s)], 2, 0.4)


def _scribble_text(surface: pygame.Surface, font: pygame.font.Font, text: str, center: tuple[float, float], angle: float) -> None:
    label = pygame.transform.rotate(font.render(text, True, INK), angle)
    surface.blit(label, label.get_rect(center=(round(center[0]), round(center[1]))))


def draw_person(surface: pygame.Surface, person: Person, font: pygame.font.Font, clock_time: float, marked: bool = False) -> None:
    """Draw a faceless, hand-drawn stick person plus their motion annotations.

    ``marked`` adds a scribbled arrow over the person the keyboard steers.
    """
    pen = _Pen(surface, int(clock_time * BOIL_RATE) + id(person) % 997)
    j = person.joints()
    head = j["head"]

    pen.loop(head[0], head[1], HEAD_RADIUS)
    neck, hip = j["neck"], j["hip"]
    pen.stroke([neck, ((neck[0] + hip[0]) / 2 + 1.5, (neck[1] + hip[1]) / 2), hip])
    pen.stroke([neck, j["le"], j["lh"]])
    pen.stroke([neck, j["re"], j["rh"]])
    pen.stroke([hip, j["lk"], j["lf"]])
    pen.stroke([hip, j["rk"], j["rf"]])
    for foot, direction in (("lf", -1), ("rf", 1)):
        fx, fy = j[foot]
        pen.stroke([(fx, fy), (fx + 6 * direction * person.facing, fy)], 3, 0.3)

    hx, hy = head
    facing = person.facing
    if person.age < 0.8 and person.state in (State.IDLE, State.WALK) and not person.speech[1]:
        _scribble_text(surface, font, "ta-da!", (hx, hy - 42), 6)
    if marked:
        top = hy - HEAD_RADIUS - 14
        pen.stroke([(hx, top - 18), (hx + 1, top)], 2, 0.4)
        pen.stroke([(hx - 6, top - 7), (hx, top), (hx + 6, top - 7)], 2, 0.3)
    if person.airborne:  # hop lines under the feet
        for dx in (-8, 0, 8):
            base = person.floor + 8
            pen.stroke([(person.x + dx, base), (person.x + dx * 1.3, base + 10)], 2, 0.3)
    elif person.ducking:
        _scribble_text(surface, font, "eep!", (hx + facing * 30, hy - 26), 8)
    elif person.state is State.WALK:  # little dust puffs at the heels
        for k in range(2):
            px = person.x - facing * (18 + 8 * k)
            pen.stroke([(px, person.floor - 4 - 4 * k), (px - facing * 8, person.floor - 6 - 4 * k)], 2, 0.3)
    elif person.state is State.WINDUP:
        start, sweep = -0.4, -2.0 * min(1.0, person.timer / 0.4)
        arc = [(hx + facing * 34 * math.cos(start + sweep * i / 10), hy - 22 + 24 * math.sin(start + sweep * i / 10)) for i in range(11)]
        pen.stroke(arc, 2, 0.6)
        _scribble_text(surface, font, "hnnng", (hx - facing * 58, hy + 6), 10 * facing)
    elif person.state is State.CROUCH:
        _scribble_text(surface, font, "oof", (hx - facing * 8, hy - 34), -8)
    elif person.waiting_under_ball():
        _scribble_text(surface, font, "mine!", (hx + facing * 30, hy - 40), -6)
    elif person.state is State.STRAIN:
        _scribble_text(surface, font, "hnnnng!!", (hx - facing * 10, hy - 40), -6 + 4 * math.sin(person.timer * 40))
        if person.ball is not None:
            bx, by, r = person.ball.x, person.ball.y, person.ball.radius
            for side in (-1, 1):  # shake lines either side of the ball
                for k in range(2):
                    x0 = bx + side * (r + 6 + 6 * k)
                    pen.stroke([(x0, by - 6), (x0 + side * 3, by + 6)], 2, 0.3)
        sweat_y = hy - 8 + (person.timer * 30) % 14
        pen.stroke([(hx - facing * 18, sweat_y - 6), (hx - facing * 21, sweat_y + 1),
                    (hx - facing * 18, sweat_y + 3), (hx - facing * 15, sweat_y + 1),
                    (hx - facing * 18, sweat_y - 6)], 2, 0.2)
    elif person.state is State.STAGGER:
        for hand in ("lh", "rh"):  # windmilling arms
            cx, cy = j[hand]
            start = person.timer * 14
            pen.stroke([(cx + 9 * math.cos(start + a / 4), cy + 9 * math.sin(start + a / 4)) for a in range(12)], 2, 0.3)
    elif person.state is State.FALLEN:
        if person.timer < 0.35:  # thud!
            pen.burst(j["hip"][0], person.floor - 4, 14, 26, rays=5)
        for i in range(3):
            angle = person.timer * 6 + i * 2.09
            pen.star(hx + 18 * math.cos(angle), hy - 18 + 5 * math.sin(angle), 5, person.timer * 4)
    elif person.state is State.BONKED:
        if person.timer < 0.45:
            pen.burst(hx, hy - HEAD_RADIUS - 4, 8, 22)
            _scribble_text(surface, font, "BONK!", (hx + 48, hy - 44), 10)
        if person.timer > 0.1:
            for i in range(3):
                angle = person.timer * 7 + i * 2.09
                pen.star(hx + 22 * math.cos(angle), hy - 20 + 6 * math.sin(angle), 5, person.timer * 5)

    text, left = person.speech
    if text and left > 0:
        _scribble_text(surface, font, text, (hx - facing * 24, hy - 56), 6 * facing)

    thrown = person.last_thrown
    if thrown is not None and person.since_throw < 0.35:
        speed = math.hypot(thrown.vx, thrown.vy)
        if speed > 0.5:
            ux, uy = thrown.vx / speed, thrown.vy / speed
            for offset in (-0.6, 0.0, 0.6):
                sx = thrown.x - ux * (thrown.radius + 6) - uy * offset * thrown.radius
                sy = thrown.y - uy * (thrown.radius + 6) + ux * offset * thrown.radius
                pen.stroke([(sx, sy), (sx - ux * 26, sy - uy * 26)], 2, 0.4)
        if person.since_throw < 0.25:
            _scribble_text(surface, font, "fwoosh!", (thrown.x, thrown.y - thrown.radius - 24), -8)


def draw_side_hint(surface: pygame.Surface, title_font: pygame.font.Font, body_font: pygame.font.Font, title: str, lines: list[str], alpha: float, top: int = 92) -> int:
    """A small controls card at the right edge; returns where the next one goes."""
    if alpha <= 0:
        return top
    width = 262
    height = 40 + 24 * len(lines)
    card = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(card, (28, 40, 62, 230), card.get_rect(), border_radius=12)
    pygame.draw.rect(card, (116, 147, 195), card.get_rect(), width=2, border_radius=12)
    card.blit(title_font.render(title, True, INK), (16, 8))
    for index, line in enumerate(lines):
        card.blit(body_font.render(line, True, (207, 220, 240)), (16, 40 + index * 24))
    card.set_alpha(round(255 * min(1.0, alpha)))
    surface.blit(card, (surface.get_width() - width - 14, top))
    return top + height + 10


# ---------------------------------------------------------------- ball editor
class Slider:
    """A labelled horizontal slider; ``fmt`` turns the value into display text."""

    def __init__(self, label: str, low: float, high: float, value: float, fmt) -> None:
        self.label, self.low, self.high, self.fmt = label, low, high, fmt
        self.value = value
        self.track = pygame.Rect(0, 0, 0, 0)
        self.dragging = False

    def place(self, x: int, y: int, width: int) -> None:
        self.track = pygame.Rect(x, y, width, 6)

    def _set_from(self, mouse_x: int) -> None:
        t = (mouse_x - self.track.x) / max(1, self.track.width)
        self.value = self.low + (self.high - self.low) * min(1.0, max(0.0, t))

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True when the value changed."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.track.inflate(16, 22).collidepoint(event.pos):
                self.dragging = True
                self._set_from(event.pos[0])
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from(event.pos[0])
            return True
        return False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        label = font.render(self.label, True, (207, 220, 240))
        surface.blit(label, (self.track.x, self.track.y - 22))
        value = font.render(self.fmt(self.value), True, (245, 249, 255))
        surface.blit(value, value.get_rect(topright=(self.track.right, self.track.y - 22)))
        pygame.draw.rect(surface, (58, 74, 104), self.track, border_radius=3)
        t = (self.value - self.low) / (self.high - self.low)
        knob_x = self.track.x + round(t * self.track.width)
        filled = pygame.Rect(self.track.x, self.track.y, knob_x - self.track.x, self.track.height)
        pygame.draw.rect(surface, (116, 147, 195), filled, border_radius=3)
        pygame.draw.circle(surface, (245, 249, 255), (knob_x, self.track.centery), 8)


SWATCHES = [(230, 84, 60), (240, 170, 60), (90, 190, 110), (70, 150, 230), (150, 100, 220), (225, 225, 235)]


class BallEditor:
    """A small card for tuning one ball's size, weight, bounciness and colour.

    Changes apply live, so you can watch the ball (and the people) react.
    """

    WIDTH, HEIGHT = 272, 262

    def __init__(self, ball: Ball, title: str = "New ball", x: int = 14, y: int = 90) -> None:
        self.ball = ball
        self.title = title
        self.rect = pygame.Rect(x, y, self.WIDTH, self.HEIGHT)
        self.closed = False
        inner = self.WIDTH - 32
        self.size = Slider("Size", 10, 60, ball.radius, lambda v: f"radius {v:.0f}")
        self.weight = Slider("Weight", 0.25, 4.0, ball.density, lambda v: f"x{v:.2f} density")
        self.bounce = Slider("Bounciness", 0.0, 1.0, ball.elasticity, lambda v: f"{v * 100:.0f}%")
        self.sliders = [self.size, self.weight, self.bounce]
        for index, slider in enumerate(self.sliders):
            slider.place(x + 16, y + 86 + index * 50, inner)
        swatch_y = y + 86 + len(self.sliders) * 50 - 14
        self.swatches = [pygame.Rect(x + 16 + i * 30, swatch_y, 22, 22) for i in range(len(SWATCHES))]
        self.done = pygame.Rect(self.rect.right - 76, swatch_y - 2, 60, 26)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True if the editor used the event (so the app should ignore it)."""
        if self.closed:
            return False
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.closed = True
            return True
        dragging = any(s.dragging for s in self.sliders)
        for slider in self.sliders:
            if slider.handle_event(event):
                self._apply()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.done.collidepoint(event.pos):
                self.closed = True
                return True
            for rect, color in zip(self.swatches, SWATCHES):
                if rect.collidepoint(event.pos):
                    self.ball.color = color
                    return True
        mouse = getattr(event, "pos", None)
        inside = mouse is not None and self.rect.collidepoint(mouse)
        return event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION) and (inside or dragging)

    def _apply(self) -> None:
        self.ball.radius = round(self.size.value)
        self.ball.density = round(self.weight.value, 2)
        self.ball.elasticity = round(self.bounce.value, 2)

    def draw(self, surface: pygame.Surface, title_font: pygame.font.Font, body_font: pygame.font.Font, clock_time: float) -> None:
        if self.closed:
            return
        # Scribbled ring around the ball being edited.
        pen = _Pen(surface, int(clock_time * BOIL_RATE) + 17)
        pen.loop(self.ball.x, self.ball.y, self.ball.radius + 7, width=2)

        card = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        pygame.draw.rect(card, (28, 40, 62, 238), card.get_rect(), border_radius=12)
        pygame.draw.rect(card, (116, 147, 195), card.get_rect(), width=2, border_radius=12)
        surface.blit(card, self.rect)
        surface.blit(title_font.render(self.title, True, INK), (self.rect.x + 16, self.rect.y + 8))
        mass = self.ball.mass
        liftable = mass <= MAX_LIFT_MASS
        note = f"mass {mass:.0f} - {'people can lift it' if liftable else 'too heavy to lift!'}"
        color = (130, 220, 175) if liftable else (255, 150, 120)
        surface.blit(body_font.render(note, True, color), (self.rect.x + 16, self.rect.y + 36))
        for slider in self.sliders:
            slider.draw(surface, body_font)
        for rect, swatch in zip(self.swatches, SWATCHES):
            pygame.draw.circle(surface, swatch, rect.center, 10)
            if swatch == tuple(self.ball.color):
                pygame.draw.circle(surface, (245, 249, 255), rect.center, 12, width=2)
        hovered = self.done.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(surface, (66, 125, 210) if hovered else (66, 105, 190), self.done, border_radius=7)
        label = body_font.render("Done", True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=self.done.center))
