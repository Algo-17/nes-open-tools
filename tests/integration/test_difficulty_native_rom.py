"""Native batch physics against the Python model checked by the ROM oracles."""

import random
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from golf.core.rom_reader import RomReader
from golf.difficulty import native_solver
from golf.difficulty.landing import LIE_CLASSES, _build_part
from golf.difficulty.player import Intent, Position, Skill, outcomes
from golf.difficulty.solver import _make_context
from golf.formats.hole_data import HoleData
from golf.physics.scene import build_scene
from golf.physics.shot import Flag, simulate
from golf.physics.state import PUTTER, Lie, ShotInput, Spin
from golf.physics.tables import PhysicsTables
from golf.physics.terrain import HoleGround, TerrainTables

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def library(tmp_path_factory) -> str:
    if shutil.which("cargo") is None:
        pytest.skip("native solver requires Cargo")
    return str(native_solver.build(tmp_path_factory.mktemp("difficulty-native-rom")))


@pytest.fixture(scope="module")
def rom() -> RomReader:
    path = ROOT / "nes_open_us.nes"
    if not path.exists():
        pytest.skip("nes_open_us.nes is absent")
    return RomReader(path)


@pytest.mark.parametrize("number", [1, 12])
def test_native_batches_match_python(library, rom, vanilla_courses, number):
    hole = HoleData()
    hole.load(vanilla_courses / "us" / f"hole_{number:02}.json")
    tables = PhysicsTables.from_rom(rom)
    ground = HoleGround(hole, TerrainTables.from_rom(rom))
    native = native_solver.Physics(library, tables, ground, ground.bottom_y)
    flags = Flag.for_pin(hole, 0), None
    positions = {}
    for y in range(ground.bottom_y):
        for x in range(176):
            lie = ground.classify(x, 0, y, 0).lie
            positions.setdefault(lie, []).append((x, y))
    rng = random.Random(42)
    shots = []
    for lie in (Lie.TEE, Lie.FAIRWAY, Lie.ROUGH, Lie.BUNKER, Lie.GREEN):
        if lie not in positions:
            continue
        for _ in range(40):
            x, y = rng.choice(positions[lie])
            shots.append(
                ShotInput(
                    club=PUTTER if lie == Lie.GREEN else rng.randrange(16),
                    swing_speed=rng.randrange(3),
                    power_stop=rng.randrange(49),
                    accuracy_stop=rng.randrange(16, 80),
                    hi_lo=rng.randrange(-1, 2),
                    spin=rng.choice(list(Spin)),
                    aim=rng.randrange(256),
                    x=x,
                    y=y,
                    x_fraction=rng.randrange(256),
                    y_fraction=rng.randrange(256),
                    frames_to_impact=rng.randrange(45),
                    bunker_depth=rng.randrange(3) if lie == Lie.BUNKER else 0,
                    rng_state=rng.randrange(65536),
                )
            )
    for flag in flags:
        for shot, actual in zip(shots, native.play(shots, flag), strict=True):
            ball = simulate(shot, ground, tables, flag=flag).ball
            assert actual == native_solver.Rest(
                ball.x,
                ball.y,
                ball.drop_x,
                ball.drop_y,
                ball.lie,
                ball.bunker_depth,
                ball.holed,
                int(ball.stopped),
            ), shot


@pytest.mark.parametrize("lie", [LIE_CLASSES[0], LIE_CLASSES[-1]])
def test_native_uniform_table_matches_python(library, rom, lie):
    tables = PhysicsTables.from_rom(rom)
    actual = _build_part((tables, lie, PUTTER, library))
    reference = _build_part((tables, lie, PUTTER, None))
    assert actual[:3] == reference[:3]
    np.testing.assert_array_equal(actual[3], reference[3])


def test_solver_outcomes_include_the_uk14_tee_trees(library, vanilla_courses):
    path = vanilla_courses / "uk" / "hole_14.json"
    skill = Skill.scaled(1)
    options = (str(ROOT / "nes_open_us.nes"), str(path), 0, None, skill)
    clear = _make_context(*options)
    reference = _make_context(*options, scene_trees=True)
    native = _make_context(*options, native_library=library, scene_trees=True)
    start_tee = reference.ground.hole.metadata["tee"]
    tee = Position(start_tee["x"], start_tee["y"])
    intent = Intent(0, 8, 0, swing_speed=2, hi_lo=1)
    before = outcomes(intent, tee, clear.hole, (0, 0), skill)
    after = outcomes(intent, tee, reference.hole, (0, 0), skill)
    assert after == outcomes(intent, tee, native.hole, (0, 0), skill)
    assert sum(r.position.y * p for r, p in after.items()) > (
        sum(r.position.y * p for r, p in before.items()) + 60
    )

    scenes = reference.hole.scenes
    assert scenes is not None
    shot = ShotInput(0, x=tee.x, y=tee.y, aim=0, rng_state=0x2468)
    for start in (shot, replace(shot, rng_state=0x1643)):
        expected = build_scene(
            scenes.ground, scenes.tables, tee.x, tee.y, 0, scenes.flag, start.rng_state
        )
        assert expected.rng_draws > 0
        prepared, scene = scenes.prepare(start)
        assert scene is not None and scene.memory == expected.scene.memory
        assert prepared.rng_state == expected.rng_state
        assert scenes.prepare(replace(start, club=2, power_stop=23))[1] is scene

    clear_shot = replace(shot, scene_aim=160)
    cached_shot, cached_scene = scenes.prepare(clear_shot)
    another = replace(clear_shot, rng_state=0x1643)
    assert cached_shot == clear_shot
    assert scenes.prepare(another) == (another, cached_scene)
