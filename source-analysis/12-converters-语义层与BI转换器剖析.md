# 12 · 语义层、BI 与数仓转换器剖析

> 第 10 篇用 Snowflake 讲了“一个转换器的标准件”，第 11 篇讲了怎样测出转换器之间的损失。本篇逐个剖析其余的语义层、BI 和数仓转换器，重点回答三个问题：
>
> - 每个厂商格式的“形状”有什么特别之处？
> - 转换器为此做了哪些设计？
> - 哪些东西注定带不过去？
>
> Tableau、ThoughtSpot、Microsoft（Power BI）、Salesforce 这四个“重型”转换器留到第 13 篇。

![16 个转换器的形状](images/12-landscape.svg)

---

## 1. 先看全局：三种“难度来源”

| 难度来源 | 代表 | 转换器要做的事 |
|---|---|---|
| **结构比 Ossie 更丰富** | dbt MetricFlow、Cube | 把 entity、measure 类型、time spine、预聚合等装进扩展；导出时“重建”结构 |
| **形态不是单文件** | Cube、Omni、Honeydew、Lightdash、Hex | 一份 Ossie 文档 ↔ 一个多文件项目：拆分、合并、记住原路径 |
| **表达式不是 SQL** | Sigma（公式）、GoodData（MAQL）、Holistics（AQL）、Power BI（DAX） | 原文进 `nonportable_dialects`，能翻译的再写一份 SQL |

各转换器源码规模（`src/` 下 `.py` 行数）：

| 转换器 | 行数 | 测试文件 | 运行时依赖 |
|---|---:|---:|---|
| cube | 9 963 | 15 | PyYAML、sqlglot |
| orionbelt | 5 493 | 18 | pyyaml、jsonschema、referencing、sqlglot |
| hex | 4 207 | 1 | apache-ossie、hex-sl-utils、pydantic |
| holistics | 3 924 | 3 | PyYAML、sqlglot |
| solid | 3 749 | 9 | PyYAML、sqlglot |
| lightdash | 2 906 | 8 | apache-ossie、PyYAML、sqlglot |
| dbt | 2 838 | 8 | apache-ossie、metricflow、sqlglot、jinja2 |
| databricks | 2 584 | 8 | jsonschema、PyYAML、sqlglot |
| sigma | 2 550 | 7 | apache-ossie、PyYAML、sqlglot |
| omni | 2 429 | 9 | PyYAML、sqlglot |
| bigquery | 1 960 | 3 | PyYAML、sqlglot |
| semantido | 1 257 | 7 | apache-ossie、semantido、SQLAlchemy |
| gooddata | 1 223 | 4 | pyyaml |
| wisdom-semantic-view | 1 204 | 2 | PyYAML |
| honeydew | 1 116 | 2 | pyyaml |
| wisdom | 1 076 | 2 | apache-ossie、PyYAML |

> Cube 将近 1 万行，在全部转换器中最大。这不是代码臃肿：Cube 的数据模型能力最强（预聚合、fan-out 运行时改写、geo、switch、子查询维度……），而转换器坚持“两个方向都无损”。

---

## 2. dbt：面对一个“结构更丰富”的对手

![dbt 映射](images/12-dbt-mapping.svg)

### 2.1 输入是什么

dbt 不直接读 YAML 源文件。它读 `dbt parse` 产生的 **`semantic_manifest.json`**，也就是 MetricFlow Semantic Interface（MSI）：

```bash
dbt parse                                   # 产出 target/semantic_manifest.json
ossie-dbt msi-to-ossie -i target/semantic_manifest.json -o semantic_model.yaml --model-name my_project
ossie-dbt ossie-to-msi -i semantic_model.yaml -o semantic_manifest.json
```

为什么选 manifest？因为它是 dbt **编译后**的权威形态：

- Jinja 已经展开；
- `ref()` 已经解析成 `node_relation`；
- MetricFlow 本身就以它为输入。

转换器依赖 `metricflow` 包。回读时用 MetricFlow 自己的解析器加载 manifest，第 11 篇 Tier B 正是借此检验导出物 MetricFlow 能否读得进去。

### 2.2 导入（MSI → Ossie）的损失清单

MSI 能表达而 Ossie 不能表达的，都会记为 `ConverterIssue`，**不会悄悄丢掉**：

| Issue | 原因 |
|---|---|
| `CONVERSION_METRIC_DROPPED` | Ossie 没有漏斗（conversion）指标类型 |
| `PRIVATE_METRIC_DROPPED` | Ossie 没有可见性修饰 |
| `NATURAL_ENTITY_DROPPED` | Ossie 没有自然键 entity |
| `CUMULATIVE_SEMANTICS_LOSS` | 窗口和粒度语义写不进表达式字符串；保留基础聚合 |
| `NON_PORTABLE_METRIC_SEMANTICS` | window、grain、offset、time spine、非可加维度等，无法表示，丢弃 |
| `AGG_TIME_DIMENSION_LOSS` | 派生指标的各部分聚合时间维度不同，一个 Ossie 指标只能带一个，**宁可不写也不猜** |

能保留的结构，以 `DBT` 扩展的形式带上：

- `config.meta` → `{"meta": {...}}`；
- `project_configuration.time_spines` → 模型上的 `{"time_spines": [...]}`；
- `defaults.agg_time_dimension` → 数据集上的扩展；
- 指标自己的聚合时间维度 → 指标上的扩展。

### 2.3 导出（Ossie → MSI）：“重建”结构

Ossie 的指标只是一条聚合表达式。MetricFlow 却要求 measure + metric 类型。转换器用 sqlglot 解析表达式，再按形状重建：

| Ossie 表达式 | MSI |
|---|---|
| `SUM(col)`、`COUNT(DISTINCT col)` | SIMPLE metric + `metric_aggregation_params` |
| `COUNT(*)` / `COUNT(orders.*)` | `count`，`expr: '1'`（MetricFlow 不能渲染裸 `*`；多数据集时必须写限定） |
| `(a) / NULLIF(b, 0)` | RATIO + 自动生成的 `<m>_numerator`、`<m>_denominator`（MetricFlow 不允许双下划线） |
| `SUM(CASE WHEN … THEN amount ELSE 0 END)` | SIMPLE，`expr` 为标量部分，`agg` 为根函数 |
| 嵌套聚合、窗口、子查询、DAX 等 | `UNSUPPORTED_METRIC_EXPRESSION`，丢弃 |

结构上的取舍：

- **关系基数决定 FOREIGN entity 在哪一侧**：
  - `OneToMany` 用 `to` 侧；
  - `ManyToOne` 和未声明基数用 `from` 侧。
- **复合主键 / 唯一键直接拒绝**。MSI 的 entity 表达不了“成组的键”。第 11 篇的实测中，TPC-DS 的 `store_sales` 正是因此 FAIL。
- **时间维度一律 `TimeGranularity.DAY`**：Ossie 没有粒度字段。
- **没有 time spine 时**，报 `TIME_SPINE_LOSS`（MetricFlow 将无法加载），而不是替用户编一个。

### 2.4 一个由 MetricFlow 规则引出的语义差异

README 的“Generated ratio helper provenance”一节提到，签名复用了 MetricFlow 的 *COUNT-to-SUM、boolean-SUM、MEDIAN-to-percentile* 规则。这解释了第 11 篇执行检查抓到的现象：

```text
authored:  COUNT(sales.order_id)
returned:  SUM(CASE WHEN sales.order_id IS NOT NULL THEN 1 ELSE 0 END)
空表：     0  vs  NULL   → DIFFERENT
```

两种写法在非空数据上相等，但它们的**空输入值**不同：

- COUNT 的空输入值是 0；
- SUM 的空输入值是 NULL。

这正是第 02 篇第 2.6 节反复强调的语义。

---

## 3. Cube：最大的转换器，坚持两个方向都无损

![Cube 往返](images/12-cube-roundtrip.svg)

### 3.1 模型边界：view，而不是 cube

```text
model/cubes/<dataset>.yml   # 每个 Ossie dataset 一个 cube
model/views/<model>.yml     # Ossie 模型 = 一个 view
```

为什么 Ossie 模型映射为 **view**？README 的理由是：

- Cube 用户以 view 为中心；
- Cube 的 AI 代理只从 view 和成员上读 `meta.ai_context`。

所以模型的 description 和 ai_context 放在 view 上。数据集级的 `ai_context` 也会保留，但在 Cube 里“不起作用”，转换器会为此记一条 issue。

实测导出 TPC-DS：

```bash
uv run ossie-cube export -i ../ossie/examples/tpcds_semantic_model.yaml -o cube_out
# Wrote 6 file(s) to cube_out
# 20 conversion issue(s):
#   [DROPPED_NO_CUBE_EQUIVALENT] relationship 'store_sales_to_date': a Cube join carries no metadata field, so relationship ai_context has nowhere to go and is dropped
#   [APPROXIMATED] metric 'customer_lifetime_value': expression spans datasets customer, store_sales; Cube reaches the others from 'store_sales' through an implicit join, so verify a join path exists
```

```yaml
# cube_out/model/cubes/store_sales.yml（节选）
cubes:
- name: store_sales
  sql_table: tpcds.public.store_sales
  meta:
    ai_context: 'Also known as: sales transactions, store purchases, retail sales, POS data.'
    ossie:                                   # ← Ossie 有、Cube 没有的东西停在这里
      unique_keys: [[ss_item_sk, ss_ticket_number]]
      ai_context: {synonyms: [...]}
  joins:
  - name: date_dim
    sql: '{CUBE}.ss_sold_date_sk = {date_dim}.d_date_sk'
    relationship: many_to_one
  dimensions:
  - name: ss_sold_date_sk
    sql: ss_sold_date_sk
    type: number
    meta:
      ossie:
        expression: {sql: ss_sold_date_sk}
        datatype: Integer
        expression_signature: d4d49137…   # ← 原生定义的指纹
```

### 3.2 两个方向的“停车场”

- **import（Cube → Ossie）**：Cube 独有的东西进 `nonportable_extensions[CUBE]`，包括：
  - cube 上的 `pre_aggregations`、`segments`、`refresh_key`、`access_policy`、`hierarchies`……
  - 维度上的 `format`、`granularities`、`case`……
  - measure 上的 `drill_members`、`public`……
  - Jinja 模板成员；
  - `.js`/`.ts` 模型文件；
  - 原文件路径。
- **export（Ossie → Cube）**：Ossie 独有的东西进 `meta.ossie`（Cube 每一层都有 `meta`），包括：
  - `unique_keys`；
  - 指标的 `datatype`；
  - 多方言表达式；
  - 他厂商扩展（`meta.ossie.nonportable_extensions`）。

结果是 **Cube → Ossie → Cube** 和 **Ossie → Cube → Ossie** 两个方向都无损，这是 README 的原话。

### 3.3 “改了就要知道”：expression_signature

Cube 一个成员只能有一条 `sql`。所以带多个方言的 Ossie 表达式，导出时要整个停放到 `meta.ossie.expression`，同时记下原生定义（`sql/type/filters/case/…`）的 SHA-256：

```python
def native_expression_signature(member):
    """Fingerprint the native expression without labels or other presentation keys."""
    keys = {"sql", "type", "filters", "case", "latitude", "longitude", "sub_query",
            "multi_stage", "time_shift", "rolling_window", "group_by", "reduce_by", "add_group_by"}
    return measure_signature({k: v for k, v in member.items() if k in keys})
```

回读时，如果有人在 Cube 里改了这个成员，指纹就对不上。转换器仍然还原停放的 Ossie 表达式，但会报 `STALE_PARKED_EXPRESSION`，提示用户确认修改是否包含在内，或删掉 `meta.ossie.expression`，改为导入 Cube 的当前定义。

这是“stash 协议”的一个重要改进：**stash 不能让人在厂商工具里做的修改悄悄失效**。Solid 也有同类策略（见第 6 节）。

### 3.4 Fan-out：Cube 有一种 Ossie 表达式表达不了的语义

![fan-out](images/12-fanout.svg)

当 measure 所在的 cube 位于 join 的“多”侧时，Cube 会做一次**运行时改写**：

1. 先 `SELECT DISTINCT <pk>`；
2. 再连接回 measure 自己的 cube；
3. 然后聚合。

这样每个源行只计一次。这与第 02 篇 L2 参考策略“按行身份 k 去重后聚合”是同一个思想，只不过 Cube 在运行时做，Ossie 在语义层面定义。

一条静态的 Ossie 表达式无法“继承”运行时改写。转换器的策略是：

- 能给出放大安全的形式，就给。例如 bare `count` 映射为 `COUNT(DISTINCT <pk>)`，在两种情况下都精确相等。
- 给不出的不假装安全，例如 `SUM(x)`。

安全性按“完全内联后的表达式、逐个聚合、逐个数据集”判断。源码注释承认，此前三种捷径都错过：

- 按 Cube type 判断；
- 按生成的表达式判断；
- 按 measure 声明在哪个 cube 上判断。

### 3.5 其他值得一读的设计

- **大小写**：
  - Ossie 的未加引号标识符不区分大小写，规范化形式是大写；
  - Cube 的成员解析区分大小写。
  - 因此按规范化形式查找，输出 Cube 的规范拼写；
  - 大小写不同的冲突直接报错，**绝不静默合并**。
- **同一对数据集的多条关系 → 拒绝**：Cube 的 `joins` 以目标为键，写两条不会报错，但会静默只保留最后一条。
- **geo 维度拆分**：一个 geo 维度有两个表达式，Ossie 字段只有一个，于是拆成 `<name>_latitude` / `<name>_longitude`，重建所需的数据挂在 latitude 上。
- **view projection**：`ossie-cube import --view sales --project` 把一个 view 的公开面投影为 Ossie：
  - 只包含暴露的成员，使用 view 上的名字；
  - 隐藏的依赖被内联。
  - 用途是“发布给其他工具”，不是往返。
- **interop 的 `bindings.py`** 专门检查 Cube 原生指标的物理绑定，即读哪张表的哪一列、在哪个粒度聚合（第 11 篇）。

---

## 4. 目录形模型：Omni、Honeydew、Lightdash、Hex

![目录形模型](images/12-directory-shapes.svg)

### 4.1 Omni

```text
model.yaml                  # 模型级配置（从上一次导入原样还原）
relationships.yaml          # 顶层 join 列表
views/<name>.view.yaml      # 每个数据集一个
topics/<name>.topic.yaml    # 每个 Ossie 模型生成一个 topic（或还原原有的）
```

- **导出**：
  - 数据集 → view；
  - 关系 → `relationships.yaml`；
  - 数据集级指标 → 所在 view 的 measure；
  - 模型级指标 → 它引用的 view 上的 measure；
  - 模型 → 一个 topic，根是事实表（FK 汇聚的那个数据集），也可以用 `--base-view` 指定。
- **导入**：
  - 兼容 Omni API / IDE 导出的各种布局：按 schema 分目录、裸 `.view` 后缀、`delighted__response` 这种 schema 限定名；
  - 从每个文件的 `# Reference this view as ...` 头注释读真名。
- **不对称的损失策略**：
  - 导出时，Omni 没有位置的 Ossie 特性**告警后丢弃**，例如 `unique_keys`、关系的 ai_context、他厂商扩展；
  - 导入时，Omni 独有的特性**全部保留**在 `OMNI` 扩展里，例如 formats、timeframes、hidden/tags、topic 编排、model 文件。
  - 结果：**Omni → Ossie → Omni 无损**。
- 专门的 `_window.py` 负责窗口 measure 的互转：Omni 把函数放在 `sql`、把窗口放在 `window:`（`partition_by`、`order_by`、`offset_start/end`、`offset_type`），Ossie 则把两者写成一条 `AVG(m) OVER (PARTITION BY … ORDER BY … frame)`。

### 4.2 Honeydew

| Ossie | Honeydew |
|---|---|
| `name` | `workspace.yml` 的 name |
| dataset | `schema/<entity>/` 下的 entity + dataset 文件 |
| `dataset.source` | `dataset.sql` |
| `primary_key` | `entity.keys` |
| 简单列字段 | Source Attribute |
| 计算字段 | Calculated Attribute |
| relationship | “from” entity 上的 `entity.relations`（`rel_type` 跟随基数） |
| metric | metric YAML（**通过解析表达式**判断归属哪个 entity） |

Honeydew 官方文档有一页 “Apache Ossie (OSI)”，从它那一侧介绍这个集成。整个转换器只有一个 `converter.py`（约 1 100 行）。

### 4.3 Lightdash

Lightdash 有两种定义来源，转换器两种都支持：

```bash
# Ossie → 可直接 lightdash deploy 的原生项目（不需要 dbt）
ossie-lightdash export -i semantic_model.yaml -o my-project --dialect BIGQUERY
# Ossie → 一个带 Lightdash meta 的 dbt schema.yml
ossie-lightdash export -i semantic_model.yaml -o schema.yml --format dbt-meta --dialect BIGQUERY
```

Lightdash 独有的属性放在 `LIGHTDASH` 扩展里。README 写明：Lightdash → Ossie → Lightdash **完全还原**，而“其他消费者只读核心词汇”。

### 4.4 Hex

- 只导出：`ossie-hex export -i <file> -o <directory> [--dialect …]`。
- 依赖 Hex 官方的 `hex-sl-utils` 来写语义项目。
- 代码按 `cli/ hex/ ossie/ ossie_to_hex/ util/` 分包。

---

## 5. 表达式不是 SQL：Sigma、GoodData、Holistics

![双写策略](images/12-dialects.svg)

三者的共同策略是“**双写**”：

1. 原文放进 `nonportable_dialects`，保证**自己**往返无损；
2. 能可靠翻译的，再写一份 SQL，让**别的**辐条也能用。

### 5.1 Sigma

Sigma 的公式不是 SQL，例如 `Sum([Orders/Amount])`、`If([Status] = "closed", 1, 0)`。`sigma_formula.py` 的处理流程：

1. 用递归下降解析器把公式解析成 AST；
2. **构造 sqlglot 表达式树**；
3. 由 sqlglot 生成 SQL。标识符引号、字符串转义、运算符优先级都交给库处理；换目标数仓只需改 `dialect=` 参数。

反方向从 sqlglot 树写回公式文本，两个方向共享同一个中间表示。

其他要点：

- 导入时每个表达式**都**带一个 `SIGMA` 方言条目，原文一字不改，所以往返无损。
- 翻译很保守。像 `RunningSum` 这样的表计算，分区和排序来自 UI 配置而不是公式参数，因此**不翻译**。
- Sigma 的 page、element id、format 等展示和治理状态，都存进 `SIGMA` 扩展，导出时还原。重新导出复用 Sigma 自己的稳定 id，而不是生成新 id。
- 指标重名时，加数据集前缀（如 `Orders_total`），并报 `METRIC_RENAMED`。

### 5.2 GoodData

```python
{"dialect": "MAQL", "expression": f"{{label/{dataset_id}.{attr.id}}}"}   # 属性
{"dialect": "MAQL", "expression": f"{{fact/{dataset_id}.{fact.id}}}"}    # 事实
```

- 导入时字段同时写 `ANSI_SQL` 和 `MAQL` 两个条目。
- 导出时用正则 `_MAQL_LABEL_RE` / `_MAQL_FACT_RE` 从 MAQL 条目判断这个字段是 fact 还是 attribute。
- label、日期粒度、geo 类型等 GoodData 专有元数据放在 `GOODDATA` 扩展里。
- 没有命令行入口，以 Python API 的形式提供；interop 通过 `adapters.py` 调用它。

### 5.3 Holistics

- AML 的一个 `Dataset` 对应一个 Ossie 模型；
- 每个模型的 measure 映射为 `<dataset>__<measure>` 形式的指标。

README 专门有一节“**The two SQLs**”：

- Holistics SQL 是 AML 的 `@sql` 体，用 `{{ … }}` 插值，在单个模型内解析；
- Ossie SQL 写成 `dataset.field`；
- 两者“不是同一段文本”。

AQL 以 `HOLISTICS_AQL` 方言原样携带。这个方言像 `THOUGHTSPOT` 一样在上游注册过（#351）。转换器**不**把 AQL 翻译成 SQL，也不在数仓方言之间改写。

导入读的是 `holistics aml compile` 产出的 JSON，而不是 AML 源文件。因此 interop 中“回读生成的 AML”需要 Holistics 编译器。

---

## 6. 其余语义层：OrionBelt、Solid、semantido、SLayer

### 6.1 OrionBelt（OBML）

- 上游在 `orionbelt-semantic-layer` 仓库开发，并从那里发布到 PyPI；这里是登记副本。
- 有 `ORIONBELT` 扩展，也读 `COMMON`。
- 有可选的 `[obml-validation]` extra：调用完整的 OrionBelt 引擎，做深度语义校验（环、重名、无效引用）。interop 准备时安装它（`--extra obml-validation`），在导出检查中做原生语义校验。
- 有一个 `ontology.py`：OBML 与本体之间也有桥接。

### 6.2 Solid：“在 Ossie 里的编辑优先”

- **导入**：Solid 独有的特性放进 `SOLID` 扩展。转换器不认识的键（例如未来 solid-server 新增的）也会**原样带上**，导出时还原，并给出告警。
- **导出**：按 Solid 自家导出器的键顺序写出。
- 一个精巧的规则：stash 的值替代某个 Ossie 字段时，**只有当那个字段仍然保持导入时写入的值**，导出才使用 stash。用户在 Ossie 里改过的，以用户的修改为准（“an edit made in Apache Ossie wins”）。

这与 Cube 的 `expression_signature` 是同一个问题的两种解法：

| 转换器 | 检测哪一侧的修改 |
|---|---|
| Cube | 检测**厂商侧**的修改 |
| Solid | 检测 **Ossie 侧**的修改 |

### 6.3 semantido 与 SLayer：没有文件格式的辐条

![代码原生](images/12-code-native.svg)

- **semantido**：语义层写在 SQLAlchemy 模型的装饰器上。
  - 正向：导入 Python 模块 → `sync_semantic_layer()` → 用 apache-ossie 的类型化对象输出 YAML；
  - 反向：**代码生成**，产出带 `@semantic_table` 装饰器的模型，以及一个 `build_registry()` 函数；
  - 概念注册表（定义、关系、外部映射、粒度）作为模型级扩展往返。
- **SLayer**：原生格式就是 Ossie。
  - 目录里没有 `src`，只有对 `motley-slayer==2.0.0` 的依赖和一条命令 `slayer ossie-roundtrip`；
  - 这条命令把模型导入临时存储再导出，不碰用户的存储；
  - 在 interop 中 `native_format: ossie`，import 和 export 是同一个命令。

---

## 7. BigQuery（LookML）：只导出，但很细致

```bash
uv run ossie-bigquery -i input.yaml -o output.lkml
```

| Ossie | LookML |
|---|---|
| 文档 | 一个 LookML 文档：头注释 + views + explores（放进 Looker 项目时拆成 `.view.lkml` / `.model.lkml`） |
| dataset | `view` + `sql_table_name`（三段 source 加反引号；子查询 source → `derived_table`） |
| 单列主键 | key 维度上的 `primary_key: yes` |
| **复合主键** | 一个隐藏的 `primary_key` 维度，用 `CONCAT(CAST(… AS STRING) …)` 拼接 |
| 时间类型字段 | `dimension_group`（`type: time`，带标准 timeframes） |
| 模型级 metric | 放在它所聚合的数据集的 view 上作为 `measure` |

几点说明：

- README 自称“under active development …… use with caution in production”。
- interop 对 LookML 的检查是数 `dimension` / `dimension_group` / `measure` 声明。
- 可移植 SQL 的文档回归会**直接解析生成的 LookML**，检查 view source、维度表达式、measure 的 SQL 和归属。原因是它没有导入器，无法回读。

---

## 8. Databricks：不只是转换器，而是 L3 查询编译器

![Databricks 编译](images/12-databricks.svg)

这是 ossie-converters 中最特别的一个包。它的子命令：

```text
to-databricks             Ossie 模型原样（Databricks 侧直接以 Ossie 为模型）
from-databricks           补全可移植表达式
deploy                    把每个数据集写成 Unity Catalog 里的 Metric View
wrap                      把一个已有 Metric View 包装成一个读它的 Ossie 模型
compile-wide-table-query  把一个宽表（Layer 3）查询编译成 Databricks SQL
```

它实现了第 02 篇讲的 **L3 降级**：

- 每个数据集是一个 Metric View；
- 每个查询是组合这些 view 的 SQL。

实测编译一个包含模型级比值指标的查询：

```bash
echo '{"dimensions":["customers.region"],"metrics":["revenue_per_customer","returns.return_count"]}' > q.json
uv run ossie-databricks compile-wide-table-query \
    ../ossie/compliance/wide_table/retail/retail_model.ossie.yaml --query q.json -o q.sql
```

`revenue_per_customer` 的定义是 `CAST(SUM(orders.amount) AS DOUBLE) / COUNT(DISTINCT customers.customer_id)`。它跨两个数据集，所以被**拆成两个组件**，分别放在各自的“家”里（第 02 篇第 5.2 节）：

```sql
CREATE OR REPLACE TEMPORARY VIEW retail_model__orders WITH METRICS LANGUAGE YAML AS $$
version: '1.1'
source: retail.orders
dimensions: [ ... order_id, customer_id, amount ... ]
measures:
- name: total_revenue
  expr: SUM(amount)
- name: c1                              # ← 组件 1：SUM(orders.amount)
  expr: SUM(amount)
$$;
-- retail_model__customers 里有 c2 = COUNT(DISTINCT customer_id)

WITH b_orders AS (
  SELECT customers.region, 1 AS present, MEASURE(orders.c1) AS c1
  FROM retail_model__orders AS orders
  LEFT JOIN retail_model__customers AS customers ON orders.customer_id = customers.customer_id
  GROUP BY customers.region
), b_customers AS ( ... MEASURE(customers.c2) ... ),
   b_returns   AS ( ... MEASURE(returns.return_count) ... ),
   e_orders    AS (SELECT MEASURE(orders.c1) AS c1 FROM retail_model__orders AS orders WHERE FALSE),
   ...
SELECT
  COALESCE(b_orders.region, b_customers.region, b_returns.region) AS region,
  CAST(CASE WHEN b_orders.present IS NULL THEN e_orders.c1 ELSE b_orders.c1 END AS DOUBLE)
    / CASE WHEN b_customers.present IS NULL THEN e_customers.c2 ELSE b_customers.c2 END AS revenue_per_customer,
  CASE WHEN b_returns.present IS NULL THEN e_returns.return_count ELSE b_returns.return_count END AS return_count
FROM b_orders
FULL JOIN b_customers ON b_orders.region IS NOT DISTINCT FROM b_customers.region
FULL JOIN b_returns   ON COALESCE(b_orders.region, b_customers.region) IS NOT DISTINCT FROM b_returns.region
CROSS JOIN e_orders CROSS JOIN e_customers CROSS JOIN e_returns;
```

把它和第 02 篇的 L3 降级图对照，逐项都对得上：

| L3 规则 | 在这段 SQL 里 |
|---|---|
| 每个家数据集一个分支 | `b_orders`、`b_customers`、`b_returns` |
| 分支内只沿“多 → 一”方向 join | `orders → customers`，事实行不会被复制 |
| `present` 标记 | 区分“分支在这个键上没有行”和“值为 NULL” |
| 空输入值 | `e_<dataset> … WHERE FALSE`：SUM 为 NULL，COUNT 为 0 |
| 键合并用 `IS NOT DISTINCT FROM` | NULL 维度值也能对齐 |
| 模型级指标在合并后再计算 | 比值在最外层 SELECT 中，由各分支的组件算出 |

`tests/fixtures/expected/query/` 保存了 compliance 套件每个案例的期望语句。多视图分支需要 Databricks Runtime 19.12 或更高版本。

> 这说明 Ossie 的 L3 不是纸面规范：已经有一个转换器把它编译成可以在商业引擎上执行的 SQL，并用同一个 compliance 套件锁定。

---

## 9. Wisdom 与 Wisdom Semantic View

| 包 | 范围 | 特点 |
|---|---|---|
| `wisdom` | WisdomAI 域导出（format `1.0`）⇄ Ossie | 通用双向；但会丢 synonyms 以及字段和指标的 `ai_context`；输出可用 schema 校验 |
| `wisdom-semantic-view` | Snowflake semantic view → Ossie → Wisdom 域导出，并可反向 | **夹具限定**：只覆盖 `tests/fixtures/finance/` 的金融模型用到的键；遇到其他键，或除裸列名和 `SUM(bookings.amount)` 之外的表达式，就以退出码 1 退出，并打印出问题的键或表达式 |

`wisdom-semantic-view` 是一个“诚实的窄桥”。它不假装通用，越界就明确失败，并保留了 Wisdom 特有的 metric synonyms 和 `module_custom_instructions.sql_generation`。通用的 Cortex Analyst ⇄ Ossie 请用 `snowflake` 转换器。

---

## 10. 横向对比与经验

```mermaid
flowchart TB
    Q1{厂商格式比 Ossie<br/>更丰富?} -->|是| A1[扩展保存结构<br/>dbt: DBT / Cube: CUBE]
    Q1 -->|否| A2[导出时补默认值<br/>并告警]
    Q2{原生形态<br/>是多文件?} -->|是| B1[拆分 / 合并<br/>记住原路径]
    Q3{表达式<br/>是 SQL?} -->|否| C1[原文进 nonportable_dialects<br/>能翻译的再写 SQL]
    Q3 -->|是| C2[sqlglot 解析 / 改写<br/>方言偏好链]
    Q4{两侧都可能<br/>被编辑?} -->|是| D1[指纹检测<br/>Cube: signature / Solid: 编辑优先]
    Q5{有运行时语义<br/>如 fan-out?} -->|是| E1[给出安全形式<br/>否则不假装安全]
```

| 经验 | 出处 |
|---|---|
| **永不猜测**：缺 time spine、缺聚合时间维度时，报告损失而不是编造 | dbt |
| **永不静默合并**：大小写冲突、多条同向关系，直接报错 | Cube |
| **stash 要能察觉修改**：厂商侧的修改（signature）、Ossie 侧的修改（编辑优先） | Cube、Solid |
| **非 SQL 表达式双写**：原文保证自身无损，SQL 保证可移植 | Sigma、GoodData、Holistics |
| **语义比语法重要**：COUNT 与 SUM(CASE) 在空表上不同；fan-out 下 SUM 不安全 | dbt + interop、Cube |
| **窄桥要窄得诚实**：超出范围就退出码 1 | wisdom-semantic-view |
| **规范可以被执行**：L3 降级在 Databricks 上编译成 SQL，并用 compliance 套件锁定 | databricks |

下一篇：[13 · 重型转换器：ThoughtSpot、Microsoft、Tableau、Salesforce](13-converters-重型转换器-ThoughtSpot-Microsoft-Tableau-Salesforce.md)。
