# 剧场装台时段对话检索 · 业务规格

只继承允许的对话槽位，先过滤剧场条文权限和版本，再逐项核验装台要求。

演出制作统筹使用 `result.decision` 处理针对进场时段和卸货通道的追问。最终交付为带有效条文出处的装台窗口答复或转人工筹备单。同一场地、业务日和角色的装台单只交付一份结果。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。同一份单据重算后阶段输出、引用条文与摘要必须保持一致。

## 换版与门位规则

- 条文可在 `repeals` 中写明被其明确废止的条文编号；只有当前角色看得见且处于适用日的条文才有废止效力。
- 最新版条文没有写到所问门位时，不得拿它顶替明确写到该门位的旧条文。旧条文仍在适用日、当前角色可见且未被明确废止时，继续作为答复依据，换版后检索效果不退化。
- 条文一旦被明确废止或已过适用日，不得作为答复依据，对应主题转筹备（证据态 `repealed` 或 `missing`）。
- 当前有效条文彼此冲突、给出不同门位时，不得拿更旧条文挑选有利门位：未指定门位则记为 `conflict` 转筹备；指定门位时只在该门位的版次链内取最高版次。
- 同一门位同一版次的并列条文全部进入证据，由证据阶段判为冲突。

## 决策阶段

### turn_bindings

只继承同场地的剧组和业务日；切换场地时必须重新给出这两个字段。追问门位 `gate` 随同场地上下文继承，切换场地时一并清空。

输入字段 `turns`。
  
对账字段 `booking.venue`、`booking.question`、`booking.gate`、`inherited`。

### clause_access

先根据场馆、适用日和角色限定可搜索条款，留存每类截断数量。条文的 `repeals` 随可见条文原样透传。

输入字段 `booking`、`clause_book`、`role`。
  
对账字段 `visible_rules.0.id`、`filter_stats.permission`、`filter_stats.date`。

### loading_retrieval

按主题与门位召回可见条文：各门位取当前有效的最高版次，同版并列全部保留；被明确废止的条文移入 `repealed_references`，不作为有效引用；指定 `booking.gate` 时只召回该门位条文。

输入字段 `visible_rules`、`booking`、`required_topics`。
  
对账字段 `retrieved_topics`、`rule_hits.0.sources.0.id`、`asked_gate`、`repealed_references.0.repealed_id`。

### slot_evidence

把时点需求与每个主题的高版规则逐项对照，条款冲突、被明确废止或过期以及没证据分别记录（`allowed`、`too-early`、`conflict`、`repealed`、`missing`）。

输入字段 `rule_hits`、`required_topics`、`requested_minute`、`repealed_references`。
  
对账字段 `evidence.0.state`、`evidence.0.gate`、`evidence.0.citations.0.id`。

### production_reply

只有完整上下文和逐项证据均许可时发出装台答复，否则出筹备交接单。`conflict`、`repealed`、`missing`、`too-early` 均转 `production-office`。

输入字段 `booking`、`evidence`、`requested_minute`。
  
对账字段 `decision`、`handoff.desk`、`handoff.evidence.0.citations.0.id`。
