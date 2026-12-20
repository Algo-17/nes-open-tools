"""Shrink a hole's green about its center, moving its pins with it, and write new hole
JSON. See `golf/algorithms/green_scale.py` and `docs/feature_brush.md`."""

import argparse
import json
from pathlib import Path

from PIL import Image

from golf.algorithms.green_scale import (
    GreenScaleError,
    scale_for_surface,
    scale_green,
    surface_tiles,
)
from golf.formats.hole_data import HoleData
from golf.rendering.hole_export import green_image
from golf.rendering.rangefinder import HoleRenderer

#: the course view's window round the green box in the overhead render, in pixels
OVERHEAD_MARGIN = 28
OVERHEAD_SCALE = 3
GAP = 8


def side_by_side(left: Image.Image, right: Image.Image) -> Image.Image:
    pair = Image.new("RGB", (left.width + GAP + right.width, left.height), "white")
    pair.paste(left, (0, 0))
    pair.paste(right, (left.width + GAP, 0))
    return pair


def render_pair(before: HoleData, after: HoleData, stem: Path) -> list[Path]:
    """The putting view and the course view round the green, before beside after."""
    renderer = HoleRenderer()
    views = [before.to_dict(), after.to_dict()]
    greens = side_by_side(*(green_image(renderer, view, 2) for view in views))
    x, y = before.green_x, before.green_y
    span = 24 + 2 * OVERHEAD_MARGIN
    box = (x - OVERHEAD_MARGIN, y - OVERHEAD_MARGIN)
    crops = [
        renderer.main(view, 0)
        .convert("RGB")
        .crop((box[0], box[1], box[0] + span, box[1] + span))
        for view in views
    ]
    overhead = side_by_side(*crops)
    overhead = overhead.resize(
        (overhead.width * OVERHEAD_SCALE, overhead.height * OVERHEAD_SCALE),
        Image.Resampling.NEAREST,
    )
    paths = [stem.with_name(f"{stem.name}_{kind}.png") for kind in ("green", "course")]
    greens.save(paths[0])
    overhead.save(paths[1])
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="""\
Examples:
  golf-green-scale courses/us/hole_07.json small.json --surface 97
  golf-green-scale courses/uk/hole_03.json small.json --scale 0.6 --render

--surface is the drawn putting surface in tiles: one tile is a course pixel, 2 x 2
yards, 36 square feet (97 tiles is an average Pebble Beach green). Only the greens
grid and the pins change; the ground a shrink uncovers is whatever the hole's terrain
holds under the green box.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", type=Path, help="a hole JSON")
    parser.add_argument("output", type=Path, help="the hole JSON to write")
    size = parser.add_mutually_exclusive_group(required=True)
    size.add_argument("--scale", type=float, help="the factor, above 0 and at most 1")
    size.add_argument(
        "--surface", type=float, help="the putting surface to shrink to, in tiles"
    )
    parser.add_argument(
        "--center",
        type=float,
        nargs=2,
        metavar=("X", "Y"),
        help="the center in the green's pixels (0-191); default the surface's "
        "center of mass",
    )
    parser.add_argument(
        "--render",
        action="store_true",
        help="also write the putting view and the course view round the green, "
        "before beside after, as OUTPUT_green.png and OUTPUT_course.png",
    )
    args = parser.parse_args()

    hole = HoleData()
    hole.load(args.source)
    center = (args.center[0], args.center[1]) if args.center else None
    try:
        if args.scale is not None:
            scaled, scale = scale_green(hole, args.scale, center), args.scale
        else:
            scaled, scale = scale_for_surface(hole, args.surface, center)
    except GreenScaleError as problem:
        raise SystemExit(f"{args.source}: {problem}") from None

    scaled.save(str(args.output))
    pins = [
        (pin["x_offset"], pin["y_offset"]) for pin in scaled.metadata["flag_positions"]
    ]
    print(
        json.dumps(
            {
                "scale": round(scale, 3),
                "surface_before": round(surface_tiles(hole), 1),
                "surface_after": round(surface_tiles(scaled), 1),
                "pins": pins,
            }
        )
    )
    print(f"Wrote {args.output}")
    if args.render:
        for path in render_pair(hole, scaled, args.output.with_suffix("")):
            print(f"Wrote {path}")


if __name__ == "__main__":
    main()
