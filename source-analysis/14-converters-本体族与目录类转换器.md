# 14 · 本体族与目录类转换器

> 第 06 篇讲了 Ossie 的第 4 层，本体（Ontology）：概念、n 元关系、角色、标识、派生与约束，以及把本体“落”到数据集上的映射文档。本篇看 ossie-converters 里围绕这一层的转换器，再看三个只触及第 1 层“形状”的目录与治理类转换器。
>
> 它们与第 12、13 篇的 BI 转换器有一个根本区别：BI 转换器关心“指标怎么算”，本体族关心“这些表说的是什么业务事实”。

![本体族依赖结构](images/14-family.svg)

---

## 1. 全景：九个本体族成员 + 三个目录类

| 项目 | 语言 / 规模 | 方向 | 依赖 | 一句话 |
|---|---|---|---|---|
| `ontology/` | Python · 6 131 行 | DTO ⇄ 运行时 | SDK、ply | 共享的运行时本体模型、公式解析器、推理器 |
| `palantir/` | 2 643 行 | Palantir → Ossie | ontology | 从对象类型与关系推出概念、继承、映射 |
| `relationalai/` | 2 133 行 | Ossie → PyRel | ontology（+ 专有 SDK 可选） | 把派生规则编译为 RelationalAI 逻辑程序 |
| `linkml/` | 248 行 | ⇄ | ontology、neverblink-linkml | 薄包装 |
| `owl/` | 307 行 | ⇄ | 同上 + rdflib | 经 LinkML 中转 |
| `rdfs/` | 297 行 | ⇄ | 同上 | 经 LinkML 中转 |
| `shacl/` | 139 行 | → | 同上 | 经 LinkML 中转 |
| `nvidia/` | 4 017 行 | ⇄ | PyYAML、sqlglot | 自己生成 ontology + mapping |
| `celonis/` | 1 743 行 | ⇄ | SDK、jsonschema | 自己生成 ontology + mapping |
| `atlan/` | 1 764 行 | ⇄ + write-back | PyYAML、sqlglot | 指标注册表 |
| `ataccama/` | 1 784 行 | ← | SDK、requests | 数据目录 / 数据质量，只导入 |
| `polaris/` | Java · 1 921 行 | ⇄ | Jackson、SnakeYAML | Iceberg REST 目录 |

![层覆盖](images/14-layers.svg)

```mermaid
flowchart TB
  subgraph sdk[ossie/python SDK]
    DTO[OssieOntologyModel<br/>Pydantic DTO]
  end
  subgraph onto[ontology/ 共享包]
    RT[OssieOntology 运行时模型]
    F[公式 AST<br/>derived_by / requires]
    R[OntologyReasoner]
    SQL[SQL 标量子集]
  end
  DTO <-->|spec_to_ossie / ossie_to_spec| RT
  RT --- F
  RT --- R
  RT --- SQL
  PAL[palantir] -->|PalantirToOssieConverter| RT
  RT -->|OssieToRelationalAIConverter| RAI[relationalai → PyRel]
  RT <-->|ohi LinkML| LML[linkml / owl / rdfs / shacl]
```

---

## 2. `ontology/`：共享的运行时本体模型

![ontology 包内部](images/14-ontology-pkg.svg)

### 2.1 为什么在 DTO 之外还需要一个“运行时模型”

SDK 的 `ossie.models.OssieOntologyModel` 是 **DTO（数据传输对象）**：冻结的 Pydantic 模型，忠实对应文件结构，列表缺失时为 `None`。它回答“文件里写了什么”。

转换器需要问的却是另一类问题：

- 这个概念的 `identify_by` 指向的关系，归属于哪个父概念？
- 这条派生规则里的 `Terminal` 变量绑定到哪个概念？
- `Transaction.registeredBy(Terminal).deployedTo.nr` 这条点连接最终落在哪个值类型上？
- 这个数据集字段**读的**是哪一列？注意：读的是表达式，不是名字。

这些问题需要一个**带引用、能遍历、能推理的对象图**，这就是 `model.py`（1 383 行）里的运行时模型：

| 类 | 作用 |
|---|---|
| `OssieOntology` / `OntologyComponent` | 本体容器；组件持有概念，可挂观察者（`OntologyObserver`） |
| `Concept` / `Relationship` / `Role` | 概念、n 元关系、角色（含角色名、多重性、读法） |
| `Formula` / `FormulaFactory` / `MappingFormulaFactory` | 公式及其工厂（可注入） |
| `SemanticModel` / `Dataset` / `DatasetField` / `Metric` / `JoinPath` | 映射所需的语义模型视图 |
| `OntologyMapping` / `ConceptMapping` / `ObjectMapping` / `ReferentMapping` / `LinkMapping` | 映射文档的树形结构 |
| `RelationshipVerbalization` / `parse_verbalizations` | 解析 `'{Employee} reports to {Employee:mgr}'` 这类读法 |

两个方向的转换器：

- `spec_to_ossie/converter.py`（626 行）：DTO → 运行时模型。负责解析引用、检测 `extends` 环（**拒绝**）、按依赖顺序注册。
- `ossie_to_spec/converter.py`（312 行）：运行时模型 → DTO。文档字符串说明其目标是让 `yaml → spec → model → spec → yaml` 结构稳定。

命名上有一个历史包袱：包内的 “Spec” 指 DTO，“Ossie” 指运行时模型，与直觉相反。旧的 `ossie_ontology.spec`（转换器自己的 DTO 副本）已弃用。名字仍能导入，但每次都发 `DeprecationWarning`，指向 `ossie.models` 的替代者。

### 2.2 公式语言：`derived_by` 与 `requires` 的解析器

`expr/formula/` 用 **ply**（Python 版 lex/yacc）实现了本体公式语言的词法、语法和 AST：

| AST 节点 | 例子（来自 `retail.yaml`） |
|---|---|
| `ConceptRefHandle` / `RelationshipRefHandle` | `Transaction.registeredBy(Terminal)` |
| `Conjunction` / `Disjunction` / `Negation` | `A AND B AND C` |
| `Exists` / `WhereExpr` | 存在量化、带条件的子句 |
| `AggExpr` + `AggregationMethod` | `AVG[Amount WHERE … GROUP BY Item, Store]` |
| `DotJoinHandle` | `Transaction.registeredBy(Terminal).deployedTo.nr` |
| `DatasetRefHandle` / `DatasetFieldHandle` | 映射公式里引用数据集与字段 |
| `VarHandle` / `LiteralHandle` | 变量、字面量 |

`validator.py`（399 行）负责变量绑定。变量先绑定到收集器推断出的概念；点连接可以再把它重新绑定到解析出的关系上。`visitor/unbound.py` 中的 `UnboundRefFinder` 查找未绑定的引用。

`retail.yaml` 里的注释展示了点连接的语义：

```yaml
- name: storeNrViaBinaryChain
  # A binary fact continues the traversal from its last role: `registeredBy`
  # lands on the Terminal, `deployedTo` on the Store, `nr` on its StoreNr.
  derived_by: ['store_nr == Transaction.registeredBy(Terminal).deployedTo.nr']
- name: storeNrViaTernaryChain
  # The same, off a ternary applied to all but its last role: the dot join
  # continues from the Store playing that role. Must agree with the binary
  # chain above, and with `transactionTerminalStore` fully applied.
  derived_by: ['store_nr == Transaction.transactionTerminalStore(Terminal).nr']
```

**工厂注入**是这个包的一个设计点：`OssieParser`、`SpecToOssieConverter`、`PalantirToOssieConverter` 都接受 `formula_factory`。

- 默认解析并校验为 AST。RelationalAI 需要 AST：未解析的公式会被跳过，永远到不了 PyRel。
- 传入朴素的 `FormulaFactory` 则只保留原文。这适合只想搬运、不想校验的场景。

### 2.3 推理器：`OntologyReasoner`

`reasoner.py`（160 行）以**观察者**身份挂在本体组件上，回答两类问题：

- 哪些关系“构造”实体，即 `identify_by`；
- 概念在类型层级中的位置。

文档字符串写明了两个前提，是一段很好的“设计契约”示范：

1. **在完成的本体上注册。** `register()` 会重放已有概念，所以最后注册没有代价。过早注册则有代价：概念的 `identify_by` 要等关系都存在后才在后续一轮里解析，于是 `is_identifier_relationship` 对所有关系都会答 False。这是唯一无法“按需回答”的查询，因为它要做反向查找：子类型 `identify_by` 中的关系，可能归属于一个自己不靠任何东西标识的父类型。
2. **`extends` 应当无环。** `spec_to_ossie` 拒绝环，`palantir_to_ossie` 会打断环（`common/graph.py` 的 `topological_sort_break_cycles`）。即使手工拼出的模型带环，推理器也“回答而不崩溃”：对 `extends` 的每次遍历都会在走不到新节点的边上停下。

### 2.4 SQL 标量子集：字段读的是表达式，不是名字

`expr/sql/__init__.py` 的模块文档：

> A field's `name` is what mappings call it; its `expression` is what it reads from the dataset's source — a column that may be named differently (`line_status` reads `L_LINESTATUS`), or a computation over columns (`missing_line_status` is `"L_LINESTATUS" IS NULL`). Anything that has to touch the source must therefore go through the expression, never the name.

这个子集足以覆盖行级字段：

- **支持：** 列（加引号或不加）、字面量、`NULL`、算术、`||`、比较、`IS [NOT] NULL`、`AND/OR/NOT`。
- **不支持：** `CASE`、`CAST`、函数调用、带表限定的列。遇到这些就让转换失败，并点名出问题的字段。
- **方言优先级：** 先取 `SNOWFLAKE`，再取 `ANSI_SQL`。

---

## 3. Palantir → Ossie

![Palantir 转换](images/14-palantir.svg)

### 3.1 输入与实测

输入是 Palantir 本体导出：一个 `.zip`，或已解压的目录，内含 `ontology.json` 和 `data_sets/*.json`。测试夹具 `retail_mini` 的 `ontology.json`（节选）：

```json
{
 "objectTypes": [
  {"id": "store", "displayName": "Store",
   "properties": [{"id": "store_id", "baseType": {"type": "STRING"}},
                  {"id": "store_name", "baseType": {"type": "STRING"}}],
   "primaryKeys": ["store_id"]},
  {"id": "sale", "displayName": "Sale",
   "properties": [{"id": "sale_id", ...}, {"id": "amount", ...}, {"id": "store_id", ...}],
   "primaryKeys": ["sale_id"]}
 ],
 "relations": [
  {"id": "sale_store",
   "definition": {"type": "oneToMany", "oneToMany": {
     "objectTypeRidOneSide": "ri.ot.store", "objectTypeRidManySide": "ri.ot.sale",
     "oneSidePrimaryKeyToManySidePropertyMapping": {"ri.p.store_id": "ri.p.store_id"}}}}
 ]
}
```

运行命令：`uv run python scripts/palantir_to_ossie.py tests/fixtures/retail_mini`。输出 133 行 Ossie，节选如下：

```yaml
version: 0.3.0.dev0
name: Palantir model
ontology:
- concept: Sale
  type: EntityType
  identify_by: [sale_id]
  relationships:
  - name: sale_id
    roles: [{concept: String}]
    multiplicity: OneToOne
    verbalizes: ['{Sale} sale_id {String}']
  - name: sale_store
    roles: [{concept: Store}]
    multiplicity: ManyToOne
    verbalizes: ['{Sale} sale_store {Store}']
- concept: Store
  type: EntityType
  identify_by: [store_id]
ontology_mappings:
- name: palantir_map
  semantic_model:
    datasets:
    - name: Sale_sale_table
      source: PALANTIR.PALANTIR.sale_table      # 库与模式来自 SNOWFLAKE_DATABASE_NAME / SNOWFLAKE_SCHEMA_NAME
  concept_mappings:
  - concept: Sale
    link_mappings:
    - object_mapping:
        referent_mappings: [{relationship: sale_id, expression: Sale_sale_table.sale_id}]
      children:
      - relationship: sale_store
        object_mapping:
          concept: Store
          referent_mappings: [{relationship: store_id, expression: Sale_sale_table.store_id}]
```

对这份输出的几点观察：

- Palantir 的 `oneToMany` 被读作 Sale 上的 `ManyToOne` 关系 `sale_store`，方向是从“多”侧出发。
- 映射以 `link_mappings` 的树形结构表达。`sale_store` 的子节点用 `store_id` 列去**引用** Store 实体，而不是复制它的属性。
- `amount` 在夹具里的 Palantir 类型就是 `STRING`，所以角色概念也是 `String`。转换器不推断“看起来像数字”的类型。

### 3.2 状态策略：可覆盖的钩子

Palantir 的对象、属性、关系都有生命周期状态：ACTIVE、ENDORSED、EXPERIMENTAL、INTERMEDIARY……转换器把“什么状态的东西进入本体”做成了一组**可被子类覆盖的方法**：`allowed_object_type_statuses()` 等。默认值体现了不同代价的权衡：

- 一条属性错了，只损失一条关系，所以属性允许 EXPERIMENTAL；
- 子类型关系会“重塑概念图”，子类型将失去自己的标识、继承父类型的标识，所以只接受 ACTIVE。

### 3.3 推断继承

Palantir **没有子类型构造**。`_subtype_relations` 的判定规则是：

- 一条 M:1 关系的属性映射是“主键对主键”；
- 并且“多”侧的**每一个**主键都被映射到。

满足这两个条件时，“一”侧的每个实例也是“多”侧的实例，并以相同方式标识，这正是 Ossie 的 `extends`。只映射了部分复合键的，按普通外键处理。代码注释说明了另一个原因：映射阶段会通过 `property_map` 解析每个父主键，部分映射会在那里抛出裸 `KeyError`。

其余关系的处理：

- **M:N**（`_convert_many_to_many`）：自关联时第二个角色名用 `snd`，读法写成 `{A} rel {A:snd}`；
- **中间对象关系**（`_convert_intermediary_relation`）：单独处理；
- **深度角色名**：用 `fst/snd/thd/frt` 命名。

---

## 4. Ossie → RelationalAI（PyRel）

![PyRel 生成](images/14-rai.svg)

RelationalAI 是一个运行在 Snowflake Native App 中的关系型知识图谱 / 逻辑推理引擎，PyRel 是它的 Python 建模接口。这个转换器把 Ossie 本体**编译**成 PyRel 程序：

- 值类型、实体类型 → `m.Concept(...)`，子类型 → `extends=[...]`；
- 关系 → `m.Property(f"{A} reads as {B:role}")`，读法字符串直接成为 PyRel 的关系声明；
- 映射 → `m.define(Employee.new(nr=table.EMPNR))`，以及 `m.where(...).define(...)`；
- `derived_by` → 逻辑规则：连接变成 `where` 中的原子，聚合变成 `avg(Amount).per(Item, Store).where(...)`，子类型条件变成 `define(CashPayment(Payment))`。

测试快照 `relationalai/tests/snapshots/.../retail/retail.py` 中的真实片段：

```python
m.where(Transaction, Terminal, Transaction.registeredBy(Terminal), Store, Terminal.deployedTo(Store),
        Region, Store.storeToRegion(Region)).define(Transaction.transactionRegion(Region))
m.where(amt := Amount.ref(), Item, Store,
        amt == avg(Amount).per(Item, Store).where(Transaction, Terminal, Transaction.registeredBy(Terminal),
                                                 Transaction.returns(Item, Amount), Terminal.deployedTo(Store))
       ).define(Store.avgReturns(Item, amt))
m.where(Payment, Payment.type == "cash").define(CashPayment(Payment))
```

`Payment.type == "cash"` 这个条件来自 `CashPayment` 概念级的 `derived_by`。retail.yaml 文件头的注释说明它是“the subtype branch of the formula emitter”。

工程上有三处值得学习：

1. **专有依赖的隔离。** README 第一段就用醒目的提示说明 `relationalai` 包**没有声明任何许可证**，不授予使用或再分发权利。因此它不是依赖，只能通过 `pip install "apache-ossie-relationalai[relationalai]"` 显式选装。没装时导入失败，测试跳过。
2. **`table_provider` 扩展点。**
   - 默认的 `warehouse_table` 连接仓库读取列类型。Snowflake 会把不加引号的名字折成大写，只有读真表才能拿对标识符。
   - `declared_table` 只按 Ossie 表达式声明列、完全离线。测试就是这样跑的：`conftest.py` 固定了离线配置，还安装了网络守卫。
   - 布尔条件的语义是闭世界：条件为 TRUE 的行才断言这个事实，所以要用 `not_(Item.flag)`，而不是 `Item.flag == False`。
3. **从不执行生成的代码。** 转换和编译都在进程内离线完成，不连接任何引擎。

---

## 5. 语义网四件套：LinkML / OWL / RDFS / SHACL

![经 LinkML 中转](images/14-linkml-hub.svg)

这四个转换器都很小（139–307 行）：映射本身由 **ohi LinkML**（经 PyPI 包 `neverblink-linkml` 分发的原生编译库）完成，Ossie 侧只是包装。README 也明确写着“please file any issues” 到 ohi 项目。结构是：

```text
Ossie ⇄ LinkML ⇄ OWL 2
              ⇄ RDFS
              → SHACL
```

每一跳的映射规则（摘自各 README）：

| 目标 | Ossie → 目标 | 目标 → Ossie | 丢失 |
|---|---|---|---|
| OWL 2 | 实体 → `owl:Class`；关系 → Object/DatatypeProperty + 基数限制；`identify_by` → `owl:hasKey`（单个 OneToOne 关系 → 必填属性）；枚举值类型 → `owl:oneOf`；其他值类型 → XSD + 范围（如 `xsd:decimal[>= -90, <= 90]`） | 类 → 实体；函数性属性或 `maxCardinality 1` → ManyToOne；`xsd:pattern` → `REGEXP_LIKE(...)` | `derived_by`、映射；属性链、一般类公理（只报警告）；不跟随 `owl:imports` |
| RDFS | 实体 → `rdfs:Class`；关系 → `rdf:Property` + domain/range | range 为空或 `rdfs:Literal` → `Any` | 多重性、`requires`、`derived_by`、映射 |
| SHACL | 实体 → `sh:NodeShape`；关系 → property shape（计数来自多重性与 `requires`） | —（只导出） | 映射、`derived_by`。子类型不连 `subClassOf`，而是重复父类的形状；默认开放，`closed=True` 拒绝未声明属性 |

### 5.1 实测：retail.yaml → OWL → Ossie

```bash
cd owl && uv sync
uv run python scripts/ossie_to_owl.py ../ontology/tests/fixtures/specs/retail.yaml https://example.org/retail# > retail.ttl
```

stderr 中的警告，每类一条：

```text
UserWarning: Ontology mapping, which is not read (1): retail_refactored_mapping
UserWarning: Derivation (`derived_by`), which is not read (11): CashPayment: Payment.type == 'cash'; ...
UserWarning: Role after the first, as relationships with several roles are not supported by the importer yet (14): Transaction.returns: Amount; ...
UserWarning: Expression that cannot be read (4): UniversalProductCode: 0 < UniversalProductCode AND UniversalProductCode <= 999999999999; ...
```

生成的 803 行 Turtle 里，`Employee` 类如下：

```turtle
RETAIL_REFACTORED:Employee a owl:Class ;
  rdfs:comment "Employee of the company." ;
  rdfs:subClassOf [ a owl:Restriction ; owl:onProperty RETAIL_REFACTORED:Employee.nr ;
                    owl:allValuesFrom xsd:integer ] ,
                  [ a owl:Restriction ; owl:onProperty RETAIL_REFACTORED:Employee.nr ;
                    owl:cardinality "1"^^xsd:nonNegativeInteger ] ,
                  [ a owl:Restriction ; owl:onProperty RETAIL_REFACTORED:Employee.reports_to ;
                    owl:maxCardinality "1"^^xsd:nonNegativeInteger ] , ...
```

几处值得注意：

- `identify_by: [nr]` 只有一个 OneToOne 关系，所以写成 `owl:cardinality 1`（必填），而不是 `owl:hasKey`。复合标识才用 `owl:hasKey`，例如 `OrderLineItem` 的 `( OrderLineItem.order OrderLineItem.nr )`。
- 值类型 `EmployeeNr` 被替换为 `xsd:integer`，名字消失了。
- `reportsTo` 变成 `reports_to`，这是 LinkML 的命名规范化。

再导回来（`owl_to_ossie.py retail.ttl`）：

```yaml
- concept: Employee
  type: EntityType
  description: Employee of the company.
  requires:
  - Employee.employee_nr          # 原来的 identify_by [nr] 变成了“必填”约束
  relationships:
  - name: employee_first_name     # 原名 firstName
    roles: [{concept: String}]
    verbalizes: ['{Employee} has first name {String}']
    iri: RETAIL_REFACTORED:Employee.first_name
  - name: employee_nr
    roles: [{concept: Integer}]   # 原来是值类型 EmployeeNr
```

`concept:` 出现的行数从 146 降到 69。这就是 README 所说的“a round trip through RDFS loses a lot”在 OWL 上的体现。原因不在转换器写得不好：OWL 的开放世界语义与 Ossie 的标识、n 元关系、派生规则本来就不对等。

---

## 6. 自己生成本体的转换器：NVIDIA Auto Ontology 与 Celonis

![三份文档](images/14-three-docs.svg)

这两个转换器不依赖 `ontology/` 包，各自用自己的 `ontology.py` 生成本体与映射。它们的特点是：**一次导入产出三份 Ossie 文档**。

- `model.yaml`：L1 核心语义模型；
- `model.ontology.yaml`：L4 本体；
- `model.mapping.yaml`：独立的映射文档，用 `ontology_ref` 和 `semantic_model_ref` 指向前两者。

### 6.1 NVIDIA Auto Ontology：被上游当作“官方导入导出”

README 开头就说明：Auto Ontology 自身就用这个转换器做 Ossie 的导入和导出，`Auto Ontology → Ossie → Auto Ontology` 的往返会保留 ID、SQL 与原生元数据。实现上的关键是**确定性 ID**：

```python
_ID_NAMESPACE = UUID("03d14261-6432-50fe-b099-77e8061af4f9")
...
return str(uuid5(_ID_NAMESPACE, "/".join((kind, *map(str, parts)))))
```

同一个对象（同 kind、同路径）每次都得到同一个 UUID，重复导出不会产生“新对象”。

实测命令：

```bash
uv run ossie-nvidia-auto-ontology export -i ../ossie/examples/tpcds_semantic_model.yaml -o tpcds.ao.yaml --database-name tpcds
```

输出 546 行，顶层为 `data_layer` / `semantic_layer` / `zones`。指标变成 custom analysis，带一条完整的 SQL 查询：

```yaml
custom_analyses:
- id: 48d8f1c0-ffa3-51e6-b38a-5e4aa02d5aca
  name: total_sales
  description: Total sales revenue across all transactions
  sql: SELECT SUM(store_sales.ss_ext_sales_price) AS "total_sales" FROM "tpcds"."public"."store_sales" AS "store_sales"
```

再导入，同时生成本体和映射：

```bash
uv run ossie-nvidia-auto-ontology import -i tpcds.ao.yaml -o nv_back.yaml \
  --ontology-output nv.ontology.yaml --mapping-output nv.mapping.yaml
```

生成的本体中，`store_sales` 的复合主键 `(ss_item_sk, ss_ticket_number)` 里，`ss_item_sk` 是指向 item 的外键，于是被**提升为实体引用**：

```yaml
- concept: StoreSales
  type: EntityType
  identify_by: [item, ss_ticket_number]
```

映射文档相应地用嵌套的 `referent_mappings` 表达“通过 `item.i_item_sk` 引用 Item”：

```yaml
concept_mappings:
- concept: StoreSales
  object_mappings:
  - referent_mappings:
    - relationship: item
      referent_mappings:
      - relationship: i_item_sk
        expression: store_sales.ss_item_sk
    - relationship: ss_ticket_number
      expression: store_sales.ss_ticket_number
```

这正是第 06 篇讲的“标识可以是对其他实体的引用”。转换器从物理键结构里自动推出了它。

`--embedded-ontology-output` 会把 mapping 内嵌进 ontology，供还不读独立 mapping 文档的工具使用。

### 6.2 Celonis：业务对象、事件源与严格的文件约定

Celonis 的模型包含业务对象（objects）、事件源（eventSources）、信息系统、字段类型、标识、SQL 绑定、数据 join 和概念关系。转换器的文件约定很严格：

- `celonis-to-ossie` 一次写三个文件。`ossie-to-celonis` 自动读取存在的伴随文件；**只有一个伴随文件时报错**。`--core-only` 跳过伴随文件。
- 数据集名是 `namespace/name`，每段做 URL 转义防止冲突；同名的 object 与 event source 直接拒绝。
- 未知原生类型 → `Opaque`，原类型存进数据集扩展。
- 显式的 `--package-key` 会覆盖转换后原生实体的创作来源，但**不改写**保留下来的流程、透视或内嵌的源 SQL。

---

## 7. 目录与治理类：Atlan、Ataccama、Polaris

![目录类转换器](images/14-catalogs.svg)

这三个转换器面对的不是“语义层”，而是**元数据目录**。它们的 README 都花了大量篇幅写“做不到什么”，这本身就是一种设计纪律。

### 7.1 Atlan：指标注册表的双向转换 + 回写

Atlan 指标注册表里的一个指标，是一条针对源表的 SQL 公式（可以是表达式，也可以是整条查询），附带声明的 join、过滤、维度、参数，以及“对话式数据代理”需要的散文：粒度、人群、排除项、再聚合规则、单位、示例问题。

Ossie 有表达“形状”的字段，却没有过滤、窗口、参数、可加性、单位这些字段，所以导入要做几件事：

- 过滤条件**移进每个聚合**，写成 `CASE WHEN`；
- 参数绑定到默认值；
- 列改写为 `dataset.field`；
- 整条查询的每个聚合输出变成一个指标；
- 代理需要、Ossie 又放不下的内容进 `nonportable_extensions[ATLAN].agent_context`，注册表 id 与定义版本进 `registry`。

实测：`ossie-atlan import -i tests/fixtures/count_filtered/input.registry.json`

```yaml
metrics:
- name: preferred_customer_count
  expression:
    nonportable_dialects:
    - dialect: OSSIE_SQL_2026
      expression: COUNT(CASE WHEN (customer.c_preferred_cust_flag = 'Y') THEN 1 END)
    - dialect: ANSI_SQL
      expression: COUNT(CASE WHEN (customer.c_preferred_cust_flag = 'Y') THEN 1 END)
  datatype: Integer
  ai_context:
    instructions: 'Grain: customer. Counts: Customers flagged as preferred.'
  nonportable_extensions:
  - vendor_name: ATLAN
    data:
      registry: {id: metric_synth_preferred_customer_count, definition_version: 1}
      agent_context: {grain: customer, population: Customers flagged as preferred, sql_dialect: snowflake}
# 1 Ossie metrics from 1 registry records; 0 issues
```

**write-back** 是 Atlan 独有的第三个方向：一份来自注册表、又被编辑过的 Ossie 文件，可以生成它所对应的注册表补丁，并以原记录的版本为基准。

- 描述、示例问题、`agent_context` 的编辑可以回写；
- 对“拆分后的查询”中某一部分做结构性编辑会被拒绝，因为注册表对所有部分只存一条查询。

拒绝的形状都在测试夹具里写明了原因（`METRIC_NOT_CONVERTIBLE`）：列表聚合（ARRAY_AGG 等）、行清单（没有聚合输出）、CTE、非 SQL 方言（如 promql）、从 SQL 中读出但没有声明基数的 join。**一个指标被拒，不影响文件里其他指标的转换。** IssueType 另有两种：

- `MERGE_CONFLICT`：两条记录对同一列或指标名给出不同定义时，保留文件中的第一条，后者不写入。这样 Ossie 文件里一个名字永远只有一种含义。
- `PROSE_DIFFERENCE_KEPT_FIRST`：表达式相同、只有描述等散文不同时，保留第一条的散文。数值上没有任何差异。

### 7.2 Ataccama ONE：只导入，并解释为什么

- **输入：** 实时 REST API，OAuth2 客户端凭据（短期令牌自动刷新），游标分页。凭据只从环境变量或 `--env-file` 读取，README 明确要求不提交凭据。
- **范围：** Ataccama 目录动辄数万条目，而且很多是 BI 制品而非表，所以转换器**总是有范围的**。URN、连接、源、位置几种过滤条件取并集；指定的 URN 匹配不到时只发警告（防止拼写错误悄悄缩小模型）；只有结果为空才报错。
- **映射：**
  - catalog item → dataset，attribute → field；
  - 业务术语 → `ai_context`；
  - **数据质量分数**和治理元数据 → `ATACCAMA` 扩展，不当作 Ossie 指标。
- **为什么不导出：** 公开的 Catalog API 只能 `PATCH` 已有条目的描述、托管信息和别名，**不能创建**条目、属性或关系。
- **其他限制：**
  - Data Trust Index 不经 REST 暴露，所以不输出；
  - API 只给目录层级，不给 `database.schema.table`，所以 `source` 只是尽力而为的点分命名空间，权威的连接/源 URN 存在扩展里；
  - 范围收窄时，指向范围外的外键被丢弃，因为 Ossie 要求关系两端都存在。

### 7.3 Apache Polaris（Java）：Iceberg 表的引导工具

README 开宗明义：这个辐条把 Ossie 数据集映射为 Iceberg 表（以及反向），**不调用** Polaris 的 `/semantic-models` API。所以指标、关系、`ai_context`、计算字段都不会存进目录。它适合“用模型建空表”，而不是作为无损的 Ossie 集成。

- **import：** 每个非空 namespace 生成一份 Ossie 文件（`0001-sales.yaml`……）。namespace 排序、文件名清洗，从不覆盖已有文件。多个 namespace 必须用 `--output-dir`，绝不合并或静默丢弃。
- **export：** 创建 namespace 和空表，并在 stderr 打印丢弃了什么：

```java
"Warning: " + n + " metric(s) not written to Polaris; this export creates Iceberg tables, not semantic-model API documents"
"Warning: " + n + " relationship(s) not written to Polaris; Iceberg createTable has no Ossie joins"
"Warning: ai_context was dropped; Iceberg tables have no Ossie AI context"
```

- **类型映射**（`IcebergTypeMapper.java`）：

| Ossie | Iceberg |
|---|---|
| String | string |
| Integer | long |
| Decimal | decimal(18, 2) |
| Float | double |
| Boolean | boolean |
| Date / Time | date / time |
| DateTime / DateTimeTz | timestamp / timestamptz |

如果字段带有 `POLARIS` 扩展中的 `iceberg_type`（导入时记录的精确类型，可以是嵌套的 struct/list/map），导出就优先使用它，并为每个嵌套字段重新分配 ID。“Decimal → decimal(18, 2)”这类有损的默认映射只在没有精确类型时才用。

---

## 8. 小结：本体族教会我们什么

1. **把“文件形状”和“可推理的对象图”分开。** DTO 与运行时模型分层后，所有本体族转换器都共享同一套解析、校验和推理能力。
2. **公式要解析成 AST，并允许“不解析”。** 工厂注入同时满足两种需求：编译器（RelationalAI）要 AST，搬运工只要原文。
3. **字段读的是表达式，不是名字。** 这条规则贯穿 ontology、RelationalAI，也贯穿第 10 篇讲的所有转换器。
4. **把不确定的推断做成可覆盖的策略。** Palantir 的状态钩子、子类型判定都写明了代价权衡。
5. **表达力不对等时，损失是结构性的。** OWL、RDFS 往返损失巨大，原因不是实现粗糙，而是目标语言没有 n 元关系、实体引用标识和派生规则。这种损失应当在报告里**按类别**说清楚（每类一条警告），而不是逐项淹没用户。
6. **目录类转换器的诚实，体现在“不做什么”上。** Ataccama 不导出，Polaris 不碰语义 API，Atlan 拒绝列表聚合和 CTE。每一条都有 README 原文或测试夹具作为依据。

---

## 9. 动手练习

1. 在 `palantir/` 运行 `uv run python scripts/palantir_to_ossie.py tests/fixtures/retail_mini`。然后把 `ontology.json` 中 `sale` 的 `primaryKeys` 改成 `["store_id"]`，让 `sale_store` 关系变成“主键对主键”，再运行一次。本文作者实测：`Store` 多出了 `extends: [Sale]`，即“一”侧成了子类型。请对照 `_subtype_relations` 的文档字符串解释为什么是这个方向。
2. 阅读 `ontology/tests/fixtures/specs/retail.yaml` 中 `storeNrViaBinaryChain` 与 `storeNrViaTernaryChain` 的注释，对照 `relationalai` 快照里生成的两条 `m.where(...)`，解释它们为什么等价。
3. 在 `owl/` 把 `retail.yaml` 转成 OWL 再转回来，用 `diff` 比较两份 Ossie。列出至少五类差异，并把每一类归到 README 写明的某条映射规则上。
4. 在 `nvidia/` 运行 export，再运行 import（带 `--ontology-output`、`--mapping-output`），用 Ossie 的 `validate.py` 分别校验三份输出。
5. 在 `atlan/` 运行 `uv run pytest -k refused`，阅读五个 `refused_*` 夹具。挑一个，思考：如果 Ossie 将来增加了 filter 或 window 构造，哪些拒绝可以变成转换？
