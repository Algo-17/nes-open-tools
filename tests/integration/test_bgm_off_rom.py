"""Integration: BGM off on the vanilla ROM, with the audio engine and the OPTIONS switch
run under py65."""

from pathlib import Path

import pytest
from py65.devices.mpu6502 import MPU

from golf.core.patches import PatchStack, StackError
from golf.core.patches.bgm_off import ALWAYS_JINGLES_PATCH, BGM_OFF_PATCH, FIRST_JINGLE

ROM_PATH = Path(__file__).resolve().parents[2] / "nes_open_us.nes"

pytestmark = pytest.mark.skipif(
    not ROM_PATH.exists(), reason=f"{ROM_PATH.name} not present"
)

HEADER, BANK = 0x10, 0x4000
AUDIO_ENGINE_MAIN = 0x8000
SFX_REQUEST, MUSIC_REQUEST, PLAYING, SUSPEND = 0xF0, 0xF4, 0xF9, 0xFF
BGM_ON_FLAG = 0x6F98
ON, OFF = 0xFF, 0x00
STOP = 0x80
MENU_MUSIC = 0x06
TRACKS = range(0x01, 0x18)
RETURN = 0x0002


class Machine:
    """One switchable bank and the fixed bank over flat RAM."""

    def __init__(self, rom: bytes, bank: int, flag: int):
        self.mpu = MPU()
        self.memory = self.mpu.memory
        start = HEADER + bank * BANK
        self.memory[0x8000:0xC000] = rom[start : start + BANK]
        self.memory[0xC000:0x10000] = rom[HEADER + 15 * BANK : HEADER + 16 * BANK]
        self.memory[BGM_ON_FLAG] = flag

    def call(self, addr: int, a: int = 0, until: int = RETURN) -> None:
        self.mpu.sp = 0xFD
        for byte in ((RETURN - 1) >> 8, (RETURN - 1) & 0xFF):
            self.memory[0x0100 + self.mpu.sp] = byte
            self.mpu.sp -= 1
        self.mpu.a, self.mpu.pc = a, addr
        for _ in range(100_000):
            if self.mpu.pc == until:
                return
            self.mpu.step()
        raise AssertionError(f"did not return from ${addr:04X}")

    def frame(self, request: int = 0) -> int:
        """One audio frame after requesting a track; what is playing after it."""
        if request:
            self.memory[MUSIC_REQUEST] = request
        self.call(AUDIO_ENGINE_MAIN)
        assert self.memory[MUSIC_REQUEST] == 0
        return self.memory[PLAYING]


@pytest.fixture(scope="module")
def vanilla() -> bytes:
    return ROM_PATH.read_bytes()


@pytest.fixture(scope="module")
def silent(vanilla) -> bytes:
    return PatchStack([BGM_OFF_PATCH]).build(vanilla).rom


@pytest.fixture(scope="module")
def jingles(silent) -> bytes:
    """The jingles let through by a second stack, as the finisher runs."""
    return PatchStack([ALWAYS_JINGLES_PATCH], base_sha1=None).build(silent).rom


def audio(rom: bytes, flag: int) -> Machine:
    return Machine(rom, 14, flag)


def test_vanilla_plays_every_request_with_bgm_off(vanilla):
    assert [audio(vanilla, OFF).frame(track) for track in TRACKS] == list(TRACKS)


@pytest.mark.parametrize("patched", ["silent", "jingles"])
def test_bgm_on_plays_every_track(patched, request):
    rom = request.getfixturevalue(patched)
    assert [audio(rom, ON).frame(track) for track in TRACKS] == list(TRACKS)


def test_bgm_off_plays_nothing(silent):
    assert {audio(silent, OFF).frame(track) for track in TRACKS} == {0}


def test_always_jingles_plays_the_tracks_that_play_once(jingles):
    played = [t for t in TRACKS if audio(jingles, OFF).frame(t) == t]
    assert played == list(range(FIRST_JINGLE, 0x18))


def test_a_muted_request_stops_a_jingle_it_would_have_replaced(jingles):
    machine = audio(jingles, OFF)
    assert machine.frame(0x14) == 0x14
    assert machine.frame() == 0x14
    assert machine.frame(0x03) == 0


@pytest.mark.parametrize("flag", [ON, OFF])
def test_a_stop_request_still_stops(jingles, flag):
    machine = audio(jingles, flag)
    machine.frame(0x14)
    assert machine.frame(STOP) == 0


def test_a_jingle_plays_to_its_end_with_bgm_off(jingles):
    machine = audio(jingles, OFF)
    machine.frame(0x14)
    for _ in range(2000):
        if machine.frame() == 0:
            return
    pytest.fail("the jingle did not end")


def test_sound_effects_play_with_bgm_off(silent, vanilla):
    """The same APU registers as vanilla with no music, beside a muted request."""

    def registers(rom: bytes, track: int) -> list[int]:
        machine = audio(rom, OFF)
        machine.memory[SFX_REQUEST] = 0x04
        seen = []
        for frame in range(10):
            machine.frame(track if frame == 0 else 0)
            seen += machine.memory[0x4000:0x4010]
        return seen

    assert registers(silent, MENU_MUSIC) == registers(vanilla, 0)


def test_a_cleared_save_does_not_stop_the_menu_music(silent):
    """CLEAR SAVED DATA leaves the flag at 0 for some frames before its $FF fill."""
    machine = audio(silent, ON)
    machine.frame(MENU_MUSIC)
    machine.memory[BGM_ON_FLAG] = OFF
    assert machine.frame() == MENU_MUSIC


@pytest.mark.parametrize(
    "chosen, handler, playing, request_made",
    [
        (OFF, 0x8BCC, MENU_MUSIC, STOP),
        (ON, 0x8BC8, 0, MENU_MUSIC),
        (ON, 0x8BC8, MENU_MUSIC, 0),
    ],
)
def test_the_options_switch_stops_and_starts_the_menu_music(
    silent, chosen, handler, playing, request_made
):
    machine = Machine(silent, 11, ON if chosen == OFF else OFF)
    machine.memory[PLAYING] = playing
    machine.call(handler, until=0x8BE8)  # where the handler redraws the option
    assert machine.memory[BGM_ON_FLAG] == chosen
    assert machine.memory[MUSIC_REQUEST] == request_made
    assert machine.memory[SFX_REQUEST] == 0x02


def test_always_jingles_requires_the_gate(vanilla):
    with pytest.raises(StackError, match="requires bgm_off"):
        PatchStack([ALWAYS_JINGLES_PATCH]).build(vanilla)


def test_always_jingles_can_be_reapplied(jingles):
    again = PatchStack([ALWAYS_JINGLES_PATCH], base_sha1=None).build(jingles)
    assert again.rom == jingles
