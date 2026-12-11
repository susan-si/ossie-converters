# 13 · 重型转换器剖析：ThoughtSpot、Microsoft（Power BI）、Tableau、Salesforce

> 第 12 篇讲的多数转换器面对的是“另一种 YAML/JSON”。本篇的四个转换器面对的是成熟的 BI 产品，每个都有三样自己的东西：
>
> - 自有的**公式语言**：TML 公式、DAX、Tableau 计算、Tua；
> - 自有的**对象模型**：TML 文档集、TMSL/TMDL、TDS XML、Semantic Model JSON；
> - 自有的**部署形态**：TML 导入、Fabric/PBIP、.tdsx 归档、Data Cloud。
>
> 所以它们的代码量最大，设计取舍也最鲜明。本篇的主线问题只有一个：**当一条表达式翻译不了时，你怎么办？** 四个转换器给出了四种不同的答案。
>
> 本篇所有“实测”都在当前容器中真实运行得到，输入都是 Ossie 仓库自带的 `examples/tpcds_semantic_model.yaml`（TPC-DS 零售模型：5 个数据集、4 条关系、8 个模型级指标 + 1 个数据集级指标，其中 3 个是窗口指标）。

![四个重型转换器概览](images/13-overview.svg)

---

## 1. 为什么说它们“重”

| 转换器 | 语言 | `src/` 规模 | 测试文件 | 原生格式 | 方向 |
|---|---|---:|---:|---|---|
| thoughtspot | Python | 15 008 行 | 45 | TML（model + table + sql_view） | ⇄ |
| microsoft | Python | 7 373 行 | 19 | TMSL `model.bim` / TMDL / PBIP | ⇄ |
| tableau | Python | 4 777 行 | 22 | `.tds/.twb/.tdsx/.twbx` | ⇄ |
| salesforce | Java 21 + Maven | 5 670 行（main）/ 4 239 行（test） | 10 个测试类 | Semantic Model JSON | ⇄ |

“重”体现在三个方面：

1. **公式语言的语义差异是本质性的，不只是语法差异。** DAX 的聚合在“筛选上下文”里求值，SQL 里没有这个概念。Tableau 的 LOD 和表计算依赖可视化的“寻址”。ThoughtSpot 的 `first_value` 是“沿日期轴的半可加函数”，而不是通用窗口函数。
2. **对象模型的粒度不同。**
   - TML 把一个模型拆成 1 + N 份文档；
   - TMSL 有分区、角色、透视、文化、KPI……；
   - TDS 有组、集合、层级、参数、文件夹、数据源过滤器……
3. **部署和校验需要真实产品。**
   - Microsoft 有一个可选的“部署到 Fabric、让真引擎编译 DAX”的校验模块；
   - ThoughtSpot 的表达式目录写着“Live-confirmed 2026-07-30”这类实机验证记录；
   - Salesforce 的 schema 必须手动从官网下载。

```mermaid
flowchart LR
  O[Ossie 表达式<br/>sql / nonportable_dialects] --> Q{目标语言能精确表达？}
  Q -- 能 --> N[原生公式]
  Q -- 不能 --> A1[ThoughtSpot：<br/>透传 sql_*_op 或 ERROR 不写]
  Q -- 不能 --> A2[Microsoft：<br/>BLANK() + annotations 保留原文]
  Q -- 不能 --> A3[Tableau：<br/>dropped / parked + loss.json]
  Q -- 不能 --> A4[Salesforce：<br/>首选方言无效即失败]
```

---

## 2. ThoughtSpot：最大、最“较真”的转换器

### 2.1 文件地图

| 文件 | 行数 | 职责 |
|---|---:|---|
| `ossie_to_thoughtspot.py` | 3 794 | Ossie → TML 文档集 |
| `tml_to_ossie.py` | 3 431 | TML 文档集 → Ossie |
| `expressions/catalog.py` | 1 990 | 146 个 Ossie 表达式构造 → ThoughtSpot 渲染的完整目录 |
| `expressions/portable.py` | 1 136 | 判定/生成可移植（ANSI_SQL）兄弟条目 |
| `expressions/reverse.py` | 1 098 | ThoughtSpot 原生函数 → Ossie 的反向清单（尚未接入主路径） |
| `constants.py` | 791 | issue code、stash 键词汇表 |
| `stash.py` | 329 | 带“见证”（witness）的 THOUGHTSPOT 扩展读写 |
| `cli.py` | 283 | `to-tml` / `to-ossie` |
| `keys.py` | 247 | 从“对一”join 反推键 |
| `identifiers.py` | — | 标识符规范化（Unicode NFKD 折叠变音符） |

### 2.2 一个模型 = 1 + N 份文档

![ThoughtSpot 文档结构](images/13-ts-docs.svg)

TML（ThoughtSpot Modeling Language）不是“一个模型一个文件”：

- 每个物理表是一份 `table` 文档，以 SQL 为源的数据集是一份 `sql_view` 文档；
- 模型本身是一份 `model` 文档。它引用前面这些表，并在 `model_tables[].joins` 里声明 join；
- `to-tml` **先写表、后写模型**，因为 ThoughtSpot 导入时模型引用的表必须已经存在；
- `to-ossie` 读入模型文档，以及它引用的全部表/视图文档。

实测输出（`ossie-thoughtspot to-tml tpcds_semantic_model.yaml -o ts_out --issues ts_issues.json`）：

```text
ts_out/
  customer.table.tml       27 行
  date_dim.table.tml       27 行
  item.table.tml           31 行
  store.table.tml          31 行
  store_sales.table.tml    43 行
  tpcds_retail_model.model.tml  371 行
```

`store_sales.table.tml` 的开头：

```yaml
table:
  name: store_sales
  db: tpcds
  schema: public
  db_table: store_sales
  description: Fact table containing all store sales transactions
  columns:
  - name: ss_sold_date_sk
    db_column_name: ss_sold_date_sk
    db_column_properties:
      data_type: INT64
```

模型文档中的 join 和公式：

```yaml
model_tables:
- name: store_sales
  joins:
  - with: date_dim
    on: ...
    type: LEFT_OUTER          # Ossie 关系没有 join 类型 → 假定 LEFT_OUTER 并报 issue
...
formulas:
- id: formula_customer_lifetime_value
  name: customer_lifetime_value
  expr: (sum ( [store_sales::ss_ext_sales_price] )) / (unique count ( [customer::c_customer_sk] ))
- id: formula_store_productivity
  name: store_productivity
  expr: (sum ( [store_sales::ss_ext_sales_price] )) / (if ( (sum ( [store::s_number_employees] )) = 0 ) then null else (sum ( [store::s_number_employees] )))
```

两个模型之间“你有我没有”的东西是双向的：

- **Ossie 有、TML 没有：**
  - **主键。** TML 没有 key 声明。导入时从“对一”的 join 反推键（`keys.py`）；导出时，如果键没有被任何“一”侧 join 列覆盖，就报 `TS-MODEL-DATASET-KEY-UNUSED`，因为它无处可写。
  - **join 类型。** Ossie 关系没有这个字段，ThoughtSpot 却要求每个 join 都有 `type`，于是假定为 `LEFT_OUTER`，并报 `TS-JOIN-TYPE-ASSUMED`。
  - **指标的 datatype。** Model TML 里“公式支撑的指标”没有 `data_type` 键，报 `TS-MODEL-METRIC-DATATYPE-UNWRITABLE`。
- **TML 有、Ossie 没有：** README 的“覆盖矩阵”L1–L6 逐层写明了归宿（见上图）。其中 L2 行级安全（RLS）是**唯一的 ERROR**。原因是它“与安全相关”：悄悄丢掉 RLS 会让导入后的模型对所有人可见。

### 2.3 表达式：读的顺序、写的形态

![ThoughtSpot 表达式](images/13-ts-expr.svg)

**读的顺序（to-tml 读 Ossie 表达式）。** README 原话的要点：

> This converter reads the `THOUGHTSPOT` entry first, and a usable `expression.sql` next. A usable `sql` **supersedes every other entry** … **A superseded sibling is not a fallback.**

1. `THOUGHTSPOT` 条目排在最前。它是上一次 `TML → Ossie` 保存下来的原文，优先用它才能保证本转换器自己的往返不坏。
2. 其次是可用的 `sql`。它**取代**所有其他条目，包括带标签的 `ANSI_SQL`/`OSSIE_SQL_2026`，以及他厂商方言。
3. 被取代的兄弟条目**不作为回退**。`sql` 翻译不了时，该字段/指标被报告并丢弃，而不是悄悄改用一条文档自己都标明“非权威”的表达式。

为什么“取代”必须覆盖所有方言？因为代码里不同的读取者问的问题不同：

- 有的读取者按方言名挑选；
- 有两个读取者扫描“列表中第一个裸列标识符”，**不论方言**。

只要还有一个“落选者”留在列表里，它就会被后两者读到。这是一个只有读过实现才会发现的细节。

**写的形态（to-ossie 写 Ossie 表达式）。**

- ThoughtSpot 公式总是原样写进 `THOUGHTSPOT` 方言条目。
- **只有**当整条公式是一个裸列引用（`[TABLE::Column]`）时，才额外写一条 `ANSI_SQL` 兄弟条目，并同时写顶层 `sql`。这是“可移植性确定”的唯一形状。
- 函数调用、运算、运行时参数、公式互引，一律只写 `THOUGHTSPOT`，再附一条 issue 解释为什么没有可移植兄弟。

README 把这称为“deliberate design position, not an oversight”，并给出理由：规范自己的默认机制就是透传（`nonportable_dialects` 正是为此设计的），而且本仓库没有任何转换器会把一种 SQL 方言重新渲染成另一种。

**146 个构造的目录。** `expressions/catalog.py`（配套文档 `docs/expression-mapping.md`）把 Ossie 表达式语言定义的**每一个**构造都映射到 ThoughtSpot：

| 判定 | 数量 | 占比 | 例子 |
|---|---:|---:|---|
| direct（原生） | 108 | 74% | `SUM` → `sum ( … )`，`COUNT(DISTINCT)` → `unique count ( … )`，`FIRST_VALUE … OVER` → `first_value ( sum ( [m] ) , query_groups ( ) , { [T::date] } )` |
| passthrough（`sql_*_op`） | 37 | 25% | 交给数据库执行的 SQL 片段：不透明，在查询时才校验 |
| unmappable | 1 | 1% | `EXISTS_IN()`：规范只在“不支持”表的原因栏提到它，没有签名、没有语义 |

目录文档里还记着许多“实机验证”的细节：

- `first_value` 的第 3 个参数必须是列表，所以 `{ }` 花括号是强制的；`emit_direct` 用 `str.format` 渲染，所以花括号要写成 `{{ }}`。
- 2026-07-30 的一次返工做了 52 次实机探测（31 次接受、21 次拒绝）。之后 `LAG`、`LEAD`、`OVER` 子句和窗口聚合从 direct 降为 passthrough。原因是 ThoughtSpot 的窗口函数没有分区参数，窗口形状由搜索上下文补全；`moving_sum` 虽然是 LAG/LEAD 的惯用替代，但与任何 OVER 形状都**不等价**。
- 原始聚合不能嵌套在 ThoughtSpot 窗口函数里：参数必须是列引用或 `group_aggregate ( … )`。排序列也必须是物理列，不能是公式列。

### 2.4 实测：43 条 issue

![ThoughtSpot issue 分布](images/13-ts-issues.svg)

每条 issue 的结构（`issues.py`）：

```json
{"code": "TS-VENDOR-EXTENSIONS-DROPPED", "severity": "INFO",
 "message": "the document carries custom_extensions owned by DBT, SALESFORCE; ThoughtSpot TML has no vendor extension field, so those entries are not carried into the model and will not survive a conversion back to Ossie",
 "object_ref": "model:tpcds_retail_model", "remedy": null}
```

三条 ERROR 都来自窗口指标。每个窗口指标先得到一条 `TS-EXPR-ANSI-UNMATCHED`，说明原因，再得到一条 `TS-MODEL-METRIC-UNTRANSLATABLE`：

```text
TS-EXPR-ANSI-UNMATCHED | metric:cumulative_sales |
  portable expression 'SUM(SUM(store_sales.ss_ext_sales_price)) OVER (ORDER BY date_dim.d_date ROWS …)'
  nests one aggregate inside another, which is not a form the specification defines
TS-EXPR-ANSI-UNMATCHED | metric:brand_rank_in_store |
  … is not lowered: Window is not a construct this converter lowers; it is not re-rendered rather than guessed
TS-MODEL-METRIC-UNTRANSLATABLE | metric:cumulative_sales |
  metric 'cumulative_sales''s expression could not be translated into any ThoughtSpot-importable form; it is not included in the model
```

其他几条值得一读的 issue：

- `TS-DATASET-CONNECTION-MISSING`：没有连接名，既没有 stash 也没有调用方提供。附带的 remedy 是“导入前把 Table 文档的 `connection.name` 设成一个有效连接的显示名”。
- `TS-FIELD-IS-TIME-DROPPED`：`d_year` 声明了 `is_time: true`，但 ThoughtSpot 按数据类型（Integer）推导角色，没有独立的时间角色标志。
- `TS-MODEL-METRIC-AGGREGATION-CONVENTION`（INFO）：公式本身已经聚合（SUM），把“列的聚合方式”设成一致，只是 ThoughtSpot 原生文档的惯例，不改变结果。

CLI 的约定也值得学习：

- issue 写到 `--issues` 文件，否则写到 stderr，**绝不混入文档输出**；
- 只有 ERROR 才让退出码为 1；
- 没有 `--force` 时绝不覆盖已有文件。

为什么 WARNING 不让退出码失败？CLI 文档字符串的原话是：“failing the exit code on a warning would just teach scripts to ignore it”。

### 2.5 工程化细节

- **带见证的 stash。** stash 条目旁边记着它当时依附的值（例如关系的端点、字段名）。只有见证与文档当前值一致时才使用 stash；Ossie 文档被改过后（换了关系目标、改了字段名），stash 对该键就“过期”了，值会重新推导，而不是悄悄套到错误的对象上。
- **标识符规范化。** `normalise()` 先做 Unicode NFKD 分解，折叠变音符。README 也承认 NFKD 解决不了的开放问题（某些带重音的拉丁字母）。
- **Hypothesis 性质测试**：对抗性输入下的往返性质。
- **`test_shipped_references.py`**：只要已发布源码里又出现一种“指向本仓库之外材料”的引用形状，测试就失败。保证代码中的每一处依据都能在仓库内找到。

---

## 3. Microsoft（Power BI）：“表达式从不被改写”

### 3.1 模块架构

![Microsoft 模块架构](images/13-ms-arch.svg)

| 文件 | 行数 | 职责 |
|---|---:|---|
| `_dax_to_sql.py` | 1 548 | （可选）DAX → OSSIE_SQL_2026 精确翻译 |
| `ossie_to_semantic_model.py` | 1 352 | Ossie → TMSL |
| `semantic_model_to_ossie.py` | 1 146 | TMSL → Ossie |
| `engine.py` | 570 | （可选）部署到 Fabric，用真引擎校验 |
| `_dax_catalog.py` | 518 | DAX 函数目录 |
| `_dax_parser.py` | 369 | DAX 解析器 |
| `_sql_to_dax.py` | 272 | “刻意狭窄”的 SQL → DAX |
| `tom.py` | 261 | TMSL/TMDL 对象模型 + 离线结构校验 |
| `pbip.py` / `pbip_export.py` | 215 / 171 | 读 / 写 PBIP 文件夹 |

CLI：

```bash
ossie-microsoft export -i model.yaml -o model.bim [--strict] [--report r.json] [--pbip out/] [--source-bindings b.yaml]
ossie-microsoft import -i model.bim -o model.yaml [--translate-dax] [--strict] [--report r.json]
```

### 3.2 设计规则：expressions are never rewritten

README 专门有一节 “Design rule: expressions are never rewritten”。核心论点：

> The reason is that a partial rewrite fails silently. An unrecognized function passed through unchanged, a `CAST` quietly dropped, or an aggregate distributed across a join all produce a model that loads and returns a number — just the wrong number.

![Microsoft 表达式处理](images/13-ms-never-rewrite.svg)

导出时选择表达式的代码（`ossie_to_semantic_model.py`）：

```python
def _preferred_expression(expressions):
    # DAX is native. The portable `sql` form is the spec's primary form, so it comes
    # next, ahead of an ANSI_SQL entry that may be a stale copy; it reads as
    # OSSIE_SQL_2026.
    if DIALECT_DAX in expressions:
        return DIALECT_DAX, expressions[DIALECT_DAX]
    if PORTABLE_SQL in expressions:
        return DIALECT_OSSIE_SQL, expressions[PORTABLE_SQL]
    for dialect in (DIALECT_ANSI, DIALECT_OSSIE_SQL):
        if dialect in expressions:
            return dialect, expressions[dialect]
    ...
```

然后：

```python
dialect, expression = _preferred_expression(expressions)
placeholder = False
if dialect == DIALECT_DAX:
    dax = _tmsl_text(expression)
else:
    dax = _translate_metric_expression(expression, dialect, tables, scope, home_table=home_table)
    if dax is None:
        dax = "BLANK()"
        placeholder = True
```

`_sql_to_dax.py` 的模块文档字符串列出了它**接受**的封闭形状：单列单聚合、`COUNT(*)`（→ `COUNTROWS`）、受支持聚合之间的除法、除以 `NULLIF(aggregate, 0)`、只由列和字符串字面量组成的拼接。其余一律拒绝，包括非除法的算术、对表达式的聚合（`SUM(a + b)`）、`CASE`、`FILTER`/`OVER`，以及无法唯一解析到一个数据集的列。它还明确列出两处“有意保留”的差异，因为它们会“可见地失败”，而不是返回一个看似合理的错数：

- SQL 的 `COUNT` 在空集上返回 0，DAX 返回 BLANK；
- DAX 的 `STDEV.*`/`VAR.*` 在少于两行时报错，SQL 返回 NULL 或 0。

另一个实现细节：`PORTABLE_SQL = ""`。`sql` 形式在内部字典里的键是**空字符串**。原因是任何非空字符串（甚至 `"sql"`）都可以是合法的方言名，而 schema 要求方言非空，所以空字符串不会和任何方言条目冲突。

**实测导出 TPC-DS**（`ossie-microsoft export`）：

| 指标 | Ossie `sql` | 导出的 DAX |
|---|---|---|
| total_sales | `SUM(store_sales.ss_ext_sales_price)` | `SUM('store_sales'[ss_ext_sales_price])` |
| customer_lifetime_value | `SUM(…) / COUNT(DISTINCT customer.c_customer_sk)` | `DIVIDE(SUM('store_sales'[ss_ext_sales_price]), DISTINCTCOUNTNOBLANK('customer'[c_customer_sk]))` |
| store_productivity | `SUM(…) / NULLIF(SUM(store.s_number_employees), 0)` | `DIVIDE(SUM('store_sales'[ss_ext_sales_price]), SUM('store'[s_number_employees]))` |
| customer_full_name（字段） | `c_first_name \|\| ' ' \|\| c_last_name` | 计算列 `'customer'[c_first_name] & " " & 'customer'[c_last_name]` |
| cumulative_sales | `SUM(SUM(…)) OVER (ORDER BY …)` | `BLANK()` |
| brand_rank_in_store | `RANK() OVER (…)` | `BLANK()` |
| monthly_sales_change | `… - LAG(SUM(…), 1) OVER (…)` | `BLANK()` |

关于两个函数选择：

- **`DISTINCTCOUNTNOBLANK`。** DAX 的 `DISTINCTCOUNT` 会把空值算作一个额外的值，SQL 的 `COUNT(DISTINCT)` 忽略 NULL，所以必须用 `DISTINCTCOUNTNOBLANK`。
- **`DIVIDE`。** 它在分母为 0 时返回 BLANK，与 `x / NULLIF(y, 0)` 返回 NULL 的语义一致。

BLANK() 占位 measure 的真实 TMSL：

```json
{
 "name": "cumulative_sales",
 "expression": "BLANK()",
 "description": "Running total of sales revenue by date (requires grouping by date_dim.d_date)",
 "annotations": [
  {"name": "OssieExpressionDialect", "value": "OSSIE_SQL_2026"},
  {"name": "OssieExpression", "value": "SUM(SUM(store_sales.ss_ext_sales_price)) OVER (ORDER BY date_dim.d_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)"},
  {"name": "OssieAIContext", "value": "{\"synonyms\": [\"running total sales\", \"cumulative revenue\", \"sales to date\"]}"}
 ]
}
```

同时产生的警告：

```text
[metric 'cumulative_sales'] no home table recorded; the measure is placed on 'store_sales'
[metric 'cumulative_sales'] a 'OSSIE_SQL_2026' expression could not be translated to DAX (only a single
  aggregate over one column translates unambiguously to DAX), and Power BI evaluates a measure or
  calculated column only as DAX; the measure uses BLANK() and preserves the original dialect and expression …
[metric 'cumulative_sales'] Power BI infers a measure's data type from its DAX expression, so datatype 'Decimal' is not applied
```

README 给用户的出路是：对超出支持子集的表达式，**导出前自己在 `DAX` 方言里写好**。转换器不替你猜。

### 3.3 反方向与 `--translate-dax`

- 导入时，Power BI measure 变成一个带 `DAX` 方言表达式的指标，而**不是** SQL 指标。
- 加上可选的 `--translate-dax`，当翻译**精确**时，还会额外写一条 `OSSIE_SQL_2026` 表达式，DAX 原文保留在旁边。
- “精确”的标准很严：
  - SUM/AVERAGE/MIN/MAX、X 迭代器、DIVIDE 等有确定对应；
  - DISTINCTCOUNT 要处理“空值 +1”的差异；
  - `STDEV.S` → `STDDEV_SAMP`、`VAR.S` → `VAR_SAMP` 可以翻译（行数不足时两边都不产生数字）；
  - `STDEV.P` / `VAR.P` 拒绝翻译，因为 SQL 的总体形式在行数不足时返回 0，DAX 则报错；
  - 需要定点小数舍入的 `decimal` 列表达式拒绝翻译。

### 3.4 无损：deny-list 式保留 + 显式报告

README 的 “Losslessness” 一节给出两条规则：

1. **Preserve。** Ossie 映射没有消费的**每一个** TMSL 属性都存进 `POWER_BI` 扩展里一个带版本的对象，包括：annotations、partitions、hierarchies、roles、perspectives、cultures、query groups、format strings、display folders、KPIs、cross-filter 行为、`rowNumber` 列……
   - 这是 **deny-list（黑名单）而不是 allow-list（白名单）**：转换器从没见过的 TMSL 属性也会被保留。
   - 所以 `model.bim → Ossie → model.bim` 得到“同一个模型”，连显式序列化的默认值和 DAX 里的空白都一样。
2. **Report。** 真正无法表示的东西会发出一条 `UserWarning`，写明对象和原因。需要硬保证的调用方可以这样升级为异常：

```python
import warnings
with warnings.catch_warnings():
    warnings.simplefilter("error")
    ossie_yaml = convert_semantic_model_to_ossie(bim)  # raises if anything is lost
```

`--report r.json` 把同一批事件写成 JSON。实测中可以看到：

- `{kind: ..., status: "dropped", reason: "unsupported_vendor"}`：DBT、SALESFORCE 等他厂商扩展被丢弃；
- 复合主键在 TMSL 中无法标记（Power BI 只支持单列键），只能存进模型级 annotation；
- `Decimal` 映射为 `decimal`（定点 4 位小数），并记一条警告；
- TMSL 只有 `dateTime` 一种时间类型，没有 date-only、time-only 或带时区的类型。

### 3.5 真引擎校验：engine.py

`tom.py` 只做**结构**校验：解析 TMSL、解析交叉引用、检查基数。它**完全不解析 DAX**，所以一个写着 `TOTALLYFAKE(1)` 的 measure 也能通过。`engine.py` 补上这个缺口：

1. 把每个分区改写成内联 M 字面量的样例行。不需要网关、湖仓或凭据；每列都有一个 null，让对 BLANK 敏感的聚合表现得和真实数据一样。
2. 发布到 Fabric 工作区。
3. 刷新模型，这一步才真正编译 DAX。
4. 逐个求值 measure，报告引擎自己的诊断。
5. 删除模型。

它**不是离线变换**：需要 Fabric 工作区，会创建并删除真实对象，并且消耗容量。所以只有调用方提供 workspace id 时才运行，不进 CI。

`--source-bindings` 是另一个面向真实部署的功能：为每个数据集生成 Snowflake **Import** 模式的 M 分区。默认生成的是 Direct Lake 分区。

---

## 4. Tableau：把“损失”做成一张 63 行的目录

### 4.1 两条路径

![Tableau 两条路径](images/13-tableau-flow.svg)

| 文件 | 行数 | 职责 |
|---|---:|---|
| `convert.py` | 1 955 | Tableau → Ossie（每个 `<datasource>` → 一份 Ossie 文档） |
| `calc_parser.py` | 1 116 | Tableau 计算公式解析为 AST |
| `tds_writer.py` | 779 | Ossie → TDS（逻辑层：`<object>` + `<relationship>`） |
| `warehouse.py` | 199 | 按连接类识别仓库（Snowflake、BigQuery） |
| `calc_catalog.py` | 190 | 函数映射目录 |
| `cli.py` | 180 | `convert` / `to-tds` |
| `losses.py` | 125 | 损失目录 |
| `formula.py` | 121 | 公式工具 |

**安全读入。** `.tdsx/.twbx` 是 zip 归档，转换器在内存中读取：

- 拒绝带 `DOCTYPE`/`ENTITY` 的 XML，防 XXE（XML 外部实体注入）；
- 拒绝大于 256 MiB 的成员，防 zip 炸弹式输入。

**`to-tds` 只支持 Snowflake 与 BigQuery 两种仓库**（`--warehouse-type`）。连接类、SQL 方言、表源的限定方式都与仓库绑定。其他连接类在导入时会记 `unknown_warehouse`（approximated），按通用 ANSI SQL 处理。

### 4.2 损失目录 losses.py

![Tableau 损失目录](images/13-tableau-loss.svg)

模块文档字符串定义了两个维度：

```python
"""Catalogue of loss kinds: category, default severity and remedy for every `Loss(kind, ...)` the converter can emit.
Categories (what happened to the information):
  preserved     stashed and re-emitted by the writer, so the round trip is lossless
  parked        stashed in a TABLEAU extension and restorable by the writer
  approximated  converted to something close but not identical
  dropped       not carried over; only the loss record remains
Severities: info (benign bookkeeping), warning (information lost or changed), error (the output is missing content a
consumer is likely to need). `--strict` fails on `error`.
"""
CATALOG: dict[str, LossSpec] = {
    "lod": _s("parked", "warning", "No Ossie metric type for level-of-detail expressions; rebuild as a window or subquery metric. ..."),
    "row_level_security": _s("dropped", "error", "Row-level security is not modelled; enforce it in the warehouse."),
    "untranslatable_expression": _s("dropped", "error", "Provide a TABLEAU-dialect expression or simplify the SQL expression."),
    "dataset_metric": _s("dropped", "error", "Tableau does not scope calculations to a logical table, ..."),
    "stash_stale": _s("approximated", "info", "The model changed since the stash was written; the stash was ignored and the live value used."),
    ...
}
```

统计（63 个 kind）：

| category | 数量 | severity | 数量 |
|---|---:|---|---:|
| approximated | 25 | warning | 34 |
| parked | 14 | info | 22 |
| preserved | 12 | error | 7 |
| dropped | 12 | | |

这个设计的价值有三点：

1. **每个 kind 只在一个地方定义 category、severity 和 remedy**，代码里只写 `Loss("lod", name, detail)`。
2. **`--strict-kinds K1,K2`** 让 CI 可以对具体某几类损失零容忍，而不是一刀切。
3. **remedy 是写给人的下一步**，例如 “Load the file into a warehouse table and point the data source at it; Excel and text files cannot back a semantic view.”

几个有代表性的 kind：

| kind | category | 说明 |
|---|---|---|
| `lod_translated` | approximated | 整式 `{AGG(x)}`、`{FIXED : AGG(x)}`、`TOTAL(AGG(x))` → 指标；单数据集 `{FIXED d : AGG(x)}` → 行级字段。每个都同时有 TABLEAU 形式和窗口 SQL 形式。Snowflake 语义视图拒绝窗口指标，所以那里只保留 TABLEAU 形式 |
| `table_calc_translated` | approximated | 反向：Snowflake 的 `PARTITION BY EXCLUDING` / 有序窗口 → Tableau 表计算（RUNNING_SUM、WINDOW_AVG、LOOKUP）。寻址跟随可视化，而不是 EXCLUDING |
| `rawsql` / `rawsql_translated` | parked / approximated | RAWSQL 默认停放。只有当它只引用单数据集的可解析列、且外层没有聚合时，才把内层 SQL 当作仓库表达式（它原样在源库运行，需自行检查方言差异） |
| `connection_customization` | preserved | 驱动能力覆盖。转换器“从不发明”它们：注释说这会让 Tableau Cloud 查询慢约 40 秒 |
| `sql_unreconciled` | approximated | 尽力生成的窗口 SQL 在 Snowflake 实测数据上与 Tableau 表计算寻址的结果不一致。SQL 保留给下游，但“不要当作已证明等价” |
| `relationship` | dropped / error | 只有表列之间的等值 join 能转换 |

### 4.3 实测：to-tds TPC-DS

```bash
ossie-tableau to-tds tpcds_semantic_model.yaml -o out/ --warehouse-type snowflake \
  --server acct.snowflakecomputing.com --warehouse WH --database TPCDS --schema PUBLIC
# OK   tpcds_semantic_model.tds losses=6
```

写出的计算：

```xml
<calculation class="tableau" formula="[c_first_name] + ' ' + [c_last_name]" />
<calculation class="tableau" formula="SUM([ss_ext_sales_price])" />
<calculation class="tableau" formula="SUM([ss_net_profit])" />
<calculation class="tableau" formula="SUM([ss_ext_sales_price]) / COUNTD([c_customer_sk])" />
<calculation class="tableau" formula="SUM([ss_ext_sales_price]) / IF SUM([s_number_employees]) = 0 THEN NULL ELSE SUM([s_number_employees]) END" />
```

逻辑层有 5 个 `<object>`（每个数据集一个，id 是名字加哈希），以及 `<relationship>` 元素。`.loss.json` 有 6 条记录：

```json
{"kind": "dataset_metric", "name": "store_sales.total_quantity", "detail": "not written: only a dataset's first COUNT(*) metric has a Tableau form (the table's count column)", "category": "dropped", "severity": "error", ...}
{"kind": "datatype_defaulted", "name": "date_dim.d_quarter_name", "detail": "no datatype; defaulted from dimension flags", "category": "approximated", "severity": "info", ...}
{"kind": "datatype_defaulted", "name": "date_dim.d_moy", ...}
{"kind": "untranslatable_expression", "name": "cumulative_sales", "detail": "window other than an aggregate over a partition", "category": "dropped", "severity": "error", ...}
{"kind": "untranslatable_expression", "name": "brand_rank_in_store", ...}
{"kind": "untranslatable_expression", "name": "monthly_sales_change", ...}
```

注意两点：

- **退出码是 0。** 没有加 `--strict`，error 级损失只记录、不让进程失败。在 CI 中应使用 `--strict` 或 `--strict-kinds`。
- **`dataset_metric` 是 Tableau 特有的结构性损失。** Tableau 的计算不属于某个逻辑表，所以数据集级指标只有“第一个 `COUNT(*)`”能成为表的计数列。其余的要求作者把它挪到模型级指标，并使用带数据集限定的字段引用。

---

## 5. Salesforce：Java 实现的可配置流水线

![Salesforce 流水线](images/13-sf-pipeline.svg)

### 5.1 为什么是 Java

Salesforce 的转换器是两个 Java 项目之一（另一个是 Polaris，见第 14 篇）。它与 Python 转换器共享同一套约定：

- 读规范的 JSON Schema。构建时把 Ossie 规范 schema 打包进 jar；Salesforce schema 必须从官网手动复制，**不提交进仓库**。
- 带扩展区：`SALESFORCE` 扩展。
- 遵守方言优先级规则。

### 5.2 配置驱动的流水线

`ossie-salesforce-converter-config.yaml`：

```yaml
pipelines:
  ossieToSalesforce:
    - DatasetMappingHandler
    - FieldMappingHandler
    - RelationshipMappingHandler
    - MetricMappingHandler
    - SemanticModelMappingHandler
  salesforceToOssie:
    - DatasetMappingHandler
    - FieldMappingHandler
    - RelationshipMappingHandler
    - MetricMappingHandler
    - SemanticModelMappingHandler

ossieToSalesforce:
  inputFormat: yaml
  outputFormat: json
  schemaPath: /schemas/ossie-schema.json
  extractModelNameFrom: apiName
salesforceToOssie:
  inputFormat: json
  outputFormat: yaml
  schemaPath: /schemas/salesforce-semantic-model-schema.json
  extractModelNameFrom: name
```

`mappings.yaml` **只放直通的属性映射**，复杂映射（数组、路由、变换）由各个 Handler 写代码完成：

```yaml
  name: apiName
  datasets: semanticDataObjects
  datasets.name: semanticDataObjects.apiName
  datasets.source: semanticDataObjects.dataObjectName
  relationships: semanticRelationships
  metrics: semanticCalculatedMeasurements
  metrics.name: semanticCalculatedMeasurements.apiName
```

最大的两个 Handler 是 `FieldMappingHandler`（905 行）和 `RelationshipMappingHandler`（457 行）。字段映射最复杂，因为要区分维度与度量、计算字段，还要识别 SQL 函数（`COALESCE|NULLIF|IFNULL|CONCAT|UPPER|LOWER|TRIM|LENGTH|…`）。

### 5.3 表达式：方言优先级与 SQL → Tua

`MetricExpressionTranslator.java`：

```java
private static final List<String> DIALECTS = List.of("TABLEAU", "SNOWFLAKE", "ANSI_SQL", "OSSIE_SQL_2026");
private static final Set<String> AGGREGATES = Set.of("SUM", "AVG", "MIN", "MAX", "COUNT", "COUNTD");
```

- 导出时按 `TABLEAU > SNOWFLAKE > ANSI_SQL > OSSIE_SQL_2026` 选择表达式。**首选条目无效即失败**，不会静默降级到下一个方言。
- 导入时，Salesforce 来的表达式被打上 `TABLEAU` 方言（注释：“as they come from Salesforce (Tableau CRM)”）。HTML 转义的公式先解码（有专门的 `SalesforceFormulaEscapingTest`）。
- SQL → Tua 的改写：

| SQL | Tua |
|---|---|
| `COUNT(DISTINCT x)` | `COUNTD(x)` |
| `CASE WHEN a THEN b WHEN c THEN d ELSE e END` | `IF a THEN b ELSEIF c THEN d ELSE e END` |
| `COALESCE(a, b, c)` | `IFNULL(a, IFNULL(b, c))` |
| `NULLIF(a, b)` | `IF a = b THEN NULL ELSE a END` |
| `CEIL(x)` | `CEILING(x)` |

### 5.4 CLI 与退出码

```bash
java -jar target/ossie-salesforce-converter-0.1.0-SNAPSHOT.jar toOssie model.json
java -jar target/ossie-salesforce-converter-0.1.0-SNAPSHOT.jar toSF model.yaml
mvn -DrequireSalesforceSchema=true clean verify   # 缺少 Salesforce schema 时让测试失败，而不是跳过
```

| 退出码 | 含义 |
|---:|---|
| 0 | 成功 |
| 1 | 用法错误（参数不足） |
| 2 | `InvalidInputException`：输入无效 |
| 3 | `ConversionException`：转换失败 |
| 4 | `ValidationException`：输出未通过 schema 校验 |

把异常类型映射到不同的退出码，让脚本能区分“输入有问题”和“转换器做不到”。

---

## 6. 横向对比：同一份 TPC-DS，四种目标语言

![同一指标在四种语言中的写法](images/13-compare.svg)

| 问题 | ThoughtSpot | Microsoft | Tableau | Salesforce |
|---|---|---|---|---|
| 翻译不了的表达式 | 不写入 + ERROR（窗口）；能透传就 `sql_*_op` + WARNING | `BLANK()` + annotations 保留原文 + 警告 | 不写入 + error 级损失；能停放就 parked | 首选方言无效即失败 |
| 厂商独有结构 | THOUGHTSPOT 扩展（带见证） | POWER_BI 扩展（deny-list，版本化） | TABLEAU 扩展（preserved / parked） | SALESFORCE 扩展 |
| 他厂商扩展 | 丢弃 + INFO | 丢弃 + `unsupported_vendor` 报告 | — | — |
| 报告格式 | JSON issue 数组 | UserWarning + JSON 报告 | `.loss.json` | stderr + 退出码 |
| 何时失败 | 有 ERROR | `--strict` | `--strict` / `--strict-kinds` | 任何异常 |
| 真实产品校验 | 实机验证记录在目录文档中 | `engine.py`（Fabric） | 各仓库的 live 测试套件 | 官方 schema |

从这四个转换器可以总结出几条经验：

1. **“不猜”是共识，但“不猜之后做什么”是产品决策。**
   - Power BI 选择留一个**可见的占位符**：模型能加载，measure 显示为空，原文还在。
   - ThoughtSpot 和 Tableau 选择**不写**：模型里没有这个指标，只有报告。
   - Salesforce 选择**直接失败**。
   - 三者都诚实，只是对“部分可用的输出”的态度不同。
2. **损失要有“目录”，而不只是日志。** Tableau 的 63 个 kind 和 ThoughtSpot 的 issue code 都是稳定的标识符。下游（包括第 11 篇的 interop 框架）可以据此做统计、设阈值、写 CI 规则。
3. **往返无损的关键是“谁的原文优先”。**
   - ThoughtSpot 的 `THOUGHTSPOT` 条目排在 `sql` 之前；
   - Microsoft 的 `DAX` 排在 `sql` 之前；
   - Tableau 的 `TABLEAU` 条目优先。

   都是同一个道理：自己上一次保存的原文，比任何“翻译稿”更权威。
4. **stash 要防止“过期还原”。**
   - ThoughtSpot 和 Tableau 都给 stash 加了见证（witness），Cube 用 `expression_signature`（第 12 篇）；
   - Ossie 文档被人编辑过之后，旧 stash 不能再被盲目套用。
5. **窗口指标是所有 BI 目标的共同断层。** Ossie 的 `SUM(SUM(x)) OVER (…)` 是“先聚合再开窗”的二阶表达式。BI 工具的 measure 语言要么用不同的机制表达（Tableau 表计算、ThoughtSpot 的 `first_value`/`cumulative_sum` 等），要么在 measure 层根本无法表达。这也是第 02 篇 L3 宽表编译要专门处理的问题。

---

## 7. 动手练习

1. 运行 ThoughtSpot 导出，然后查看 issue 文件：

   ```bash
   cd ossie-converters/thoughtspot && uv sync
   uv run ossie-thoughtspot to-tml ../ossie/examples/tpcds_semantic_model.yaml -o /tmp/ts --issues /tmp/ts.json; echo $?
   ```

   预期退出码为 1，因为有 3 条 ERROR。给 `cumulative_sales` 加一条 `THOUGHTSPOT` 方言条目，例如 `cumulative_sum ( [store_sales::ss_ext_sales_price] , [date_dim::d_date] )`，再运行一次，观察 ERROR 是否消失。注意参数要用列引用，不能嵌套 `sum ( … )`：ThoughtSpot 拒绝在窗口函数里嵌套原始聚合（见 `catalog.py` 注释）。本文作者实测：ERROR 从 3 条减为 2 条（只剩 `brand_rank_in_store` 和 `monthly_sales_change`），`formula_cumulative_sales` 原样写进了 model TML。
2. 运行 Microsoft 导出，再导入回来：

   ```bash
   cd ../microsoft && uv sync
   uv run ossie-microsoft export -i ../ossie/examples/tpcds_semantic_model.yaml -o /tmp/m.bim --report /tmp/m.json
   uv run ossie-microsoft import -i /tmp/m.bim -o /tmp/back.yaml
   ```

   对比 `/tmp/back.yaml` 中三个窗口指标的表达式：BLANK() 的 annotations 是否让原文回来了？
3. 运行 Tableau 的 `to-tds`，分别加 `--strict` 和 `--strict-kinds datatype_defaulted`，观察退出码的变化。
4. 阅读 `thoughtspot/docs/expression-mapping.md` 中窗口函数那一节，理解为什么只有 `FIRST_VALUE … OVER` 在 2026-07-30 的返工后保留了 direct 判定。
5. 阅读 `microsoft/src/ossie_microsoft/_sql_to_dax.py` 的模块文档字符串，列出它支持的全部 SQL 形状，再解释为什么 `SUM(a) - SUM(b)` 这样看似简单的表达式也被拒绝。提示：在 DAX 里 BLANK 参与减法时按 0 处理，而 SQL 的 NULL 会让整个结果为 NULL。
