import random

from physics_engine.config import HEIGHT
from physics_engine.entities import Ball
from physics_engine.person import (
    BODY_WIDTH,
    HEAD_RADIUS,
    Person,
    State,
    update_people,
)
from physics_engine.physics import advance_ball, resolve_collisions

DT = 1 / 60


def step(people: list[Person], balls: list[Ball], seconds: float, until=None) -> float:
    elapsed = 0.0
    while elapsed < seconds:
        for ball in balls:
            advance_ball(ball, DT)
        resolve_collisions(balls)
        update_people(people, balls, DT)
        elapsed += DT
        if until is not None and until():
            break
    return elapsed


def resting_ball(x: float, radius: float = 20) -> Ball:
    return Ball(x, HEIGHT - radius, radius, (200, 80, 60))


def test_person_walks_to_a_ball_picks_it_up_and_throws_it() -> None:
    ball = resting_ball(600)
    person = Person(x=400, rng=random.Random(1))
    step([person], [ball], 5.0, until=lambda: person.holding)
    assert person.holding and ball.is_held
    assert person.x > 450  # walked over to it

    step([person], [ball], 3.0, until=lambda: person.state is State.FOLLOW)
    assert not ball.is_held
    assert person.last_thrown is ball
    assert ball.vy < 0  # thrown upwards


def test_held_ball_ignores_gravity_and_rides_in_the_hands() -> None:
    ball = resting_ball(430)
    person = Person(x=400, rng=random.Random(2))
    step([person], [ball], 3.0, until=lambda: person.state is State.WINDUP)
    hold_x, hold_y = person.hold_point(ball)
    assert abs(ball.x - hold_x) < 1e-6 and abs(ball.y - hold_y) < 1e-6
    assert ball.y < HEIGHT - 120  # overhead


def test_ball_falling_on_the_head_bonks_the_person() -> None:
    person = Person(x=400)
    hx, hy = person.joint("head")
    ball = Ball(hx, hy - 40, 15, (0, 0, 0), vy=8)
    for _ in range(10):
        advance_ball(ball, DT)
        person.update(DT, [ball], set())
        if person.state is State.BONKED:
            break
    assert person.state is State.BONKED
    assert ball.vy < 0  # bounced off the head


def test_two_people_never_chase_the_same_ball() -> None:
    near, far = resting_ball(300), resting_ball(700)
    first, second = Person(x=320), Person(x=330)
    update_people([first, second], [near, far], DT)
    step([first, second], [near, far], 0.5)
    assert first.ball is not None and second.ball is not None
    assert first.ball is not second.ball


def test_removed_or_grabbed_ball_is_let_go() -> None:
    ball = resting_ball(420)
    person = Person(x=400)
    step([person], [ball], 2.0, until=lambda: person.holding)
    ball.is_dragging = True  # the cursor snatches it
    person.update(DT, [ball], set())
    assert not person.holding and not ball.is_held and person.ball is None

    other = resting_ball(420)
    person = Person(x=400)
    step([person], [other], 2.0, until=lambda: person.holding)
    person.update(DT, [], set())  # "Clear" removed every ball
    assert person.ball is None and person.state is State.IDLE


def test_keys_walk_the_person_and_take_them_off_autopilot() -> None:
    far_ball = resting_ball(100)
    person = Person(x=400, controlled=True)
    for _ in range(30):  # hold "D" for half a second
        person.steer(1, False)
        person.update(DT, [far_ball], set())
    assert not person.auto
    assert person.x > 470 and person.facing == 1  # walked away from the ball
    x = person.x
    person.steer(0, False)
    step([person], [far_ball], 3.0)  # keys released: stays put, no fetching
    assert abs(person.x - x) < 1e-6 and not person.holding


def test_toggle_auto_throws_the_nearest_balls_continuously() -> None:
    first, second = resting_ball(250), resting_ball(560)
    person = Person(x=400, auto=False, rng=random.Random(4))
    step([person], [first, second], 2.0)
    assert not person.holding  # manual: nothing happens on its own
    assert person.toggle_auto()
    thrown: set[int] = set()

    def both_thrown() -> bool:
        if person.state is State.FOLLOW and person.last_thrown is not None:
            thrown.add(id(person.last_thrown))
        return len(thrown) == 2

    step([person], [first, second], 20.0, until=both_thrown)
    assert thrown == {id(first), id(second)}


def test_throw_key_grabs_the_nearest_ball_and_throws_it_the_way_they_face() -> None:
    ball = resting_ball(430)
    person = Person(x=400, auto=False, facing=-1, rng=random.Random(3))
    assert person.throw_now([ball])
    step([person], [ball], 3.0, until=lambda: person.state is State.FOLLOW)
    assert person.last_thrown is ball
    assert ball.vx < 0  # faced left when the key was pressed


def test_throw_key_with_nothing_in_reach_just_shrugs() -> None:
    person = Person(x=400, auto=False)
    assert not person.throw_now([resting_ball(700)])
    assert person.speech[0] == "?"


def test_jump_lifts_the_person_and_lands_again() -> None:
    person = Person(x=400, controlled=True)
    assert person.jump()
    assert not person.jump()  # no double jumps
    heights = []
    for _ in range(90):
        person.update(DT, [], set())
        heights.append(person.lift)
    assert max(heights) > 40
    assert person.lift == 0 and not person.airborne


def test_ducking_lowers_the_head_under_a_ball() -> None:
    person = Person(x=400, controlled=True)
    standing_head = person.joint("head")[1]
    for _ in range(30):
        person.steer(0, True)
        person.update(DT, [], set())
    assert person.ducking
    assert person.joint("head")[1] > standing_head + 40


def test_held_direction_key_aims_the_throw() -> None:
    ball = resting_ball(420)
    person = Person(x=400, auto=False, facing=1, rng=random.Random(3))
    person.throw_now([ball])
    for _ in range(120):
        person.steer(-1, False)
        person.update(DT, [ball], set())
        if person.state is State.FOLLOW:
            break
    assert person.state is State.FOLLOW
    assert ball.vx < 0  # thrown to the left because "A" was held


# ------------------------------------------------------------ weight & impacts
def test_too_heavy_ball_makes_the_person_strain_and_fall_over() -> None:
    boulder = resting_ball(430, radius=34)  # mass 1156 > lift limit
    person = Person(x=400, rng=random.Random(1))
    seen = []
    step([person], [boulder], 4.0,
         until=lambda: seen.append(person.state) or person.state is State.FALLEN)
    assert State.STRAIN in seen and person.state is State.FALLEN
    assert not boulder.is_held
    assert id(boulder) in person.avoid  # autopilot won't keep trying
    step([person], [boulder], 3.0)
    assert person.upright  # got back up


def test_heavier_throws_recoil_harder() -> None:
    def recoil(radius: float) -> float:
        ball = resting_ball(430, radius)
        person = Person(x=400, rng=random.Random(2))
        step([person], [ball], 4.0, until=lambda: person.state is State.FOLLOW)
        return abs(person.vx)

    assert recoil(28) > recoil(15) > 0


def test_small_ball_staggers_or_bonks_but_a_heavy_one_knocks_them_flat() -> None:
    def hit(radius: float, speed: float) -> State:
        person = Person(x=400, auto=False)
        hx, hy = person.joint("head")
        ball = Ball(hx - HEAD_RADIUS - radius - 2, hy, radius, (0, 0, 0), vx=speed)
        for _ in range(5):
            ball.x += ball.vx
            person.update(DT, [ball], set())
        return person.state

    assert hit(15, 4) in (State.BONKED, State.STAGGER)
    assert hit(34, 12) is State.FALLEN


def test_people_shove_each_other_apart() -> None:
    walker = Person(x=380, auto=False)
    other = Person(x=440, auto=False)
    for _ in range(60):
        walker.steer(1, False)
        update_people([walker, other], [], DT)
    assert other.x - walker.x >= BODY_WIDTH - 1e-6
    assert other.x > 440  # got pushed along
    assert State.STAGGER not in (walker.state, other.state)  # a nudge, not a hit


def test_a_flung_person_can_knock_another_over() -> None:
    flying = Person(x=300, auto=False, vx=700)
    victim = Person(x=360, auto=False)
    for _ in range(30):
        update_people([flying, victim], [], DT)
        if victim.state is State.FALLEN:
            break
    assert victim.state is State.FALLEN


def test_landing_on_a_head_bounces_and_bonks() -> None:
    jumper = Person(x=400, auto=False)
    victim = Person(x=405, auto=False)
    jumper.lift, jumper.lift_speed = 140.0, -200.0
    for _ in range(30):
        update_people([jumper, victim], [], DT)
        if victim.state is State.BONKED:
            break
    assert victim.state is State.BONKED
    assert jumper.lift_speed > 0 or jumper.lift > 0


def test_autopilot_gives_up_on_a_ball_it_cannot_reach() -> None:
    target = resting_ball(200)
    person = Person(x=400)
    person.ball = target
    for _ in range(int(3 / DT)):  # pinned in place, e.g. wedged behind a boulder
        person.x = 400
        person.update(DT, [target], set())
        if id(target) in person.avoid:
            break
    assert id(target) in person.avoid and person.ball is None


def test_a_ball_resting_on_a_head_rolls_off() -> None:
    person = Person(x=400, auto=False)
    hx, hy = person.joint("head")
    ball = Ball(hx, hy - HEAD_RADIUS - 15, 15, (0, 0, 0))
    for _ in range(120):
        advance_ball(ball, DT)
        person.update(DT, [ball], set())
    assert abs(ball.x - hx) > HEAD_RADIUS + ball.radius  # slid off the side


# ------------------------------------------------------------ aiming at people
def _throw_at(target_moves: bool) -> bool:
    """Throw at a second person; report whether the ball hit them before landing."""
    ball = resting_ball(230)
    thrower = Person(x=200, rng=random.Random(5))
    target = Person(x=560, auto=False)
    people = [thrower, target]
    step(people, [ball], 4.0, until=lambda: thrower.state is State.FOLLOW)
    assert thrower.last_thrown is ball
    for _ in range(int(3 / DT)):
        if target_moves:
            target.steer(1, False)  # run away as soon as it's thrown
        advance_ball(ball, DT)
        update_people(people, [ball], DT)
        if target.state in (State.STAGGER, State.BONKED, State.FALLEN) or target.vx:
            return True
        if ball.y >= HEIGHT - ball.radius - 0.5:  # landed on the floor first
            return False
    return False


def test_people_throw_at_the_nearest_person() -> None:
    assert _throw_at(target_moves=False)  # the ball found its mark


def test_a_target_who_moves_gets_missed() -> None:
    assert not _throw_at(target_moves=True)


def test_without_anyone_to_aim_at_they_throw_into_open_space() -> None:
    class NoSurprises(random.Random):
        def random(self) -> float:
            return 0.9  # never the occasional "throw the other way"

    ball = resting_ball(130)
    person = Person(x=100, rng=NoSurprises())
    step([person], [ball], 4.0, until=lambda: person.state is State.FOLLOW)
    assert ball.vx > 0  # toward the roomier side
