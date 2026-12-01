from copy import deepcopy

import pytest

from stage_clause.loading_retrieval.contracts import StageInputError
from stage_clause.loading_retrieval.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "visible_rules": [
        {
            "audience": "crew",
            "from_day": 8,
            "gate": "East dock",
            "id": "G9",
            "revision": 2,
            "start": 1020,
            "text": "Crew loading uses East dock after 17:00.",
            "topic": "loadin",
            "until_day": 20,
            "venue": "Grand",
        }
    ],
    "booking": {
        "venue": "Grand",
        "production": "opera",
        "day": 10,
        "question": "loadin",
    },
    "required_topics": ["loadin"],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_loading_retrieval_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "retrieved_topics") == ["loadin"]
    assert value_at(data, "rule_hits.0.sources.0.id") == "G9"
    assert value_at(data, "asked") == "loadin"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_unrelated_topic_has_no_citable_document(inputs):
    change = {"required_topics": ["parking"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "rule_hits") == []
    assert value_at(data, "retrieved_topics") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_case_fold_retains_topic_name_used_by_customer(inputs):
    change = {"required_topics": ["LOADIN"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "retrieved_topics") == ["LOADIN"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_prompt_still_yields_structured_sources(inputs):
    change = {
        "booking": {
            "venue": "Grand",
            "production": "opera",
            "day": 10,
            "question": None,
        }
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "asked") == None
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_visible_rules_is_a_contract_failure(inputs):
    inputs.pop("visible_rules")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "loading_retrieval"
    assert invalid.value.fields == [{"field": "visible_rules", "kind": "missing"}]
    assert "visible_rules" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()


CREW_RULES = [
    {
        "audience": "crew",
        "from_day": 8,
        "gate": "East dock",
        "id": "G9",
        "revision": 2,
        "start": 1020,
        "text": "Crew loading uses East dock after 17:00.",
        "topic": "loadin",
        "until_day": 20,
        "venue": "Grand",
    },
    {
        "audience": "crew",
        "from_day": 1,
        "gate": "West dock",
        "id": "G7",
        "revision": 1,
        "start": 900,
        "text": "Use West dock from 15:00.",
        "topic": "loadin",
        "until_day": 20,
        "venue": "Grand",
    },
]


def _multi_gate_inputs(gate=None, rules=None):
    booking = {
        "venue": "Grand",
        "production": "opera",
        "day": 10,
        "question": "loadin",
    }
    if gate is not None:
        booking["gate"] = gate
    return {
        "visible_rules": deepcopy(rules if rules is not None else CREW_RULES),
        "booking": booking,
        "required_topics": ["loadin"],
    }


def test_new_revision_without_asked_gate_keeps_old_gate_clause(inputs):
    inputs.update(_multi_gate_inputs(gate="West dock"))
    data = execute(inputs)
    assert value_at(data, "rule_hits.0.sources.0.id") == "G7"
    assert value_at(data, "asked_gate") == "West dock"
    assert value_at(data, "retrieved_topics") == ["loadin"]


def test_unasked_topic_keeps_every_effective_gate_as_separate_evidence(inputs):
    inputs.update(_multi_gate_inputs())
    data = execute(inputs)
    ids = [d["id"] for d in value_at(data, "rule_hits.0.sources")]
    assert ids == ["G9", "G7"]
    gates = {d["gate"] for d in value_at(data, "rule_hits.0.sources")}
    assert gates == {"East dock", "West dock"}


def test_asking_one_gate_never_uses_older_clause_from_another_gate(inputs):
    inputs.update(_multi_gate_inputs(gate="East dock"))
    data = execute(inputs)
    assert value_at(data, "rule_hits.0.sources.0.id") == "G9"


def test_explicitly_repealed_clause_is_retired_not_cited(inputs):
    rules = deepcopy(CREW_RULES)
    rules[0]["repeals"] = ["G7"]
    inputs.update(_multi_gate_inputs(gate="West dock", rules=rules))
    data = execute(inputs)
    assert value_at(data, "retrieved_topics") == []
    assert value_at(data, "repealed_references") == [
        {"topic": "loadin", "repealed_id": "G7", "repealed_by": "G9"}
    ]
    reviewed = inspect(inputs)
    assert reviewed["observations"]["repealed_reference_ids"] == ["G7"]


def test_same_revision_coequal_clauses_both_reach_evidence(inputs):
    rules = deepcopy(CREW_RULES)
    rules[1]["revision"] = 2
    rules[1]["gate"] = "East dock"
    inputs.update(_multi_gate_inputs(gate="East dock", rules=rules))
    data = execute(inputs)
    ids = [d["id"] for d in value_at(data, "rule_hits.0.sources")]
    assert ids == ["G7", "G9"]


def test_retrieval_is_deterministic_across_recomputation(inputs):
    inputs.update(_multi_gate_inputs())
    first = inspect(inputs)
    second = inspect(deepcopy(inputs))
    assert first == second
    assert first["output_sha256"] == second["output_sha256"]
