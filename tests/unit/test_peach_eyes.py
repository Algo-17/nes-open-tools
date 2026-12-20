"""Peach's eye color patch: the metasprite it writes and the colors it accepts."""

from pathlib import Path

import pytest

from golf.core.cutscene_sprites import parse_metasprite
from golf.core.patches import parse_step_arg, peach_eyes_patch
from golf.core.patches.peach_eyes import (
    DEFAULT_EYE_COLOR,
    FREE_LIMIT,
    OPEN_EYES,
    VANILLA_OPEN_EYES,
    hook_program,
)


def sprites(data: bytes) -> list[tuple[int, int, int, int]]:
    return [(s.dy, s.tile, s.attr, s.dx) for s in parse_metasprite(data).sprites]


class TestMetasprite:
    def test_same_sprites_with_the_iris_tiles_on_palette_2(self):
        vanilla = sprites(VANILLA_OPEN_EYES)
        moved = [
            (dy, tile, 2 if tile in (0x0B, 0x0C) else attr, dx)
            for dy, tile, attr, dx in vanilla
        ]
        assert sprites(OPEN_EYES) == moved

    def test_reads_exactly_its_bytes(self):
        assert parse_metasprite(OPEN_EYES).byte_length == len(OPEN_EYES)


class TestPatch:
    def test_default_is_light_blue(self):
        assert DEFAULT_EYE_COLOR == 0x21
        assert bytes([0xA9, 0x21]) in hook_program(DEFAULT_EYE_COLOR).code

    def test_the_frame_and_hook_fit_the_dead_routine(self):
        assert len(OPEN_EYES) + hook_program(0x21).size <= FREE_LIMIT

    @pytest.mark.parametrize("color", [0x28, 0x36, 0x40, -1, 0x0D, 0x1F])
    def test_rejects_hair_skin_spare_blacks_and_non_colors(self, color):
        with pytest.raises(ValueError):
            peach_eyes_patch(color)

    def test_inline_step(self):
        step = parse_step_arg("peach_eyes:color=0x12", Path("."))
        assert step.params.color == 0x12
