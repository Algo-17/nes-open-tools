# Gameplay Design Language

> **Note**: This document was written by Claude from a review with jdharms. It is for
> agents: the facts about how NES Open and Mario Open holes are built and played that
> are easy to get wrong by reasoning from real golf or from other golf games.

Each point says what is true, why (the mechanism, with where to read more), and what it
means for designing, rating or analyzing a hole. Numbers are from `golf-shots` on the US
ROM at medium swing speed unless stated; a pixel is 2 yards.

## The hole

- **There is no elevation outside the green.** The ground is a lie per pixel, from the
  palette of its 16x16 supertile and its 8x8 tile (`ClassifyProbePosition`,
  [shot_physics.md](shot_physics.md), **Lies on a real hole**). Nothing is uphill,
  downhill, raised or sunken. The ball's height is the only third dimension, and trees
  are the only obstacle with any. Do not describe a hole as elevated, a green as
  perched, or a shot as playing up or down hill.
- **The green is the only place with slope.** Its box is 24x24 pixels (48 yards square)
  in the course, one tile of the green's own grid per pixel. Slope tiles push the ball,
  dark ones 2.5x and light ones 2x, and less the slower the ball goes: the opposite of
  a real green ([green_slope_physics.md](green_slope_physics.md)).
- **Every hole plays up the screen.** `GreenY` is 8-bit and the tee's Y 16-bit, so the
  green, and every pin on it, sits in the top 256 pixels (32 rows): a pin past 255 wraps
  to the top of the map (`$DB2A`; Check refuses it). A hole grows by adding rows at the
  bottom ([putting_practice.md](putting_practice.md)). Vanilla green boxes sit at y
  15-90 and tees at y 146-314. A hole cannot play down the screen or sideways as its main
  direction. Much of the repo assumes this: wind `$00` is a tailwind and `$80` a headwind
  on every hole ([wind.md](wind.md)), and the ratings model prices wind that way.
- **The playfield is narrow.** 176 pixels (352 yards) wide; `BallX >= $B0` is out of
  bounds on any frame, which is the right edge of the screen beside the HUD. A hole is
  30-60 rows of 8 pixels, always even; vanilla NES Open uses 30-46.
- **Printed yardage follows the route.** The distance is metadata, not computed, and is
  the length of the way the hole has to be played. The US 12th is listed at 642 yards
  against about 450 tee to green in a straight line, because a very large out-of-bounds
  area forces play around it. Do not check a hole's distance against the straight line.
- **Surface type is per supertile.** The palette of each 16x16 supertile makes its plain
  surface fairway, sand or water; tiles shape the edges with pixel masks. One supertile
  cannot hold two of those kinds, which limits how tightly hazards can sit together
  ([feature_brush.md](feature_brush.md)).
- **Light and deep rough are not painted.** A shaped edge's rough pixels are light rough
  next to fairway and deep rough elsewhere; `$25` is light rough and `$DF` deep rough
  ([shot_physics.md](shot_physics.md), **Lies on a real hole**).
- **A playable green has a margin.** Publishing refuses a putting surface closer than 3
  tiles to the top of the green's grid and 2 to the other sides, and a pin without
  putting surface all round it (ADR 0032, [editor.md](editor.md), **Check**).

## Clubs and lies

- **Woods from the fairway cost nothing.** The launch scales power down only for rough
  and sand. Tee and fairway are the same lie for the power, and the *perfect drive*
  bonus (1W, full power, dead-center accuracy) applies from either
  ([shot_physics.md](shot_physics.md), **Launch**). A driver off the fairway is a normal
  shot, not a gamble.
- **The lie's penalty is to power, not distance.** Rough and sand scale the launch power,
  then add or take away a random share of it (`_lie_variance` in `golf/physics/launch.py`).
  Carry grows faster than power, about as power to the 2.7th for the driver down to the
  2.1th for the wedges, so a 10% cut in power costs 20-25% of the carry. Read the
  penalty tables in [shot_physics.md](shot_physics.md) as power; quote yards to players.
- **Woods from the rough cost a lot.** The rough's penalty has a wood column (1W-4W) and
  an iron column (1I-SW), and the woods' is much harsher. Carry as a share of the
  fairway carry, average and the most either side of it, over every RNG state:

  | Lie | Woods | Irons |
  |-----|-------|-------|
  | Light rough | 74% ±9% | 88% ±8% |
  | Deep rough | 62% ±14% | 77% ±15% |
  | Sand, depth 0 | 74% ±9% | 65% ±2% |
  | Sand, depth 1 | 50% ±8% | 44% ±4% |
  | Sand, depth 2 | 40% ±9% | 34% ±5% |

  The driver fares worse than the other woods (69%, 58%, 69%, 46%, 36%): away from tee
  and fairway it also loses the perfect drive. In total yards, landing on fairway,
  average (range):

  | Club | Fairway | Light rough | Deep rough | Sand 0 | Sand 1 | Sand 2 |
  |------|---------|-------------|------------|--------|--------|--------|
  | 1W | 268 | 202 (186-224) | 172 (140-211) | 202 (186-224) | 145 (128-169) | 118 (94-147) |
  | 3W | 224 | 179 (159-200) | 151 (122-186) | 179 (159-200) | 130 (111-150) | 107 (87-129) |
  | 2I | 199 | 182 (169-200) | 161 (131-194) | 139 (134-144) | 96 (89-108) | 78 (70-91) |
  | 5I | 177 | 160 (146-177) | 143 (120-169) | 122 (120-129) | 88 (83-97) | 71 (64-82) |
  | 9I | 134 | 123 (114-133) | 111 (93-129) | 96 (93-101) | 72 (67-78) | 58 (52-67) |
  | SW | 113 | 103 (98-111) | 94 (82-109) | 82 (79-85) | 61 (57-65) | 50 (45-56) |

  From the rough the driver's lead over a long iron nearly disappears, so a missed
  fairway costs distance on the next shot, not only accuracy. Deep rough's spread is
  wide: a 5I can finish anywhere across 50 yards. The sand figures are for a ball with
  room to clear the lip.
- **Sand traps long clubs.** 1W-2I hit from sand are put back at the sand's edge if they
  reach it while still low, within 3-5 pixels on a strong swing; the putter is always
  stopped there. 3I-SW get out on a strong swing ([shot_physics.md](shot_physics.md),
  **The bunker lip**). Most sand landings plug the ball where it lands, at a random
  depth 0-2. A wood that does clear the lip loses less than an iron: the sand's wood
  column is milder, and at depth 0 it is the same as light rough.
- **Topspin does nothing.** TOP 1 and TOP 2 play as NORMAL ([topspin.md](topspin.md)).
  The real spin choices are NORMAL, BACK 1 and BACK 2.

## Approaching the green

- **High shots that stick usually beat running it on.** That is rarer in this game than
  real-golf intuition suggests:
  - a first landing on the green grabs hard (`$70` friction on contact) unless the shot
    is low, and the ball then rolls with little friction (2/256 a frame);
  - backspin bites only on the green, and only for irons and wedges (clubs 4 and up). A
    high BACK 2 PW carries 95 yards and finishes at 75;
  - a ball landing short in rough takes `$90` on contact and 15-19/256 a frame after,
    so it dies before reaching the green;
  - a low shot that does land on the green rolls a long way (a low 7I carries 145 and
    finishes at 183), which is hard to judge.

  When reasoning about an approach, start from a high shot, with or without backspin,
  that lands on the green.
- **High shots feel more wind.** Wind moves the ball's position by up to 3.5x more when
  it is high ([shot_physics.md](shot_physics.md), **In the air**), so height trades
  against wind.
- **Woods chip well from the fringe.** Speedrunners use them. Short irons and wedges can
  still be better from some spots; the solver found both
  ([hole_difficulty.md](hole_difficulty.md), **The screen against exact play**).

## Aiming and shaping

- **Every shot starts aimed at the pin.** `CalcAimTowardFlag` sets the aim before each
  shot ([putting_view.md](putting_view.md), **The aim at the flag**). Otherwise the
  player sees only a direction marker a few dozen pixels from the ball, not where the
  aim points at the shot's distance. So "aim at the pin" is free and exact, and any
  other aim is a blind adjustment. In design terms, a hazard on the line to the pin, a
  dogleg or a layup is what makes the player choose; a hole whose best play is at the
  pin asks nothing of the aim.
- **Hooks and slices on purpose are a real strategy.** Experienced players use them a
  handful of times a round. The curve is how far the accuracy press is from center
  (capped at `$18`), less the club's forgiveness, times 8. It acts only in the air and
  ends at first contact, and left and right are not symmetric
  ([shot_physics.md](shot_physics.md), **Launch**, **In the air**). The difficulty solver
  includes accuracy targets 8 and 16 either side of center as intents.
- **The swing view's trees depend on the aim at setup.** The behind-the-golfer scene is
  built once, along the aim, reaching about 99 pixels ahead; trees outside that wedge
  are not in it. Aiming away and back to leave trees out is treated as an exploit, not
  strategy ([hole_difficulty.md](hole_difficulty.md), **Decisions**).

## Penalties

- **Water drops the ball where it was last over anything else, in the air or not**
  ([shot_physics.md](shot_physics.md), **After the shot**). A carry that falls into
  water is dropped back where the ball left land, not beside the water near where it
  landed. On Mario Open's U.K. 10th, an island tee to an island green, every miss goes
  back to the tee island's edge.
- **Out of bounds is stroke and distance**, from where the shot was played.

## Randomness and wind

- **Little of a shot from a good lie is random.** From the tee or fairway, the main
  spread is a first bounce on the fairway, which flips between two friction values (a 5I
  finishes at 177 or 182). Rough and sand add a random share of power, which spreads the
  distance much more (**Clubs and lies**). See
  [shot_physics.md](shot_physics.md), **Where randomness enters**.
- **Wind is dealt per hole.** Direction is one of 16 (steps of `$10`) and the speed
  anchor 0-10, drawn once per hole; each swing varies the speed a little. Calm is rare (4
  in 64 vanilla). The vanilla ROM distorts eight directions so crosswinds also push up or
  down the screen; every randomizer seed carries the fix ([wind.md](wind.md)). Seeds set
  their own wind ([wind_profiles.md](wind_profiles.md)).

## Swing details worth knowing

- **Faster swing speed, longer shots**: 84%, 89% and 93% power for slow, medium and fast,
  with a faster meter.
- **Twin power stops**: some neighboring power stops play identical shots
  ([shot_physics.md](shot_physics.md), **Twin power stops**).
- **The TAS roll**: holding Down at the accuracy press, then releasing it within a few
  frames, launches high and rolls normally ([shot_physics.md](shot_physics.md), **The TAS
  roll**).
