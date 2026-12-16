# Architecture

The project uses a `src` package layout. `physics_engine.entities` owns simulation
data, `physics_engine.physics` contains renderer-independent simulation rules,
`physics_engine.person` holds the stick-person behaviour (a small state machine:
walk, crouch or catch, wind up, throw, get bonked) as renderer-independent joint
positions, and `physics_engine.ui` contains Pygame-only drawing controls,
including the hand-drawn person. `app` coordinates input, simulation, and
rendering.

A ball carried by a person is flagged `is_held`, so physics skips it while the
person moves it.

This separation lets collision, boundary and person code run in automated tests
without a window. `PhysicsEngine.py` remains a compatibility launcher for the
original command.
