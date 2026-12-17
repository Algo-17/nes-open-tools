"""The daily's formats: the standing, ties shared by default or broken by countback
when a day's rules have one, skins with carryover, matches over all 18 and decided as
match play states them, gross stroke play, and a field too small to win."""

from dataclasses import replace

from golf.ratings.formats import (
    FieldCard,
    countback_key,
    day_results,
    match_play,
    skins,
    standing,
    stroke_play,
)
from golf.ratings.rules import GROSS, MATCHES, SKINS, STANDING, DailyRules

RULES = DailyRules(allowance=0.9)
STROKE_INDEXES = list(range(1, 19))
COUNTBACK = (9, 6, 3, 1)


def points(front: int, back: list[int]) -> list[int]:
    """Nine holes of `front` points, then the back nine as given."""
    return [front] * 9 + back


def test_countback_reads_the_last_9_6_3_and_1_holes():
    pts = list(range(18))
    assert countback_key(pts, COUNTBACK) == (153, 117, 87, 48, 17)


def test_a_tie_on_points_is_broken_by_the_back_nine():
    by_back = {
        "ann": points(2, [3] + [2] * 8),  # 37 points, 19 on the back
        "bo": points(3, [1] * 9),  # 36 points
        "cy": [2] * 8 + [3] + [2] * 9,  # 37 points, 18 on the back
    }
    assert standing(by_back, COUNTBACK) == {"ann": 1, "cy": 2, "bo": 3}


def test_the_last_six_breaks_a_tie_the_back_nine_does_not():
    ann = points(2, [3, 1, 2, 2, 2, 2, 2, 2, 2])  # 18 on the back, 12 on the last 6
    bo = points(2, [1, 3, 2, 2, 2, 2, 2, 2, 2])
    cy = points(2, [2, 2, 1, 3, 2, 2, 2, 2, 2])  # 13 on the last 6
    assert standing({"ann": ann, "bo": bo, "cy": cy}, COUNTBACK) == {
        "cy": 1,
        "ann": 2,
        "bo": 2,
    }


def test_players_tied_past_countback_share_and_the_next_takes_the_place_after():
    same = [2] * 18
    assert standing({"ann": same, "bo": same, "cy": [1] * 18}, COUNTBACK) == {
        "ann": 1,
        "bo": 1,
        "cy": 3,
    }


def test_a_tied_holes_skin_carries_to_the_next_hole_won():
    nets = {"ann": [4, 4, 3] + [5] * 15, "bo": [4, 4, 4] + [5] * 15}
    # holes 1 and 2 tie; ann takes hole 3 and the two carried; 4 to 18 tie
    assert skins(nets) == {"ann": 3, "bo": 0}


def test_skins_carried_past_the_last_hole_are_won_by_nobody():
    nets = {"ann": [3] + [4] * 17, "bo": [4] * 18}
    assert skins(nets) == {"ann": 1, "bo": 0}


def test_without_carryover_a_tied_holes_skin_is_lost():
    nets = {"ann": [4, 4, 3] + [5] * 15, "bo": [4, 4, 4] + [5] * 15}
    assert skins(nets, carryover=False) == {"ann": 1, "bo": 0}


def card(player: str, strokes: list[int], handicap: int = 0) -> FieldCard:
    return FieldCard(
        player=player,
        strokes=tuple(strokes),
        handicap=handicap,
        nets=tuple(strokes),
        points=tuple(max(0, 2 + 4 - s) for s in strokes),
    )


def test_by_default_players_level_on_points_share_the_position():
    # countback would put ann first on the back nine
    ann = points(2, [3] + [2] * 8)
    bo = [2] * 8 + [3] + [2] * 9
    results = day_results(
        [
            card("ann", [6 - p for p in ann]),
            card("bo", [6 - p for p in bo]),
            card("cy", [4] * 17 + [5]),
        ],
        STROKE_INDEXES,
        RULES,
    )
    assert {p: r.position for p, r in results.players.items()} == {
        "ann": 1,
        "bo": 1,
        "cy": 3,
    }
    assert results.players["ann"].won and results.players["bo"].won


def test_by_default_players_level_on_strokes_share_the_gross_position():
    # countback would put bo first on the back nine
    ann = [4] * 9 + [5] + [4] * 8
    bo = [5] + [4] * 17
    results = day_results(
        [card("ann", ann), card("bo", bo), card("cy", [3] * 18)], STROKE_INDEXES, RULES
    )
    positions = {p: r.gross_position for p, r in results.players.items()}
    assert positions == {"cy": 1, "ann": 2, "bo": 2}


def test_a_day_stored_with_countback_still_breaks_ties_by_it():
    stored = RULES.to_json() | {"countback": list(COUNTBACK)}
    rules = DailyRules.from_json(stored)
    assert rules.countback == COUNTBACK
    ann = [4] * 9 + [5] + [4] * 8
    bo = [5] + [4] * 17
    results = day_results([card("ann", ann), card("bo", bo)], STROKE_INDEXES, rules)
    assert results.players["bo"].gross_position == 1
    assert results.players["ann"].gross_position == 2


def test_a_field_of_one_wins_nothing():
    results = day_results([card("ann", [3] * 18)], STROKE_INDEXES, RULES)
    ann = results.players["ann"]
    assert (ann.position, ann.won, ann.skins) == (1, False, 0)
    assert ann.points == 54
    assert results.matches == []


def test_a_field_of_two_has_a_winner_skins_and_a_match():
    results = day_results(
        [card("ann", [4] * 17 + [3]), card("bo", [4] * 18)], STROKE_INDEXES, RULES
    )
    assert results.players["ann"].won and not results.players["bo"].won
    assert results.players["ann"].skins == 18  # 17 carried onto the 18th
    (only,) = results.matches
    assert (only.holes_a, only.holes_b, only.winner, only.margin) == (1, 0, "ann", 1)
    assert only.to_play == 0


def test_tied_for_first_both_win():
    same = [4] * 18
    results = day_results([card("ann", same), card("bo", same)], STROKE_INDEXES, RULES)
    assert results.players["ann"].won and results.players["bo"].won
    assert results.matches[0].winner is None


def test_a_match_gives_the_weaker_player_the_difference_by_stroke_index():
    # bo's 5 on every hole is a net 4 on the two hardest holes with 2 strokes
    ann = card("ann", [4] * 18, handicap=1)
    bo = card("bo", [5] * 18, handicap=3)
    (only,) = day_results([ann, bo], STROKE_INDEXES, RULES).matches
    assert (only.holes_a, only.holes_b) == (16, 0)
    # bo halves the first two holes, then ann wins 3 to 11: 9 up with 7 to play
    assert (only.winner, only.margin, only.to_play) == ("ann", 9, 7)


# -- Match play -----------------------------------------------------------------------


def play(results: str) -> tuple[int, int, int]:
    """A match from the first player's side, written a hole a character: w won, l lost,
    h halved. Returns its lead when decided, the holes left then, and when it was
    decided."""
    nets = {"w": (3, 4), "l": (4, 3), "h": (4, 4)}
    played = match_play([nets[r][0] for r in results], [nets[r][1] for r in results])
    return played.lead, played.to_play, played.decided_after


def test_a_match_is_decided_when_the_lead_is_more_than_the_holes_left():
    # 7 up after 12, 6 left
    assert play("wwwwwww" + "hhhhh" + "llllll") == (7, 6, 12)
    # the earliest a match can end: 10 and 8
    assert play("w" * 18) == (10, 8, 10)


def test_holes_after_the_match_is_decided_count_for_nothing():
    # 3 up with 2 left: 3 and 2, though the loser takes the last two
    assert play("www" + "h" * 13 + "ll") == (3, 2, 16)
    assert play("lll" + "h" * 13 + "ww") == (-3, 2, 16)


def test_dormie_goes_to_the_last_hole():
    # 1 up with 1 left is dormie: winning the 18th makes it 2 up, not 2 and 0
    assert play("w" + "h" * 16 + "w") == (2, 0, 18)
    assert play("w" + "h" * 16 + "h") == (1, 0, 18)
    # halved when the trailing player takes the last hole
    assert play("w" + "h" * 16 + "l") == (0, 0, 18)


def test_a_match_level_after_every_hole_is_halved():
    assert play("h" * 18) == (0, 0, 18)
    assert play("wl" * 9) == (0, 0, 18)


def test_a_match_states_its_lead_after_each_hole():
    played = match_play([3, 4, 5, 4], [4, 4, 4, 3])
    assert played.holes == (1, 0, -1, -1)
    assert played.leads == (1, 1, 0, -1)


def test_a_format_left_out_of_the_rules_is_not_scored():
    rules = replace(RULES, formats=("standing",))
    results = day_results(
        [card("ann", [3] * 18), card("bo", [4] * 18)], STROKE_INDEXES, rules
    )
    assert results.matches == [] and results.players["ann"].skins == 0


def test_stroke_play_ranks_the_fewest_strokes_first():
    assert stroke_play(
        {"ann": [5] * 18, "bo": [4] * 18, "cy": [6] * 18}, COUNTBACK
    ) == {"bo": 1, "ann": 2, "cy": 3}


def test_a_tie_on_strokes_is_broken_by_the_fewest_on_the_back_nine():
    ann = [4] * 9 + [5] + [4] * 8  # 73, 37 on the back
    bo = [5] + [4] * 17  # 73, 36 on the back
    assert stroke_play({"ann": ann, "bo": bo}, COUNTBACK) == {"bo": 1, "ann": 2}


def test_the_last_hole_breaks_a_tie_the_last_three_do_not():
    ann = [4] * 15 + [3, 5, 4]
    bo = [4] * 15 + [4, 5, 3]
    assert stroke_play({"ann": ann, "bo": bo}, COUNTBACK) == {"bo": 1, "ann": 2}


def test_players_tied_on_strokes_past_countback_share_the_position():
    same = [4] * 18
    assert stroke_play(
        {"ann": same, "bo": same, "cy": [3] * 18, "di": [5] * 18}, COUNTBACK
    ) == {"cy": 1, "ann": 2, "bo": 2, "di": 4}


def test_low_gross_is_scored_apart_from_the_net_standing():
    # bo receives a stroke a hole: fewer strokes for ann, more points for bo
    ann = replace(card("ann", [4] * 18), points=(1,) * 18)
    bo = replace(card("bo", [5] * 18, handicap=18), nets=(4,) * 18, points=(2,) * 18)
    results = day_results([ann, bo], STROKE_INDEXES, RULES)
    a, b = results.players["ann"], results.players["bo"]
    assert (a.strokes, a.gross_position, a.gross_won) == (72, 1, True)
    assert (b.strokes, b.gross_position, b.gross_won) == (90, 2, False)
    assert b.won and not a.won


def test_a_field_of_one_wins_no_low_gross():
    results = day_results([card("ann", [3] * 18)], STROKE_INDEXES, RULES)
    ann = results.players["ann"]
    assert (ann.gross_position, ann.gross_won) == (1, False)


def test_tied_for_low_gross_both_win_it():
    same = [4] * 18
    results = day_results([card("ann", same), card("bo", same)], STROKE_INDEXES, RULES)
    assert results.players["ann"].gross_won and results.players["bo"].gross_won


def test_a_day_without_gross_stroke_play_has_no_gross_results():
    rules = replace(RULES, formats=(STANDING, MATCHES, SKINS))
    results = day_results(
        [card("ann", [3] * 18), card("bo", [4] * 18)], STROKE_INDEXES, rules
    )
    ann = results.players["ann"]
    assert (ann.strokes, ann.gross_position, ann.gross_won) == (54, None, None)


def test_gross_stroke_play_is_a_default_format():
    assert GROSS in DailyRules(allowance=0.9).formats


def test_a_day_stored_before_gross_stroke_play_keeps_its_formats():
    stored = {"allowance": 0.9, "formats": ["standing", "matches", "skins"]}
    assert GROSS not in DailyRules.from_json(stored).formats
