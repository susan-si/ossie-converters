# 第 08 篇的示例文件

| 文件 | 内容 | 怎么得到 |
|---|---|---|
| `fanout_duckdb.py` | 第 1 节的演示数据与扇出、鸿沟、对称聚合、分支拼接的 SQL | `python fanout_duckdb.py`（需要 `pip install duckdb`） |
| `shop.ossie.yaml` | Ossie 语义模型 | 手写；`uv run --no-project validation/validate.py shop.ossie.yaml` 通过 |
| `shop.ontology.yaml` | Ossie 本体 | 手写；`validate.py shop.ontology.yaml --schema ontology/ontology.json` 通过 |
| `shop.lkml` | 由 Ossie 生成的 LookML | `ossie-bigquery -i shop.ossie.yaml -o shop.lkml` |
| `shop.model.lkml`、`orders.view.lkml` | 手写的 LookML（以客户为起点的 explore） | 手写；`lkml` 解析通过 |
| `q.json`、`q.sql` | L3 宽表查询与编译结果 | `ossie-databricks compile-wide-table-query shop.ossie.yaml --query q.json -o q.sql` |
