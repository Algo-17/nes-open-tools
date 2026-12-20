"""Scaling a green: its putting surface shrunk about a center, with its pins.

The putting surface is mapped about a center (by default its center of mass) by
`scale`, and whatever falls outside the scaled outline is erased with the Green Brush
(`golf.algorithms.feature_brush.paint_green`), which fits the fringe round what is left.
The surface kept is a subset of the original, so slopes stay where they were at their
own size: the scaled shape crops them, it does not resample them. Each pin moves toward
the center by the same factor, and further toward it if it is not yet on putting
surface with putting surface round it (`golf.formats.hole_check`).

Only the greens grid and the pins change. The terrain under the green box is what the
course view uses wherever the greens grid is rough, so the ground a shrink uncovers is
whatever the hole's terrain holds there, often light rough, sometimes deep rough or a
fairway's edge; it was never in play before. See `docs/feature_brush.md`.
"""

import copy

import numpy as np

from golf.formats.hole_check import PIN_CLEARANCE, green_problems, is_putting_surface
from golf.formats.hole_data import HoleData

from .feature_brush import paint_green
from .feature_fit import green_grid, load_fitters
from .green_zones import GREEN

#: screen pixels in a tile of the green, so a tile's worth of drawn putting surface
TILE_PIXELS = 64
#: how far a pin steps toward the center, as a fraction of its distance, when the scaled
#: spot is not clear
PIN_STEP = 0.02
#: the search's bounds and iterations in `scale_for_surface`
SEARCH_LOW, SEARCH_ITERATIONS = 0.05, 20


class GreenScaleError(ValueError):
    pass


def putting_surface(hole: HoleData) -> np.ndarray:
    """The green's drawn putting surface as a 192x192 pixel mask: the flat tile and
    slopes, and the putting-surface parts of the fringe tiles."""
    family = load_fitters()["green"].family
    return family.render(green_grid(family, hole)) == GREEN


def surface_tiles(hole: HoleData) -> float:
    """The drawn putting surface's area in tiles: one tile is a course pixel, 2 x 2
    yards."""
    return float(putting_surface(hole).sum()) / TILE_PIXELS


def surface_center(hole: HoleData) -> tuple[float, float]:
    """The putting surface's center of mass, (x, y) in the green's pixels."""
    ys, xs = np.nonzero(putting_surface(hole))
    if not len(xs):
        raise GreenScaleError("the green has no putting surface")
    return float(xs.mean()), float(ys.mean())


def _pin_clear(greens: list[list[int]], x: int, y: int) -> bool:
    row, col = y // 8, x // 8
    rows, cols = len(greens), len(greens[0])
    return all(
        0 <= r < rows and 0 <= c < cols and is_putting_surface(greens[r][c])
        for r in range(row - PIN_CLEARANCE, row + PIN_CLEARANCE + 1)
        for c in range(col - PIN_CLEARANCE, col + PIN_CLEARANCE + 1)
    )


def _scaled_pin(
    greens: list[list[int]], pin: dict[str, int], scale: float, cx: float, cy: float
) -> dict[str, int]:
    factor = scale
    while factor >= 0:
        x = round(cx + factor * (pin["x_offset"] - cx))
        y = round(cy + factor * (pin["y_offset"] - cy))
        if _pin_clear(greens, x, y):
            return {**pin, "x_offset": x, "y_offset": y}
        factor -= PIN_STEP
    raise GreenScaleError(
        f"no clear spot for the pin at ({pin['x_offset']}, {pin['y_offset']}) "
        "between its scaled place and the center"
    )


def scale_green(
    hole: HoleData, scale: float, center: tuple[float, float] | None = None
) -> HoleData:
    """A copy of the hole with its putting surface scaled by `scale` (0 < scale <= 1)
    about `center`, (x, y) in the green's pixels, by default the surface's center of
    mass, and its pins scaled about the same center.

    Raises `GreenScaleError` if the result breaks a rule every vanilla green keeps
    (`green_problems`), such as a pin with no clear spot.
    """
    if not 0 < scale <= 1:
        raise GreenScaleError(f"scale must be above 0 and at most 1, got {scale}")
    cx, cy = center if center is not None else surface_center(hole)
    scaled = copy.deepcopy(hole)
    paint_green(scaled, _erased(hole, scale, (cx, cy)), erase=True)
    scaled.metadata["flag_positions"] = [
        _scaled_pin(scaled.greens, pin, scale, cx, cy)
        for pin in hole.metadata["flag_positions"]
    ]
    problems = green_problems(scaled.greens, scaled.metadata["flag_positions"])
    if problems:
        raise GreenScaleError("; ".join(problems))
    return scaled


def scale_for_surface(
    hole: HoleData, tiles: float, center: tuple[float, float] | None = None
) -> tuple[HoleData, float]:
    """The hole scaled until its drawn putting surface is about `tiles` tiles, and the
    scale that does it: the least scale whose surface reaches `tiles`, found by
    bisection. A green no larger than `tiles` is returned unchanged, at scale 1."""
    if surface_tiles(hole) <= tiles:
        return copy.deepcopy(hole), 1.0
    if center is None:
        center = surface_center(hole)
    low, high = SEARCH_LOW, 1.0
    for _ in range(SEARCH_ITERATIONS):
        middle = (low + high) / 2
        candidate = copy.deepcopy(hole)
        paint_green(candidate, _erased(hole, middle, center), erase=True)
        if surface_tiles(candidate) < tiles:
            low = middle
        else:
            high = middle
    return scale_green(hole, high, center), high


def _erased(hole: HoleData, scale: float, center: tuple[float, float]) -> np.ndarray:
    """The putting surface outside the outline scaled by `scale` about `center`."""
    original = putting_surface(hole)
    cx, cy = center
    ys, xs = np.indices(original.shape)
    source_y = np.rint(cy + (ys - cy) / scale).astype(int)
    source_x = np.rint(cx + (xs - cx) / scale).astype(int)
    inside = (
        (source_y >= 0)
        & (source_y < original.shape[0])
        & (source_x >= 0)
        & (source_x < original.shape[1])
    )
    keep = np.zeros_like(original)
    keep[inside] = original[source_y[inside], source_x[inside]]
    return original & ~keep
