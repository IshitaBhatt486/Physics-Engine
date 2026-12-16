import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from physics_engine.app import Scene
from physics_engine.entities import Ball
from physics_engine.person import MAX_LIFT_MASS
from physics_engine.ui import SWATCHES, BallEditor, person_font


@pytest.fixture(scope="module", autouse=True)
def display():
    pygame.init()
    surface = pygame.display.set_mode((800, 600))
    yield surface
    pygame.quit()


def click(editor: BallEditor, pos, button: int = 1) -> bool:
    down = editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))
    editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=button))
    return down


def test_dragging_sliders_changes_the_ball_live() -> None:
    ball = Ball(400, 300, 20, (0, 0, 0))
    editor = BallEditor(ball)
    assert click(editor, editor.weight.track.midright)
    assert ball.density == 4.0 and ball.mass > MAX_LIFT_MASS
    assert click(editor, editor.size.track.midleft)
    assert ball.radius == 10
    assert click(editor, editor.bounce.track.midleft)
    assert ball.elasticity == 0.0


def test_slider_keeps_tracking_while_dragged_outside_the_card() -> None:
    ball = Ball(400, 300, 20, (0, 0, 0))
    editor = BallEditor(ball)
    track = editor.size.track
    editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=track.center, button=1))
    used = editor.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(track.right + 300, 500), rel=(0, 0), buttons=(1, 0, 0)))
    assert used and ball.radius == 60


def test_swatch_done_and_escape() -> None:
    ball = Ball(400, 300, 20, (0, 0, 0))
    editor = BallEditor(ball)
    click(editor, editor.swatches[2].center)
    assert ball.color == SWATCHES[2]
    click(editor, editor.done.center)
    assert editor.closed
    editor = BallEditor(ball)
    editor.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert editor.closed


def test_clicks_outside_the_card_pass_through() -> None:
    editor = BallEditor(Ball(400, 300, 20, (0, 0, 0)))
    assert not click(editor, (700, 500))


def test_draws_without_error(display) -> None:
    editor = BallEditor(Ball(400, 300, 20, (0, 0, 0)))
    font = person_font()
    editor.draw(display, font, font, 1.0)


def test_scene_opens_an_editor_for_new_and_right_clicked_balls() -> None:
    scene = Scene()
    scene.add_ball(0.0)
    assert scene.editor is not None and scene.editor.ball is scene.balls[-1]
    scene.balls[-1].x, scene.balls[-1].y = 100, 100  # keep it clear of the first
    first = scene.balls[0]
    assert scene.edit_ball_at((round(first.x), round(first.y)))
    assert scene.editor.ball is first and scene.editor.title == "Edit ball"
    scene.clear_balls()
    scene.tidy_editor()
    assert scene.editor is None
