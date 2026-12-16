"""Simulation entities independent of Pygame rendering."""

from dataclasses import dataclass

from .config import WALL_ELASTICITY

Color = tuple[int, int, int]


@dataclass
class Ball:
    """A circular body whose mass is its area (radius²) times its density."""

    x: float
    y: float
    radius: float
    color: Color
    vx: float = 0.0
    vy: float = 0.0
    is_dragging: bool = False
    is_held: bool = False  # carried by a Person; physics leaves it alone
    density: float = 1.0  # weight multiplier: 2.0 is twice as heavy for its size
    elasticity: float = WALL_ELASTICITY  # bounciness, 0 (dead) to 1 (perfect)

    def __post_init__(self) -> None:
        if self.radius <= 0:
            raise ValueError("Ball radius must be positive.")
        if self.density <= 0:
            raise ValueError("Ball density must be positive.")

    @property
    def mass(self) -> float:
        return self.density * self.radius**2

    def contains_point(self, position: tuple[float, float]) -> bool:
        """Return whether a screen-space point lies inside this ball."""
        dx = position[0] - self.x
        dy = position[1] - self.y
        return dx * dx + dy * dy <= self.radius * self.radius
