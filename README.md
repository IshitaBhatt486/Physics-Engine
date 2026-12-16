<p align="center">
  <picture>
    <source srcset="media/banner.webp" type="image/webp">
    <img src="media/banner.gif" alt="Hand-drawn stick figure throws a ball that bounces off the floor, ricochets off a 50kg ball and bonks them on the head" width="800">
  </picture>
</p>

# 2D Physics Engine
>(complete)

An interactive 2D ball-physics sandbox built with Python and Pygame. Add balls,
drag them, and throw them into a simulation with gravity, damping, wall bounce,
and mass-aware circle collisions.

![Preview](media/Preview.png)

## People

Click **Add person** to drop a hand-drawn stick person into the middle of the
floor. On autopilot they walk to the nearest free ball, scoop it off the floor
(or catch it out of the air), wind up overhead, and lob it at the nearest other
person, just like the banner above. They aim at where the target is standing
when the ball leaves their hands, so a target who walks, jumps or ducks out of
the way makes them miss. With nobody to aim at, they throw into open space. A controls card slides in at the side the
first time you add a person or a ball.

People are part of the physics:

- **Weight matters.** Heavier balls take longer to lift, fly slower and shove
  the thrower back. Balls heavier than the lift limit (radius over 30) can't be
  lifted at all: the person strains, gives up and topples over.
- **Impacts.** Balls bounce off heads and bodies and push people by their
  momentum: a light tap makes them stagger, a hit on the head bonks them, and a
  heavy or fast ball knocks them flat for a moment.
- **Each other.** People bump and push each other; someone sent sliding by a
  hit can knock over whoever they crash into, and jumping onto a head bounces
  you off it and bonks them.

Press **← / →** to pick which person the keyboard steers (an arrow marks them),
then use **WASD**. Steering takes that person off autopilot; **Q** puts them
back on it, fetching and throwing the nearest balls continuously.

## Tuning balls

Every time you add a ball, a card opens beside it with live sliders for
**size**, **weight** (density, so a small ball can still be heavy),
**bounciness**, and a choice of colours. It shows the ball's mass and whether
people can still lift it. Close it with **Done**, `Esc` or `Enter`; right-click
any ball later to edit it again.

![Ball editor](media/Ball-Editor-Preview.png)

## Run it

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
physics-engine
```
or
```powershell
python PhysicsEngine.py
```

## Controls

![Controls panel](media/Controls-Preview.png)

| Action | Input |
| --- | --- |
| Add a ball | Click **Add Ball** or press `B` |
| Add a person | Click **Add person** or press `P` |
| Switch person | `←` / `→` |
| Walk the person | `A` / `D` |
| Jump | `W` |
| Duck | Hold `S` |
| Grab the nearest ball and throw it | `F` (hold `A`/`D` to aim) |
| Auto-throw on/off | `Q` |
| Edit a ball (size, weight, bounce, colour) | Right-click it; opens automatically for new balls |
| Grab a ball | Left-click and hold a ball |
| Throw a ball | Drag it and release |
| Pause/resume | Click **Pause** or press `Space` |
| Reset the scene (removes people too) | Click **Reset** or press `R` |
| Remove all balls | Click **Clear** or press `C` |
| View controls | Click the **?** toolbar button |
| Exit | Close the window |

## Project layout

| Path | Responsibility |
| --- | --- |
| `src/physics_engine/entities.py` | Ball model and hit testing |
| `src/physics_engine/physics.py` | Motion, walls, and collisions |
| `src/physics_engine/person.py` | Stick person who fetches and throws balls |
| `src/physics_engine/ui.py` | Pygame-only widgets and drawing |
| `src/physics_engine/app.py` | Application loop |
| `tests/` | Headless simulation tests |
| `docs/` | Architecture, physics, and contribution notes |

## Configuration

Tune `src/physics_engine/config.py` to adjust gravity, damping, restitution,
window size, or framerate. The engine uses elapsed time for consistent motion
instead of assuming every frame lasts equally long.

## Development

```powershell
pytest
ruff check .
```
