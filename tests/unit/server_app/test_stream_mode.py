"""Stream Mode (`docs/stream_mode.md`): its pages, the link to it, and the metadata it reads.

Its script is run by no test, so `HOLE_FIELDS` and the checks on it stand in: they list
what `stream.js` reads from the metadata the rangefinder and the yardage books make. A
change that renames one of these has to change `stream.js` with it.
"""

import json
import re

import pytest
from fastapi.testclient import TestClient

from golf.randomizer.catalog import JP_ROM, US_ROM, HoleStore
from golf.rendering.rangefinder import MARIO_OPEN_GROUP, METADATA, NES_OPEN_GROUP
from server.app import create_app
from server.config import Config
from server.rangefinder import vanilla_courses
from server.yardage_book import COURSE
from tests.unit.server_app.helpers import FakeBuilder, generate_seed

HOLE_FIELDS = {
    "number",
    "par",
    "distance",
    "image",
    "width",
    "height",
    "green_image",
    "flag_images",
}

#: a page's link to Stream Mode, and the script that opens it
LAUNCH_LINK = r'<a href="{url}"[^>]*\sdata-stream-launch'
LAUNCHER = r'src="/static/rangefinder/stream_launcher\.js\?v=[0-9a-f]{12}"'


@pytest.fixture
def site(tmp_path, catalog, curation):
    """The site with its renders under `tmp_path`."""
    builder = FakeBuilder(catalog, curation, HoleStore(), tmp_path / "unused.nes")
    config = Config(database=":memory:", rangefinder_dir=tmp_path / "rangefinder")
    with TestClient(create_app(config, builder=builder)) as client:
        yield client


def test_the_rangefinder_links_to_stream_mode(client):
    page = client.get("/rangefinder").text
    assert re.search(LAUNCH_LINK.format(url="/rangefinder/stream"), page)
    assert re.search(LAUNCHER, page)


def test_stream_mode_is_the_rangefinder_alone_in_its_own_window(unwritten_client):
    response = unwritten_client.get("/rangefinder/stream")
    assert response.status_code == 200
    page = response.text
    assert 'data-kind="catalog"' in page
    assert 'data-metadata-url="/rangefinder/metadata.json"' in page
    assert re.search(r'src="/static/rangefinder/stream\.js\?v=[0-9a-f]{12}"', page)
    assert re.search(r'href="/static/rangefinder/stream\.css\?v=[0-9a-f]{12}"', page)
    assert '"stream.script.total": null' in page
    # nothing of the site around it: no nav, no Pico, no footer
    assert "nav-links" not in page
    assert "pico" not in page
    assert "site-footer" not in page
    # a book's tee-shot wind only
    assert 'id="stream-wind-arrow"' not in page
    # the cog that opens the settings window, and the X that closes the green
    assert 'data-settings-url="/rangefinder/stream/settings"' in page
    assert 'id="stream-settings-open"' in page
    assert 'id="stream-green-close"' in page


def test_stream_mode_settings_are_a_window_of_their_own(unwritten_client):
    response = unwritten_client.get("/rangefinder/stream/settings")
    assert response.status_code == 200
    page = response.text
    assert re.search(
        r'src="/static/rangefinder/stream_settings\.js\?v=[0-9a-f]{12}"', page
    )
    assert '"stream.script.percent": null' in page
    for control in ("stream-settings-save", "stream-settings-restore-yes"):
        assert f'id="{control}"' in page
    assert "nav-links" not in page


def test_a_book_links_to_stream_mode_at_its_own_address(client):
    seed_id = generate_seed(client)
    page = client.get(f"/h/{seed_id}/book").text
    assert re.search(LAUNCH_LINK.format(url=f"/h/{seed_id}/book/stream"), page)
    assert re.search(LAUNCHER, page)
    stream = client.get(f"/h/{seed_id}/book/stream")
    assert stream.status_code == 200
    assert 'data-kind="book"' in stream.text
    assert f'data-metadata-url="/h/{seed_id}/book.json"' in stream.text
    assert 'id="stream-wind-arrow"' in stream.text
    # one settings window for every Stream Mode window
    assert 'data-settings-url="/rangefinder/stream/settings"' in stream.text


def test_a_seed_that_does_not_exist_has_no_stream_mode(client):
    assert client.get("/h/0000000001/book/stream").status_code == 404


def test_the_rangefinders_vanilla_holes_have_what_stream_mode_reads(
    client, rangefinder_assets
):
    courses = client.get("/rangefinder/metadata.json").json()["courses"]
    assert courses["japan"]["rom"] == US_ROM
    for course in courses.values():
        assert course["name"]
        for hole in course["holes"]:
            assert hole.keys() >= HOLE_FIELDS


def test_the_rangefinders_community_holes_have_what_stream_mode_reads(site):
    courses = site.get("/rangefinder/metadata.json").json()["courses"]
    # without vanilla renders, the community's are the only ones
    assert courses
    for course in courses.values():
        assert course["name"]
        assert course["group_kind"] in ("community", "community_courses")
        for hole in course["holes"]:
            assert hole.keys() >= HOLE_FIELDS
            if course["group_kind"] == "community":
                assert hole.keys() >= {"name", "slug"}


def test_a_books_holes_have_what_stream_mode_reads(site):
    seed_id = generate_seed(site)
    holes = site.get(f"/h/{seed_id}/book.json").json()["courses"][COURSE]["holes"]
    for hole in holes:
        assert hole.keys() >= HOLE_FIELDS | {"wind", "source"}
        assert hole["wind"].keys() >= {"direction", "speed", "compass"}
        assert hole["source"].keys() in (
            {"rom", "course", "hole"},
            {"author", "name"},
        )


def test_a_course_group_stream_mode_does_not_know_still_loads(tmp_path):
    """The rangefinder shows a group whatever Stream Mode makes of it."""
    groups = {"us": NES_OPEN_GROUP, "jp": MARIO_OPEN_GROUP, "new": "A New Group"}
    courses = {
        course: {"name": course, "group": group, "holes": []}
        for course, group in groups.items()
    }
    (tmp_path / METADATA).write_text(json.dumps({"courses": courses}))
    loaded = vanilla_courses(tmp_path, "/data")
    assert {course: loaded[course]["rom"] for course in loaded} == {
        "us": US_ROM,
        "jp": JP_ROM,
        "new": None,
    }
