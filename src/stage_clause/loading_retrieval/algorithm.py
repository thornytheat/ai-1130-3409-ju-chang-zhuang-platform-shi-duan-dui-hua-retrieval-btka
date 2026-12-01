from .contracts import LoadingRetrieval


def _topic_match(rule, topic):
    return rule["topic"].casefold() == topic.casefold()


def _gate_match(rule, gate):
    return gate is None or rule["gate"].casefold() == gate.casefold()


def calculate(request: LoadingRetrieval) -> dict:
    visible_rules = request.visible_rules
    booking = request.booking
    required_topics = request.required_topics
    asked_gate = booking.get("gate")

    # 只有当前角色看得见、且在适用日内的条文才有资格废止别的条文。
    repeal_sources = {}
    for rule in visible_rules:
        for retired_id in rule.get("repeals", []):
            repeal_sources.setdefault(retired_id, rule["id"])
    repealed_ids = set(repeal_sources)

    by_topic = {}
    repealed_by_topic = {}
    for topic in required_topics:
        options = [
            r
            for r in visible_rules
            if _topic_match(r, topic) and _gate_match(r, asked_gate)
        ]
        if not options:
            continue

        retired = sorted(
            (r for r in options if r["id"] in repealed_ids),
            key=lambda e: e["id"],
        )
        active = [r for r in options if r["id"] not in repealed_ids]
        if retired:
            repealed_by_topic[topic] = retired

        # 按门位各自取最高版次：新版没写到的门位，其旧有效条文不能被顶替。
        # 同版次并列条文全部保留，交由 slot_evidence 判为冲突，不得擅自挑一条。
        best_revision = {}
        for rule in active:
            current = best_revision.get(rule["gate"])
            if current is None or rule["revision"] > current:
                best_revision[rule["gate"]] = rule["revision"]
        selected = sorted(
            (
                rule
                for rule in active
                if rule["revision"] == best_revision[rule["gate"]]
            ),
            key=lambda e: (e["gate"], e["id"]),
        )
        if selected:
            by_topic[topic] = selected

    rule_hits = [
        {"topic": topic, "sources": rows}
        for topic, rows in sorted(by_topic.items())
    ]
    return {
        "retrieved_topics": sorted(by_topic),
        "rule_hits": rule_hits,
        "asked": booking.get("question"),
        "asked_gate": asked_gate,
        "repealed_references": [
            {
                "topic": topic,
                "repealed_id": rule["id"],
                "repealed_by": repeal_sources[rule["id"]],
            }
            for topic, rules in sorted(repealed_by_topic.items())
            for rule in rules
        ],
    }


def make_loading_retrieval_receipt(request: LoadingRetrieval, output: dict) -> dict:
    if not (set(output["retrieved_topics"]) <= set(request.required_topics)):
        raise ValueError("loading_retrieval 结果无法与业务输入对账")
    selected_ids = {
        d["id"] for r in output["rule_hits"] for d in r["sources"]
    }
    retired_ids = {row["repealed_id"] for row in output["repealed_references"]}
    if selected_ids & retired_ids:
        raise ValueError("被废止条文不得作为有效引用")
    return {
        "topic_hits": len(output["retrieved_topics"]),
        "requested_loadin_topics": request.required_topics,
        "unproven_requirement": sorted(
            set(request.required_topics) - set(output["retrieved_topics"])
        ),
        "reference_ids_by_topic": {
            r["topic"]: [d["id"] for d in r["sources"]] for r in output["rule_hits"]
        },
        "coequal_documents": [
            r["topic"] for r in output["rule_hits"] if len(r["sources"]) > 1
        ],
        "retrieved_rule_count": sum(len(r["sources"]) for r in output["rule_hits"]),
        "followup_topic": output["asked"],
        "asked_gate": output["asked_gate"],
        "repealed_reference_ids": sorted(retired_ids),
    }
