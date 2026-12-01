> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 剧场装台时段对话检索

演出制作统筹用它处理针对进场时段和卸货通道的追问，取得带有效条文出处的装台窗口答复或转人工筹备单。只继承允许的对话槽位，先过滤剧场条文权限和版本，再逐项核验装台要求。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m stage_clause.cli answer-loadin --summary
docker compose exec -T app python -m stage_clause.cli answer-loadin --case exception --summary
docker compose exec -T app python -m stage_clause.cli answer-loadin --case repealed --summary
docker compose exec -T app python -m stage_clause.cli inspect turn_bindings
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18288/docs`

调用 `/api/scenarios/regular`、`/api/scenarios/exception` 或 `/api/scenarios/repealed` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

追问可带 `gate` 指定所问门位（随同场地上下文继承，切换场地清空）。条文用 `repeals` 写明明确废止的条文编号：新版未写到所问门位时不顶替写到该门位的旧有效条；被明确废止或过期的条文转筹备；当前有效条文给出不同门位且未指定门位时按冲突转筹备。详见 [业务规格](docs/SPEC.md) 的「换版与门位规则」。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

运行 `compare <原单据路径> <修订单据路径>` 可以得到变更阶段和业务交接动作。HTTP 可将两份单据作为 `original` 和 `amendment` 提交给 `/api/compare`。

[业务规格](docs/SPEC.md)
