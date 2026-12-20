"""
BGM off silences all the music, and a finisher may let the jingles through.

In vanilla `BGMOnFlag` ($6F98) is read by `StartCourseBgm` ($DA05) alone, so the
OPTIONS screen's BGM OFF mutes the course theme and nothing else: the title, menu,
scorecard and cutscene music are requested by some twenty other writes to
`MusicRequest` ($F4) that never look at it. All of them reach the sequencer through
one call, `JSR MusicSequencerTick` at bank 14 $8044 in `AudioEngineMain`.

`BGM_OFF_PATCH` makes two changes:

- **The gate.** The call goes to `GateMusicRequest`, in the $FF fill after the DMC
  code. While BGM is off, a request for a music ID below `BgmOffFirstTrack` is
  dropped, stopping whatever was playing, as the new track would have replaced it.
  Sound effects run before this call and are untouched. Nothing in the game waits
  for a track to end: outside the engine, `PlayingMusicID` is only compared with the
  track about to be requested.
- **The switch.** The OPTIONS screen's handler ($8BCE) jumps to
  `SetBgmAndMenuMusic`, in the fill at the end of bank 11, which also stops the menu
  music when BGM goes off and starts it when BGM comes back on.

The gate looks at requests and not at the track playing, because `InitializeSram`
leaves `BGMOnFlag` at $00 for several frames when CLEAR SAVED DATA clears
everything: checking every frame would stop the menu music of a player with BGM on.

`BgmOffFirstTrack` is $FF, above every music ID, so off is silence.
`ALWAYS_JINGLES_PATCH`, a finishing patch, makes it $10. From there up are the tracks
that play once and stop: the walk-out from the club house ($10), the match play
signpost and the scenes sharing its tracks ($11-$13) and the hole results ($14-$16).
$17 has no known request. The scorecard's $0A loops and stays muted.
See docs/music_format.md, **BGM off**.
"""

from golf.core import rom_utils
from golf.core.asm6502 import Program, assemble

from .byte_patch import BytePatch
from .composite import CompositePatch

AUDIO_BANK = 14
OPTIONS_BANK = 11

#: `JSR MusicSequencerTick` in `AudioEngineMain`
CALL_ADDR = 0x8044
CALL_ORIGINAL = bytes([0x20, 0x99, 0x88])
#: `MaybeBank14AudioPadding`, $8E44-$8E9D
GATE_ADDR = 0x8E44
GATE_ROOM = 0x8E9E - GATE_ADDR

#: the OPTIONS screen's `STA BGMOnFlag` / `LDA #$02` / `STA SfxRequest` / `JMP $8BE8`
SWITCH_ADDR = 0x8BCE
SWITCH_ORIGINAL = bytes.fromhex("8d986fa90285f04ce88b")
#: the $FF fill at the end of bank 11, $BF97-$BFF2
MENU_MUSIC_ADDR = 0xBF97
MENU_MUSIC_ROOM = 0xBFF3 - MENU_MUSIC_ADDR

#: above every music ID ($01-$17): BGM off lets nothing through
NO_TRACKS = 0xFF
#: the first of the tracks that play once and stop
FIRST_JINGLE = 0x10

_SYMBOLS = {
    "BGMOnFlag": 0x6F98,
    "SfxRequest": 0xF0,
    "MusicRequest": 0xF4,
    "PlayingMusicID": 0xF9,
    "MusicSequencerTick": 0x8899,
    "RedrawBgmOption": 0x8BE8,
    "MENU_MUSIC": 0x06,
    "STOP_MUSIC": 0x80,
    "NO_TRACKS": NO_TRACKS,
}


def _gate() -> Program:
    program = assemble(
        """
        GateMusicRequest:
            lda BGMOnFlag
            bne @run
            lda MusicRequest
            beq @run
            bmi @run            ; a stop
            cmp BgmOffFirstTrack
            bcs @run
            lda PlayingMusicID
            beq @drop
            lda #STOP_MUSIC     ; the new track would have replaced the old one
        @drop:
            sta MusicRequest
        @run:
            jmp MusicSequencerTick
        BgmOffFirstTrack:
            .byte NO_TRACKS
        """,
        GATE_ADDR,
        _SYMBOLS,
    )
    assert program.size <= GATE_ROOM
    return program


def _menu_music() -> Program:
    program = assemble(
        """
        SetBgmAndMenuMusic:     ; A = the new BGMOnFlag, its flags set
            sta BGMOnFlag
            beq @off
            lda #MENU_MUSIC
            cmp PlayingMusicID
            beq @done
            bne @request
        @off:
            lda #STOP_MUSIC
        @request:
            sta MusicRequest
        @done:
            lda #$02
            sta SfxRequest
            jmp RedrawBgmOption
        """,
        MENU_MUSIC_ADDR,
        _SYMBOLS,
    )
    assert program.size <= MENU_MUSIC_ROOM
    return program


_GATE = _gate()
_MENU_MUSIC = _menu_music()
#: the byte the finisher may change: the lowest music ID that plays with BGM off
FIRST_TRACK_ADDR = _GATE.symbol("BgmOffFirstTrack")
FIRST_TRACK_OFFSET = rom_utils.cpu_to_prg_switched(FIRST_TRACK_ADDR, AUDIO_BANK)

_CALL = BytePatch(
    name="bgm_off_call",
    description=f"AudioEngineMain's sequencer call at ${CALL_ADDR:04X} goes to GateMusicRequest",
    prg_offset=rom_utils.cpu_to_prg_switched(CALL_ADDR, AUDIO_BANK),
    original=CALL_ORIGINAL,
    patched=bytes([0x20, GATE_ADDR & 0xFF, GATE_ADDR >> 8]),
)

BGM_OFF_PATCH = CompositePatch(
    name="bgm_off",
    description="Turning BGM off silences all the music, not the course theme alone",
    patches=[
        BytePatch(
            name="bgm_off_gate",
            description=f"GateMusicRequest at bank {AUDIO_BANK} ${GATE_ADDR:04X}",
            prg_offset=rom_utils.cpu_to_prg_switched(GATE_ADDR, AUDIO_BANK),
            original=bytes([0xFF] * _GATE.size),
            patched=_GATE.code,
        ),
        _CALL,
        BytePatch(
            name="bgm_off_menu_music",
            description=(
                f"SetBgmAndMenuMusic at bank {OPTIONS_BANK} ${MENU_MUSIC_ADDR:04X}"
            ),
            prg_offset=rom_utils.cpu_to_prg_switched(MENU_MUSIC_ADDR, OPTIONS_BANK),
            original=bytes([0xFF] * _MENU_MUSIC.size),
            patched=_MENU_MUSIC.code,
        ),
        BytePatch(
            name="bgm_off_switch",
            description=(
                f"The OPTIONS screen's BGM switch at ${SWITCH_ADDR:04X} jumps to "
                "SetBgmAndMenuMusic"
            ),
            prg_offset=rom_utils.cpu_to_prg_switched(SWITCH_ADDR, OPTIONS_BANK),
            original=SWITCH_ORIGINAL,
            patched=bytes([0x4C, MENU_MUSIC_ADDR & 0xFF, MENU_MUSIC_ADDR >> 8])
            + bytes([0xEA] * (len(SWITCH_ORIGINAL) - 3)),
        ),
    ],
)

# A finisher checks the gate's code without its track byte, so it still applies to a ROM
# whose byte is already changed.
_CODE_LENGTH = FIRST_TRACK_ADDR - GATE_ADDR
BGM_OFF_INSTALLED = CompositePatch(
    name="bgm_off",
    description="The music gate is installed",
    patches=[
        BytePatch(
            name="bgm_off_gate_code",
            description="Installed GateMusicRequest before its track byte",
            prg_offset=rom_utils.cpu_to_prg_switched(GATE_ADDR, AUDIO_BANK),
            original=bytes([0xFF] * _CODE_LENGTH),
            patched=_GATE.code[:_CODE_LENGTH],
        ),
        _CALL,
    ],
)

ALWAYS_JINGLES_PATCH = CompositePatch(
    name="always_jingles",
    description="With BGM off, still play the tracks that play once and stop",
    patches=[
        BytePatch(
            name="always_jingles_first_track",
            description=f"BGM off lets music ${FIRST_JINGLE:02X} and up through",
            prg_offset=FIRST_TRACK_OFFSET,
            original=bytes([NO_TRACKS]),
            patched=bytes([FIRST_JINGLE]),
        )
    ],
    requires=[BGM_OFF_INSTALLED],
)
