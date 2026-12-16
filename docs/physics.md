# Physics model

Each ball's mass is `density × radius²` (density 1 by default), and each ball
has its own `elasticity`, used for wall bounces; ball-ball restitution scales
`COLLISION_DAMPING` by the pair's average elasticity. Every update applies gravity, exponential air damping, motion, and wall
constraints. Pair collisions first separate overlapping balls in proportion to
their masses, then apply a one-dimensional impulse along the collision normal.

`COLLISION_DAMPING` is the coefficient of restitution for ball-ball impacts;
`WALL_ELASTICITY` is the equivalent value for walls. The simulation is discrete,
so very fast small balls can still tunnel through other bodies.

## People

A person is a body of mass `PERSON_MASS` (1000, the same as a radius-31.6
ball) with a round head and a capsule torso and legs. A ball touching them
gets a 2D impulse along the contact normal with restitution `RESTITUTION`;
the opposite impulse changes the person's horizontal knock-back speed, which
then decays with `GROUND_FRICTION`. That change in speed decides the reaction:
above `STAGGER_DV` they stagger, a head hit above `BONK_DV` stuns them, and
anything above `FALL_DV` knocks them flat. Walking into a ball kicks it but
does not shove the walker.

Catching a moving ball absorbs its momentum (a perfectly inelastic catch), and
throwing pushes the thrower back by the ball's momentum. Balls heavier than
`MAX_LIFT_MASS` cannot be lifted. People collide with each other along x:
walking only nudges, but knock-back speed is exchanged as an equal-mass
collision, so a person sliding from a hit can topple someone else.

### Aiming

People throw at the nearest other person with `physics.launch_velocity`, which
solves the discrete integrator exactly: with damping `d` per frame, after `N`
frames a ball has moved `v₀·S` horizontally and `v₀·S + g·d/(1-d)·(N - S)`
vertically, where `S = d(1-dᴺ)/(1-d)`. It tries flight times from a distance-
based minimum upward (so throws are catchable lobs, not line drives) and picks
the first one within the thrower's strength that stays below the ceiling. It
aims at the target's current position; it does not lead a moving target.
