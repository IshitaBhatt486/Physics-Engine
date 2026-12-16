"""Pygame application entry point."""

import random
from dataclasses import dataclass, field

import pygame

from .config import BLUE, FPS, HEIGHT, WIDTH
from .entities import Ball
from .person import Person, update_people
from .physics import advance_ball, resolve_collisions
from .ui import (
    BallEditor,
    Button,
    draw_background,
    draw_ball,
    draw_controls_overlay,
    draw_pause_overlay,
    draw_person,
    draw_side_hint,
    draw_status,
    draw_toolbar,
    person_font,
)

HINT_SECONDS = 6.0  # how long the first-time controls card stays up
HINT_FADE = 1.2  # ... of which this many seconds are a fade-out

PERSON_HINT = ("Steering people", [
    "A / D     walk",
    "W          jump",
    "S           duck",
    "F           grab & throw",
    "Q          auto-throw on / off",
    "← / →    switch person",
])
BALL_HINT = ("Balls", [
    "Drag & release to throw",
    "Right-click a ball to edit it",
    "Heavy balls knock people over",
    "B   add ball      C   clear",
])


def create_random_ball() -> Ball:
    radius = random.randint(15, 35)
    return Ball(
        x=random.randint(radius + 50, WIDTH - radius - 50),
        y=random.randint(max(radius + 90, 110), 300),
        radius=radius,
        color=tuple(random.randint(50, 255) for _ in range(3)),
        vx=random.choice([-5, -4, -3, 3, 4, 5]),
        vy=random.choice([-5, -4, -3, 3, 4, 5]),
    )


def initial_scene() -> list[Ball]:
    """Create a fresh scene without coupling reset behaviour to the UI."""
    return [Ball(400, 200, 30, BLUE, vx=3, vy=-3)]


def create_person() -> Person:
    """A new stick person, dropped into the middle of the floor."""
    return Person(x=WIDTH / 2, facing=random.choice([-1, 1]))


@dataclass
class Scene:
    """Everything the main loop mutates, so key handlers stay small."""

    balls: list[Ball] = field(default_factory=initial_scene)
    people: list[Person] = field(default_factory=list)
    selected: int = 0  # index of the person the keyboard steers
    dragged_ball: Ball | None = None
    hints: list[tuple[str, list[str], float]] = field(default_factory=list)
    hinted: set[str] = field(default_factory=set)
    editor: BallEditor | None = None

    @property
    def player(self) -> Person | None:
        return self.people[self.selected] if self.people else None

    def add_ball(self, now: float) -> None:
        ball = create_random_ball()
        self.balls.append(ball)
        self.editor = BallEditor(ball, "New ball")  # tune it straight away
        self._hint_once(BALL_HINT, now)

    def edit_ball_at(self, position: tuple[int, int]) -> bool:
        for ball in reversed(self.balls):
            if ball.contains_point(position):
                self.editor = BallEditor(ball, "Edit ball")
                return True
        return False

    def tidy_editor(self) -> None:
        """Drop the editor once it is closed or its ball is gone."""
        editor = self.editor
        if editor and (editor.closed or not any(b is editor.ball for b in self.balls)):
            self.editor = None

    def add_person(self, now: float) -> None:
        self.people.append(create_person())
        self.selected = len(self.people) - 1  # steer the newcomer
        self._hint_once(PERSON_HINT, now)

    def switch(self, step: int) -> None:
        if self.people:
            self.selected = (self.selected + step) % len(self.people)
            self.people[self.selected].say("me!", 0.7)

    def reset(self) -> None:
        self.balls, self.people, self.selected = initial_scene(), [], 0
        self.dragged_ball = None

    def clear_balls(self) -> None:
        self.balls.clear()
        self.dragged_ball = None

    def _hint_once(self, hint: tuple[str, list[str]], now: float) -> None:
        title, lines = hint
        if title not in self.hinted:
            self.hinted.add(title)
            self.hints.append((title, lines, now))


def steer_people(scene: Scene) -> None:
    """The selected person follows the held WASD keys; the rest do their own thing."""
    pressed = pygame.key.get_pressed()
    for index, person in enumerate(scene.people):
        person.controlled = index == scene.selected
    player = scene.player
    if player is not None:
        move = pressed[pygame.K_d] - pressed[pygame.K_a]
        player.steer(move, bool(pressed[pygame.K_s]))


def handle_key(scene: Scene, key: int, now: float) -> None:
    """One-shot key presses (held keys are read in ``steer_people``)."""
    player = scene.player
    if key == pygame.K_b:
        scene.add_ball(now)
    elif key == pygame.K_p:
        scene.add_person(now)
    elif key == pygame.K_r:
        scene.reset()
    elif key == pygame.K_c:
        scene.clear_balls()
    elif key == pygame.K_LEFT:
        scene.switch(-1)
    elif key == pygame.K_RIGHT:
        scene.switch(1)
    elif player is None:
        return
    elif key == pygame.K_w:
        player.jump()
    elif key == pygame.K_f:
        claimed = {id(p.ball) for p in scene.people if p is not player and p.ball}
        player.throw_now(scene.balls, claimed)
    elif key == pygame.K_q:
        player.toggle_auto()


def draw_hints(screen: pygame.Surface, scene: Scene, now: float, title_font: pygame.font.Font, body_font: pygame.font.Font) -> None:
    scene.hints = [h for h in scene.hints if now - h[2] < HINT_SECONDS]
    top = 92
    for title, lines, start in scene.hints:
        alpha = min(1.0, (HINT_SECONDS - (now - start)) / HINT_FADE)
        top = draw_side_hint(screen, title_font, body_font, title, lines, alpha, top)


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Physics Engine")
    clock = pygame.time.Clock()
    status_font = pygame.font.SysFont("Segoe UI", 16, bold=True)
    overlay_font = pygame.font.SysFont("Segoe UI", 42, bold=True)
    controls_font = pygame.font.SysFont("Segoe UI", 18)
    hint_font = pygame.font.SysFont("Segoe UI Symbol,Segoe UI", 16)
    annotation_font = person_font()
    buttons = [
        Button(14, 20, 86, 36, "Add ball", (43, 150, 89)),
        Button(106, 20, 100, 36, "Add person", (196, 112, 150)),
        Button(212, 20, 62, 36, "Reset", (66, 105, 190)),
        Button(280, 20, 64, 36, "Pause", (179, 119, 43)),
        Button(350, 20, 58, 36, "Clear", (172, 71, 76)),
        Button(414, 20, 34, 36, "?", (99, 86, 174)),
    ]
    scene = Scene()
    elapsed = 0.0
    paused = False
    show_onboarding = True
    show_controls = False
    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        elapsed += dt
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue
            if event.type == pygame.MOUSEBUTTONDOWN:
                show_onboarding = False
            if scene.editor and scene.editor.handle_event(event):
                continue
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                scene.edit_ball_at(event.pos)
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    paused = not paused
                else:
                    handle_key(scene, event.key, elapsed)
                continue

            button_actions = [button.handle_event(event) for button in buttons]
            if any(button_actions):
                if button_actions[0]:
                    scene.add_ball(elapsed)
                elif button_actions[1]:
                    scene.add_person(elapsed)
                elif button_actions[2]:
                    scene.reset()
                elif button_actions[3]:
                    paused = not paused
                elif button_actions[4]:
                    scene.clear_balls()
                elif button_actions[5]:
                    show_controls = not show_controls
                continue

            dragged = scene.dragged_ball
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for ball in reversed(scene.balls):
                    if ball.contains_point(event.pos):
                        ball.is_dragging = True
                        scene.dragged_ball = ball
                        break
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and dragged:
                dragged.is_dragging = False
                scene.dragged_ball = None
            elif event.type == pygame.MOUSEMOTION and dragged:
                dragged.x, dragged.y = event.pos
                dragged.vx, dragged.vy = event.rel

        scene.tidy_editor()
        if not paused:
            for ball in scene.balls:
                advance_ball(ball, dt)
            resolve_collisions(scene.balls)
            steer_people(scene)
            update_people(scene.people, scene.balls, dt)

        draw_background(screen)
        for ball in scene.balls:
            draw_ball(screen, ball)
        for person in scene.people:
            marked = person.controlled and len(scene.people) > 1
            draw_person(screen, person, annotation_font, elapsed, marked)
        draw_toolbar(screen, buttons)
        player = scene.player
        draw_status(screen, status_font, len(scene.balls), clock.get_fps(), paused,
                    len(scene.people), scene.selected, bool(player and player.auto))
        draw_hints(screen, scene, elapsed, annotation_font, hint_font)
        if scene.editor:
            scene.editor.draw(screen, annotation_font, hint_font, elapsed)
        if paused:
            draw_pause_overlay(screen, overlay_font)
        if show_onboarding or show_controls:
            draw_controls_overlay(screen, overlay_font, controls_font, show_onboarding)
        pygame.display.flip()

    pygame.quit()
