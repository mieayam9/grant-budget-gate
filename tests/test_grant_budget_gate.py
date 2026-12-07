import json
import re
from pathlib import Path

import pytest

CONTRACT = Path(__file__).resolve().parents[1] / "contracts" / "grant_budget_gate.py"
URL = "https://publisher.example/grant/budget.json"
CAPS = '{"equipment":300,"travel":400}'
LIMIT = 600


def line(key, category, amount):
    return {"id": key, "category": category, "minor": amount}


def budget(entries, **updates):
    return {"schema": "grant-budget-gate/v1", "grant": "demo", "currency": "USD",
            "status": "submitted", "revision": 1, "lines": entries, **updates}


def mock(vm, payload, status=200):
    vm.clear_mocks()
    vm.mock_web("^" + re.escape(URL) + "$",
                {"status": status, "body": payload if isinstance(payload, str) else json.dumps(payload)})


@pytest.fixture
def gate(direct_deploy, direct_vm):
    direct_vm.check_pickling = True
    return direct_deploy(CONTRACT, "demo", "USD", URL, LIMIT, CAPS)


def test_permissionless_equal_caps_are_approved(gate, direct_vm, direct_alice):
    mock(direct_vm, budget([line("a", "equipment", 300), line("b", "travel", 300)]))
    with direct_vm.prank(direct_alice):
        gate.review(1)
    assert json.loads(gate.get_report(1)) == {
        "revision": 1, "currency": "USD", "total_minor": 600,
        "by_category": {"equipment": 300, "travel": 300},
        "status": "approved", "violations": [],
    }
    assert json.loads(gate.get_state()) == {"revision": 1, "waiting": False}
    with direct_vm.expect_revert("Not the current open revision"):
        gate.review(1)


def test_reject_over_caps_and_unknown_categories(gate, direct_vm):
    mock(direct_vm, budget([line("c", "other", 50), line("a", "equipment", 310),
                            line("b", "travel", 400)]))
    gate.review(1)
    info = json.loads(gate.get_report(1))
    assert info["status"] == "rejected"
    assert info["violations"] == [["total_limit", "", 160], ["category_limit", "equipment", 10],
                                   ["unfunded_category", "other", 50]]


def test_equivalence_accepts_split_and_reordered_lines(gate, direct_vm):
    mock(direct_vm, budget([line("a", "equipment", 250), line("b", "travel", 200)]))
    gate.review(1)
    mock(direct_vm, budget([line("z", "travel", 200), line("x", "equipment", 150),
                            {**line("y", "equipment", 100), "description": "irrelevant"}], title="changed"))
    assert direct_vm.run_validator() is True


def test_validator_rejects_same_total_with_changed_category_risk(gate, direct_vm):
    mock(direct_vm, budget([line("a", "equipment", 300), line("b", "travel", 250)]))
    gate.review(1)
    mock(direct_vm, budget([line("a", "equipment", 301), line("b", "travel", 249)]))
    assert direct_vm.run_validator() is False
    assert direct_vm.run_validator(leader_result={}) is False
    mock(direct_vm, "not json", status=503)
    assert direct_vm.run_validator() is False


@pytest.mark.parametrize("changes", [
    {"grant": "wrong"}, {"currency": "EUR"}, {"revision": True}, {"revision": 2},
    {"status": "draft"}, {"schema": "old"},
    {"lines": [line("a", "travel", 10), line("a", "equipment", 11)]},
    {"lines": [line("a", "travel", -10)]}, {"lines": [line("a", "travel", True)]},
    {"lines": [line("a", "travel", 1.5)]}, {"lines": [line("a", "travel", 10**12 + 1)]},
    {"lines": [line(str(i), "travel", 1) for i in range(65)]},
])
def test_malformed_or_wrong_revision_is_retryable(gate, direct_vm, changes):
    mock(direct_vm, budget([line("a", "travel", 10)], **changes))
    gate.review(1)
    assert gate.get_report(1) == ""
    assert json.loads(gate.get_state())["waiting"] is True


@pytest.mark.parametrize("status,syntax", [
    (404, ""), (200, "x" * 16385), (200, "{"),
    (200, '{"schema":"grant-budget-gate/v1","revision":1,"revision":1}'),
])
def test_bad_http_or_json_does_not_reject_grant(gate, direct_vm, status, syntax):
    mock(direct_vm, syntax, status=status)
    gate.review(1)
    assert gate.get_report(1) == ""
    mock(direct_vm, budget([line("a", "travel", 10)]))
    gate.review(1)
    assert json.loads(gate.get_report(1))["status"] == "approved"


def test_cancel_and_open_next_is_guarded_and_keeps_history(gate, direct_vm, direct_alice):
    with direct_vm.prank(direct_alice):
        with direct_vm.expect_revert("Owner only"):
            gate.cancel_round(1)
        with direct_vm.expect_revert("Owner only"):
            gate.open_next(1)
    with direct_vm.expect_revert("Close the current revision first"):
        gate.open_next(1)
    gate.cancel_round(1)
    gate.open_next(1)
    with direct_vm.expect_revert("Not the current open revision"):
        gate.review(1)
    mock(direct_vm, budget([line("a", "travel", 10)], revision=2))
    gate.review(2)
    assert json.loads(gate.get_report(1))["status"] == "canceled"
    assert json.loads(gate.get_report(2))["status"] == "approved"
    assert gate.get_report(3) == ""


def test_history_cap(gate, direct_vm):
    for i in range(1, 25):
        gate.cancel_round(i)
        if i < 24:
            gate.open_next(i)
    with direct_vm.expect_revert("Revision limit reached"):
        gate.open_next(24)
    assert json.loads(gate.get_report(1))["revision"] == 1


@pytest.mark.parametrize("caps", ['{"travel":true}', '{"travel":1,"travel":2}', '{"travel":601}', '[]'])
def test_policy_validation(direct_deploy, direct_vm, caps):
    with direct_vm.expect_revert("Invalid spending policy"):
        direct_deploy(CONTRACT, "demo", "USD", URL, LIMIT, caps)
