"""Deterministic, renderer-independent 2D circle physics."""

import math
from collections.abc import Iterable

from .config import COLLISION_DAMPING, FRICTION, GRAVITY, HEIGHT, WALL_ELASTICITY, WIDTH
from .entities import Ball


def advance_ball(ball: Ball, dt: float) -> None:
    """Advance one ball by ``dt`` seconds using a 60 FPS reference scale."""
    if ball.is_dragging or ball.is_held:
        return

    frame_scale = dt * 60.0
    ball.vy += GRAVITY * frame_scale
    damping = FRICTION**frame_scale
    ball.vx *= damping
    ball.vy *= damping
    ball.x += ball.vx * frame_scale
    ball.y += ball.vy * frame_scale
    resolve_wall_collision(ball)


def resolve_wall_collision(ball: Ball) -> None:
    """Keep a ball inside the window and apply wall restitution."""
    if ball.x + ball.radius > WIDTH:
        ball.x = WIDTH - ball.radius
        ball.vx = -abs(ball.vx) * ball.elasticity
    elif ball.x - ball.radius < 0:
        ball.x = ball.radius
        ball.vx = abs(ball.vx) * ball.elasticity

    if ball.y + ball.radius > HEIGHT:
        ball.y = HEIGHT - ball.radius
        ball.vy = -abs(ball.vy) * ball.elasticity
        if abs(ball.vy) < GRAVITY * 2:
            ball.vy = 0.0
    elif ball.y - ball.radius < 0:
        ball.y = ball.radius
        ball.vy = abs(ball.vy) * ball.elasticity


def pair_restitution(first: Ball, second: Ball) -> float:
    """Ball-ball bounciness: ``COLLISION_DAMPING`` for two default balls,
    scaled by how bouncy the pair is compared with the default."""
    average = (first.elasticity + second.elasticity) / 2
    return min(1.0, COLLISION_DAMPING * average / WALL_ELASTICITY)


def launch_velocity(
    start: tuple[float, float],
    target: tuple[float, float],
    max_speed: float,
    ceiling: float = 0.0,
    min_frames: int = 10,
) -> tuple[float, float, bool]:
    """Velocity (px per 60 FPS frame) that carries a ball from ``start`` to
    ``target`` under this module's gravity and air damping.

    Tries flight times from ``min_frames`` up and returns the flattest throw
    that needs at most ``max_speed`` and stays below ``ceiling``. If none does, it
    returns the gentlest attempt, capped to ``max_speed`` (it will fall short).
    The last value says whether the throw can actually reach.
    """
    d = FRICTION
    dx, dy = target[0] - start[0], target[1] - start[1]
    best: tuple[float, float, float] | None = None
    for frames in range(max(2, min_frames), max(181, min_frames + 1), 2):
        reach = d * (1 - d**frames) / (1 - d)  # sum of d^n, n = 1..frames
        drop = GRAVITY * d / (1 - d) * (frames - reach)
        vx, vy = dx / reach, (dy - drop) / reach
        speed = math.hypot(vx, vy)
        apex = start[1] + _rise(vy, d)
        if speed <= max_speed and apex > ceiling:
            return vx, vy, True
        if best is None or speed < best[2]:
            best = (vx, vy, speed)
    assert best is not None
    vx, vy, speed = best
    scale = min(1.0, max_speed / speed) if speed else 1.0
    return vx * scale, vy * scale, False


def _rise(vy: float, d: float) -> float:
    """How far (negative = up) a ball launched with ``vy`` climbs before falling."""
    y, total = vy, 0.0
    while True:
        y = (y + GRAVITY) * d
        if y >= 0:
            return total
        total += y


def resolve_collisions(balls: Iterable[Ball]) -> None:
    """Resolve pairwise overlaps and damped elastic velocity exchanges."""
    bodies = list(balls)
    for index, first in enumerate(bodies):
        for second in bodies[index + 1 :]:
            _resolve_pair(first, second)


def _resolve_pair(first: Ball, second: Ball) -> None:
    dx = second.x - first.x
    dy = second.y - first.y
    distance_squared = dx * dx + dy * dy
    minimum_distance = first.radius + second.radius
    if distance_squared >= minimum_distance * minimum_distance:
        return

    if distance_squared == 0:
        nx, ny, distance = 1.0, 0.0, 0.0
    else:
        distance = math.sqrt(distance_squared)
        nx, ny = dx / distance, dy / distance

    overlap = minimum_distance - distance
    total_mass = first.mass + second.mass
    first.x -= nx * overlap * (second.mass / total_mass)
    first.y -= ny * overlap * (second.mass / total_mass)
    second.x += nx * overlap * (first.mass / total_mass)
    second.y += ny * overlap * (first.mass / total_mass)

    relative_normal_velocity = (second.vx - first.vx) * nx + (second.vy - first.vy) * ny
    if relative_normal_velocity >= 0:
        return
    impulse = -(1 + pair_restitution(first, second)) * relative_normal_velocity
    impulse /= (1 / first.mass) + (1 / second.mass)
    impulse_x, impulse_y = impulse * nx, impulse * ny
    first.vx -= impulse_x / first.mass
    first.vy -= impulse_y / first.mass
    second.vx += impulse_x / second.mass
    second.vy += impulse_y / second.mass
