+++
status = "accepted"
date = 2026-12-15
area = "site"
permanent = false
revisit_when = "players treat low gross as the day's real result, the field splits into players who play only for one or the other, or players want ties for low gross settled another way than countback"
drafted_by = "Claude"
supersedes = []
+++

# Gross stroke play is scored beside the net formats and never decides the day

## Context

The daily scores its field under three formats, all net: the standing by Stableford
points, which decides the day, match play against every other player, and skins
(docs/competitive/design.md, Formats). design.md turned down gross play of any kind as
the main competition, by its first constraint: players of every skill level compete. The
daily drew 3 to 6 players a day when it was designed, and 13 to 14 as of 2026-12, and
players want to know who shot the fewest strokes.

## Decision

- **Every daily opened from the release scores gross stroke play** as a fourth format,
  `gross` in a day's rules (`golf/ratings/rules.py`). A day stores its formats when it
  opens, so a day opened before the release has no gross standing.
- **The gross standing is by total strokes, fewest first.** Ties are broken by
  countback, the fewest strokes over the last 9, 6, 3 and 1 holes in turn, the day's
  `countback` as the net standing uses it; players still tied share the position.
- **Low gross is won** in a field of at least the day's `min_field`, by every player in
  first after countback, and is a career count of its own when records are built.
- **The net standing decides the day.** The day's `won`, and the home page's podium,
  stay the net standing's.
- **`daily_results` stores each player's strokes**, their gross position and whether
  they won low gross; the last two are NULL on a day without the format.

## Rejected alternatives

- **Gross as the day's result**: the strongest player would win nearly every day,
  against the first constraint.
- **Backfilling gross results on past days**: a day keeps the formats it opened with.
- **Working out low gross wins from the position and the field size** rather than
  storing them: the net standing stores its `won`, and records read both the same way.

## Consequences

- A migration to `daily_results`. The strokes it stores also serve a later competition
  scored on gross, such as a major (docs/planning/majors.md).
- Records count low gross wins apart from daily wins.
- A seed page's results show a second standing, ordered differently from the first.

## Sources

- docs/planning/majors.md, Gross stroke play in the daily: planning sessions with
  jdharms on 2026-12-07 and 2026-12-08; the layout chosen on 2026-12-15.
- docs/competitive/design.md, Formats.
