# 01 · Ossie 规范体系与核心数据模型（Layer 1）

> 本篇对应源码：`core-spec/spec.md`（1084 行）、`core-spec/spec_layers.md`、`core-spec/expression_language.md`（876 行）、`core-spec/extended_metadata.md`、`core-spec/ossie-schema.json`、`core-spec/spec.yaml`、`core-spec/grammar/OssieExpression.g4`。
>
> 读完本篇你应当能回答：
> 1. Ossie 规范由哪几层组成？每层解决什么问题、彼此依赖关系如何？
> 2. 一份 Ossie 文档（YAML/JSON）里有哪些对象？每个属性是什么意思？哪些是必填？
> 3. 为什么要区分「源列（source column）」「字段（field）」「指标（metric）」三级名字？
> 4. 数据集级指标与模型级指标有什么区别？9 条 Metric Scoping 规则分别防止了什么错误？
> 5. `AGG` / `METRIC` 为什么要被保留？`FILTER (WHERE …)` 与 `WHERE` 有何不同？
> 6. `OSSIE_SQL_2026` 表达式语言为何要"钉死" `DATEDIFF`、`ROUND`、`/`、`DAYOFWEEK` 的语义？
> 7. `nonportable_extensions` / `nonportable_dialects` 是怎样同时满足"可移植"和"厂商私有信息不丢"的？

---

## 1. 规范的整体结构：为什么分四层

### 1.1 一句话定位

Ossie 规范把"语义层"这个概念拆成**四个可以独立实现、独立合规的层次**。厂商可以只实现第 1 层（只读写模型文件），也可以一路实现到第 3 层（能回答宽表查询）。分层的根本原因是：**不同厂商在语义层能力上差距极大**——有的只有"指标目录"（Catalog 类工具，如 Atlan、Ataccama），有的有完整查询引擎（Snowflake Semantic View、Databricks Metric View、Cube），有的只有本体建模（OWL/LinkML/RelationalAI）。如果规范是一个整体，只有少数厂商能"合规"；分层后，每家都能找到自己能声明合规的层次，互操作的门槛大幅降低。

### 1.2 四层架构图

```mermaid
flowchart TB
    subgraph L4["Layer 4 · 本体层 Ontology（ontology/ontology.md）"]
        direction LR
        C["Concept<br/>EntityType / ValueType"] --- R["Relationship<br/>roles + multiplicity"]
        MAP["Ontology Mapping 文档<br/>concept/object/referent/link"]
    end
    subgraph L3["Layer 3 · 宽表查询接口 Wide Table（wide_table_semantics.md）"]
        direction LR
        Q3["JSON 查询绑定<br/>dimensions / metrics / filter"] --> WT["逻辑宽表<br/>按路径+组件+合并键求值"]
    end
    subgraph L2["Layer 2 · 关系查询接口 Relational（relational_semantics.md）"]
        direction LR
        MEAS["measure 列类型<br/>METRIC() 定义 / AGG() 求值"] --> G["G1 任意切片 · G2 不重复计数"]
    end
    subgraph L1["Layer 1 · 模型定义 Model Definition（spec.md + expression_language.md）"]
        direction LR
        DS["datasets / fields"] --- REL["relationships"] --- MET["metrics"]
        EXPR["OSSIE_SQL_2026 表达式语言"]
    end
    L4 -- "映射到 semantic_model_ref" --> L1
    L3 -- "在 L1 模型上编译" --> L1
    L3 -. "宽表 ≠ 度量关系<br/>但可降级为 L2 SQL" .-> L2
    L2 -- "数据集即 measure relation" --> L1
```

### 1.3 各层职责对照表

| 层 | 规范文件 | 回答的问题 | 典型实现者 | 合规的最小动作 |
|---|---|---|---|---|
| L1 模型定义 | `spec.md`、`expression_language.md`、`ossie-schema.json` | "模型长什么样？字段/指标/关系如何声明？" | 所有转换器、目录产品 | 能读写通过 `validate.py` 的文档，且对 `nonportable_*` 做到"不认识也保留" |
| L2 关系查询 | `relational_semantics.md` | "在 SQL 里，度量（measure）是什么类型？如何在任意分组下正确求值、并保证 Join 后不重复计数？" | SQL 引擎/语义视图（Snowflake、Databricks、DuckDB 参考实现） | 通过 `compliance/query/*.ost`（38 个用例） |
| L3 宽表查询 | `wide_table_semantics.md` | "给我维度 A、B 和指标 M、N，过滤 F —— 结果是什么？" | BI 工具、AI Agent、Cube/Databricks 编译器 | 通过 `compliance/wide_table/*.ost`（49 个用例） |
| L4 本体 | `ontology/ontology.md` | "这些表/字段在业务上代表什么概念？概念之间是什么关系？" | OWL/LinkML/SHACL/RelationalAI/NVIDIA 等 | 本体文档 + 映射文档通过校验 |

### 1.4 层之间的依赖与"降级"原则

`spec_layers.md` 强调的几个关键原则（源码原文含义整理）：

1. **下层不依赖上层**：L1 可单独存在；L2 的"数据集是 measure relation"只依赖 L1；L3 在 L1 模型之上定义，结果可以被编译成 L2 风格的 SQL（OST 里的 `lower` 内建命令就是这么做的）；L4 通过 `semantic_model_ref` 指向 L1 文档。
2. **L3 宽表不是 L2 的 measure relation**：宽表查询返回的分组集合会随"选了哪些指标"而变化（S5：组合键是各分支键的并集），违反了 measure relation 的"一个固定的行多重集"条件（`spec.md`「Measure Relation as a source」条件 1）。这一点在规范中被反复强调，是理解 L2/L3 区别的钥匙。
3. **模型声明 ≠ 查询**：`expression_language.md` 明确表达式语言只用于**声明**模型；注册一个方言（如 `SNOWFLAKE`）不代表 Ossie 支持用该方言查询。

---

## 2. 一份 Ossie 文档的完整结构

### 2.1 根对象（Semantic Model）

自 `0.3.0.dev0` 起，**每个 JSON/YAML 文档只表示一个语义模型**，模型属性直接放在根上（早期的 `semantic_model: [...]` 数组已被移除，属于破坏性变更）。

| 属性 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `version` | string | 是 | 规范版本，当前只能是 `0.3.0.dev0`（Python SDK 用 `Literal["0.3.0.dev0"]` 强约束） |
| `name` | string | 是 | 模型唯一标识 |
| `description` | string | 否 | 人类可读描述 |
| `ai_context` | string / object | 否 | 给 AI 的上下文（指令、同义词、示例问题） |
| `datasets` | array（非空） | 是 | 逻辑数据集（事实表/维表） |
| `relationships` | array | 否 | 数据集间的等值连接关系 |
| `metrics` | array | 否 | **模型级**指标（跨数据集） |
| `nonportable_extensions` | array | 否 | 厂商私有属性 |

> 规范**不定义"捆绑格式"（bundle）和跨模型引用**。多个模型 = 多个文档。迁移旧文档时"不得静默只取第一个模型，也不得在拆分时覆盖文件"——这条规则直接影响了转换器（例如 ossie-converters 中各转换器对多模型输入的处理）。

![文档对象结构](images/01-document-structure.svg)

### 2.2 对象模型总图（类图）

```mermaid
classDiagram
    direction LR
    class SemanticModel {
        +version: "0.3.0.dev0"
        +name: string
        +description?: string
        +ai_context?: string|AIContext
        +datasets: Dataset[1..*]
        +relationships?: Relationship[]
        +metrics?: Metric[]  «模型级»
        +nonportable_extensions?: Extension[]
    }
    class Dataset {
        +name: string
        +source: string  «表/视图/查询»
        +primary_key?: string[]  «字段名，各出现一次»
        +unique_keys?: string[][]
        +description?: string
        +ai_context?
        +fields?: Field[]
        +metrics?: Metric[]  «数据集级»
        +nonportable_extensions?
    }
    class Field {
        +name: string
        +expression: Expression
        +dimension?: Dimension
        +label?: string
        +display_name?: string
        +description?: string
        +datatype?: DataType
        +ai_context?
        +extended_metadata?: FieldExtMeta
        +nonportable_extensions?
    }
    class Metric {
        +name: string
        +expression: Expression
        +display_name?: string
        +description?: string
        +datatype?: DataType
        +ai_context?
        +extended_metadata?: MetricExtMeta
        +nonportable_extensions?
    }
    class Relationship {
        +name: string
        +from: string
        +to: string
        +from_columns: string[]
        +to_columns: string[]
        +cardinality?: ManyToOne|OneToMany|OneToOne
        +ai_context?
        +nonportable_extensions?
    }
    class Expression {
        +sql?: string  «OSSIE_SQL_2026，唯一可移植形式»
        +nonportable_dialects?: DialectExpr[]
    }
    class DialectExpr {
        +dialect: string  «自由字符串»
        +expression: string
    }
    class Dimension {
        +is_time?: bool  «严格布尔»
    }
    class Extension {
        +vendor_name: string
        +data: object  «任意 JSON»
    }
    SemanticModel "1" *-- "1..*" Dataset
    SemanticModel "1" *-- "*" Relationship
    SemanticModel "1" *-- "*" Metric : 模型级
    Dataset "1" *-- "*" Field
    Dataset "1" *-- "*" Metric : 数据集级
    Field *-- Expression
    Metric *-- Expression
    Expression *-- "*" DialectExpr
    Field *-- Dimension
    Relationship ..> Dataset : from/to
```

### 2.3 一个最小但完整的示例

```yaml
version: 0.3.0.dev0
name: sales
datasets:
  - name: orders
    source: sales.public.orders        # 源：库.模式.表
    primary_key: [order_id]            # 字段名，不是源列名
    fields:
      - name: order_id
        expression: { sql: o_orderkey }
      - name: customer_id
        expression: { sql: o_custkey }
      - name: net_amount
        expression: { sql: amount - discount }
        datatype: Decimal
      - name: order_date
        expression: { sql: o_orderdate }
        datatype: Date                 # is_time 默认推导为 true
    metrics:                           # 数据集级：单段名 + source.column
      - name: total_net
        expression: { sql: SUM(net_amount) }
  - name: customers
    source: sales.public.customers
    primary_key: [id]
    fields:
      - name: id
        expression: { sql: c_custkey }
      - name: region
        expression: { sql: c_region }
relationships:
  - name: orders_to_customers
    from: orders
    to: customers
    from_columns: [customer_id]
    to_columns: [id]
    cardinality: ManyToOne             # 缺省即 ManyToOne
metrics:                               # 模型级：dataset.field + AGG(dataset.metric)
  - name: net_per_customer
    expression:
      sql: AGG(orders.total_net) / COUNT(DISTINCT customers.id)
```

---

## 3. 枚举：方言（Dialect）与数据类型（DataType）

### 3.1 方言是"开放字符串"，`OSSIE_SQL_2026` 不是方言条目

- `dialect` 是**自由字符串**——规范不维护封闭枚举，因此新厂商无需修改规范就能登记自己的方言（非规范性的目录在 `extensions/nonportable_dialects.md`）。
- `OSSIE_SQL_2026` 是**唯一**被规范定义语义的表达式语言，并且它**只写在表达式的顶层 `sql` 中**。
- 破坏性变更：在 `nonportable_dialects` 里放一个 `dialect: OSSIE_SQL_2026` 的条目，现在被视作与其它厂商条目一样**不透明**；以前"顶层 sql 对该条目具有权威性"的规则被删除。原因：避免同一份文档里出现两个"可移植"版本，消除歧义。

### 3.2 DataType：类型与角色分离

| DataType | 含义 |
|---|---|
| `String` | 变长 Unicode，长度/排序规则未指定 |
| `Integer` | 精确整数，宽度/符号未指定 |
| `Decimal` | 精确十进制，精度/标度未指定 |
| `Float` | 近似浮点 |
| `Boolean` | 二值逻辑 |
| `Date` | 日期，无时间 |
| `Time` | 一天中的时间，无日期/时区 |
| `DateTime` | 本地（民用）日期时间，无时区 |
| `DateTimeTz` | 带偏移或时区、可确定一个瞬时；不保证保留命名时区 |
| `Opaque` | **已知**但不在可移植词汇表内的类型（未知就省略 `datatype`）；厂商原生类型名可记录在 `nonportable_extensions` |

**`datatype` 与 `dimension.is_time` 的分工**（规范专门一节讨论）：

```mermaid
flowchart LR
    A["字段"] --> B{"显式设置了<br/>dimension.is_time?"}
    B -- "是" --> C["以显式值为准<br/>（true=时间维度）"]
    B -- "否" --> D{"datatype ∈<br/>Date/Time/DateTime/DateTimeTz?"}
    D -- "是" --> E["is_time 默认 true"]
    D -- "否/缺省" --> F["is_time 默认 false"]
    C --> G["角色问题（时间轴、时序 UI）<br/>看 is_time"]
    E --> G
    F --> G
    A --> H["类型问题（CAST、序列化）<br/>看 datatype；只有 is_time 时不推断标量类型"]
```

典型用例：`d_year` 是 `Integer` 但 `is_time: true`；审计列 `created_at` 是 `DateTime` 但 `is_time: false`。这一设计借鉴了 Snowflake Semantic View 的 `time_dimensions` 与 LookML 的 `dimension_group`。Python SDK 中 `OssieField.is_time_dimension()` 完整实现了这个推导逻辑，`OssieDimension.is_time` 使用 `StrictBool`，拒绝 `"yes"`、`1` 这类会被宽松解析的值。

---

## 4. 数据集（Dataset）

### 4.1 属性

| 属性 | 必填 | 要点 |
|---|---|---|
| `name` | 是 | 数据集唯一名 |
| `source` | 是 | 物理表/视图（`db.schema.table`）或查询；**本版本不支持以另一个数据集作为 source** |
| `primary_key` | 否 | 字段名数组，**每个字段只出现一次**；字段名大小写不敏感，`[email, EMAIL]` 视为重复 → 校验失败 |
| `unique_keys` | 否 | 二维数组，每个子数组是一组唯一键；重复声明同一组键只给**警告** |
| `fields` | 否 | 行级属性 |
| `metrics` | 否 | 数据集级指标 |

### 4.2 为什么主键这么重要

主键不仅是"文档信息"，它是**整个查询语义的地基**：

- L2 的"行身份（row identity）"与 Section 9 参考策略中"按键 k 去重的相关子查询"都依赖数据集主键（`ost/expander.py::_expand_join` 直接读取数据集的 `primary_key`）；
- L3 中 ManyToOne 路径判断、扇出（fan-out）安全性判断也依赖键；
- ossie-converters 中 Cube 转换器的 `FANOUT_UNSAFE_METRIC` 诊断同样依赖主键/关系基数。

因此"主键中字段重复"这种看似无害的错误被升级为**破坏性变更**——过去 `[a, a]` 让人以为声明了两列复合键，实际只有一列，下游会做出错误的去重。

---

## 5. 关系（Relationship）

```mermaid
flowchart LR
    subgraph orders["orders（from，多的一侧）"]
        oc["customer_id"]
        ov["variant_id"]
    end
    subgraph products["products（to，一的一侧）"]
        pid["id"]
        pv["variant_id"]
    end
    oc -- "from_columns[0] = to_columns[0]" --> pid
    ov -- "from_columns[1] = to_columns[1]" --> pv
```

要点：

1. **`from_columns`/`to_columns` 是字段名，不是源列名**（名字虽然叫 columns，这是历史遗留）。
2. 两数组**等长**且**按位置一一对应**（SDK 中 `OssieRelationship` 有 equal-arity 校验器；`validate.py` 有 `validate_relationship_column_arity`）。
3. `cardinality`：`ManyToOne`（默认，每个 from 行最多匹配一个 to 行）、`OneToMany`、`OneToOne`；**不支持多对多**。
4. 基数是**信息性**的：不蕴含参照完整性、不决定 JOIN 类型、不决定过滤传播方向。L3 规范据此自行规定：路径只能沿 ManyToOne/OneToOne 方向走，分支一律 LEFT JOIN。
5. 引入 `cardinality` 之前，很多消费者默认"from 就是多的一侧"；现在它们**必须读取**该属性（版本历史里专门提醒）。

SDK 实现细节：`from` 是 Python 关键字，所以模型里叫 `from_dataset`，`alias="from"`、`populate_by_name=True`；但在**文档输入**（`_DOCUMENT_INPUT` 上下文）中会拒绝 `from_dataset` 这个键，防止用户在 YAML 里写出两种拼法。

---

## 6. 字段（Field）与表达式对象（Expression）

### 6.1 字段属性

`name`、`expression`（必填）、`dimension`、`label`、`display_name`、`description`、`datatype`、`ai_context`、`extended_metadata`、`nonportable_extensions`。字段名与**同数据集**的数据集级指标名共享一个命名空间，不得冲突。

### 6.2 表达式对象

![表达式与方言选择](images/01-dialects.svg)

```yaml
expression:
  sql: DATE_TRUNC('month', order_date)       # 可移植形式（OSSIE_SQL_2026）
  nonportable_dialects:                       # 厂商变体（Ossie 视为不透明）
    - dialect: SNOWFLAKE
      expression: DATE_TRUNC('month', order_date)
    - dialect: BIGQUERY
      expression: DATE_TRUNC(order_date, MONTH)
```

规则：
- `sql` 与 `nonportable_dialects` **至少有一个**，任一可单独存在（SDK `OssieExpression` 的 model_validator 强制）。
- 字段表达式**只能是标量**（不含聚合），标识符指向**同数据集 source 的列**，不能引用其它字段，也不能引用 source 中的 measure 列。
- 只有顶层 `sql` 是可移植的；方言条目永远不能"顶替"它。
- 若同一表达式有多个方言版本，实现必须**确定性地**选择一个（各转换器因此都有明确的"方言优先级"，例如 Snowflake 转换器：`SNOWFLAKE` 条目 > 顶层 `sql` > `ANSI_SQL` > `OSSIE_SQL_2026` 条目 > 经翻译的 `BIGQUERY`）。

```mermaid
flowchart TD
    E["Expression"] --> S{"有顶层 sql?"}
    S -- "有" --> P["可移植：OSSIE_SQL_2026<br/>所有合规实现必须理解"]
    S -- "无" --> N["只有 nonportable_dialects<br/>→ 该成员不可移植"]
    E --> D["nonportable_dialects[]"]
    D --> V1["SNOWFLAKE"]
    D --> V2["DAX"]
    D --> V3["TABLEAU / …"]
    V1 & V2 & V3 --> O["对 Ossie 不透明<br/>实现可忽略，但必须保留"]
    P --> R["portability_report：<br/>MemberForm = OSSIE_SQL_2026"]
    N --> R2["MemberForm = ANSI_SQL / other<br/>计入 extension_share"]
```

---

## 7. 指标（Metric）与作用域规则（Metric Scoping）

### 7.1 两种指标

| | 数据集级（`datasets[].metrics`） | 模型级（根 `metrics`） |
|---|---|---|
| 表达式能引用 | 本数据集字段（单段名 `field`）；本数据集 source 列（`source.column`）；在 `AGG` 内引用 source 的 measure（`AGG(source.measure)`） | 任意数据集字段（必须 `dataset.field`）；在 `AGG` 内引用数据集级指标（`AGG(dataset.metric)`） |
| 是否跨数据集 | 否 | 是（经由关系） |
| 外部引用名 | `dataset_name.metric_name` | `metric_name` |

为什么要区分？**让数据集自己就是一个完整、可单独查询的 measure relation**（它自带指标），同时把"跨表计算"集中到模型层，由查询语义负责正确的连接与去重。这是 L2 的 Hyde & Fremlin "Measures in SQL" 思想在 L1 的落地。

### 7.2 九条规则逐条解读

![指标作用域](images/01-metric-scoping.svg)

```mermaid
flowchart TB
    subgraph DSM["数据集级指标的合法引用"]
        F1["field（单段，必须是本数据集声明的字段）"]
        F2["source.column（源列，source 大小写不敏感）"]
        F3["AGG(source.measure)（仅当 source 是 measure relation）"]
    end
    subgraph MSM["模型级指标的合法引用"]
        G1["dataset.field（必须限定）"]
        G2["AGG(dataset.metric)（唯一的指标引用方式）"]
    end
    X1["❌ 引用其它数据集字段"] -.-> DSM
    X2["❌ 未限定名指向源列"] -.-> DSM
    X3["❌ SUM(source.measure) / AGG(field) / AGG(metric)"] -.-> DSM
    X4["❌ 裸 orders.total_revenue / AGG(field) / AGG(模型级指标)"] -.-> MSM
    X5["❌ AGG(...) FILTER (WHERE ...)"] -.-> MSM
    X6["❌ 引用源列"] -.-> MSM
```

| # | 规则 | 防止的问题 |
|---|---|---|
| 1 | 数据集级指标只能引用本数据集字段（单段）与 `source.column` | 防止"伪数据集级"指标偷偷跨表，导致单独查询该数据集时无法求值 |
| 2 | 未限定名必须是声明字段；源列必须用 `source.` 限定；`source.amount` 即使有同名字段也指源列 | 消除"字段 amount 与源列 amount 同名"时的二义性 |
| 3 | `source` 不是保留字；若数据集声明了名为 `source` 的字段，则 `source` 指该字段，此时指标无法引用源列 | 兼容已有命名，规则确定 |
| 4 | 同一数据集内字段名与数据集级指标名共享命名空间、必须唯一 | 避免 `AGG(x)` / 维度 `x` 歧义 |
| 5 | 模型级指标必须 `dataset.field`，不得引用源列 | 模型级只看"公共接口"（字段），不穿透数据集 |
| 6 | 模型级指标可 `AGG(dataset.metric)`，参数必须是单个引用、不得带 FILTER；其它方式引用指标均非法 | 确保被复用的数据集指标在**自身的行身份**上求值，保留"不重复计数"保证 |
| 7 | 数据集级指标在 source 为 measure relation 时可 `AGG(source.measure)`；否则不得调用 `AGG` | 防止把 measure 当普通列再 `SUM` 一遍（双重聚合） |
| 8 | 调用 `AGG` 的数据集级指标是**派生 measure**；`AGG(source.measure)` 是"组合"而非"当场求值"，在消费查询的上下文里求值 | 保证派生指标在任意切片下仍然正确，并继承 source measure 的去重保证 |
| 9 | 文档校验只检查 `AGG` 调用**形式**；生成 SQL 的消费者必须拒绝"在 AGG 外引用 measure""对非 measure 列调用 AGG"，**不得把 AGG 替换为普通聚合** | 规范无法知道 source 哪些列是 measure，于是把语义检查责任交给消费者，并明令禁止"静默降级" |

### 7.3 "Measure Relation 作为 source"的四个条件

只有满足下列条件的 source 才算 measure relation（从而允许 `AGG(source.measure)`）：

1. **一个行多重集**：无论查询选了几个 measure，相同分组+过滤下返回相同的组（closure 推论 8.4）；
2. **每个 measure 可被每个非 measure 列分组/过滤**；
3. **measure 求值**：每个 measure 聚合的行在定义处固定，具有不被查询改变的行身份；
4. **Join**：与其它关系连接后，每个 measure 在每个组中至多聚合其每行一次。

**L3 宽表不满足条件 1**，因此宽表不是 measure relation；而"带数据集级指标的 Ossie 数据集"本身是 measure relation（L2 Section 3.4）。

---

## 8. 名字解析（Name Resolution）——三级名字

### 8.1 三级名字架构图

```mermaid
flowchart BT
    subgraph S["① 源列（不在文档中声明）"]
        c1["o_orderkey"]
        c2["o_custkey"]
        c3["o_totalprice"]
        c4["total_cents"]
        cm["total_revenue (measure 列)"]
    end
    subgraph F["② 数据集字段（公共接口）"]
        f1["order_id := o_orderkey"]
        f2["customer_id := o_custkey"]
        f3["total_amount := o_totalprice"]
        f4["total_usd := total_cents / 100.0"]
    end
    subgraph M["③ 指标"]
        m1["数据集级：SUM(total_usd) / SUM(source.o_totalprice) / AGG(source.total_revenue)"]
        m2["模型级：SUM(orders.total_usd) / AGG(orders.m)"]
    end
    K["primary_key / unique_keys<br/>relationships.from/to_columns"]
    S --> F
    F --> M
    S -. "仅数据集级指标可经 source. 访问" .-> m1
    F --> K
```

![三级名字解析](images/01-name-resolution.svg)

### 8.2 名字出现位置与含义（规范原表）

| 名字出现在 | 指向 |
|---|---|
| 字段 `expression` | 同数据集 source 的**非 measure 列** |
| `primary_key`、`unique_keys` | 同数据集的**字段** |
| `relationships[].from_columns` / `to_columns` | from / to 数据集的**字段** |
| 数据集级指标 | 未限定：本数据集字段；`source.column`：源的非 measure 列；`AGG` 内 `source.measure`：源的 measure 列 |
| 模型级指标 | `dataset.field`；`AGG` 内 `dataset.metric` |

### 8.3 为什么这么设计（动机）

- **封装**：字段是数据集的"公共接口"，就像视图的 SELECT 列表。键、关系、模型级指标都只能看到接口，物理表改名（`o_totalprice`→`totalprice`）只需改字段表达式，其它地方不受影响。
- **转换器正确性**：历史上一些转换器把这些名字当作源列读取，导致在重命名字段的模型（`examples/renamed_fields.*`）上产生错误 SQL。该规则被列为**破坏性变更**，要求所有转换器改为按字段解析。
- **编译规则**：直接对源表生成 SQL 的消费者需把字段引用替换为字段表达式、把 `source.column` 替换为 `column`：`SUM(orders.total_amount)` → `SUM(o_totalprice)`；`AGG(source.total_revenue)` → `AGG(total_revenue)`。
- **当前版本不支持**：字段引用字段、指标引用指标（除 `AGG(dataset.metric)`）、数据集以数据集为源。这些"未来可能加入"的限制让第一版语义保持封闭、可验证。

---

## 9. 扩展元数据（Extended Metadata）

`extended_metadata` 是**不改变查询结果**的展示约定（实现**不得**因设置它而改变结果）。

| 属性 | 适用 | 取值 |
|---|---|---|
| `group_labels` | 字段、指标 | 字符串数组（文件夹，不构成层级/下钻路径） |
| `hidden` | 字段、指标 | bool；**不是访问控制**，消费者不得依赖其保护数据 |
| `desired_direction` | 仅指标 | `higher_is_better` / `lower_is_better` / `neutral` |
| `default_aggregation` | 仅字段 | `sum/avg/min/max/count/count_distinct/median/stddev/variance/none` |
| `default_time_granularity` | 仅字段 | `day/week/month/quarter/year/auto` |

设计原则（`extended_metadata.md`）：
1. **非执行性**；
2. **显式 vs 未设置**：当"什么都不做"与"无偏好"不同时，词汇表专门给出一个值（`none`、`auto`），省略表示无偏好；
3. **封闭词汇表**：消费者要据此行动的值采用封闭枚举，未知值直接校验失败；放错对象（如字段上的 `desired_direction`）是 schema 错误。

为什么方向放在指标而不是字段：同一个字段可支撑方向相反的指标（收入 vs 退款）。第二部分（`display_format`、`default_sort`、`semantic_type`、`measurement`、术语表引用、本地化）在后续 PR 中。

---

## 10. 非可移植扩展（nonportable_extensions）

### 10.1 三条可移植性铁律

1. 核心语义**不得依赖**扩展；schema 与合规测试在忽略扩展区的情况下定义与验证可移植行为；
2. 只经由扩展定义的行为是非可移植的，**不得**被宣传为可移植 Ossie 行为；
3. 生产者**应**优先用核心构造表达语义，而不是在扩展里重复。

### 10.2 结构与 JSON 可表示性

```yaml
nonportable_extensions:
  - vendor_name: SNOWFLAKE      # 自由字符串
    data:                        # 任意 JSON 对象，可为 {}
      _v: 1
      some_setting: value
      nested: { option: true }
```

- 消费者**必须保留**不理解的 `data`，**可以**忽略；
- `data` 内的 `null` **按原样保留**（与核心可选字段的"null 即省略"不同）——SDK 的 `OssieAIContextObject` 与扩展对象都实现了"额外键中的 null 保留"；
- `data` 必须可 JSON 表示：日期、时间戳、非有限浮点（NaN/Inf）都是 schema 错误。规范专门列表提醒 YAML 陷阱：`yes/NO` 可能变布尔、`010` 可能变 8、`1e3` 可能变数字、`2024-01-01` 会变日期——**要防御性加引号**。

### 10.3 "暂存协议（stash）"——扩展区的实际用途

![stash 协议](images/01-stash.svg)

```mermaid
sequenceDiagram
    participant V as 厂商 A 原生模型
    participant CA as 转换器 A
    participant O as Ossie 文档
    participant CB as 转换器 B
    participant W as 厂商 B 原生模型
    V->>CA: 导入（含 A 私有属性 X）
    CA->>O: 可移植部分 → 核心字段<br/>X → nonportable_extensions[vendor_name=A].data
    O->>CB: 导出到 B
    CB-->>W: 只用核心字段生成；A 的 data 不理解 → 忽略但保留在中间文档
    O->>CA: 回到 A（round trip）
    CA->>V: 从 data 中恢复 X（带 _v 版本号）→ 无损
```

ossie-converters 中大量转换器（Snowflake 的 `write_stash/read_stash`、ThoughtSpot、Microsoft、Tableau 等）都遵循这一模式：自身私有信息写入自己 `vendor_name` 的扩展区，并带 `_v` 版本号以便未来演进。

---

## 11. AI Context

```yaml
ai_context: "orders, purchases, sales"        # 简单字符串
# 或
ai_context:                                    # 结构化对象（推荐键）
  instructions: "Use this for sales analysis"
  synonyms: [orders, purchases, sales]
  examples: ["Show total sales last month"]
```

它出现在模型、数据集、字段、指标、关系上，是 Ossie "让 AI 不再猜语义"这一目标的直接载体——Agent 可以把同义词、示例问题与指令一起作为检索/提示上下文，避免把"revenue"错误映射到"gross_sales"之类的幻觉。SDK 的 `OssieAIContextObject` 是 `frozen` 且 `extra="allow"`，即推荐键以外的自定义键也被保留。

---

## 12. 表达式语言 OSSIE_SQL_2026

### 12.1 定位与设计原则

- 基于 **ANSI SQL:2003 Core**（ISO/IEC 9075-2:2003），另外**必须**支持可选特性 **T612**（聚合 `FILTER (WHERE …)`）；
- 只用于**逻辑层声明**（指标、字段、过滤），不是查询语言；
- 四原则：可移植、熟悉、面向分析、可扩展。

### 12.2 支持 / 不支持的构造

```mermaid
mindmap
  root(("OSSIE_SQL_2026"))
    支持
      列/指标引用
      算术 + - * / %
      比较 = <> != < > <= >=
      AND OR NOT
      BETWEEN / IN 值列表
      LIKE / ILIKE
      IS NULL / IS DISTINCT FROM
      CASE WHEN
      聚合函数 + FILTER
      窗口函数 OVER
      标量函数（日期/字符串/数学/类型转换）
    不支持
      SELECT FROM JOIN
      GROUP BY（由粒度控制）
      WHERE（用 filter 属性）
      子查询 / CTE
      UNION INTERSECT EXCEPT
      DDL / DML
      指标外的 AGG
      METRIC（保留）
```

### 12.3 标识符与命名空间

- 标识符遵循 ANSI SQL，**最长 128 字符**（保守兼容多数厂商）；
- 非引用标识符大小写不敏感（`id`=`Id`=`ID`）；引用标识符精确匹配（`"id"` 不匹配规范化后的 `ID`）；
- **规范化标识符**：非引用 → 大写；引用 → 去引号并反转义；
- 函数名大小写不敏感；引号字符为 ANSI 双引号。

### 12.4 运算符优先级（高 → 低）

1. `()` → 2. 一元 `+ -` → 3. `* / %` → 4. `+ -` → 5. 比较（含 `LIKE/ILIKE/IN/BETWEEN/IS NULL/IS DISTINCT FROM`）→ 6. `NOT` → 7. `AND` → 8. `OR`

ANTLR 文法（`grammar/OssieExpression.g4`）中值得注意的实现选择：`caseInsensitive=true`；函数名宽松（不在文法中枚举函数）；`||` 与 `+/-` 同级；**不允许链式比较**（`a < b < c` 是语法错误）。文法是"工具辅助"，与文档冲突时以文档为准。

### 12.5 聚合函数与 `FILTER (WHERE …)`

| 类别 | 函数 | 等级 |
|---|---|---|
| 核心 | SUM、COUNT、COUNT(DISTINCT)、AVG、MIN、MAX | REQUIRED |
| 统计 | STDDEV、VARIANCE 等 | REQUIRED |
| 百分位 | MEDIAN、PERCENTILE_CONT/DISC | REQUIRED |
| 近似 | APPROX_COUNT_DISTINCT、APPROX_PERCENTILE | RECOMMENDED |
| 条件聚合 | `FILTER (WHERE …)` | REQUIRED |

**`FILTER` 的关键语义**：作用于聚合的**输入**，不是查询级 `WHERE`，因此**永不删除输出组**。转换器/引擎**不得**把内在 FILTER 谓词改写成查询级 WHERE（会改变组成员）。可改写为 `CASE`（无 `ELSE`）：

```sql
SUM(amount) FILTER (WHERE status = 'completed')
  --> SUM(CASE WHEN status = 'completed' THEN amount END)
COUNT(*) FILTER (WHERE status = 'completed')
  --> COUNT(CASE WHEN status = 'completed' THEN 1 END)
```

> 注意：**写 `ELSE 0` 会破坏 AVG/MIN/MAX/COUNT**；该等价对不忽略 NULL 的聚合（如 `ARRAY_AGG`）不成立。

**可分解性参考**（用于多阶段聚合/预聚合）：

| 类别 | 函数 | 含义 |
|---|---|---|
| 分布式 Distributive | SUM、COUNT、MIN、MAX | 子结果可直接再聚合 |
| 代数式 Algebraic | AVG、STDDEV、VARIANCE | 需保存固定个数的中间量（如 sum+count） |
| 整体式 Holistic | MEDIAN、PERCENTILE、COUNT DISTINCT | 不能由子结果合并 |
| 草图 Sketch | APPROX_COUNT_DISTINCT、APPROX_PERCENTILE | 可借助草图结构合并 |

这张表直接被 Cube 转换器的"跨 cube 复合指标分解"、Databricks 的指标视图翻译等使用，用于判断能否安全地拆分到不同粒度。

### 12.6 `AGG` 与 `METRIC`：为什么保留

```mermaid
flowchart LR
    A["聚合表达式 e<br/>如 SUM(amount)"] -- "METRIC(e)<br/>（L2 查询中定义 measure）" --> M["measure 列<br/>（未求值的聚合）"]
    M -- "AGG(m)<br/>（在查询上下文中求值）" --> V["值"]
    DSM["数据集级指标 expression<br/>= METRIC 的操作数"] -. "等价于" .-> A
```

- `AGG` 保留用于**求值 measure**；本版本只允许两种用法：模型级 `AGG(dataset.metric)`、数据集级 `AGG(source.measure)`，都不带 FILTER；
- `METRIC` 保留用于**定义 measure**，属于 L2 查询；OSSIE_SQL_2026 表达式**不得**调用 `METRIC`。数据集级指标 `total_revenue: SUM(amount)` 等价于 L2 的 `METRIC(SUM(amount)) AS total_revenue`，写成 `METRIC(SUM(amount))` 反而非法；
- 保留覆盖所有大小写（`agg`、`Agg`），但不妨碍字段/列命名为 `agg`、`metric`；
- 兼容性：旧表达式若有同名自定义函数，需改名或改写为厂商方言。

### 12.7 被"钉死"的语义（破坏性变更的根源）

不同引擎对以下函数/运算行为不同，**同一个指标在不同引擎上会算出不同数字**——这正是"指标漂移"的技术根源之一。Ossie 选择把它们钉死，并给出等价改写，让转换器可以在目标引擎上生成等价表达式：

| 项目 | Ossie 规定 | 引擎差异示例 | 等价改写 |
|---|---|---|---|
| `DATEDIFF(part, s, e)` | 计数跨越的 `part` **边界**数（= 截断到 part 后的整单位差）；周从周一开始；e<s 时为负 | 有的引擎计"完整经过单位" | 见 `extensions/function_mappings.md` |
| `ROUND(x, d)` | **四舍五入远离零**（`ROUND(2.5,0)=3`，`ROUND(-2.5,0)=-3`） | 银行家舍入（half-to-even） | `SIGN(x)*(FLOOR(y)+CASE WHEN y-FLOOR(y)>=0.5 THEN 1 ELSE 0 END)/f`，`y=ABS(x)*f` |
| `/` | **真除法**（`5/2=2.5`） | 整数除法 | `CAST(x AS DECIMAL(p,s))/y` 或 `CAST(x AS DOUBLE)/y` |
| `DAYOFWEEK` | **ISO 8601**：周一=1 … 周日=7 | 周日=1、周日=0 等 | 等价表达式 |
| 窗口 `ORDER BY` NULL 位置 | 未写 `NULLS FIRST/LAST` 时 NULL 视为最大（ASC 末尾、DESC 开头） | 各引擎默认不同、可被会话修改 | 引擎无该子句时插入排序键 `CASE WHEN e IS NULL THEN 1 ELSE 0 END`；无法插入时**必须报错** |

> 这些规则体现了 Ossie 的核心价值观：**宁可报错，也不静默给出不同的答案**。

![被钉死的跨引擎语义](images/01-pinned-semantics.svg)

### 12.8 方言扩展与合规等级

- 实现**应总是**支持 Ossie 方言，其它方言**可**忽略；同一表达式多方言时须确定性选择；未知值默认透传。
- 合规等级：**MUST**（REQUIRED 函数）、**SHOULD**（RECOMMENDED 函数）、**MAY**（方言扩展，需文档化为方言特定）。

---

## 13. 版本历史与破坏性变更汇总

```mermaid
timeline
    title Ossie 规范演进
    2025-12-11 : 0.1.1 首个发布 : 数据集/关系/字段/指标 : 多方言表达式 : 厂商扩展框架 : AI 上下文
    0.2.0.dev0 : 未发布即被替换
    0.3.0.dev0（开发中） : custom_extensions → nonportable_extensions（data 为对象） : dialects → nonportable_dialects : 根即模型（移除 semantic_model 数组） : 名字解析改为字段 : AGG / source.column : DATEDIFF·ROUND·/·DAYOFWEEK 语义钉死 : 主键字段不可重复 : cardinality : display_name + extended_metadata
```

| 变更 | 类型 | 对转换器的影响 |
|---|---|---|
| `custom_extensions` → `nonportable_extensions`，`data` 由 JSON 字符串变为对象 | 破坏 | 旧名不再接受；data 中日期/时间戳/NaN 为错误 |
| `dialects` → `nonportable_dialects` | 破坏 | 仅键名变化 |
| `OSSIE_SQL_2026` 方言条目变为不透明 | 破坏 | 需把文本迁移到顶层 `sql` |
| 移除 `semantic_model` 数组 | 破坏 | 一文档一模型；多模型拆分为多文档 |
| `DATEDIFF`/`ROUND`/`/`/`DAYOFWEEK` 语义 | 破坏 | 目标引擎默认不同时须生成等价表达式 |
| 键/关系/指标引用字段而非源列 | 破坏 | 转换器须按字段解析 |
| 主键/唯一键字段不可重复 | 破坏 | 原来"看似复合键"的文档现在失败 |
| `source.column`、`AGG(dataset.metric)`、`AGG(source.measure)` | 新增 | 新的引用形式 |
| `cardinality` | 新增 | 不再默认 from 为多侧 |
| `display_name`、`extended_metadata` | 新增 | 不改变查询结果 |

更详细的合并变更说明、动机与迁移影响见 `docs/spec_changes.md`。

---

## 14. Schema 与规范的一致性保障

```mermaid
flowchart LR
    MD["spec.md<br/>（规范性文本，权威）"] --> JS["ossie-schema.json<br/>（JSON Schema，机器校验）"]
    JS -- "scripts/generate-spec-types.py<br/>--check / --apply" --> SY["spec.yaml<br/>（枚举等派生视图）"]
    JS --> V["validation/validate.py<br/>第一步：schema 校验"]
    MD --> G["grammar/OssieExpression.g4<br/>（工具辅助）"]
    G --> GT["grammar-ci：valid.txt 66 条 / invalid.txt 25 条"]
    JS --> SDK["python/src/ossie/models.py<br/>Pydantic 模型（枚举与 schema 对齐）"]
    CI["CI：make spec-check"] -.-> SY
```

- `ossie-schema.json` 是结构约束的单一来源；`spec.yaml` 的枚举由 `scripts/generate-spec-types.py` 从 schema 生成，CI（`make spec-check`）用 `--check` 保证二者不漂移；
- 文法与表达式合规用例（`compliance/expressions/valid.txt`、`invalid.txt`）由 `grammar-ci` 工作流验证；
- 语义规则（schema 无法表达的，例如 9 条作用域规则、名字解析、主键重复）由 `validate.py` 的语义校验阶段实现，详见第 04 篇。

---

## 15. 小结：L1 的设计哲学

1. **字段即接口**：三级名字 + 封装，隔离物理变化；
2. **数据集自带度量**：数据集是 measure relation，模型级指标只能通过 `AGG(dataset.metric)` 复用，保证不重复计数；
3. **只有一种可移植形式**：顶层 `sql`；其它一切（方言、扩展）都是"可保留的不透明载荷"；
4. **钉死跨引擎差异**：用规范消灭"同指标不同数"；
5. **宁拒绝不出错**：无法等价表达时报错，而非静默降级；
6. **为 AI 留接口**：`ai_context`、`display_name`、`extended_metadata` 让 Agent 获得业务含义。

下一篇（02）将进入 L2/L3 查询语义——这是 Ossie 最"硬核"、也是它区别于"又一个 YAML 格式"的部分。
