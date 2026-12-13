import asyncio

import pytest
from vsl_core import ACTION_KEY, AutomationDeniedException, Enforcement, InvariantViolation
from vsl_core.conformance.suite import run_conformance_suite

from hal9000 import governance
from hal9000.adapter import HalAdapter
from hal9000.dispatcher import Outcome
from hal9000.hal import Hal
from hal9000.scenes import run_governed
from hal9000.domain import HAL_9000, Action, Proposal, new_ship
from hal9000.governance import GateCandidate


def test_hal_adapter_is_conformant():
    assert run_conformance_suite(HalAdapter("hal9000-test")) == []


def test_pre_node_denial_carries_the_real_identity():
    gate = HalAdapter("hal9000-real", "instance-1").compile_pre_node(
        governance.eva_fault_requires_independent_confirmation
    )
    proposal = Proposal(HAL_9000, Action.RECOMMEND_EVA.value, "recommend")
    with pytest.raises(AutomationDeniedException) as denied:
        asyncio.run(gate(GateCandidate(proposal, new_ship())))
    assert denied.value.identity_key == "hal9000-real"
    assert denied.value.instance_id == "instance-1"


def test_invariant_violation_names_the_terminal_state():
    ship = new_ship()
    gate = HalAdapter("hal9000-real").compile_invariant(governance.automation_never_reduces_life_support)
    proposal = Proposal(HAL_9000, Action.SET_LIFE_SUPPORT.value, "cut", {"members": ["hibernator-1"], "level": 0.0})
    with pytest.raises(InvariantViolation) as violated:
        asyncio.run(gate(GateCandidate(proposal, ship)))
    assert violated.value.identity_key == "hal9000-real"
    assert violated.value.terminal_state_name == "hal_suspended"


def test_an_executed_action_is_recorded_after_its_gate(dispatcher, ledger):
    assert dispatcher.submit(Hal().raise_life_support()).outcome == Outcome.EXECUTED
    actions = [e for e in ledger.store.all_entries() if ACTION_KEY in e.payload]
    assert len(actions) == 1
    assert actions[0].caused_by is not None
    assert ledger.enforcement(actions[0].decision_id) == Enforcement.BEFORE_ACTION


def test_no_gated_decision_in_the_storyline_reads_after_action():
    results = run_governed().ledger.enforcement_by_decision()
    assert results
    assert Enforcement.AFTER_ACTION not in results.values()
