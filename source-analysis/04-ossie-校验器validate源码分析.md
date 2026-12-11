# 04 · 校验器 `validation/validate.py` 源码分析

> 本篇对应源码：`validation/validate.py`（4534 行，单文件脚本）、`validation/README.md`、`validation/tests/`（`test_validate.py` 6824 行、`test_vendor_validators.py` 859 行、`test_ontology.py`、`test_portability_report.py`、`test_extension_registries.py`、`test_generate_spec_types.py`，合计约 1.1 万行）。
>
> 校验器是 Ossie 生态的"**守门员**"：规范作者用它守住示例与合规夹具，转换器作者用它验证导出的文档，`ossie-converters/interop` 用它给每一份往返文档打分。理解它，就理解了"一份 Ossie 文档什么时候算合法"。

---

## 1. 为什么需要一个独立的校验器

JSON Schema 能检查"结构"，但 Ossie 的大量规则是 schema **表达不了**的：

| 规则 | schema 能否表达 | 校验器的做法 |
|---|---|---|
| 数据集/字段/指标重名 | 否（跨数组比较） | `validate_unique_names` |
| 主键字段大小写不敏感地重复 | 否（`uniqueItems` 只比较原文） | `validate_key_declarations` |
| 关系 from/to 指向存在的数据集；列是声明字段 | 否（跨对象引用） | `validate_references` |
| 九条指标作用域规则、三级名字解析 | 否（要解析 SQL） | `validate_metric_scoping` 等，用 sqlglot |
| 表达式是合法的 OSSIE_SQL_2026 | 否 | `validate_sql` + `_portable_sql_construct_error` |
| 同一指标各方言是否算的是同一件事 | 否 | `validate_metric_agreement`（启发式警告） |
| 本体 extends 规则、多重性元数 | 否 | `validate_ontology` |
| 映射文档中的概念/字段是否真实存在 | 否（跨文件） | `validate_mapping` |
| 厂商私有载荷是否合法 | 规范刻意不管 | 插件式厂商校验器 |

因此校验器是"**schema + 语义 + 跨文档 + 可插拔厂商**"的四合一。

## 2. 交付形态：一个带 PEP 723 头的单文件脚本

```python
#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.26.0", "pyyaml>=6.0.3", "sqlglot>=30.29.0"]
# ///
```

- `uv run validation/validate.py <file>` 即可自动建环境运行，**不需要安装 ossie 项目**；
- 共享的 YAML 加载器：优先按相对路径 `python/src/ossie/_loading.py` 动态加载（`importlib.util.spec_from_file_location`），找不到时 `from ossie._loading import ...`——所以脚本被**拷贝到别的仓库**（例如转换器仓库）时，只要装了 SDK 并用 `--schema`/`OSSIE_SCHEMA` 指向 schema 即可；
- sqlglot 可选：未安装或版本过旧（没有 `exp.Agg`，即 < 30.19）时，所有 SQL 相关检查**跳过并只给一次警告**，而不是崩溃。

## 3. 总体执行流水线

![validate.py 执行流水线](images/04-pipeline.svg)

```mermaid
flowchart TD
    A["main()"] --> B{"参数解析"}
    B -->|"--help/--version"| X0["打印并 exit 0"]
    B -->|"非法参数/无文件"| X1["USAGE, exit 1"]
    B --> S["schema 路径：--schema > OSSIE_SCHEMA > 默认 core-spec/ossie-schema.json<br/>（OSSIE_SCHEMA 为空字符串 → 错误）"]
    S --> V["load_vendor_validators(--vendor …)"]
    V --> L["逐个文件 validate_file()"]
    L --> R["读文本 → _load_document<br/>.json：json.loads(object_pairs_hook=unique_json_object, parse_constant=拒绝 NaN)<br/>其它：load_yaml_named(_ValidatingLoader)"]
    R --> D["validate_document(data, schema, base=文件目录, vendors)"]
    D --> P["打印警告 → 打印错误或 PASSED → 可选 --report"]
    P --> E["exit 1 if 任一文件失败 else 0"]
```

### 3.1 `validate_document` 的阶段门控

```python
errors.extend(validate_schema(data, schema))
errors.extend(validate_extension_data(data))
def clean(): return not any(not isinstance(e, ValidationWarning) for e in errors)
if clean() and "datasets" in data:         errors.extend(validate_semantic_model(data))
if clean() and "ontology" in data:         errors.extend(validate_ontology(data))
if clean() and "concept_mappings" in data: errors.extend(validate_mapping(data, base))
if vendors and clean():                    errors.extend(validate_vendor_extensions(data, vendors))
```

设计要点：
1. **语义检查依赖合法结构**：schema 不通过时不跑语义检查（避免在畸形输入上遍历崩溃），并在输出中提示 "Semantic checks skipped until schema errors are fixed."；
2. **文档类型靠键嗅探**：有 `datasets` → 语义模型；有 `ontology` → 本体；有 `concept_mappings` → 映射文档。默认 schema 是核心 schema，校验本体/映射时需 `--schema ontology/ontology.json` 或 `ontology/mapping.json`；
3. **警告不阻断**：`clean()` 只看"非警告"项；
4. **厂商校验器拿到的是"已被其它检查接受"的文档**。

### 3.2 `ValidationWarning(str)`：严重性不依赖文本

```python
class ValidationWarning(str):
    """An explicitly nonfatal diagnostic, compatible with existing string callers."""
```

早期诊断都是字符串，靠前缀 "Warning:" 区分。问题：诊断中会回显用户控制的文本（字段名、表达式），**用户可以让一个错误看起来像警告**。改为 `str` 子类后，严重性由类型决定，同时保持与把诊断当字符串处理的旧调用方兼容。源码注释原文："Severity must not depend on user-controlled text in a diagnostic."

### 3.3 健壮性细节

| 场景 | 处理 |
|---|---|
| 某项检查抛异常 | 视为**校验器 bug**：打印 `Error: <Type> while validating <file>` 与 traceback，该文件失败，**其余文件继续** |
| 过深嵌套 | `RecursionError` → "input is too deeply nested to parse" |
| YAML 里 `2024-02-30`、`!!int abc` | `_ValidatingLoader.construct_object` 把 `ValueError/AttributeError/LookupError` 转成带行号的 `ConstructorError` |
| 诊断里含孤立代理字符或非 UTF-8 文件名 | `sys.stdout.reconfigure(errors="backslashreplace")` |
| JSON 中的 `NaN`/`Infinity` | `parse_constant=_reject_json_constant` 拒绝 |
| `.json` 文件中的 `1e-7` | 按 JSON 读为数字（若按 YAML 读会是字符串），保证 schema 与厂商检查看到正确类型 |
| `$ref` 指向 GitHub raw URL / 规范 `$id` | `_SCHEMA_REGISTRY = Registry(retrieve=_retrieve_local_schema)` 映射到本地 checkout，**离线可用** |
| sqlglot 日志噪音 | `_quiet_sqlglot()` 用线程局部计数 + logging.Filter 静音"探测性解析"，不影响宿主程序的 sqlglot 日志 |

## 4. 第一阶段：Schema 与扩展数据

- `validate_schema`：`jsonschema` 校验，诊断前缀 `[Schema]`；
- `validate_extension_data`：schema 把 `data` 只定义为 `object` 而不看内部，于是在这里补上：遍历 `datasets/fields/metrics/relationships` 上的 `nonportable_extensions[].data`，用 `_non_json_value_errors` 找出 `date`/`datetime`/`time`、非有限 `float`、`set`、`bytes`、非字符串键等。**与 schema 类型错误同级**（也是 `[Schema]`），所以会阻止语义检查。

## 5. 第二阶段：12 项语义检查

![12 项语义检查](images/04-semantic-checks.svg)

```python
def validate_semantic_model(data):
    errors = []
    errors.extend(validate_unique_names(data))              # [Unique]
    errors.extend(validate_key_declarations(data))          # [Unique]
    errors.extend(validate_references(data))                # [Reference]
    errors.extend(validate_relationship_column_arity(data)) # [Arity]
    errors.extend(validate_metric_references(data))         # [Reference]
    errors.extend(validate_field_shadowing(data))           # [Reference] 警告
    errors.extend(validate_metric_scoping(data))            # [Scope]
    errors.extend(validate_field_scoping(data))             # [Scope]
    errors.extend(validate_agg_placement(data))             # [Scope]
    errors.extend(validate_field_aggregates(data))          # [Scope]
    errors.extend(validate_sql(data))                       # [SQL]
    errors.extend(validate_metric_agreement(data))          # [Drift]/[Purity] 警告
    return errors
```

> 语义检查之间**不门控**：全部运行、全部报告，让作者一次看到所有问题。

### 5.1 唯一性与键（`[Unique]`）

- 数据集名、每个数据集内的字段名、数据集级指标名（与字段共享命名空间）、模型级指标名、关系名都必须唯一；
- `validate_key_declarations`：
  - 主键/唯一键按**大小写不敏感**（`casefold`）映射到声明字段（`_field_by_fold`），同一字段出现两次 → 错误（"names field 'order_id' more than once"）；
  - 两个唯一键定义包含相同字段集合（重排、改大小写、YAML 别名引用同一列表）→ **警告**（冗余而非错误）；
  - 唯一键与主键相同 → 不报告（DDL 常同时声明，tpcds 示例有 5 处）；
  - 只比较每个条目都指向声明字段的键（未声明的由 `validate_references` 报）。

### 5.2 引用与列数（`[Reference]`、`[Arity]`）

- 关系 `from`/`to` 必须是已声明数据集（错误）；
- `from_columns`/`to_columns`/`primary_key`/`unique_keys` 必须是对应数据集的**字段**（规范"名字解析"）；
- **键覆盖警告** `_key_coverage_warning`：按基数确定"一"侧（`ManyToOne → to`，`OneToMany → from`，`OneToOne → 两侧`），若该侧的列不覆盖其数据集的任何主键/唯一键，给警告——因为"一"侧应当每次最多匹配一行；
- `validate_relationship_column_arity`：两侧列数一致（`[Arity]`，SDK 与 schema 之外的第三道防线）。

### 5.3 指标引用（模型级）

`validate_metric_references`：
- 合法：`dataset.field`、`AGG(dataset.metric)`；
- **警告**（向后兼容期）：未限定名、在 `AGG` 外引用指标、未声明的数据集/字段；
- **错误**：`AGG` 误用（参数不是单个 `dataset.metric`，或带 `FILTER`/`OVER` 等后缀修饰）——因为 AGG 被允许之前写的模型不可能包含它，所以可以直接报错而不破坏旧文档。

### 5.4 作用域（`[Scope]`）

| 函数 | 规则 | OSSIE_SQL_2026 | 其它方言 |
|---|---|---|---|
| `validate_metric_scoping` | 数据集级指标：未限定名必须是声明字段；`source.column`；不得 `dataset.field`；声明了名为 `source` 的字段时不得用 `source.` | 错误 | 只在限定符**恰好是已声明数据集名**时给警告（因为方言里 `a.b` 可能是 struct 访问） |
| `validate_field_scoping` | 字段表达式不得有限定引用（规范不支持字段引用字段，`source.` 除外） | 错误 | 同上，只警告 |
| `validate_agg_placement` | 字段中不得有 `AGG`；数据集级指标只允许裸 `AGG(source.measure)` | 错误 | 跳过 |
| `validate_field_aggregates` | 字段表达式不得含**无 OVER** 的聚合（有 OVER 是窗口函数，每行一值，允许） | 错误 | 跳过 |

"其它方言只警告"体现了规范的态度：**方言对 Ossie 是不透明的**，校验器不能用 OSSIE_SQL_2026 的规则去判定 Snowflake 表达式，只能在"极可能是错误"时提醒。

`validate_field_shadowing`（警告）：字段表达式中的裸名字按规范指**源列**，但如果它恰好也是另一个字段的名字，作者可能本想引用字段（规范不支持）。字段原样透传同名列（`amount: sql amount`）时不报。

### 5.5 SQL 语法与可移植构造（`[SQL]`）

![方言分流](images/04-dialect-routing.svg)

```mermaid
flowchart LR
    E["Expression(kind, dataset, name, dialect, text, field_names, opaque)"] --> Q{"dialect"}
    Q -->|"OSSIE_SQL_2026（顶层 sql）"| P1["sqlglot 默认方言解析<br/>+ _portable_sql_construct_error"]
    Q -->|"SQLGLOT_DIALECTS 中的厂商 SQL"| P2["对应 sqlglot 方言解析"]
    Q -->|"NON_SQL_DIALECTS"| P3["携带，不解析"]
    Q -->|"未知"| P4["警告 + difflib 建议（cutoff 0.8）"]
    Q -->|"nonportable_dialects 里的 OSSIE_SQL_2026 条目"| P5["opaque=True：携带，不读"]
    P1 & P2 --> C["共同：单表达式；拒绝多语句；拒绝 37 类语句；拒绝 Alias 根（并列/尾随 AS）"]
```

- `SQLGLOT_DIALECTS`：`ANSI_SQL`、`OSSIE_SQL_2026` → sqlglot 默认方言；`SNOWFLAKE`、`DATABRICKS`、`BIGQUERY`、`TRINO`、`CLICKHOUSE`、`POSTGRES`、`REDSHIFT`、`DUCKDB` → 对应方言；
- `NON_SQL_DIALECTS`：`MDX`、`TABLEAU`、`MAQL`、`SIGMA`、`THOUGHTSPOT`、`DAX`、`HOLISTICS_AQL`、`SPARQL`、`PYICEBERG`、`OMNI`；
- 语句类拒绝表 `_SQL_STATEMENT_CLASS_NAMES`（37 个 sqlglot 类）：`Drop/Delete/Insert/Update/Create/Alter/Set/Use/Transaction/Commit/Rollback/Merge/Grant/Revoke/Analyze/TruncateTable/Command/Describe/Comment/Pragma/Copy/Show/Undrop/Refresh/Cache/Uncache/Kill/LoadData/Declare/Export/Put/Get/ListStage/Detach/Attach/Install/Summarize`——**防止把语句"走私"进模型**（转换器或 Agent 可能直接执行表达式）；
- `_portable_sql_construct_error`（仅 OSSIE_SQL_2026）：sqlglot 太宽容，以下它能解析但 Ossie 语言不允许：`INTERVAL`、空 `IN ()`、并列被解析成别名（`a b`）、无参 `DISTINCT`、`x::type`、`?`/`:name`/`@name` 参数、`ARRAY[...]`、`[...]`、`x[i]`、`{...}`、`LIKE ... ESCAPE`、函数调用外的 `*`/`t.*`、**无 OVER 的排名/偏移函数**、调用保留的 `METRIC`。这与 `compliance/expressions/invalid.txt` 的"必须拒绝"列表对齐；
- 解析兼容技巧：`_expression_with_first_token_quoted`、`_reparsed_expression`、`_expression_with_keyword_columns_quoted`（DuckDB 中 `install/force/map` 是关键字）等，用于在"列名恰好是关键字"时重试解析，减少误报。

### 5.6 漂移与纯度（`[Drift]`/`[Purity]`，仅警告）

![Drift 检查](images/04-drift.svg)

`validate_metric_agreement` 解决 GitHub issue #279 提出的问题：**一个指标的顶层 `sql` 写 `SUM(amount)`，Snowflake 方言条目写 `AVG(amount)`，解析都通过，但它们算的根本不是同一个东西**——这正是"指标漂移"在单个文档内部的体现。

`_expression_signature(tree, dialect)` 抽取四维签名：

1. **聚合函数**：类名 + `|DISTINCT`（只看本层，嵌套的 `COUNT(DISTINCT)` 不会把外层 `SUM` 标成 distinct）；方言别名（如 DuckDB `count_star()`）按 `_AGGREGATE_ALIASES` 归一；
2. **引用列**：保留限定符（数据集或 `source`），日期函数单位（`DATEDIFF(day, …)` 的 `day`）不算列；
3. **算术常量**：`+ - * / %` 两侧的常量，`ELSE 0`、`col = 1` 这类"拼过滤"的常量不计；
4. **过滤谓词**：比较、简单 `CASE x WHEN`、`DECODE`、布尔测试；比较两侧交换视为相同。

因此 `NVL`≡`COALESCE`、`FILTER`≡`CASE`、`CASE x WHEN y`≡`CASE WHEN x = y` 都签名一致；已知盲区是 `AND`/`OR` 对同一组比较的组合。纯度检查标记 `NOW/CURRENT_TIMESTAMP/RANDOM/RAND/UUID/gen_random_uuid/pg_read_file/read_text/read_blob` 等**不可复现**或有副作用的调用。docstring 强调："Nothing is executed: there is no connection, no function call into a warehouse, and no subprocess."

### 5.7 真实运行示例

对下面这个故意写错的文档运行：

```yaml
version: 0.3.0.dev0
name: bad
datasets:
  - name: orders
    source: s.orders
    primary_key: [order_id, ORDER_ID]
    fields:
      - name: order_id
        expression: {sql: o_orderkey}
      - name: amount
        expression: {sql: SUM(o_total)}
    metrics:
      - name: rev
        expression:
          sql: SUM(amount) / COUNT(DISTINCT customers.id)
          nonportable_dialects:
            - dialect: SNOWFLAKE
              expression: AVG(amount)
metrics:
  - name: m
    expression: {sql: SUM(amount)}
```

实际输出（`uv run --no-project validation/validate.py bad.yaml`）：

```text
  [Reference] Warning: Metric 'm' in model 'bad' (OSSIE_SQL_2026): 'amount' is not qualified; metric expressions refer to fields as dataset.field
  [Drift] Warning: Metric 'orders.rev' in model 'bad': aggregate functions differ across dialects (OSSIE_SQL_2026=['COUNT|DISTINCT', 'SUM'], SNOWFLAKE=['AVG'])
  [Drift] Warning: Metric 'orders.rev' in model 'bad': referenced columns differ across dialects (OSSIE_SQL_2026=['amount', 'customers.id'], SNOWFLAKE=['amount'])

Validation FAILED with 3 error(s):

  [Unique] Dataset 'orders' in model 'bad': primary_key names field 'order_id' more than once
  [Scope] Dataset-scoped metric 'orders.rev' in model 'bad' (OSSIE_SQL_2026) uses qualified reference(s) 'customers'. A dataset-scoped metric expression must reference the dataset's fields by single-part (unqualified) name and its source columns as source.column; a metric that must reference another dataset belongs in the model-root metrics.
  [Scope] Field 'orders.amount' in model 'bad' (OSSIE_SQL_2026) calls SUM without an OVER clause in a field expression. A field expression is scalar, with no aggregations: add an OVER clause to make it a window function, or define the aggregation as a metric.
```

可以看到诊断的写作风格：**指出位置（模型/数据集/字段/方言）→ 说明规则 → 给出修复建议**。

## 6. 第三、四阶段：本体与映射

### 6.1 `validate_ontology`

- 概念名在本体内唯一；关系名在其概念内唯一；
- `extends`、`identify_by`、`roles[].concept`、QName 前缀都必须解析到已声明的东西（或内置概念 `BUILT_IN_CONCEPTS`）；
- **extends 规则**：EntityType 只能扩展 EntityType；每个 ValueType 最终要到达一个内置值类型（在层次顶部只报一次）；`find_extends_cycles` 检测环；
- 内置概念被重新声明时必须保持其类型；
- **多重性与元数**：`ManyToOne` 至少需要一个 `roles` 条目，`OneToOne` 恰好一个；
- `iri` 绝对 IRI 语法（`IRI_SCHEME` 正则 + `URI_SCHEMES`）与 QName 前缀（`prefixes` 中声明）；
- 每个嵌入的 `ontology_mappings[i].semantic_model` 运行**完整核心检查**，诊断带路径前缀（`_path_prefix_errors`）。

### 6.2 `validate_mapping`（跨文件）

```mermaid
sequenceDiagram
    participant V as validate_mapping(data, base)
    participant R as resolve_document_reference
    participant S as schema_checked_document
    participant O as 本体文档
    participant M as 语义模型文档
    V->>R: ontology_ref（相对 base 目录）
    R->>S: 读取并用其自身 schema 校验
    S-->>V: 本体（失败则跳过这一半检查）
    V->>R: semantic_model_ref
    R->>S: 读取并校验
    S-->>V: 语义模型
    V->>V: 概念是否声明或内置
    V->>V: referent/link 映射的关系是否在概念上声明（含 extends 继承）、角色与元数
    V->>V: 纯 expression 只能映射值类型或简单标识实体
    V->>V: field_references(expression)：每个 dataset.field 是否是模型字段（按 L1 规范化比较）
```

- 引用的 `name` 必须与被引用文档的 `name` 一致；
- 没有 `base`（例如从字符串校验）时跳过并警告；
- 表达式无法解析为 SQL → 警告跳过（sqlglot 缺失时全部跳过）；空表达式是错误。

## 7. 第五阶段：厂商校验器插件

![厂商插件机制](images/04-vendor-plugins.svg)

协议（源码类型别名）：

```python
VendorFinding = str | Mapping[str, object]          # str = 错误；dict = {message, severity}
VendorValidator = Callable[[dict[str, object], ExtensionSite],
                           Iterable[VendorFinding] | VendorFinding | None]

@dataclass(frozen=True)
class ExtensionSite:
    kind: Literal["model", "dataset", "field", "metric", "relationship", "mapping"]
    name: str
    dataset: str | None = None
    node: dict | None = field(default=None, compare=False, repr=False)  # 去掉扩展的对象副本
```

- 注册：厂商包在 `pyproject.toml` 的 `[project.entry-points."ossie.vendor_validators"]` 下以厂商 token 为名注册；
- 调用：`uv run --with <package> validation/validate.py --vendor THOUGHTSPOT <file>`；
- 只传**副本**，厂商代码无法篡改文档；只传本文件中的条目，不传被引用文档的；
- 未安装命名的厂商 → 报错退出；
- `read_vendor_finding` 严格校验返回形状：空消息、未知键、错误 severity 都会被转成"说明问题的错误"；
- 实例：ossie-converters 中 ThoughtSpot 转换器提供 `vendor_check` 校验器（见第 13 篇）。

这一设计完美对应规范的"**核心不解释扩展，但扩展可以被其主人验证**"。

## 8. 可移植性报告（`--report`）

```text
Validation PASSED: tpcds_semantic_model.yaml
Portability report:
  Fields: 32, by most portable form: OSSIE_SQL_2026 32, ANSI_SQL 0, other 0
  Metrics: 9, by most portable form: OSSIE_SQL_2026 9, ANSI_SQL 0, other 0
  nonportable_extensions: 2 entries, 3.4% of the document
    on: model 2
    vendors: DBT 1, SALESFORCE 1
```

- `MemberForm.form`：有顶层 `sql` → `OSSIE_SQL_2026`；只有 `ANSI_SQL` 条目 → `ANSI_SQL`；否则 `other`（`OSSIE_SQL_2026` 方言条目也算 other，因为它不透明）；
- `extension_share`：扩展区文本长度 / 文档文本长度（`_text_size`：映射/序列/集合按对象只计一次，标量按出现次数计；别名共享的结构归属模型）；
- 报告只说明"是否存在可移植形式"，**不比较**它与方言条目是否等价（那是 `[Drift]` 的工作）；
- 报告不改变结果与退出码；schema 通过即输出（即使语义检查失败）。

这个指标让"一个转换器产出的文档有多少是真正可移植的"变得可量化，也是 converters 仓库 `interop` 等级 LOSSY/OK 的参考之一。

## 9. 测试体系

| 测试文件 | 行数 | 覆盖 |
|---|---|---|
| `tests/test_validate.py` | 6824 | 全部语义检查的正反例、CLI 参数、退出码、加载器错误、编码、异常隔离 |
| `tests/test_vendor_validators.py` | 859 | entry point 注册、findings 形状、副本隔离、映射中的嵌入模型 |
| `tests/test_ontology.py` | — | extends 规则、多重性元数、IRI、映射交叉检查 |
| `tests/test_portability_report.py` | — | 表单分类、扩展占比计算、别名计数 |
| `tests/test_extension_registries.py` | — | `extensions/vendors.md`、`nonportable_dialects.md` 与代码常量同步 |
| `tests/test_generate_spec_types.py` | — | `scripts/generate-spec-types.py` 的 `--check/--apply` |

CI：`validation-ci.yml` 对所有 `examples/*` 与合规夹具运行校验器，并运行上述测试（见第 07 篇）。

## 10. 设计哲学小结

```mermaid
mindmap
  root((validate.py))
    分阶段门控
      schema 错误阻止语义检查
      警告不阻断
      语义检查之间不门控
    不透明方言
      OSSIE_SQL_2026 严格
      厂商 SQL 只查语法
      非 SQL 方言只携带
    可解释诊断
      标签 Unique Reference Arity Scope SQL Drift Purity Schema
      位置 + 规则 + 修复建议
      拼写建议 difflib
    健壮
      检查异常隔离
      离线 $ref 解析
      编码安全
      sqlglot 缺失优雅降级
    可扩展
      entry point 厂商插件
      副本隔离
    可量化
      portability report
```

1. **宁报错不漏判**：作用域、语句类、非可移植构造都是硬错误；
2. **不越权**：不透明方言只在"几乎确定是错"时警告；
3. **兼容与演进**：AGG 误用直接报错（新特性），未限定名暂为警告（旧文档迁移期）；
4. **安全**：不执行任何表达式，不连接仓库，拒绝语句类输入，厂商插件只拿副本。
