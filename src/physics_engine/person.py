"""Stick people who fetch, lift, throw, dodge and get knocked over by balls.

Everything here is renderer-independent: a person exposes world-space joint
positions and a state, and ``ui.draw_person`` turns those into ink lines.

Units: person speeds are px/s; ball speeds follow ``physics`` and are px per
60 FPS frame, so they are multiplied by ``FRAME_RATE`` when the two meet.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import Enum

from .config import HEIGHT, WIDTH
from .entities import Ball
from .physics import launch_velocity

Point = tuple[float, float]
Pose = dict[str, Point]

JOINTS = ("head", "neck", "hip", "le", "lh", "re", "rh", "lk", "lf", "rk", "rf")
FRAME_RATE = 60.0  # converts ball velocities (px/frame) to px/s

# Body
HEAD_RADIUS = 13.0
BODY_RADIUS = 5.0  # thickness of the torso/legs for ball contacts
BODY_WIDTH = 26.0  # how close two people can stand
PERSON_MASS = 1000.0  # same units as Ball.mass (radius²): a radius-31.6 ball

# Movement
WALK_SPEED = 170.0
EDGE_MARGIN = 24.0
JUMP_SPEED = 430.0
JUMP_GRAVITY = 1500.0
GROUND_FRICTION = 5.0  # 1/s decay of knock-back sliding

# Weight and impact reactions (all speeds in px/s of the person)
MAX_LIFT_MASS = 900.0  # heavier balls (radius > 30) can't be lifted
STAGGER_DV = 45.0  # a knock at least this hard makes them stagger
BONK_DV = 60.0  # ... this hard on the head stuns them
FALL_DV = 260.0  # ... this hard knocks them flat
RESTITUTION = 0.5  # bounciness of person-ball and person-person contacts
MAX_THROW_SPEED = 15.0  # px/frame for a light ball; heavier balls go slower
AVOID_SECONDS = 15.0  # autopilot leaves a too-heavy ball alone for this long
STUCK_SECONDS = 1.5  # give up on a ball after this long without getting closer
CHASE_SECONDS = 4.0  # ... or after chasing it this long in total

# Poses are relative to the point between the feet, facing right; -y is up.
# Joint names: le/lh = back elbow/hand, re/rh = front elbow/hand, *k knee, *f foot.
_LEGS = {"lk": (-9, -25), "lf": (-14, 0), "rk": (10, -25), "rf": (15, 0)}
_UPRIGHT = {"head": (0, -112), "neck": (0, -98), "hip": (0, -50)}
POSES: dict[str, Pose] = {
    "IDLE": {**_UPRIGHT, "le": (-11, -74), "lh": (-15, -52), "re": (11, -74),
             "rh": (15, -52), **_LEGS},
    "HOLD": {**_UPRIGHT, "le": (-14, -117), "lh": (-7, -139), "re": (14, -117),
             "rh": (8, -139), **_LEGS},
    "READY": {**_UPRIGHT, "le": (-18, -119), "lh": (-13, -145), "re": (18, -119),
              "rh": (14, -145), **_LEGS},
    "CROUCH": {"head": (24, -72), "neck": (17, -62), "hip": (-4, -36),
               "le": (24, -44), "lh": (34, -24), "re": (18, -40), "rh": (30, -20),
               "lk": (14, -22), "lf": (4, 0), "rk": (-16, -16), "rf": (-18, 0)},
    "STRAIN": {"head": (20, -64), "neck": (14, -55), "hip": (-6, -32),
               "le": (22, -40), "lh": (32, -26), "re": (18, -36), "rh": (30, -22),
               "lk": (14, -20), "lf": (6, 0), "rk": (-20, -14), "rf": (-22, 0)},
    "WINDUP": {"head": (-16, -107), "neck": (-11, -94), "hip": (2, -48),
               "le": (-24, -115), "lh": (-32, -137), "re": (-10, -121),
               "rh": (-20, -141), "lk": (-9, -23), "lf": (-17, 0), "rk": (22, -26),
               "rf": (32, 0)},
    "THROW": {"head": (30, -105), "neck": (22, -92), "hip": (6, -49),
              "le": (36, -105), "lh": (56, -117), "re": (38, -113), "rh": (58, -127),
              "lk": (-4, -23), "lf": (-15, 0), "rk": (26, -26), "rf": (40, 0)},
    "FOLLOW": {"head": (16, -108), "neck": (11, -95), "hip": (3, -49),
               "le": (-10, -73), "lh": (0, -59), "re": (30, -99), "rh": (52, -109),
               "lk": (-6, -24), "lf": (-14, 0), "rk": (16, -25), "rf": (24, 0)},
    "BONK": {"head": (-2, -95), "neck": (-2, -83), "hip": (0, -39),
             "le": (-26, -85), "lh": (-40, -99), "re": (24, -85), "rh": (40, -99),
             "lk": (-20, -17), "lf": (-18, 0), "rk": (20, -17), "rf": (18, 0)},
    "DAZE": {"head": (0, -109), "neck": (0, -96), "hip": (0, -48),
             "le": (-12, -73), "lh": (-14, -51), "re": (12, -73), "rh": (16, -51),
             "lk": (-8, -24), "lf": (-14, 0), "rk": (9, -24), "rf": (15, 0)},
    # Arms windmilling, leaning back (toward -x) as if shoved from the front.
    "STAGGER": {"head": (-12, -108), "neck": (-9, -95), "hip": (0, -50),
                "le": (-26, -110), "lh": (-30, -130), "re": (8, -114),
                "rh": (26, -126), "lk": (-12, -24), "lf": (-20, 0),
                "rk": (12, -26), "rf": (18, 0)},
    # Flat on their back, head toward -x, legs comically in the air.
    "FALLEN": {"head": (-62, -12), "neck": (-48, -10), "hip": (-8, -8),
               "le": (-44, -28), "lh": (-54, -44), "re": (-36, -26),
               "rh": (-26, -42), "lk": (8, -26), "lf": (20, -42), "rk": (14, -18),
               "rf": (32, -26)},
    "JUMP": {"head": (0, -110), "neck": (0, -96), "hip": (0, -52),
             "le": (-16, -108), "lh": (-24, -126), "re": (16, -108),
             "rh": (24, -126), "lk": (-10, -34), "lf": (-16, -14),
             "rk": (12, -36), "rf": (8, -16)},
    "DUCK": {"head": (4, -60), "neck": (3, -48), "hip": (-2, -30),
             "le": (-12, -58), "lh": (-2, -72), "re": (14, -58),
             "rh": (6, -74), "lk": (10, -20), "lf": (-2, 0),
             "rk": (-12, -16), "rf": (-16, 0)},
}


class State(str, Enum):
    IDLE = "idle"
    WALK = "walk"
    CROUCH = "crouch"  # bending down to a ball on the floor
    STRAIN = "strain"  # trying (and failing) to lift a ball that is too heavy
    LIFT = "lift"  # bringing the ball up overhead
    CATCH = "catch"  # snatching a ball out of the air
    WINDUP = "windup"
    THROW = "throw"
    FOLLOW = "follow"  # follow-through after release
    BONKED = "bonked"  # stunned by a ball to the head
    STAGGER = "stagger"  # shoved, sliding and windmilling
    FALLEN = "fallen"  # knocked flat
    GETUP = "getup"


# How long each timed state lasts, in seconds (LIFT also scales with weight).
DURATIONS = {
    State.CROUCH: 0.22,
    State.STRAIN: 0.75,
    State.LIFT: 0.32,
    State.CATCH: 0.2,
    State.WINDUP: 0.45,
    State.THROW: 0.1,
    State.FOLLOW: 0.5,
    State.BONKED: 1.1,
    State.FALLEN: 1.4,
    State.GETUP: 0.45,
}
QUICK_WINDUP = 0.22  # a throw asked for with the throw key skips the long wind-up
FREE_STATES = (State.IDLE, State.WALK)  # states in which a person can be steered
UPRIGHT_STATES = FREE_STATES + (State.FOLLOW, State.STAGGER)


@dataclass
class Person:
    """A slapstick ball-thrower that lives on the floor of the window."""

    x: float
    facing: int = 1
    auto: bool = True  # fetch and throw the nearest balls on their own
    controlled: bool = False  # the one the keyboard steers (for drawing a marker)
    state: State = State.IDLE
    timer: float = 0.0
    age: float = 0.0
    ball: Ball | None = None  # current target, or the ball being held
    holding: bool = False
    throw_dir: int = 1
    throw_queued: bool = False  # the throw key was pressed: throw ASAP
    aim: int = 0  # direction to throw a key-requested throw (0 = no preference)
    lift_from: Point = (0.0, 0.0)
    walk_phase: float = 0.0
    walk_v: float = 0.0  # this frame's walking velocity, px/s
    vx: float = 0.0  # knock-back / recoil velocity, px/s
    lift: float = 0.0  # height of the feet above the floor while jumping
    lift_speed: float = 0.0
    move_input: int = 0  # -1 left, 0 none, +1 right
    duck_input: bool = False
    last_thrown: Ball | None = None
    since_throw: float = 99.0
    avoid: dict[int, float] = field(default_factory=dict)  # id(ball) -> seconds
    closest: float = 1e9  # nearest the autopilot has got to its current ball
    stuck: float = 0.0  # seconds without getting any closer
    chase: float = 0.0  # seconds spent going after the current ball
    pause: float = 0.3  # breather between throws (varies, so people fall out of step)
    speech: tuple[str, float] = ("", 0.0)  # a short shout and how long it shows
    target: Person | None = field(default=None, repr=False, compare=False)
    others: list[Person] = field(default_factory=list, repr=False, compare=False)
    rng: random.Random = field(default_factory=random.Random, repr=False)
    pose: Pose = field(default_factory=lambda: dict(POSES["IDLE"]))

    # ------------------------------------------------------------ geometry
    @property
    def floor(self) -> float:
        """Where the feet are: the window floor, or higher while jumping."""
        return float(HEIGHT) - self.lift

    @property
    def airborne(self) -> bool:
        return self.lift > 0 or self.lift_speed > 0

    @property
    def upright(self) -> bool:
        return self.state not in (State.FALLEN, State.GETUP)

    @property
    def ducking(self) -> bool:
        return self.duck_input and not self.airborne and self.state in FREE_STATES

    def joint(self, name: str) -> Point:
        px, py = self.pose[name]
        return self.x + px, self.floor + py

    def joints(self) -> dict[str, Point]:
        return {name: self.joint(name) for name in JOINTS}

    def chest(self) -> Point:
        """Where throwers aim: between the neck and the hips."""
        (nx, ny), (hx, hy) = self.joint("neck"), self.joint("hip")
        return (nx + hx) / 2, (ny + hy) / 2 - 8

    def hold_point(self, ball: Ball) -> Point:
        (lx, ly), (rx, ry) = self.joint("lh"), self.joint("rh")
        return (lx + rx) / 2, (ly + ry) / 2 - ball.radius + 2

    def say(self, text: str, seconds: float = 0.8) -> None:
        self.speech = (text, seconds)

    # ------------------------------------------------------------ controls
    def steer(self, move: int, duck: bool) -> None:
        """Feed this frame's held keys; any input takes the person off autopilot."""
        self.move_input = max(-1, min(1, move))
        self.duck_input = duck
        if (move or duck) and self.auto:
            self.auto = False

    def jump(self) -> bool:
        """Hop into the air; returns False if they can't right now."""
        self.auto = False
        busy = self.state in (State.CROUCH, State.STRAIN, State.THROW, State.BONKED)
        if self.airborne or busy or not self.upright:
            return False
        self.lift_speed = JUMP_SPEED
        return True

    def toggle_auto(self) -> bool:
        """Switch continuous fetch-and-throw on or off; returns the new setting."""
        self.auto = not self.auto
        self.say("auto-throw!" if self.auto else "manual", 1.0)
        if self.auto and self.state in FREE_STATES:
            self.timer = 1.0  # start looking right away
        return self.auto

    def throw_now(self, balls: list[Ball], claimed: set[int] | None = None) -> bool:
        """Throw the held ball, or grab the nearest reachable one and throw it."""
        if self.holding:
            self.throw_queued = True
            self.aim = self.aim or self.facing
            if self.state is State.WINDUP:
                self.timer = max(self.timer, DURATIONS[State.WINDUP] - QUICK_WINDUP)
            return True
        if self.state not in FREE_STATES or self.airborne:
            return False
        claimed = claimed or set()
        reachable = [
            b for b in self._free_balls(balls, claimed)
            if abs(b.x - self.x) <= b.radius + 34
            and self.floor - 175 < b.y < self.floor + b.radius
        ]
        if not reachable:
            self.say("?", 0.6)
            return False
        self.ball = min(reachable, key=lambda b: abs(b.x - self.x))
        self.throw_queued = True
        self.aim = self.facing  # throw the way they faced, not toward the ball
        low = self.ball.y > self.floor - 75
        self._grab(State.CROUCH if low else State.CATCH)
        return True

    # ------------------------------------------------------------ update
    def update(self, dt: float, balls: list[Ball], claimed: set[int],
               others: list[Person] | None = None) -> None:
        self.others = others if others is not None else []
        self.age += dt
        self.timer += dt
        self.since_throw += dt
        self.walk_v = 0.0
        text, left = self.speech
        self.speech = (text, max(0.0, left - dt))
        self.avoid = {k: t - dt for k, t in self.avoid.items() if t > dt}

        self._update_jump(dt)
        self._update_slide(dt)
        self._validate_ball(balls)
        self._step_state(dt, balls, claimed)
        self._ball_contacts(balls)  # after walking, so walking shoves balls
        self._animate(dt)
        self._carry()

    def _step_state(self, dt: float, balls: list[Ball], claimed: set[int]) -> None:
        state, done = self.state, self.timer >= DURATIONS.get(self.state, 1e9)
        if state in FREE_STATES:
            if self.auto:
                self._seek(dt, balls, claimed)
            else:
                self._walk_by_keys(dt)
        elif state is State.CROUCH and done:
            assert self.ball is not None
            heavy = self.ball.mass > MAX_LIFT_MASS
            self._enter(State.STRAIN if heavy else State.LIFT)
        elif state is State.STRAIN and done:
            self._give_up_heavy_lift()
        elif state in (State.LIFT, State.CATCH) and self._lifted():
            self._start_windup()
        elif state is State.WINDUP:
            if not self.auto and self.move_input and self.move_input != self.throw_dir:
                self.throw_dir = self.move_input  # aim the throw with A / D
                self.target = self._pick_target(self.throw_dir)
            self.facing = self.throw_dir
            if done:
                self._enter(State.THROW)
        elif state is State.THROW and done:
            self._release()
            self._enter(State.FOLLOW)
        elif state is State.STAGGER:
            if self.timer > 0.3 and abs(self.vx) < 40:
                self._enter(State.IDLE)
        elif state is State.FALLEN and done:
            self._enter(State.GETUP)
        elif state in (State.FOLLOW, State.BONKED, State.GETUP) and done:
            self._enter(State.IDLE)

    def _enter(self, state: State) -> None:
        self.state = state
        self.timer = 0.0

    def _update_jump(self, dt: float) -> None:
        if not self.airborne:
            return
        self.lift_speed -= JUMP_GRAVITY * dt
        self.lift += self.lift_speed * dt
        if self.lift <= 0:
            self.lift, self.lift_speed = 0.0, 0.0

    def _update_slide(self, dt: float) -> None:
        """Knock-back and recoil slide the person along the floor."""
        if not self.vx:
            return
        self.x += self.vx * dt
        if self.x < EDGE_MARGIN or self.x > WIDTH - EDGE_MARGIN:
            self.x = min(max(self.x, EDGE_MARGIN), WIDTH - EDGE_MARGIN)
            self.vx = -self.vx * RESTITUTION  # bounce off the wall
        if not self.airborne:
            self.vx *= math.exp(-GROUND_FRICTION * dt)
        if abs(self.vx) < 2:
            self.vx = 0.0

    def _validate_ball(self, balls: list[Ball]) -> None:
        """Forget a ball that was removed or grabbed by the cursor."""
        if self.ball is None:
            return
        gone = not any(b is self.ball for b in balls)
        if gone or self.ball.is_dragging:
            self.ball.is_held = False
            self.ball, self.holding, self.throw_queued, self.aim = None, False, False, 0
            if self.state not in (State.BONKED, State.FALLEN, State.GETUP,
                                  State.STAGGER):
                self._enter(State.IDLE)

    def _free_balls(self, balls: list[Ball], claimed: set[int]) -> list[Ball]:
        return [
            b for b in balls
            if not b.is_dragging and not b.is_held
            and (id(b) not in claimed or b is self.ball)
        ]

    # ------------------------------------------------------------ autopilot
    def _seek(self, dt: float, balls: list[Ball], claimed: set[int]) -> None:
        if self.state is State.IDLE and self.timer < self.pause:
            return  # catch a breath between throws
        candidates = [
            b for b in self._free_balls(balls, claimed) if id(b) not in self.avoid
        ]
        if not candidates:
            self.ball = None
            if self.state is State.WALK:
                self._enter(State.IDLE)
            return
        if not any(b is self.ball for b in candidates):
            self.ball = min(candidates, key=lambda b: abs(b.x - self.x))
            self.closest, self.stuck, self.chase = 1e9, 0.0, 0.0
        ball = self.ball

        if ball.x != self.x:
            self.facing = 1 if ball.x > self.x else -1
        if self._try_grab(ball):
            return

        stand = ball.x - self.facing * (ball.radius + 14)
        stand = min(max(stand, EDGE_MARGIN), WIDTH - EDGE_MARGIN)
        dx = stand - self.x
        if abs(dx) > 3:
            if self._blocked(abs(dx), dt):
                return
            self._walk(math.copysign(1, dx), dt, limit=abs(dx))
        elif self.state is State.WALK:
            self._enter(State.IDLE)
            self.timer = 1.0  # waiting under a ball: no extra pause needed

    def _blocked(self, distance: float, dt: float) -> bool:
        """Something (a heavy ball, a person) is in the way: pick another ball."""
        self.chase += dt
        if distance < self.closest - 2:
            self.closest, self.stuck = distance, 0.0
        else:
            self.stuck += dt
        gave_up = self.stuck >= STUCK_SECONDS or self.chase >= CHASE_SECONDS
        if not gave_up or self.ball is None:
            return False
        self.avoid[id(self.ball)] = AVOID_SECONDS / 2
        self.ball, self.closest, self.stuck, self.chase = None, 1e9, 0.0, 0.0
        self.say("hmm...", 0.8)
        self._enter(State.IDLE)
        return True

    def _try_grab(self, ball: Ball) -> bool:
        """Grab ``ball`` if it is within reach; returns whether it was taken."""
        reach_x = self.x + self.facing * 22
        within = abs(ball.x - reach_x) < ball.radius + 22
        # Catch it in the air if it drops into the arms (also mid-jump).
        if within and self.floor - 165 < ball.y < self.floor - 75 and ball.vy > -3:
            self._grab(State.CATCH)
            return True
        # Scoop it up from (near) the floor once the hands can reach it.
        close = abs(ball.x - self.x) <= ball.radius + 20
        if close and not self.airborne and ball.y > self.floor - 75:
            self._grab(State.CROUCH)
            return True
        return False

    # ------------------------------------------------------------ walking
    def _walk(self, direction: float, dt: float, limit: float = 1e9) -> None:
        old_x = self.x
        step = math.copysign(min(limit, WALK_SPEED * dt), direction)
        self.x = min(max(self.x + step, EDGE_MARGIN), WIDTH - EDGE_MARGIN)
        self.facing = 1 if direction > 0 else -1
        self.walk_v = (self.x - old_x) / dt if dt else 0.0
        self.walk_phase += abs(self.x - old_x) / 9.0
        if self.state is not State.WALK:
            self._enter(State.WALK)

    def _walk_by_keys(self, dt: float) -> None:
        if self.move_input and not self.ducking:
            self._walk(self.move_input, dt)
        elif self.state is State.WALK:
            self._enter(State.IDLE)
            self.timer = 1.0

    # ------------------------------------------------------------ lifting
    def _grab(self, state: State) -> None:
        """Take hold of ``self.ball``; catching a moving ball pushes the catcher."""
        ball = self.ball
        assert ball is not None
        if ball.x != self.x:
            self.facing = 1 if ball.x > self.x else -1
        if state is State.CATCH:
            push = ball.mass / (PERSON_MASS + ball.mass)
            dvx = ball.vx * FRAME_RATE * push
            dv = math.hypot(ball.vx, ball.vy) * FRAME_RATE * push
            if ball.mass > MAX_LIFT_MASS or dv > FALL_DV:
                self.avoid[id(ball)] = AVOID_SECONDS
                self.say("whoa!")
                self._fall(1 if ball.vx >= 0 else -1, dvx)
                return
            self.vx += dvx
        ball.is_held = True
        ball.vx = ball.vy = 0.0
        self.holding = True
        self.lift_from = (ball.x, ball.y)
        self._enter(state)

    def _lifted(self) -> bool:
        if self.state is State.LIFT:
            return self.timer >= self._lift_time()
        return self.timer >= DURATIONS[State.CATCH]

    def _lift_time(self) -> float:
        """Heavier balls take longer to heave overhead."""
        mass = self.ball.mass if self.ball else 0.0
        return DURATIONS[State.LIFT] * (0.6 + mass / MAX_LIFT_MASS)

    def _give_up_heavy_lift(self) -> None:
        """The ball won't budge: let go and topple over backwards."""
        if self.ball is not None:
            self.avoid[id(self.ball)] = AVOID_SECONDS
        self.say("too heavy!", 1.2)
        self._fall(-self.facing, -self.facing * 80.0)

    def _start_windup(self) -> None:
        self.throw_dir = self._choose_throw_dir()
        self.target = self._pick_target(self.throw_dir if self._has_aim() else 0)
        if self.target is not None:
            self.throw_dir = 1 if self.target.x >= self.x else -1
        self._enter(State.WINDUP)
        if self.throw_queued:
            self.timer = DURATIONS[State.WINDUP] - QUICK_WINDUP

    def _has_aim(self) -> bool:
        """A key-requested or manual throw keeps to the side it was aimed at."""
        return not self.auto or self.throw_queued

    def _pick_target(self, side: int = 0) -> Person | None:
        """The nearest other person (on ``side`` if given), preferring upright ones."""
        people = [
            p for p in self.others
            if p is not self and (not side or (p.x - self.x) * side > 0)
        ]
        if not people:
            return None
        return min(people, key=lambda p: (not p.upright, abs(p.x - self.x)))

    def _choose_throw_dir(self) -> int:
        if not self.auto or self.throw_queued:
            return self.move_input or self.aim or self.facing
        toward_space = 1 if self.x < WIDTH / 2 else -1
        return -toward_space if self.rng.random() < 0.2 else toward_space

    def _release(self) -> None:
        """Let fly; a heavier ball goes slower and shoves the thrower back."""
        if not (self.holding and self.ball):
            return
        ball = self.ball
        strength = min(1.2, max(0.6, math.sqrt(484.0 / ball.mass)))
        target = self.target
        if not any(p is target for p in self.others):
            target = None
        if target is not None:
            # Aim at where they are *now*: if they move, the ball misses.
            # A lob, not a line drive: longer throws hang in the air longer,
            # which gives the target a fair chance to get out of the way.
            aim = target.chest()
            hang = int(18 + abs(aim[0] - ball.x) / 14)
            ball.vx, ball.vy, _ = launch_velocity(
                (ball.x, ball.y), aim, MAX_THROW_SPEED * strength,
                ceiling=ball.radius + 4, min_frames=hang)
            target.say("!?", 0.6)
        else:
            ball.vx = self.throw_dir * self.rng.uniform(6.0, 12.0) * strength
            ball.vy = -self.rng.uniform(9.0, 15.0) * strength
        ball.is_held = False
        self.target = None
        recoil = ball.mass * abs(ball.vx) * FRAME_RATE / PERSON_MASS * 0.6
        self.vx -= self.throw_dir * recoil
        self.last_thrown, self.since_throw = ball, 0.0
        self.pause = self.rng.uniform(0.2, 1.0)
        self.ball, self.holding, self.throw_queued, self.aim = None, False, False, 0

    def _drop(self) -> None:
        if self.holding and self.ball is not None:
            self.ball.is_held = False
            self.ball.vx, self.ball.vy = self.facing * 1.5, -2.0
        self.ball, self.holding, self.throw_queued, self.aim = None, False, False, 0

    # ------------------------------------------------------------ reactions
    def _fall(self, direction: int, slide: float = 0.0) -> None:
        """Get knocked flat, head first in ``direction``."""
        self._drop()
        self.facing = -direction if direction else -self.facing
        self.vx += slide
        self._enter(State.FALLEN)

    def react(self, dvx: float, impact: float, head: bool = False) -> None:
        """Respond to a knock that changed the person's speed by ``impact`` px/s."""
        if not self.upright or impact < STAGGER_DV:
            return
        direction = 1 if dvx > 0 else -1
        if impact > FALL_DV:
            self.say("oof!")
            self._fall(direction)
        elif head and impact > BONK_DV:
            if self.state is not State.BONKED:
                self._drop()
                self._enter(State.BONKED)
        elif self.state in UPRIGHT_STATES and abs(dvx) > STAGGER_DV:
            self.facing = -direction  # lean the way the shove pushes them
            self._enter(State.STAGGER)

    def _shapes(self) -> list[tuple[Point, Point, float, bool]]:
        """Contact shapes as capsules: (start, end, radius, is_head)."""
        head = self.joint("head")
        shapes = [(head, head, HEAD_RADIUS, True),
                  (self.joint("neck"), self.joint("hip"), BODY_RADIUS, False)]
        if self.upright:
            hip, (lfx, lfy), (rfx, rfy) = self.joint("hip"), self.joint("lf"), \
                self.joint("rf")
            shapes.append((hip, ((lfx + rfx) / 2, (lfy + rfy) / 2), BODY_RADIUS, False))
        return shapes

    def _ball_contacts(self, balls: list[Ball]) -> None:
        """Balls bounce off the head and body, shoving the person by momentum."""
        for ball in balls:
            if ball.is_held or ball.is_dragging:
                continue
            if ball is self.last_thrown and self.since_throw < 0.5:
                continue
            for start, end, radius, is_head in self._shapes():
                if self._collide(ball, start, end, radius, is_head):
                    break

    def _collide(self, ball: Ball, a: Point, b: Point, radius: float,
                 is_head: bool) -> bool:
        cx, cy = _closest_on_segment(a, b, (ball.x, ball.y))
        dx, dy = ball.x - cx, ball.y - cy
        dist = math.hypot(dx, dy)
        reach = radius + ball.radius
        if dist >= reach:
            return False
        nx, ny = (dx / dist, dy / dist) if dist else (0.0, -1.0)
        ball.x, ball.y = cx + nx * reach, cy + ny * reach
        if is_head and ny < -0.6:  # heads are round: a ball on top rolls off
            side = nx if abs(nx) > 0.05 else (1.0 if self.rng.random() < 0.5 else -1.0)
            ball.vx += math.copysign(0.6, side)

        # 2D impulse between the ball and the person's body along the normal.
        # Walking kicks the ball along, but only the ball's own momentum (and
        # any knock-back the person already has) pushes the person around.
        vbx, vby = ball.vx * FRAME_RATE, ball.vy * FRAME_RATE
        vpx, vpy = self.vx, -self.lift_speed
        inv_mass = 1 / ball.mass + 1 / PERSON_MASS
        approach = (vbx - vpx) * nx + (vby - vpy) * ny
        kick = approach - self.walk_v * nx
        if kick < 0:
            impulse = -(1 + RESTITUTION) * kick / inv_mass
            ball.vx += impulse / ball.mass * nx / FRAME_RATE
            ball.vy += impulse / ball.mass * ny / FRAME_RATE
        if approach < 0:
            impulse = -(1 + RESTITUTION) * approach / inv_mass
            dvx = -impulse / PERSON_MASS * nx
            self.vx += dvx if self.upright else dvx * 0.3
            self.react(dvx, impulse / PERSON_MASS, head=is_head)
        return True

    # ------------------------------------------------------------ animation
    def waiting_under_ball(self) -> bool:
        """Standing beneath a ball that is still high in the air."""
        ball = self.ball
        return (
            self.auto
            and self.state is State.IDLE
            and ball is not None
            and ball.y < self.floor - 165
            and abs(ball.x - self.x) < 80
        )

    def target_pose(self) -> Pose:
        if self.airborne and self.state in FREE_STATES:
            return POSES["JUMP"]
        if self.ducking:
            return POSES["DUCK"]
        if self.state is State.WALK:
            return self._walk_pose()
        if self.state is State.BONKED:
            base = POSES["BONK"] if self.timer < 0.25 else POSES["DAZE"]
            return self._wobble(base, 7, 16, 2.2)
        if self.state is State.STAGGER:
            return self._wobble(POSES["STAGGER"], 4, 22, 1.0)
        if self.state is State.STRAIN:
            return self._wobble(POSES["STRAIN"], 1.5, 60, 0.0)
        if self.waiting_under_ball():
            return POSES["READY"]
        name = {
            State.CROUCH: "CROUCH", State.LIFT: "HOLD", State.CATCH: "READY",
            State.WINDUP: "WINDUP", State.THROW: "THROW", State.FOLLOW: "FOLLOW",
            State.FALLEN: "FALLEN", State.GETUP: "DUCK",
        }.get(self.state, "IDLE")
        pose = dict(POSES[name])
        if name == "IDLE":  # breathing
            bob = math.sin(self.age * 2.4) * 1.2
            for j in ("head", "neck", "le", "lh", "re", "rh"):
                pose[j] = (pose[j][0], pose[j][1] + bob)
        return pose

    def _wobble(self, base: Pose, amount: float, speed: float, decay: float) -> Pose:
        shake = amount * math.sin(self.timer * speed) * math.exp(-self.timer * decay)
        pose = dict(base)
        for name, k in (("head", 1.0), ("neck", 0.8), ("le", 0.5), ("re", 0.5)):
            pose[name] = (pose[name][0] + shake * k, pose[name][1])
        return pose

    def _walk_pose(self) -> Pose:
        s, c = math.sin(self.walk_phase), math.cos(self.walk_phase)
        bob = abs(c) * 2.5
        return {
            "head": (4, -112 + bob), "neck": (3, -98 + bob), "hip": (0, -50 + bob),
            "le": (-6 - s * 6, -74 + bob), "lh": (-4 - s * 14, -54 + bob),
            "re": (6 + s * 6, -74 + bob), "rh": (4 + s * 14, -54 + bob),
            "lk": (4 + s * 9, -26 + bob), "lf": (s * 15, -max(0.0, c) * 7),
            "rk": (4 - s * 9, -26 + bob), "rf": (-s * 15, -max(0.0, -c) * 7),
        }

    def _animate(self, dt: float) -> None:
        fast = self.state in (State.THROW, State.WALK, State.FALLEN) or (
            self.state is State.BONKED and self.timer < 0.25)
        rate = 30.0 if fast else 16.0
        alpha = 1 - math.exp(-dt * rate)
        target = self.target_pose()
        for name in JOINTS:
            tx, ty = target[name]
            tx *= self.facing
            px, py = self.pose[name]
            self.pose[name] = (px + (tx - px) * alpha, py + (ty - py) * alpha)

    def _carry(self) -> None:
        """Keep the held ball in the hands (it travels in from where it was grabbed)."""
        if not (self.holding and self.ball):
            return
        ball = self.ball
        hold = self.hold_point(ball)
        if self.state is State.CROUCH:
            target = self.lift_from
        elif self.state is State.STRAIN:  # it barely leaves the floor
            fx, fy = self.lift_from
            target = (fx, fy - 3 * abs(math.sin(self.timer * 30)))
        elif self.state in (State.LIFT, State.CATCH):
            duration = self._lift_time() if self.state is State.LIFT else \
                DURATIONS[State.CATCH]
            t = min(1.0, self.timer / duration)
            t = t * t * (3 - 2 * t)
            fx, fy = self.lift_from
            target = (fx + (hold[0] - fx) * t, fy + (hold[1] - fy) * t)
        else:
            target = hold
        ball.x, ball.y = target
        ball.vx = ball.vy = 0.0


def _closest_on_segment(a: Point, b: Point, p: Point) -> Point:
    (ax, ay), (bx, by) = a, b
    abx, aby = bx - ax, by - ay
    length_sq = abx * abx + aby * aby
    if length_sq == 0:
        return a
    t = max(0.0, min(1.0, ((p[0] - ax) * abx + (p[1] - ay) * aby) / length_sq))
    return ax + abx * t, ay + aby * t


def _shove_apart(first: Person, second: Person) -> None:
    """Two upright people bump: separate them and trade momentum along x."""
    if not (first.upright and second.upright):
        return  # you can step over someone lying on the floor
    if abs(first.lift - second.lift) > 60:
        _stomp(first, second)
        return
    dx = second.x - first.x
    if abs(dx) >= BODY_WIDTH:
        return
    n = 1.0 if dx > 0 else -1.0 if dx < 0 else (1.0 if first.facing < 0 else -1.0)
    push = (BODY_WIDTH - abs(dx)) / 2
    first.x -= n * push
    second.x += n * push
    # Walking only nudges (the overlap push above); momentum is traded only
    # when someone is already sliding, e.g. knocked back by a ball.
    approach = (first.vx - second.vx) * n
    if approach <= 0:
        return
    dv = (1 + RESTITUTION) * approach / 2  # equal masses
    first.vx -= n * dv
    second.vx += n * dv
    first.react(-n * dv, dv)
    second.react(n * dv, dv)


def _stomp(first: Person, second: Person) -> None:
    """Landing on someone's head bounces you up and bonks them."""
    top, bottom = (first, second) if first.lift > second.lift else (second, first)
    if top.lift_speed >= 0 or abs(top.x - bottom.x) > 20:
        return
    head_top = bottom.joint("head")[1] - HEAD_RADIUS
    if head_top - 6 <= top.floor <= head_top + 14:
        top.lift_speed = JUMP_SPEED * 0.85
        top.say("boing!")
        bottom.react(0.0, BONK_DV + 1, head=True)


def update_people(people: list[Person], balls: list[Ball], dt: float) -> None:
    """Advance everyone; nobody chases a ball someone else is after, and
    people shove each other when they collide."""
    for person in people:
        others = [p for p in people if p is not person]
        claimed = {id(p.ball) for p in others if p.ball is not None}
        person.update(dt, balls, claimed, others)
    for i, first in enumerate(people):
        for second in people[i + 1:]:
            _shove_apart(first, second)
