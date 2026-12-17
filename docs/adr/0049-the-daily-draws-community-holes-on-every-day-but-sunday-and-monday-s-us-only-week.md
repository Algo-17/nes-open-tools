+++
status = "accepted"
date = 2026-12-17
area = "site"
permanent = false
revisit_when = "the community pool grows enough to fill a course or tip a day's rating by more than half a stroke, a weekday's field shrinks after the change, or a community hole proves to need the expert tag"
drafted_by = "Claude"
supersedes = []
+++

# The daily draws community holes on every day but Sunday and Monday's US-only week

## Context

ADR 0044 made community holes a source beside the two ROMs and left the daily's requests
on NES Open and Mario Open alone. The catalog now holds 11 live community holes, 7 par 3s,
2 par 4s and 2 par 5s, each with 9 to 17 rounds from 7 to 9 players, and the ratings run
of 2026-12-17 fits a layout effect for every one, so none is rated as an unplayed hole.
They need no ROM of their own, so they never take a seed's US-only chance away. None
carries the `expert` tag, so the expert caps do not screen them.

Rated under that run, 400 simulated seeds a weekday, each day's request as scheduled and
with `community` added to its sources:

| Day | As scheduled | With community | Community holes a course |
|-----|--------------|----------------|--------------------------|
| Monday, both ROMs | +5.2 | +5.5 | 1.48 |
| Monday, US only | +1.2 | +2.2 | 2.35 |
| Tuesday | +8.3 | +8.3 | 1.59 |
| Wednesday | +10.1 | +10.2 | 1.68 |
| Thursday | +8.7 | +8.8 | 1.65 |
| Friday | +5.2 | +4.9 | 4.33 |
| Saturday | +11.6 | +11.7 | 1.31 |

Slopes moved by at most 0.015. The community par 4s and par 5s rate harder than the NES
Open holes they displace, and in the US-only Monday they are a large share of a small
pool, the more so as the expert cap of 0 shrinks the vanilla par 4s.

## Decision

- **Tuesday to Saturday draw from all three sources**: NES Open, Mario Open and
  Community.
- **Monday's both-ROM week adds Community; its US-only week does not**, and stays NES
  Open alone, to keep the week's easiest course as easy as it was.
- **Sunday is unchanged**: a vanilla course draws no other holes.
- **No daily asks for new holes** (`new_min`, ADR 0042). With no fallback, rolling holes
  off by hand could leave a weekday's request one the pool cannot meet, and the day
  would not generate. A dated override for an event may still ask for them.

## Rejected alternatives

- **Community holes on Monday's US-only week too.** It serves the same players, since
  the holes need no ROM, but takes the week from +1.2 to +2.2, no longer clearly easier
  than Friday.
- **Only Friday**, where the par 3s fit best. The standard days move by a tenth of a
  stroke, so leaving them out keeps nothing the arc needs and shows the holes to fewer
  players.
- **Waiting for an expert review of the hardest community holes** before Monday and
  Saturday take them. Almost Done's layout effect, +0.48, is above the expert holes'
  mean of +0.38, but it comes up in about one daily in six and moves neither day's
  rating by more than 0.3. Tagging it is a curation edit that can come at any time.
- **A guaranteed minimum of new holes on a weekday** (`new_min`), for the reason above.

## Consequences

- A daily averages 1.3 to 1.7 community holes on the standard and natural-par days, none
  in about one course in seven, and 4.3 on a Friday, where three Fridays in four hold
  four or more.
- ADR 0044's consequence that the daily keeps NES Open and Mario Open as its only sources
  no longer holds; the rest of that record stands.
- Each published batch, withdrawal or roll-off is a curation edit and changes what later
  dailies draw, as for any seed; days already made are stored and do not change.
- As the pool grows, a day's share of community holes and its rating move with it, which
  the revisit condition watches. A community hole that rates like an expert hole should
  be tagged, or the expert caps stop meaning what Monday and Saturday rely on.

## Sources

- ADR 0033, ADR 0042, ADR 0044; `docs/competitive/schedule.md`,
  `golf/randomizer/data/daily_schedule.json`
- Session with jdharms, 2026-12-17 (bc50c14d-3bb8-4233-9f4d-d7ff8a6c04e4): which days
  suit community holes, the simulation above, and Monday's US-only week left out.
