+++
status = "accepted"
date = 2026-12-20
area = "randomizer"
permanent = true
revisit_when = "players ask for a setting between silence and the jingles, or a track at $10 or above turns out to play where a player with BGM off does not want it"
drafted_by = "Claude"
supersedes = []
+++

# Finish ABI 3 keeps the jingles with BGM off, which otherwise silences all the music

## Context

Issue #51: the OPTIONS screen's BGM OFF mutes the course theme only. The title, menu,
scorecard and cutscene music and the jingles after a hole still play, which defeats the
setting for anyone playing their own music or streaming. In the ROM only `StartCourseBgm`
reads `BGMOnFlag` (`$6F98`), and about twenty other places request music without looking.

Whether the short jingles should go silent too is a matter of taste, so players should be
able to choose. The OPTIONS screen draws and handles two values, and its highlight table
has room for no third.

## Decision

- **BGM off is silence.** `bgm_off`, in the unfinished build from build version 13, drops
  every music request while the in-game setting is off, however it came to be off. BGM on
  is vanilla. Sound effects always play.
- **Always play jingles is chosen at download, not in the game.** It says what off means in
  that ROM: music `$10` and up still plays. Those are the tracks that play once and stop:
  the club house walk-out, the match play scenes and the hole results. The scorecard's
  music loops, so it is muted with the rest.
- It is a setting beside BGM, not a third value of it, and is off by default. BGM still
  only picks where a new save starts.
- **Finish ABI 3** is ABI 2 and one byte, `BgmOffFirstTrack` at bank 14 `$8E5F`, which the
  unfinished build leaves at `$FF` and `always_jingles` makes `$10`.
- Seeds of ABI 1 and 2 finish as before. Their forms leave the setting out, the finisher
  refuses it, and a download of one leaves the player's saved choice alone.

## Rejected alternatives

- **On, off and jingles only as three in-game values.** It needs a third option drawn and
  handled on the OPTIONS screen, and older seeds' ROMs would read the third value as on.
- **On, off and jingles only as one download setting.** It is named for one of its two
  effects, and a player could not start with music on and keep the jingles for when they
  turn it off.
- **Off in the game stays vanilla when the download chose on.** The same word on the same
  screen would mean different things in different ROMs, and a player who turned music off
  in the game would still meet the issue.
- **Checking the track playing every frame**, rather than each request. CLEAR SAVED DATA
  zeroes the flag for several frames, which would stop the music of a player with BGM on.

## Consequences

- Nobody can mute the course theme alone in a new seed.
- The choice of jingles is fixed in a downloaded ROM. Downloading the seed again changes
  it, and an existing save takes the new meaning at once, keeping its own on or off.
- The gate's byte and the code before it are part of the ABI: moving either is a new one.
- New music for a seed must respect the split: a track that should go silent needs an ID
  below `$10`.

## Sources

- Issue #51.
- `golf/core/patches/bgm_off.py`, `docs/music_format.md` (**BGM off**),
  `docs/patch_stack.md`.
- Planning session with Claude, 2026-12-20.
