+++
status = "accepted"
date = 2026-12-17
area = "site"
permanent = false
revisit_when = "players ask for ties to be settled again, or a tie for first is common enough that sharing the day's win feels empty"
drafted_by = "Claude"
supersedes = []
+++

# Tied players share a daily position, with no countback

## Context

From the first net dailies (2026-11-17), ties in the standing were broken by countback:
the most Stableford points over the last 9 holes, then the last 6, the last 3 and the
18th, with only players still level sharing a position. ADR 0047 broke ties in gross
stroke play the same way, on the fewest strokes. Players' feedback in 2026-12 was that
nobody likes the tiebreakers: a place decided by the back nine reads as arbitrary when
the totals are level.

## Decision

- **Players level on the total share the position** in both the net standing and
  gross stroke play, and the next player takes the place after them (1, T2, T2, 4).
  Players tied for first all win the day, or low gross.
- **A shared position is written with a T before it** (T4), on the seed page's
  standings, the home page's podium and a round's net card.
- **`DailyRules.countback` defaults to none** (`golf/ratings/rules.py`). A day stores
  its rules when it opens, so this applies from the first day opened after the release;
  every day opened before it stored `[9, 6, 3, 1]` and keeps countback if it is rescored.
  No day is rescored for the change.
- **Countback stays as a rule**: `countback_key`, `standing` and `stroke_play` in
  `golf/ratings/formats.py` still break ties by whatever stretches a day's rules name,
  and their tests stay.

## Rejected alternatives

- **Rewriting past days' rules and rescoring them**: it would change winners and places
  players have already seen, and a day's rules are copied at open precisely so a later
  change applies only to days after it.
- **Removing the countback code**: it costs nothing to keep, and an older day's stored
  rules still name it.

## Consequences

- A tie for first gives the day more than one winner, and more of them on a small field;
  career win counts, when built, count each.
- The podium shows more than three lines more often, since it already shows every
  player in a shared top-three place.
- Bringing a tiebreak back is a change to the default, again for days opened after it.
- ADR 0047's countback for low gross no longer applies to new days.

## Sources

- jdharms, Claude Code session 2026-12-17: players' feedback on the tiebreakers, and
  the decision not to rescore past days.
- docs/competitive/design.md, Formats.
