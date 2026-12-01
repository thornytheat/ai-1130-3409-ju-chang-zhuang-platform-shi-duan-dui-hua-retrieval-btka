"""跨阶段端到端：换版不退化、明确废止转筹备、重算引用一致。"""
from copy import deepcopy

from conftest import value_at


def _book(clause_book, gate=None):
    last_turn = {"question": "loadin"}
    if gate is not None:
        last_turn["gate"] = gate
    return {
        "turns": [
            {"venue": "Grand", "production": "opera", "day": 10},
            last_turn,
        ],
        "clause_book": clause_book,
        "role": "crew",
        "required_topics": ["loadin"],
        "requested_minute": 1035,
    }


CREW = [
    {"id": "G9", "venue": "Grand", "revision": 2, "from_day": 8,
     "until_day": 20, "audience": "crew", "topic": "loadin",
     "text": "East dock after 17:00.", "gate": "East dock", "start": 1020},
    {"id": "G7", "venue": "Grand", "revision": 1, "from_day": 1,
     "until_day": 20, "audience": "crew", "topic": "loadin",
     "text": "West dock from 15:00.", "gate": "West dock", "start": 900},
]


def test_old_gate_clause_still_answers_after_a_new_version(client):
    response = client.post("/api/run", json=_book(deepcopy(CREW), "West dock"))
    assert response.status_code == 200
    result = response.json()["result"]
    assert value_at(result, "decision") == "confirm-loadin"
    evidence = value_at(result, "handoff.evidence.0")
    assert evidence["state"] == "allowed"
    assert evidence["gate"] == "West dock"
    assert value_at(evidence, "citations.0.id") == "G7"


def test_effective_conflicting_gates_become_a_manual_handoff(client):
    response = client.post("/api/run", json=_book(deepcopy(CREW)))
    result = response.json()["result"]
    assert value_at(result, "decision") == "manual-coordination"
    assert value_at(result, "handoff.desk") == "production-office"
    evidence = value_at(result, "handoff.evidence.0")
    assert evidence["state"] == "conflict"
    assert {c["id"] for c in evidence["citations"]} == {"G7", "G9"}


def test_explicit_repeal_routes_to_manual_coordination(client):
    book = deepcopy(CREW)
    book[0]["repeals"] = ["G7"]
    response = client.post("/api/run", json=_book(book, "West dock"))
    result = response.json()["result"]
    assert value_at(result, "decision") == "manual-coordination"
    evidence = value_at(result, "handoff.evidence.0")
    assert evidence["state"] == "repealed"
    assert evidence["citations"] == []
    assert value_at(result, "handoff.followups") == ["loadin:repealed"]


def test_expired_old_clause_falls_back_to_manual_handoff(client):
    book = deepcopy(CREW)
    book[1]["until_day"] = 9
    response = client.post("/api/run", json=_book(book, "West dock"))
    result = response.json()["result"]
    assert value_at(result, "decision") == "manual-coordination"
    assert value_at(result, "handoff.evidence.0.state") == "missing"


def test_same_document_recomputes_to_identical_citations(client):
    payload = _book(deepcopy(CREW), "West dock")
    first = client.post("/api/run", json=payload).json()
    second = client.post("/api/run", json=deepcopy(payload)).json()
    assert first["receipt_sha256"] == second["receipt_sha256"]
    assert first["result"] == second["result"]


def test_gate_inheritance_resets_when_venue_changes(client):
    payload = {
        "turns": [
            {"venue": "Grand", "production": "opera", "day": 10,
             "gate": "West dock"},
            {"venue": "Depot", "question": "loadin"},
        ],
        "clause_book": [],
        "role": "crew",
        "required_topics": ["loadin"],
        "requested_minute": 1035,
    }
    response = client.post(
        "/api/run", json=payload, params={"stop_at": "turn_bindings"}
    )
    booking = response.json()["result"]["booking"]
    assert booking["gate"] is None
    assert booking["venue"] == "Depot"
