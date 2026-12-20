"""Scaling a green: shrinking its putting surface about a center, with its pins."""

import copy

import numpy as np
import pytest

from golf.algorithms.feature_brush import green_stroke_mask, paint_green
from golf.algorithms.green_scale import (
    TILE_PIXELS,
    GreenScaleError,
    putting_surface,
    scale_for_surface,
    scale_green,
    surface_center,
    surface_tiles,
)
from golf.formats.hole_check import green_problems
from golf.formats.hole_data import HoleData
from tests.synthetic_holes import synthetic_hole

SLOPE = 0x33
#: the pins: one at the center and three out toward the edge
PINS = [(96, 96), (72, 96), (120, 96), (96, 120)]


@pytest.fixture(scope="module")
def round_green() -> HoleData:
    """A synthetic hole with a round green of radius 56 pixels at the grid's center, a
    patch of slope round its middle, and pins at the center and out toward the edge."""
    hole = synthetic_hole()
    hole.greens = HoleData.blank().greens
    paint_green(hole, green_stroke_mask([(96, 96)], 56))
    for row in range(10, 14):
        for col in range(10, 14):
            hole.greens[row][col] = SLOPE
    hole.metadata["flag_positions"] = [{"x_offset": x, "y_offset": y} for x, y in PINS]
    assert not green_problems(hole.greens, hole.metadata["flag_positions"])
    return hole


@pytest.fixture
def green(round_green) -> HoleData:
    return copy.deepcopy(round_green)


def test_shrinks_the_surface_by_the_square_of_the_scale(green):
    before = surface_tiles(green)
    after = surface_tiles(scale_green(green, 0.6))
    assert after == pytest.approx(before * 0.36, rel=0.15)


def test_the_surface_kept_is_part_of_the_original(green):
    scaled = scale_green(green, 0.6)
    assert not (putting_surface(scaled) & ~putting_surface(green)).any()


def test_slopes_are_kept_where_they_were(green):
    scaled = scale_green(green, 0.6)
    assert all(
        scaled.greens[r][c] == SLOPE for r in range(10, 14) for c in range(10, 14)
    )


def test_pins_move_toward_the_center_by_the_scale(green):
    cx, cy = surface_center(green)
    scaled = scale_green(green, 0.6)
    for (x, y), pin in zip(PINS, scaled.metadata["flag_positions"], strict=True):
        assert pin["x_offset"] == pytest.approx(cx + 0.6 * (x - cx), abs=1)
        assert pin["y_offset"] == pytest.approx(cy + 0.6 * (y - cy), abs=1)


def test_a_pin_too_near_the_new_edge_moves_further_in(green):
    green.metadata["flag_positions"][1] = {"x_offset": 50, "y_offset": 96}
    cx, _ = surface_center(green)
    pin = scale_green(green, 0.6).metadata["flag_positions"][1]
    assert cx + 0.6 * (50 - cx) + 1 < pin["x_offset"] < cx


def test_the_result_keeps_the_rules_every_vanilla_green_keeps(green):
    scaled = scale_green(green, 0.5)
    assert not green_problems(scaled.greens, scaled.metadata["flag_positions"])


def test_only_the_greens_and_pins_change(green):
    original = copy.deepcopy(green)
    scaled = scale_green(green, 0.6)
    assert green.to_dict() == original.to_dict()
    before, after = original.to_dict(), scaled.to_dict()
    for data in (before, after):
        del data["greens"], data["flag_positions"]
    assert before == after


def test_scale_one_changes_nothing(green):
    assert scale_green(green, 1.0).greens == green.greens


def test_a_center_moves_the_shrink(green):
    scaled = scale_green(green, 0.5, center=(80, 96))
    x, _ = surface_center(scaled)
    assert x < surface_center(green)[0] - 4


@pytest.mark.parametrize("scale", [0, -0.5, 1.2])
def test_a_scale_out_of_range_is_refused(green, scale):
    with pytest.raises(GreenScaleError, match="scale"):
        scale_green(green, scale)


def test_a_pin_with_no_clear_spot_is_refused(green):
    # A center off the surface: pins pulled toward it run out of green
    with pytest.raises(GreenScaleError, match="pin"):
        scale_green(green, 0.3, center=(10, 10))


def test_scale_for_surface_reaches_its_target(green):
    scaled, scale = scale_for_surface(green, 60)
    assert 0 < scale < 1
    assert 60 <= surface_tiles(scaled) < 60 + 4


def test_scale_for_surface_leaves_a_small_green_alone(green):
    scaled, scale = scale_for_surface(green, surface_tiles(green) + 1)
    assert scale == 1.0
    assert scaled.greens == green.greens


def test_surface_tiles_counts_pixels_in_tiles(green):
    assert surface_tiles(green) == putting_surface(green).sum() / TILE_PIXELS


@pytest.mark.parametrize("country", ["us", "japan", "uk"])
def test_every_vanilla_green_shrinks_legally(vanilla_courses, country):
    for number in range(1, 19):
        hole = HoleData()
        hole.load(vanilla_courses / country / f"hole_{number:02}.json")
        scaled = scale_green(hole, 0.6)
        assert not green_problems(scaled.greens, scaled.metadata["flag_positions"])
        assert not (putting_surface(scaled) & ~putting_surface(hole)).any()
        assert np.array_equal(np.array(scaled.terrain), np.array(hole.terrain))
