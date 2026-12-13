"""Native batch physics against the Python model checked by the ROM oracles."""

import random
import shutil
from pathlib import Path

import numpy as np
import pytest

from golf.core.rom_reader import RomReader
from golf.difficulty import native_solver
from golf.difficulty.landing import LIE_CLASSES, _build_part
from golf.formats.hole_data import HoleData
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
