import math

from physics_engine.entities import Ball
from physics_engine.physics import advance_ball, launch_velocity, pair_restitution


def fly(start, velocity, target, frames=400):
    """Closest the simulated ball gets to ``target``."""
    ball = Ball(start[0], start[1], 5, (0, 0, 0), vx=velocity[0], vy=velocity[1])
    best = math.inf
    for _ in range(frames):
        advance_ball(ball, 1 / 60)
        best = min(best, math.hypot(ball.x - target[0], ball.y - target[1]))
    return best


def test_launch_velocity_hits_the_target() -> None:
    for start, target in (((100, 400), (600, 500)), ((700, 450), (250, 480)),
                          ((400, 460), (430, 470))):
        vx, vy, ok = launch_velocity(start, target, max_speed=20)
        assert ok
        assert fly(start, (vx, vy), target) < 3


def test_launch_velocity_respects_speed_limit_and_falls_short() -> None:
    vx, vy, ok = launch_velocity((20, 500), (780, 500), max_speed=4)
    assert not ok
    assert math.hypot(vx, vy) <= 4 + 1e-9


def test_density_scales_mass_and_elasticity_sets_wall_bounce() -> None:
    assert Ball(0, 0, 10, (0, 0, 0), density=3).mass == 300
    dead = Ball(0, 0, 10, (0, 0, 0), elasticity=0.0)
    bouncy = Ball(0, 0, 10, (0, 0, 0), elasticity=1.0)
    assert pair_restitution(dead, dead) == 0
    assert pair_restitution(bouncy, bouncy) == 1.0
