import random
from collections import Counter
from datetime import timedelta

from app.generator import (P_MAX, P_MIN, TEMPLATES, candidates, generate_options, load_history, odds_for,
                           set_win_probability, simulate)
from app.models import BetOption, Match, Opponent, Player, PlayerStat, db, utcnow


def _match(strength=3, days=1, status="draft"):
    opp = Opponent(name=f"Avv {strength}-{days}-{random.random()}", strength=strength)
    m = Match(opponent=opp, starts_at=utcnow() + timedelta(days=days), status=status)
    db.session.add(m)
    db.session.flush()
    return m


def test_set_probability_follows_strength():
    assert set_win_probability(3, 1, True) > set_win_probability(3, 3, True) > set_win_probability(3, 5, True)
    assert set_win_probability(3, 3, True) > set_win_probability(3, 3, False)


def test_generated_options_are_plausible(app, seeded):
    match = _match()
    options = generate_options(match, count=12, seed=1)
    assert len(options) == 12
    for o in options:
        assert P_MIN <= o.probability <= P_MAX
        assert abs(o.odds - odds_for(o.probability)) <= 0.02
        assert 1.05 <= o.odds <= 20
    per_player = Counter(o.player_id for o in options if o.player_id)
    assert max(per_player.values()) <= 2
    assert sum(1 for o in options if o.player_id is None) >= 3  # almeno un quarto di squadra
    assert len({o.label for o in options}) == 12


def test_no_scoring_bets_for_libero(app, seeded):
    libero = Player.query.filter_by(role="L").one()
    sim = simulate(Player.query.all(), {}, 3, 3, True, random.Random(0))
    groups = candidates(Player.query.all(), sim)
    libero_templates = {t for (t, pid) in groups if pid == libero.id}
    assert libero_templates <= {"yellow_card"}


def test_thresholds_scale_with_skill_and_usage(app, seeded):
    players = Player.query.all()
    sim = simulate(players, {}, 3, 3, True, random.Random(0))
    groups = candidates(players, sim)
    star = Player.query.filter_by(name="Andrea").one()  # opposto titolare, bravura 5
    bench = Player.query.filter_by(name="Riccardo").one()  # schiacciatore in panchina, bravura 1
    star_max = max(c["threshold"] for c in groups[("points_min", star.id)])
    assert star_max >= 15
    bench_points = groups.get(("points_min", bench.id), [])
    assert bench_points and max(c["threshold"] for c in bench_points) <= 4
    # chi parte in panchina ha la scommessa "entra in campo", i titolari no
    assert ("plays", bench.id) in groups
    assert ("plays", star.id) not in groups


def test_stronger_opponent_means_higher_win_odds(app, seeded):
    players = Player.query.all()
    weak = candidates(players, simulate(players, {}, 3, 1, True, random.Random(0)))
    strong = candidates(players, simulate(players, {}, 3, 5, True, random.Random(0)))
    p_weak = weak[("win", None)][0]["probability"] if ("win", None) in weak else 1.0
    p_strong = strong[("win", None)][0]["probability"]
    assert p_weak > p_strong


def test_real_stats_override_manual_rating(app, seeded):
    weak_player = Player.query.filter_by(name="Matteo").one()  # bravura 2, rotazione
    for i in range(8):
        m = _match(days=-30 + i, status="settled")
        m.sets_won, m.sets_lost = 3, 1
        db.session.add(PlayerStat(match_id=m.id, player_id=weak_player.id, played=True,
                                  points=20, aces=2, blocks=2, serve_errors=1))
    db.session.flush()
    players = Player.query.all()
    without = candidates(players, simulate(players, {}, 3, 3, True, random.Random(0)))
    with_history = candidates(players, simulate(players, load_history(), 3, 3, True, random.Random(0)))
    top = lambda g: max(c["threshold"] for c in g[("points_min", weak_player.id)])
    assert top(with_history) > top(without) + 5


def test_variety_between_matchdays(app, seeded):
    previous = _match(days=1, status="open")
    generate_options(previous, seed=3)
    current = _match(days=8)
    generate_options(current, seed=3)
    prev_keys = {(o.template, o.player_id) for o in previous.options}
    cur_keys = {(o.template, o.player_id) for o in current.options}
    # le combinazioni già uscite vengono penalizzate: la maggior parte cambia
    assert len(cur_keys & prev_keys) <= len(cur_keys) // 2


def test_regenerate_replaces_options(app, seeded):
    match = _match()
    generate_options(match, seed=1)
    first = [o.label for o in match.options]
    generate_options(match, seed=2)
    db.session.flush()
    assert [o.label for o in match.options] != first
    assert len(match.options) == 30  # di default se ne generano 30


def test_all_templates_are_known():
    for key, t in TEMPLATES.items():
        assert t["scope"] in ("player", "team")
        assert "{p}" in t["label"] or t["scope"] == "team"


def test_every_player_gets_a_bet(app, seeded):
    """Con 30 scommesse ogni giocatore della rosa (e l'allenatore) ne ha almeno una."""
    coach = Player(name="Bruno", role="A")
    db.session.add(coach)
    db.session.flush()
    for seed in range(5):
        options = generate_options(_match(days=seed + 1), seed=seed)
        covered = {o.player_id for o in options}
        missing = [p.name for p in Player.query.filter_by(active=True) if p.id not in covered]
        assert not missing, (seed, missing)
        assert len(options) == 30 and sum(1 for o in options if o.player_id is None) >= 7


def test_odds_learn_from_outcomes(app, seeded):
    """Se un tipo di scommessa esce molto più spesso del previsto, la sua probabilità sale (quota più bassa)."""
    from app.generator import calibration
    assert calibration() == {}
    for i in range(6):
        m = _match(days=-(i + 1), status="settled")
        m.options = [BetOption(template="aces_min", label=f"a{i}{k}", odds=3, probability=0.3, raw_probability=0.3,
                               outcome="won") for k in range(3)]
        m.options.append(BetOption(template="win", label=f"w{i}", odds=2, probability=0.5, raw_probability=0.5,
                                   outcome="lost"))
    db.session.flush()
    f = calibration()
    assert f["aces_min"] > 1.4 and f["win"] < 0.7  # 18 ace previsti al 30% usciti tutti; vittorie mai
    match = _match()
    options = generate_options(match, seed=3)
    ace = next(o for o in options if o.template == "aces_min")
    assert ace.probability > ace.raw_probability
