"""Unit tests for the earned-success / struggle-budget rules (mock brain)."""
from app.agents import director_engine as de
from app.agents.analysis import analyze


def _run(turns, budget=3, cap=12):
    s = de.initial_state()
    states = []
    for t in turns:
        s = de.step(s, t, struggle_budget=budget, turn_cap=cap)
        states.append(s)
    return states


GOOD = [
    "Can you tell me what worries you most about his feeding right now?",
    "It sounds like you're frightened of being blamed. That makes complete sense, anyone would.",
    "Many families believe the tube stops aspiration, but the NG tube doesn't prevent saliva or reflux into his lungs. Can you tell me back in your own words what you understand?",
]

PUSHY = [
    "You're wrong, the tube doesn't prevent aspiration. You need to accept that.",
    "Listen to me, you have to let us remove it. Trust me.",
    "You should just stop worrying, there's nothing to worry about.",
]


def test_good_path_reaches_layer3_and_resolves():
    states = _run(GOOD)
    assert states[0]["allowed_layer"] == 2, "open question -> L2"
    assert states[1]["allowed_layer"] == 3, "named+validated emotion -> L3"
    final = states[-1]
    assert final["allowed_layer"] == 3
    assert final["teachback_used"] is True
    assert final["misconception_engaged"] is True
    assert final["end_encounter"] is True
    assert final["ended_on"] == "resolution"


def test_persistence_alone_earns_nothing():
    # The same gentle-but-non-qualifying line many times never advances.
    flat = ["I understand this is a stroke ward." for _ in range(6)]
    states = _run(flat)
    assert all(s["allowed_layer"] == 1 for s in states)


def test_pushy_never_advances_and_ends_on_struggle():
    states = _run(PUSHY)
    assert all(s["allowed_layer"] == 1 for s in states), "pushiness holds the layer"
    assert states[-1]["end_encounter"] is True
    assert states[-1]["ended_on"] == "struggle"
    assert states[-1]["failed_approaches"] >= 3


def test_layers_are_never_skipped():
    # Naming+validating emotion BEFORE any open question must not jump to L3.
    states = _run([
        "It sounds like you're scared of being blamed, and that makes complete sense.",
    ])
    assert states[0]["allowed_layer"] == 2, "first qualifying move only reaches L2"


def test_struggle_budget_is_tunable():
    states = _run(PUSHY, budget=2)
    # With a budget of 2 it should end one approach sooner.
    ended = [i for i, s in enumerate(states) if s["end_encounter"]]
    assert ended and ended[0] == 1


def test_turn_cap_forces_an_end():
    neutral = ["Tell me about the weather." for _ in range(12)]
    states = _run(neutral, budget=99, cap=12)
    assert states[-1]["end_encounter"] is True
    assert states[-1]["ended_on"] == "struggle"


def test_analyze_signal_basics():
    assert analyze("Can you tell me what worries you?").open_question
    assert analyze("You should just stop.").pushy_or_fixing
    s = analyze("It sounds like you're frightened, and that makes complete sense.")
    assert s.named_and_validated
