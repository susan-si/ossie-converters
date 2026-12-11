# 02 · Ossie 查询语义：Layer 2 关系接口与 Layer 3 宽表接口

> 本篇对应源码：`core-spec/relational_semantics.md`（1386 行）、`core-spec/wide_table_semantics.md`（542 行），以及参考实现 `ost/src/ossie_ost/expander.py`（930 行，L2 展开）和 `ost/src/ossie_ost/lowering.py`（886 行，L3 降级）。
>
> 这两层是 Ossie 区别于"又一个 YAML 模型格式"的核心：**只交换定义是不够的，还要保证任何工具查询同一模型得到同一（且正确的）数字**。

---

## 1. 为什么需要"查询语义"

### 1.1 只有交换格式会发生什么

假设 Snowflake 与 Tableau 都导入了同一份 Ossie 模型，模型里有 `orders.total_revenue = SUM(amount)`。用户在两边都拖出"按地区的收入 + 按地区的工单数"：

- Tableau 自己生成 `orders JOIN support ON customer_id`，然后对 join 后的行做 `SUM(amount)`；
- 每个订单与多个工单配对，`SUM(amount)` 被放大——**扇出（fan-out）**；
- 两个独立事实表（orders、support）通过共享维度相连，`COUNT(ticket)` 同样被放大——**断层陷阱（chasm trap）**；
- Snowflake 那边如果使用的是语义视图引擎，会给出正确数字。

**同一模型、同一问题，两个数字**。这就是"指标漂移"在查询侧的根源：**纯 SQL 能给灵活性，但给不了正确性**（`relational_semantics.md` 第 1.1 节 原话）。

![扇出与断层陷阱](images/02-fanout-chasm.svg)

### 1.2 Ossie 的两种回答

```mermaid
flowchart LR
    subgraph Consumers["消费者"]
        BI["BI 工具<br/>（自己会写 SQL）"]
        AI["AI Agent / 即席查询<br/>（不想写 JOIN）"]
    end
    subgraph Ossie["Ossie 查询接口"]
        L2["Layer 2 关系接口<br/>标准 SQL + AGG(measure)<br/>消费者决定 JOIN"]
        L3["Layer 3 宽表接口<br/>{dimensions, metrics, filter}<br/>引擎决定 JOIN"]
    end
    BI --> L2
    AI --> L3
    L3 -- "降级（lowering）为 L2 查询" --> L2
    L2 --> ENG["引擎：每个 measure 在自己的源行上<br/>去重求值（G1 + G2）"]
```

| | Layer 2 关系接口 | Layer 3 宽表接口 |
|---|---|---|
| 面向 | 会自己生成 SQL 的 BI/AI 工具 | Agent、即席查询、没有自己数据模型的 BI |
| 查询形式 | 普通 SQL，只把原始聚合替换为 `AGG(name)` | 维度列表 + 指标列表 + 一个过滤表达式 |
| 谁选 JOIN | **消费者**（JOIN 是权威的） | **引擎**（按关系图自动寻路） |
| 正确性来源 | measure 类型 + 行身份 → G1/G2 | 复用 L2 的 `AGG()`（不新增求值规则） |
| 是否闭包 | 是（字段域不随 measure 变化） | **否**（组随所选指标变化） |
| 理论基础 | Hyde & Fremlin《Measures in SQL》arXiv:2406.00251 | 星型/多事实共享维度的经典 BI 语义 |

---

## 2. Layer 2：关系查询接口

### 2.1 设计原则

- **P1 透明的关系接口**：模型暴露为一组相关的 SQL 关系，多表结构不隐藏；带 measure 的关系在 join/filter/projection/子查询下可组合，标准 SQL 重写和优化依然成立（依赖闭包推论 第 8.4 节）。
- **P2 正确的度量**：引擎拥有 measure 的求值方式。消费者按名引用，**永不重建其计算**。
- **P3 最小消费者改动**：与普通聚合只差一个替换：原始聚合 → `AGG(name)`。

### 2.2 数据模型：关系、字段、度量、行身份

```mermaid
classDiagram
    class Relation {
        行的多重集
        列名唯一（字段与 measure 共享命名空间）
    }
    class FieldColumn {
        类型 T（标量）
    }
    class MeasureColumn {
        类型 T measure
        未求值的聚合计算
        +行身份（row identity）
    }
    class RowIdentity {
        不同源行 → 不同身份
        同身份 → 同一源行（聚合输入函数依赖于身份）
        可缺失（外连接补空行）
        定义时固定，查询不可改变
    }
    Relation "1" *-- "*" FieldColumn
    Relation "1" *-- "*" MeasureColumn
    MeasureColumn --> RowIdentity
    note for MeasureColumn "measure relation = 至少有一个 measure 列的关系"
```

**行身份是 measure 与原始聚合的唯一区别**：原始聚合把到达它的所有行都加起来，join 复制了行就会被放大；measure 记住了源行的身份，因此无论上游如何复制行，每个源行只聚合一次。

与 Ossie L1 模型的对应（第 3.4 节）：

| L2 概念 | Ossie L1 | 说明 |
|---|---|---|
| relation | `dataset` | 事实表或维表 |
| field | `field` | 标量列；`dimension.is_time` 等角色元数据 L2 不需要 |
| measure | **数据集级** `metric` | 其 expression 是 `METRIC()` 的操作数 |
| 行身份 | `primary_key` | 基础 measure 行身份的自然来源 |
| join relationship | `relationship` | `cardinality` 缺省为 `MANY_TO_ONE` |
| L1 表达式 | `expression.sql` | OSSIE_SQL_2026 |

> **模型级指标不会作为 measure 列暴露**（第 10.3 节）：它们没有声明的"家关系（home relation）"，其值随每个查询选择的 join 路径而变化，属于"漂浮 measure"，不属于 L2；它们由 L3 处理。

### 2.3 类型纪律：`T measure`

- **R1**：`T measure` 是新类型，SQL 运算符/函数对它未定义。不能作为标量运算的操作数、不能作为 `WHERE`/JOIN/`HAVING` 谓词、不能作为 `GROUP BY` 键；但可以**穿过 SELECT 列表**继续传递。
- **R2**：唯一把 `T measure` 转为 `T` 的运算是聚合函数 `AGG`，只在聚合上下文有效。

```sql
-- total_sales : int measure
SELECT total_sales + 1 FROM v;                       -- ❌ '+' 未定义于 (int measure, int)
SELECT total_sales FROM v GROUP BY total_sales;      -- ❌ 不能按 measure 分组
... JOIN w ON v.total_sales = w.total_sales;          -- ❌ 连接条件必须是 boolean
SELECT region, AGG(total_sales) FROM v GROUP BY region;  -- ✅
```

![T measure 生命周期](images/02-l2-types.svg)

### 2.4 `METRIC()` 定义 measure，`AGG()` 求值 measure

```mermaid
stateDiagram-v2
    [*] --> 聚合表达式: SUM(o_totalprice)
    聚合表达式 --> 基础measure: METRIC(e) AS total_revenue<br/>（仅作为未聚合 SELECT 的完整选择项）
    基础measure --> 派生measure: METRIC(AGG(total_revenue) / COUNT(DISTINCT order_id))
    基础measure --> 传播: 投影/WHERE/JOIN/子查询/CTE/视图<br/>（类型与行身份保持）
    派生measure --> 传播
    传播 --> 值: AGG(m)（聚合上下文：SELECT/HAVING/ORDER BY）
    值 --> [*]: 普通列，无特殊规则
```

`METRIC` 规则要点：
- 操作数必须是聚合表达式，且不得含 `METRIC`；
- `METRIC` **不是**聚合函数，它让操作数保持未求值，因此不会让外层查询变成聚合查询；
- 只能作为未聚合 `SELECT` 的**完整选择项**（可带别名）——本版本没有匿名 measure，`AGG(METRIC(...))` 非法；
- 源行与行身份从定义处的 `FROM` 子句捕获。

`AGG` 规则要点：
- `AGG(m)`：参数类型 `T measure` → 返回 `T`；
- 是聚合函数，出现位置与 `SUM` 相同（SELECT、HAVING、ORDER BY，不能在 WHERE/GROUP BY）；
- 参数只能是 measure 列引用（可带别名限定）；`AGG(a + b)` 非法，应写 `AGG(a) + AGG(b)`；
- 引擎可提供同义词（如 Databricks 的 `MEASURE()`），但可移植查询与合规测试使用 `AGG()`。

### 2.5 运算符语义总表

| 运算 | measure 列行为 |
|---|---|
| 未聚合 SELECT | 原样穿过（可改名，`*` 包含），可用 `METRIC()` 定义；出现 `AGG()` 即变为聚合查询 |
| 聚合 SELECT | measure 只能出现在 `AGG()` 内；裸 measure 报错 |
| WHERE | 普通谓词，在求值前过滤 measure 的输入行；`AGG()` 只能经标量子查询出现 |
| GROUP BY / GROUPING SETS / CUBE / ROLLUP | 只对字段分组；`GROUP BY ALL` 按非 measure 选择表达式分组 |
| HAVING / ORDER BY | 允许 `AGG()` |
| JOIN | 任意 join 类型/条件（基于字段）；每个 measure 保留自己的行身份并在求值前去重；在 measure 上 join 报错 |
| 子查询 / CTE | measure 以 `T measure` 类型与行身份传播 |
| 集合运算 / DISTINCT | 输入含未求值 measure 时**报错**（未求值 measure 没有值可比较/追加） |

JOIN 对 measure 输入行的三种影响（第 7.6 节）：

```mermaid
flowchart LR
    J["JOIN"] --> F["过滤：内连接未匹配行<br/>→ 从输入集中移除（同 WHERE）"]
    J --> D["复制：一个源行匹配多行<br/>→ 输入集中仍只出现一次（不放大）"]
    J --> N["补空：外连接 NULL 行<br/>→ 不来自任何源行，不贡献"]
```

### 2.6 求值语义（第 8.1 节，唯一规范性定义）

- **源行**：measure 定义处 `FROM` 产生的行，每行有不同的行身份；
- **派生（derivation）**：每个携带 m 的关系中的行，最多"派生自"一个 m 的源行；投影、WHERE（保留的行）、JOIN（携带 m 的一侧）、子查询/CTE/视图都保持派生关系；外连接中 m 一侧的补空行不派生自任何源行；自连接时每侧 measure 分别跟踪；
- **输入集**：聚合查询中，组 g 的 `AGG(m)` 输入集 = 至少有一个 g 中的行派生自它的 m 的源行集合；在该集合上求聚合，**每个源行贡献一次**；
- **空输入值**：输入集为空时，取宿主 SQL 方言中该聚合对空输入的标准值（`SUM/AVG → NULL`，`COUNT → 0`）；
- **输入集只影响 measure 看到的行，从不影响查询返回哪些行/组**——组由 join/filter/grouping 决定（标准 SQL），输入集为空的组保留并取空输入值。

### 2.7 两大保证与闭包推论

```mermaid
flowchart TB
    S["第 8.1 节 求值语义"] --> G1["G1 切片切块响应性<br/>WHERE 限制输入行、GROUP BY 决定报告层级<br/>表现与普通聚合一致"]
    S --> G2["G2 不重复<br/>任意 join 类型/基数下<br/>每个源行在每组至多贡献一次"]
    G2 --> FO["消灭扇出（fan-out）"]
    G2 --> CH["消灭断层陷阱（chasm trap）"]
    G1 --> C["第 8.4 节 闭包推论<br/>SELECT d, AGG(m1) 与 SELECT d, AGG(m2)<br/>返回相同的 d 值域"]
    C --> OPT["标准 SQL 重写/优化依然成立<br/>（如 Top-N 子查询折叠）"]
```

**消费者义务**（第 8.5 节）：
1. **只通过 `AGG()` 求值 measure**，不得从底层列重建（否则失去 G2）；
2. **不得在客户端对 `AGG()` 结果再聚合**（就像不能把各州的 `COUNT(DISTINCT)` 相加得到全国值），要换粒度就重新查询。

### 2.8 参考求值策略（第 9 节，非规范性）——Section 9 SQL 形状

把行身份具体化为**行身份键 k**（来自声明的主键或行号），对每个分组行用**相关标量子查询**"先去重到身份，再聚合"：

```sql
-- 对 spine（SELECT DISTINCT D FROM joined）的每一行求值：
SELECT agg(e1, ..., en)
FROM ( SELECT ANY_VALUE(e1) AS e1, ..., ANY_VALUE(en) AS en
       FROM joined
       WHERE k IS NOT NULL                         -- 丢弃补空行
         AND joined.D IS NOT DISTINCT FROM spine.D -- NULL 分组键匹配自己的组
       GROUP BY k )                                 -- 每个源行一行
```

```mermaid
flowchart LR
    subgraph joined["joined：查询的 join + filter 结果（带每个 measure 的键 k）"]
        r1["k=1, D=EAST, amt=100"]
        r2["k=1, D=EAST, amt=100 (join 复制)"]
        r3["k=2, D=EAST, amt=50"]
        r4["k=NULL, D=WEST (补空)"]
    end
    spine["spine = DISTINCT D<br/>{EAST, WEST}"]
    joined --> dedup["按 k 分组 + ANY_VALUE<br/>EAST: {k1:100, k2:50}<br/>WEST: {}"]
    spine --> dedup
    dedup --> agg["SUM：EAST=150（不是 250）<br/>WEST=NULL（空输入值，组保留）"]
```

`ANY_VALUE` 之所以安全：聚合参数在函数上依赖于 k（第 3.2 节）。`COUNT(*)` 也会先缩减为每 k 一行，因此计数的是不同源行。

**这一策略被 `ost/src/ossie_ost/expander.py::_expand_join`（第 562 行起）直接实现**——它读取 Ossie 数据集的 `primary_key` 作为 k，生成 joined CTE、spine 和相关子查询，在 DuckDB 上执行。详见第 05 篇。

![L2 参考求值策略](images/02-l2-evaluation.svg)

### 2.9 多表模型与一致性契约（第 10 节）

- **标准化的**：给定同一查询（同样的关系、join、join 类型、filter、分组），两个合规引擎对每个 measure 聚合**同一输入集**；measure 永不改变返回哪些行。
- **不标准化的**：工具生成哪个查询（选哪些关系、INNER 还是 LEFT、过滤如何传播）——这是工具的分析选择。
- **与传统 BI 语义层的区别**：查询的 `FROM`/JOIN 是权威的，引擎**不会**因所选 measure/字段而增删改 join；"随选择重新生成查询"是 L3 的职责。
- **家关系（home relation）**：依赖 join 才能正确求值的 measure，应定义在其定义本身就包含该 join 的关系上（如 `SUM(qty*price)` 定义在 `FROM orders JOIN products` 上）。跨事实的比率通过**一致维度桥**（附录 A.7 的 `region_metrics` 视图）定义成普通 measure relation。

### 2.10 模型发现（第 11 节）

| 发现内容 | 机制 | 要求 |
|---|---|---|
| 哪些列是 measure | `DESCRIBE`/`information_schema` 中类型加 `MEASURE` 标记，如 `DECIMAL MEASURE` | C6 必需 |
| 模型边界 | 基线（手工）/ 同一 schema（推荐）/ 显式 `MODEL='sales'` 标签（可选） | 推荐 |
| 关系 | 源关系上类型为 `RELATIONSHIP` 的表约束，`ALTER VIEW ... ADD CONSTRAINT departure_city MANY_TO_ONE RELATIONSHIP TO cities ON ...` | 推荐 |
| 描述性元数据 | label/description/synonyms 走常规列元数据；`ai_context`、扩展可带外 | 非规范 |

> 关系**不是外键**：不要求目标唯一、允许同字段上多个关系、纯信息性。关系挂在**源**上返回，避免共享维度被所有事实"扇入"。

### 2.11 合规条件 C1–C6

C1 类型纪律（R1/R2）· C2 运算符语义（含必须拒绝的构造）· C3 G1 · C4 G2（结果等于 第 9 节 参考策略）· C5 闭包 · C6 measure 可发现。

### 2.12 附录示例速览

| 示例 | 场景 | 说明的要点 |
|---|---|---|
| A.2 | Top-N 自连接过滤 | 闭包保证子查询排名的 `state_id` 与回连的完全一致；宽表接口无此保证 |
| A.3 | LOD 两阶段聚合 | 内层 `AGG` 按州去重，外层 `AVG` 是普通聚合 |
| A.4 | 多事实比率 | 多对多 join 不放大任一 measure |
| A.5 | 扇出到更细粒度表 | 订单 join 明细，收入仍按订单计一次 |
| A.6 | join 类型由工具选择 | INNER/LEFT 只决定行是否出现；共有行上 `AGG` 值相同 |
| A.7 | 一致维度桥 | 多事实 measure 定义在包含两侧 join 的视图上 |

### 2.13 开放问题（第 13 节）

行身份是否需要声明语法；顶层查询能否返回未求值 measure；如何经由 JDBC/ODBC 暴露 measure/关系/AI 元数据。超出范围：求值控制（总计、窗口、半可加）、参数化、ASOF/范围关系、提示、标准错误类、能力协商、可移植合规套件、行列级安全交互。

---

## 3. Layer 3：宽表查询接口

### 3.1 概念：一张"逻辑宽表"

模型中所有字段与指标构成一张逻辑宽表，引用形式：

| 列 | 引用 | 例子 |
|---|---|---|
| 字段 | `dataset.field` | `customers.region` |
| 数据集级指标 | `dataset.metric` | `orders.total_revenue` |
| 模型级指标 | `metric` | `revenue_per_customer` |

查询（JSON 绑定示意）：

```json
{
  "dimensions": ["customers.region"],
  "metrics": [
    {"metric": "orders.total_amount", "alias": "order_amount"},
    {"metric": "returns.total_amount", "alias": "return_amount"}
  ],
  "filter": "customers.segment = 'SMB'"
}
```

规则：至少一个维度或指标；按所有维度分组（类似 `GROUP BY ALL`）；只有维度时返回不同元组；只有指标时返回一行；输出名=别名或引用最后一段，规范化后必须唯一；`null` 值和不支持的键都是 `E_INVALID_QUERY`（**不得静默忽略**）。**不支持**：指标表达式、明细行列表、排序、limit、指标值谓词（附录 A.1 的未来扩展）。

### 3.2 设计原则

- **P1 复用 `AGG()`**：L2 已处理扇出与重复计数，L3 不新增求值规则；
- **P2 显式默认**：指标聚合的每一行都贡献（除非被过滤），未匹配行进入 NULL 组，所有指标的组都保留；
- **P3 拒绝不支持的情况**：未来可能支持的情况现在一律报错；
- **P4 语义与语法分离**：规范定义含义，绑定定义表示。

### 3.3 路径（第 4 节）

```mermaid
flowchart LR
    SS["store_sales"] -- "ManyToOne ✅ 可走" --> D["date_dim"]
    SS -- "ManyToOne ✅" --> ST["store"]
    ST -- "ManyToOne（closing_date）" --> D
    C["customers"] -. "反向（to→from）❌ 本版不支持" .-> O["orders"]
    O -- "ManyToOne ✅" --> C
    style D fill:#fdd
```

- **步（step）**：`ManyToOne`/`OneToOne` 时从 from 走到 to；`OneToMany`/`OneToOne` 时从 to 走到 from。若数据满足声明基数，每步对每个起点行最多匹配一行；
- **路径**：不重复数据集的步序列；到自身为空路径；
- **歧义**：X 到 Y 有两条以上路径 → `E_AMBIGUOUS_PATH`，**即使其中一条更短**（上图 store_sales→date_dim 有直接路径与经 store 的路径，二者冲突）；
- 一律 `LEFT JOIN`；自关系不参与路径；声明基数只影响"哪些路径存在"。

![L3 路径规则](images/02-l3-paths.svg)

### 3.4 降级（Lowering）流程

![L3 降级流程](images/02-l3-lowering.svg)

```mermaid
flowchart TD
    Q["宽表查询 {dimensions, metrics, filter}"] --> V["第 3 节 校验<br/>E_INVALID_QUERY … E_NAME_COLLISION"]
    V --> C["第 5.2 节 拆分组件<br/>数据集级指标 = 1 个组件<br/>模型级指标：每个聚合调用 = 1 个组件"]
    C --> R["第 5.3 节 可达性检查<br/>每个维度数据集、过滤数据集<br/>必须从每个指标的每个家数据集可达"]
    R --> B["第 5.4 节 按家数据集分支<br/>branch = 家数据集 + LEFT JOIN 树 + WHERE filter + GROUP BY dims"]
    B --> K["第 5.5 节 合并分支<br/>keys = 各分支维度元组 UNION（NULL 视为相等）<br/>缺失分支行 → 组件取空输入值"]
    K --> E["计算指标标量表达式<br/>按 第 3.6 节 输出列"]
    Q -->|"无指标"| A["第 5.6 节 锚点 anchor<br/>能到达所有其它维度数据集的那个维度数据集"]
    A --> B
```

#### 组件（component）

- **数据集级指标 `D.m`**：无论表达式多复杂（`SUM(revenue)/NULLIF(COUNT(*),0)`、带 FILTER、含 `AGG(source.measure)`），都只是**一个组件**、**一次 `AGG()` 调用**，家数据集为 D；
- **模型级指标**：每个聚合调用是独立组件，家数据集 = 其参数读取的那个数据集；FILTER 必须只读同一数据集；`AGG(D.m)` 是一个家为 D 的组件；
- **空输入值**：`SUM(x)`→NULL，`COUNT(*)`→0，`COALESCE(SUM(x),0)`→0，`SUM(revenue)/NULLIF(COUNT(*),0)`→NULL。

模型级指标中必须拒绝的形式：

| 形式 | 例子 | 错误码 |
|---|---|---|
| 聚合外的字段 | `SUM(orders.amount) * customers.rate` | `E_UNAGGREGATED_FINER_GRAIN_REFERENCE` |
| 窗口函数 | `SUM(orders.amount) OVER (...)` | `E_DEFERRED_WINDOWED_METRIC`（暂缓） |
| 聚合参数跨数据集 | `SUM(order_lines.quantity * products.price)` | `E_AMBIGUOUS_MEASURE_GRAIN`（暂缓） |
| FILTER 读其它数据集 | `SUM(orders.amount) FILTER (WHERE customers.region='WEST')` | `E_AMBIGUOUS_MEASURE_GRAIN` |
| 参数不读任何数据集 | `COUNT(*)` | `E_AMBIGUOUS_MEASURE_GRAIN`（应改为数据集级指标） |

**为什么每个组件在自己的分支独立求值？** 规范举例：`revenue_per_customer = SUM(orders.amount) / COUNT(DISTINCT customers.customer_id)`，组件 c1 在 orders、c2 在 customers。正确值 650/4=162.5（c2 计入没有订单的客户 C4）；若在一个 `orders JOIN customers` 查询里同时算两者，只会数到 3 个有订单的客户，得到 650/3——**错误**。

#### 分支 SQL 形状

```sql
SELECT <dimensions>, AGG(h.c1) AS c1, ..., AGG(h.cn) AS cn
FROM   <home dataset> h
LEFT JOIN <dataset 1> ON <relationship predicate>
...
WHERE  <filter>
GROUP BY <dimensions>
```

#### 多分支合并（三分支示例）

```sql
WITH keys AS (
  SELECT region FROM b_orders
  UNION SELECT region FROM b_returns
  UNION SELECT region FROM b_visits
)
SELECT k.region,
       o.total_revenue,                                   -- SUM：缺失时 NULL
       r.total_returns,                                   -- SUM：缺失时 NULL
       CASE WHEN v.present IS NULL THEN 0
            ELSE v.visit_count END AS visit_count         -- COUNT(*)：缺失时 0
FROM keys k
LEFT JOIN b_orders  o ON o.region IS NOT DISTINCT FROM k.region
LEFT JOIN b_returns r ON r.region IS NOT DISTINCT FROM k.region
LEFT JOIN b_visits  v ON v.region IS NOT DISTINCT FROM k.region;
```

关键细节：
- 每个分支选出常量 `1 AS present`，`present IS NULL` 表示**分支行缺失**（区别于"分支行存在但值在 NULL 组"）；
- 逐个 `FULL JOIN` 分支的计划必须与**已合并的键**比较（`COALESCE(a.region, b.region) IS NOT DISTINCT FROM c.region`），只与前一个分支比较会把一个键拆成两行（附录 B.2）；
- 无维度时每个分支一行，计划退化为 `CROSS JOIN`。

```mermaid
flowchart LR
    subgraph b1["b_orders"]
        o1["EAST 350"]
        o2["WEST 300"]
    end
    subgraph b2["b_returns"]
        r1["EAST 25"]
        r2["NORTH 10"]
    end
    b1 --> K["keys = UNION<br/>{EAST, WEST, NORTH}"]
    b2 --> K
    K --> RES["EAST | 350 | 25<br/>WEST | 300 | NULL<br/>NORTH | NULL | 10"]
```

#### 仅维度查询：锚点

无指标时，行来自**锚点**：能到达所有其它维度数据集的维度数据集；没有 → `E_NO_ANCHOR`，多个 → `E_AMBIGUOUS_PATH`；过滤数据集必须从锚点可达。过滤不影响锚点选择。

### 3.5 过滤器（第 3.4 节）

- 一个 L1 布尔表达式，聚合**前**求值；
- 所有字段引用必须属于**同一个**数据集（否则 `E_CROSS_DATASET_FILTER`）；
- 不含字段引用的过滤（`TRUE`、`1=0`）无数据集，在每个分支求值；
- 不得含聚合/指标（`E_AGGREGATE_IN_WHERE`）或窗口（`E_WINDOW_IN_WHERE`）；
- 对每个分支生效；对未匹配客户的订单，`customers.region <> 'WEST'` 会**删除**该订单（NULL 谓词），`customers.region IS DISTINCT FROM 'WEST'` 会**保留**。

### 3.6 保证 S1–S6

| 保证 | 内容 | 依据 |
|---|---|---|
| S1 保留家行 | 每个家行至少贡献一个组（不匹配进 NULL 组），除非被过滤；数据满足基数时恰好一个 | 家数据集出发的 LEFT JOIN |
| S2 不重复计数 | 家行在每组至多计一次 | L2 `AGG()` |
| S3 保留指标组 | 每个组的维度元组在合并后恰好出现一次 | 第 5.5 节 |
| S4 避免不安全再聚合 | 组件在所请求的粒度求值 | `AGG()` |
| S5 不静默出错 | 要么正确结果，要么报错 | 第 5.1 节 |
| S6 过滤不增加行 | 过滤不改变分支/锚点选择 | 各分支 WHERE |

### 3.7 宽表不是 SQL 关系（第 6.1 节）

在附录 B.1 数据上：
- `customers.region` + `orders.total_revenue` → EAST、WEST；
- `customers.region` + `returns.total_returns` → EAST、NORTH；
- 只要 `customers.region` → EAST、WEST、NORTH。

**组随指标变化 → 不满足闭包**。因此 L3 不暴露 measure 列也不暴露 `AGG()`；依赖闭包的工具（如折叠 Top-N）应使用 L2。想看全部维度值，可以加一个来自维度数据集的指标（如 `customers.customer_count`）。

### 3.8 何时直接使用 L2（第 7 节）

一对多路径（`movies.total_gross` 按 `actors.height`，经 `appearances`）、指标专属过滤、跨数据集过滤、保留所有维度值、`ORDER BY/LIMIT/HAVING/INNER JOIN`、在歧义路径中显式选择、明细行——这些 L3 都报错，L2 都能写，并且 `AGG()` 保证不重复计数。

### 3.9 错误码（按优先级，先命中者为准）

```mermaid
flowchart TD
    e1["1 E_INVALID_QUERY"] --> e2["2 E_EMPTY_AGGREGATION_QUERY"] --> e3["3 E_NAME_NOT_FOUND"] --> e4["4 E_METRIC_IN_DIMENSIONS"] --> e5["5 E_FIELD_IN_METRICS"]
    e5 --> e6["6 E_AGGREGATE_IN_WHERE"] --> e7["7 E_WINDOW_IN_WHERE"] --> e8["8 E_CROSS_DATASET_FILTER"] --> e9["9 E_NAME_COLLISION"]
    e9 --> e10["10 E_UNAGGREGATED_FINER_GRAIN_REFERENCE"] --> e11["11 E_DEFERRED_WINDOWED_METRIC"] --> e12["12 E_AMBIGUOUS_MEASURE_GRAIN"]
    e12 --> e13["13 E_NO_PATH"] --> e14["14 E_PARTIAL_DIMENSION_REACHABILITY"] --> e15["15 E_NO_ANCHOR"] --> e16["16 E_UNSUPPORTED_FILTER_PATH"] --> e17["17 E_AMBIGUOUS_PATH"]
```

| # | 代码 | 条件 |
|---|---|---|
| 1 | `E_INVALID_QUERY` | 格式错误或含不支持的部分/属性 |
| 2 | `E_EMPTY_AGGREGATION_QUERY` | 既无维度也无指标 |
| 3 | `E_NAME_NOT_FOUND` | 引用无法解析 |
| 4 | `E_METRIC_IN_DIMENSIONS` | 维度位置写了指标 |
| 5 | `E_FIELD_IN_METRICS` | 指标位置写了字段 |
| 6 | `E_AGGREGATE_IN_WHERE` | 过滤含聚合或指标 |
| 7 | `E_WINDOW_IN_WHERE` | 过滤含窗口函数 |
| 8 | `E_CROSS_DATASET_FILTER` | 过滤读取多个数据集 |
| 9 | `E_NAME_COLLISION` | 输出名重复 |
| 10 | `E_UNAGGREGATED_FINER_GRAIN_REFERENCE` | 模型级指标含聚合外字段 |
| 11 | `E_DEFERRED_WINDOWED_METRIC` | 模型级指标含窗口（暂缓） |
| 12 | `E_AMBIGUOUS_MEASURE_GRAIN` | 聚合参数跨数据集/FILTER 读别的数据集/参数不读数据集 |
| 13 | `E_NO_PATH` | 某维度数据集没有任何指标能到达 |
| 14 | `E_PARTIAL_DIMENSION_REACHABILITY` | 部分指标能到达 |
| 15 | `E_NO_ANCHOR` | 无指标查询找不到锚点 |
| 16 | `E_UNSUPPORTED_FILTER_PATH` | 过滤数据集不可达 |
| 17 | `E_AMBIGUOUS_PATH` | 多条路径或多个锚点 |

错误 13/14/16 必须指出出问题的维度/过滤以及无法到达的指标（或锚点），并建议补救（如改用 L2 查询）。**错误码顺序是规范性的**——这让合规测试（`compliance/wide_table/e*.ost`）可以精确断言。

![L3 错误码](images/02-l3-errors.svg)

### 3.10 参考实现映射：`lowering.py`

```mermaid
sequenceDiagram
    participant T as OST 测试 (lower / executeLower)
    participant L as lowering.lower(model, query)
    participant P as parse_query
    participant LW as _Lowerer
    participant M as Model（关系图）
    T->>L: Ossie 模型 + JSON 查询文本
    L->>P: 解析 JSON（拒绝重复键、null、未知键）→ Query(dimensions, metrics, filter)
    L->>LW: _Lowerer(model, query).lower()
    LW->>LW: _resolve()：解析引用（E_NAME_NOT_FOUND / E_METRIC_IN_DIMENSIONS / E_FIELD_IN_METRICS）
    LW->>LW: _check_filter()：聚合/窗口/跨数据集
    LW->>LW: _check_names()：输出名冲突
    LW->>LW: _check_model_metrics()：错误码 10–12
    LW->>LW: _metric()：拆组件 c1, c2…（_fresh 生成不冲突名字）、_empty() 求空输入值
    LW->>M: paths(start)：枚举无重复路径；reaches()
    LW->>LW: _check_paths()：E_NO_PATH / PARTIAL / NO_ANCHOR / FILTER_PATH / AMBIGUOUS
    LW->>LW: _join_tree() + _branch()：生成 b_<home> CTE
    LW->>LW: _sql()：keys UNION + LEFT JOIN … IS NOT DISTINCT FROM + present 标记
    LW->>LW: _model_with_components()：把组件作为内部数据集级指标加入模型
    LW-->>T: Lowering(sql, model)  → 交给 expander 展开 AGG 并在 DuckDB 执行
```

`LoweringError(code, detail)` 携带规范错误码；`normalize()` 实现 L1 标识符规范化（非引用大写、引用去引号）。降级产物是一条**L2 SQL**（含 `AGG()`），连同"带组件的模型"一起交给 `expander.expand()` 展开成纯 DuckDB SQL——这正是"L3 降级为 L2、L2 再展开为普通 SQL"的分层落地。

---

## 4. 两层语义的全景对照

```mermaid
flowchart TB
    subgraph U["用户意图：按地区看收入与退货"]
    end
    U --> L3Q["L3：{dims:[customers.region], metrics:[orders.total_revenue, returns.total_returns]}"]
    L3Q --> LOW["lowering.py：分支 b_orders、b_returns + keys UNION"]
    LOW --> L2Q["L2 SQL：每个分支 AGG(o.total_revenue)…"]
    U --> L2W["或：工具直接写 L2 SQL<br/>FROM orders JOIN returns …<br/>AGG(...)"]
    L2Q --> EXP["expander.py：AGG → 相关子查询（按主键去重）"]
    L2W --> EXP
    EXP --> SQL["纯 DuckDB SQL"]
    SQL --> DB[("DuckDB fixtures<br/>scott / retail / stores")]
```

| 维度 | Layer 2 | Layer 3 |
|---|---|---|
| 正确性保证 | G1、G2、闭包 | S1–S6（S2/S4 来自 L2） |
| 模型级指标 | 不暴露 | 支持（拆组件） |
| 一对多路径 | 支持（AGG 去重） | 不支持（E_NO_PATH） |
| 结果是否关系 | 是 | 否 |
| 合规套件 | `compliance/query/`（38） | `compliance/wide_table/`（49） |
| 参考实现 | `expander.py` | `lowering.py` → `expander.py` |

## 5. 小结

1. L2 把"度量"从一个 SQL 聚合表达式提升为**带行身份的类型**，从根本上消灭扇出与断层陷阱，并让 BI 工具只需做一个替换；
2. L3 在 L2 之上为不写 SQL 的消费者提供"选维度/选指标"的体验，引擎负责寻路，严格的错误码让歧义无处藏身；
3. 两层都坚持"**宁可报错，也不给出静默错误的答案**"；
4. 参考实现（OST + DuckDB）把规范变成可执行的合规测试，任何引擎都能拿来自证。
