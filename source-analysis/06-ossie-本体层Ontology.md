# 06 · 本体层（Layer 4 Ontology）与本体映射

> 对应源码：
> - `ontology/ontology.md`（768 行规范）、`ontology/ontology.json`、`ontology/mapping.json`；
> - `validation/validate.py` 中的 `validate_ontology`、`validate_mapping`、`OntologyRelationships`；
> - `python/src/.../models.py` 中的 `OssieOntologyModel` 等类；
> - 示例：`examples/flights.*`、`people.*`、`sap_business_partner.*`、`foaf_owl_import.yaml`。
>
> 与 converters 的关系：ossie-converters 里的 `ontology/` 公共包和 owl / rdfs / shacl / linkml / palantir / relationalai 等转换器都以本篇的数据模型为输入输出，详见第 14 篇。

---

## 1. 为什么需要本体层

### 1.1 语义模型还缺什么

Layer 1 语义模型回答的问题是：**“数据长什么样？”** 有哪些数据集，各有哪些字段，主键是什么，表之间怎么连接，指标怎么算。它是**逻辑层**，贴着物理表走，比如 `AIRPORT.state_code`、`FLIGHT.cancelled`。

企业里还有一类知识，语义模型表达不了：

| 知识 | 例子 | 语义模型里能写吗 |
|------|------|-----------|
| 业务概念与类型层级 | “员工是一种人”，“延误是一种以分钟计的时长” | 不能：只有字段和数据类型 |
| 对象的标识方式 | “城市由城市名 + 所在州共同标识” | 只能写主键列，不能说“标识的是哪个业务对象” |
| 多元事实 | “某航班在某时刻位于某纬度”（三元） | 只能拆成列 |
| 业务规则 | “社保号在 1 到 999999999 之间”，“不能向自己汇报” | 不能 |
| 派生知识 | “祖先 = 父母，或父母的祖先”（递归） | 不能 |
| 与外部词汇对齐 | `foaf:Person`、`schema.org/Person` | 不能 |
| 自然语言表述 | “{Person} earns {Salary}” | 不能 |

这些正是**本体（ontology）**要表达的。Ossie 的本体建模思路来自**事实导向建模**（ORM，Object-Role Modeling）：概念分实体类型和值类型；关系是 n 元的，由角色组成；每个关系都要给出自然语言读法（`verbalizes`）。

### 1.2 为什么要把本体和语义模型分开，再用映射连起来

![本体层的位置](images/06-ontology-position.svg)

- **关注点分离**。同一个业务本体（比如“航班”）可以映射到多个不同的物理模型：Snowflake 上一套，Databricks 上一套。同一个语义模型也可以映射到多个本体。
- **生命周期不同**。本体由业务和数据治理团队维护，变化慢；语义模型跟着数仓表结构变化。
- **映射是一份独立文档**。它只**引用**两边（`ontology_ref`、`semantic_model_ref`），不嵌入任何一边。规范保证：同一对“语义模型 × 本体”最多只有一份映射，使用方永远不需要在两份映射之间做选择。
- **与 AI 的关系**。本体给 LLM 提供“业务世界的词汇表和规则”，语义模型提供“怎么从数据里算出来”。两者结合，AI 才能从“找到 `AIRPORT.state_code` 列”提升到“理解机场所在的州”。

### 1.3 四份规范的分工

| 文档 | Schema | 回答 |
|------|--------|------|
| `core-spec/spec.md` | `core-spec/ossie-schema.json` | 语义模型：数据集、字段、关系、指标 |
| `ontology/ontology.md` 第 2 节 | `ontology/ontology.json` | 本体：概念、关系、规则、IRI |
| `ontology/ontology.md` 第 3 节 | `ontology/mapping.json` | 映射：字段 → 对象 / 链接 |
| `core-spec/spec_layers.md` | — | 四层总图（见 01 篇） |

---

## 2. 元模型

![本体元模型](images/06-ontology-metamodel.svg)

```mermaid
classDiagram
    class OssieOntologyModel {
      version: str
      name: NonEmptyStr
      description
      ai_context
      requires: DistinctNames
      prefixes: dict
      ontology: list~OssieConceptComponent~ (min 1)
      annotations
      ontology_mappings (deprecated)
    }
    class OssieConceptComponent {
      concept: NonEmptyStr
      type: EntityType | ValueType
      extends / identify_by / derived_by / requires: DistinctNames
      relationships: list
      iri: NonEmptyStr
      annotations
    }
    class OssieOntologyRelationship {
      name: NonEmptyStr
      roles: list~OssieRole~
      multiplicity: ManyToOne | OneToOne
      verbalizes: DistinctNames (required)
      derived_by / requires
      iri / annotations
    }
    class OssieRole {
      concept: NonEmptyStr
      name: NonEmptyStr
      annotations
    }
    OssieOntologyModel "1" --> "1..*" OssieConceptComponent
    OssieConceptComponent "1" --> "*" OssieOntologyRelationship
    OssieOntologyRelationship "1" --> "*" OssieRole
    OssieConceptComponent ..> OssieConceptComponent : extends
```

### 2.1 文档组织：按概念分组

本体用分层方式表示：`ontology` 是一个列表，**每个元素声明一个概念**，并列出“该概念扮演第一个角色”的所有关系。所以：

- 关系的全名是 `Concept.name`，比如 `Person.earns`；
- 表达式里可以像面向对象语言一样做“点连接”导航：`Flight.route.departure`。

### 2.2 概念类型

| ConceptType | 含义 | 例子 |
|-------------|------|------|
| `EntityType` | 现实世界的对象，**必须借助其他信息引用**（不能直接写字面量） | Person、Airport、Flight |
| `ValueType` | 带额外语义的数据类型（“域”） | SocialSecurityNr（9 位整数）、NrMiles、TailNr |

### 2.3 内置概念

`Any`（最一般的实体类型）、`Boolean`、`Date`、`DateTime`、`Decimal`、`Float`、`Integer`、`String`。每个本体都隐式包含它们，可以直接按名字引用，不用声明。

### 2.4 extends 规则

1. 每个用户声明的概念至少扩展一个概念。实体类型隐式扩展 `Any`。
2. **实体类型只能扩展实体类型**；值类型只能扩展值类型。
3. **值类型必须直接或间接扩展某个内置值类型**。例如 `Capacity → NrPounds → Integer`。
4. extends 图不能有环。

### 2.5 0.3 版的两条横切规则（Breaking）

- **非空**：名字、引用、IRI、前缀 IRI、表达式都不能是 `""`。SDK 用 `NonEmptyStr` 类型实现。
- **只列一次**：`extends`、`identify_by`、`verbalizes`、`requires`、`derived_by` 不能有重复项。SDK 用 `DistinctNames` 实现。规范的理由是：重复一遍，并不比第一遍多说任何东西。

---

## 3. 关系：n 元、角色、多重性

![关系即窄表](images/06-relationship-arity.svg)

### 3.1 关系 = 窄表

把一个关系想成一张窄表：**角色是列，链接是行**。关系有两条重要语义：

- **集合（set）语义**，不是包（bag）语义：同一条链接不会出现两次；
- **链接中不含 NULL**。

第一个角色**总是**由声明该关系的概念扮演，`roles` 列表只列出其余角色。因此：

| 元数 | `roles` 长度 | 例子 |
|------|------------|------|
| 1（一元） | 0 | `Person.files_married_joint`：“{Person} files married filing joint” |
| 2（二元） | 1 | `Person.earns`：“{Person} earns {Salary}” |
| 3（三元） | 2 | `Person.purchased_on`：“{Person} purchased {Vehicle} on {Date}” |

### 3.2 角色名

同一个概念在一个关系里扮演多个角色时，必须给后面的角色起名，否则无法区分：

```yaml
- concept: Store
  type: EntityType
  relationships:
    - name: ships_to_in_days
      roles:
        - concept: Store
          name: destination
        - concept: NrDays
      multiplicity: ManyToOne
      verbalizes: [ "{Store} ships to {Store:destination} in {NrDays}" ]
```

表达式里用角色名引用角色：没有角色名时就是概念名（`Store`、`NrDays`），有角色名时用角色名（`destination`）。`verbalizes` 里的写法是 `{Store:destination}`。

### 3.3 多重性

- **`ManyToOne`**：最后一个角色由前面所有角色**函数决定**。`Person.earns` 表示每人至多一个 Salary；`Store.ships_to_in_days` 表示每对 (Store, destination) 至多一个 NrDays。
- **`OneToOne`**：只用于二元关系，即两个方向都是 ManyToOne。例如 `Person.nr`：一个人至多一个社保号，一个社保号至多标识一个人。
- **不写**：没有函数依赖，即多对多。

`validate.py` 中的元数检查：

```python
arity = len(raw_roles or ()) + 1
if multiplicity == "ManyToOne" and arity < 2:
    errors.append(f"[Arity] Relationship '{rel_name}' has arity {arity}; "
                  f"multiplicity 'ManyToOne' needs at least one entry in roles")
elif multiplicity == "OneToOne" and arity != 2:
    errors.append(f"[Arity] Relationship '{rel_name}' has arity {arity}; "
                  f"multiplicity 'OneToOne' is only valid for binary relationships")
```

### 3.4 verbalizes：同一事实的多种读法

```yaml
verbalizes: [ "{Person} is a parent of {Person:child}", "{Person:child} is a child of {Person}" ]
```

一个关系可以给多个读法，比如正读和反读，但它们表达的是**同一个事实**，不是两个关系。这对生成自然语言约束说明、对 LLM 解释模型都很有用。flights 示例里 `'{CancelationReason} has description- {String}'` 的连字符是 ORM 动词化约定，表示“description”是绑定在前一个对象上的谓词。

---

## 4. 标识：实体对象怎么被引用

实体类型的对象**不能直接引用**，只能通过一个或多个**标识关系**引用。`identify_by` 列出首选标识用的关系名，这些关系总是二元的，第一个角色是被标识的概念。

![实体标识](images/06-identity.svg)

| 类型 | 例子 | 映射写法 |
|------|------|---------|
| 简单标识 | `Person identify_by [nr]`，`nr → SocialSecurityNr`（值类型） | `expression: PERSONS.SSN` |
| 复合标识 | `City identify_by [name, state]` | `referent_mappings`：每个标识关系各给一个 |
| 嵌套标识 | `OrderLineItem` 的 `order → CustOrder`，CustOrder 又是实体 | `referent_mappings` 里再嵌套 `referent_mappings` |

`validate.py` 中的判断逻辑：

```python
def allows_expression_only(self, concept: str) -> bool:
    """Return whether one expression can identify an object of this concept."""
    if concept in self._value_types:
        return True
    # 沿 extends 链（按 ancestors() 的顺序）找第一个声明了 identify_by 的概念
    declaring = next((c for c in self.ancestors(concept) if self._identifiers.get(c)), None)
    if declaring is None or len(self._identifiers[declaring]) != 1:
        return False
    relationship = self.find(declaring, self._identifiers[declaring][0])
    roles = relationship.get("roles", []) if relationship else []
    # 实体隐式扮演二元关系的第一个角色
    return len(roles) == 1 and roles[0]["concept"] in self._value_types
```

`ancestors()` 的注释说明，它的遍历顺序（深度优先，按 `extends` 列表顺序）**刻意与 converters 仓库中 `OntologyReasoner.ref_scheme` 保持一致**。校验器和转换器对同一份本体必须得出相同的标识方案，否则校验通过的映射，转换器可能读不出来。

---

## 5. 派生与约束：`derived_by` / `requires`

### 5.1 派生关系：像视图一样

```yaml
- name: ancestor_of
  roles:
    - concept: Person
      name: "descendant"
  verbalizes: [ "{Person} is an ancestor of {Person:descendant}" ]
  derived_by:
    - "Person.parent_of(descendant)"                    # 基础情况
    - "Person.ancestor_of.parent_of(descendant)"        # 递归情况
```

- 多条 `derived_by` 表达式之间是**并集**，像 Datalog 的多条规则。
- 表达式可以**递归**引用自己。
- 表达式如果“求值为某个对象”，这个对象隐式扮演最后一个角色，其余角色必须显式引用；否则所有角色都要显式引用。这和 SQL 查询“构造新表的行”是同一个道理。
- 某个对象上所有表达式都无法求值时，该对象就不在这个关系里。例如 `taxed_at` 按报税身份和收入分段计算税率，收入超出所有分段的人就没有税率链接。

flights 示例里的聚合派生：

```yaml
- name: average_departure_delay
  roles: [ concept: Delay ]
  derived_by: [ 'Delay == AVG[Flight.departure_delay WHERE Airport == Flight.route.departure GROUP BY Airport]' ]
```

### 5.2 派生概念

```yaml
- concept: Employee
  type: EntityType
  extends: [Person]
  derived_by: [ "EXISTS ( Person.earns )" ]   # 有工资的人就是员工
```

派生概念的总体是从超类型总体中**分类**出来的，不是单独断言的。`sap_business_partner` 示例里的“客户”角色就是这样派生的，并且通过映射让派生关系的输入可观测。

### 5.3 约束

```yaml
- concept: SocialSecurityNr
  type: ValueType
  extends: [Integer]
  requires: [ "0 < SocialSecurityNr", "SocialSecurityNr <= 999999999" ]
```

- 概念上的 `requires` 必须引用该概念；关系上的 `requires` 必须引用它的一个或多个角色。
- 本体根节点上的 `requires` 是全局约束，例如 flights 的 `COUNT[Airport] > 0`。
- `people` 示例中，环形关系“汇报给”带一条 `requires`：不能向自己汇报。

> 注意：本体表达式语言（`AVG[… WHERE … GROUP BY …]`、`EXISTS(...)`、点连接导航）**不是** `OSSIE_SQL_2026`。规范目前把它当作不透明的非空字符串，validate.py 只检查非空和去重，不解析它。映射文档里的 `expression` 则是 SQL 表达式，会用 sqlglot 解析出 `dataset.field` 做交叉检查（见第 8 节）。

---

## 6. IRI、前缀与 annotations

### 6.1 全局标识

概念名和关系名只在本体内部有效。要与外部定义对齐（RDF/OWL 词汇），可以给概念或关系加 `iri`，有两种写法：

- 完整 IRI：`http://www.w3.org/ns/org#Organization`；
- QName：`foaf:Agent`，其中前缀在顶层 `prefixes` 中声明。

```python
def undeclared_qname_prefix(iri, prefixes):
    if not isinstance(iri, str) or ":" not in iri:
        return None
    prefix, local = iri.split(":", 1)
    # "scheme://..."、第二个冒号（urn:isbn:...）或已知 URI scheme → 完整 IRI
    if local.startswith("//") or ":" in local or prefix.lower() in URI_SCHEMES:
        return None
    return None if prefix in prefixes else prefix
```

IRI 不改变本体内部的引用方式：表达式、角色、映射仍然用本地名。它服务于两类场景：与 IRI 语言（RDF、OWL、SHACL）互译的工具，以及多个本体声明“我们指的是同一个外部概念”。

### 6.2 annotations

本体根、概念、关系、角色都可以带 `annotations`：一个开放的键值集合，用来存放规范**无法表达**的数据。规范不解释它们，工具也应原样保留。典型用途是从 OWL 导入时保证可往返（`foaf_owl_import.yaml`）：

```yaml
- concept: Person
  type: EntityType
  description: A person.            # rdfs:comment 有家可归 → description
  iri: foaf:Person
  annotations:                       # 无家可归的 RDF 数据 → annotations
    rdfs:label: Person
    owl:equivalentClass: http://schema.org/Person
    vs:term_status: stable
```

规范的原则是：**有家可归的数据必须放回它的家**，比如 description、extends、derived_by、requires、verbalizes；`annotations` 只收容规范确实表达不了的东西。用 qualified name 作键是这个导入器自己的约定，不是规范要求。这和核心规范中 `nonportable_extensions` 与 `extended_metadata` 的分工（见 01 篇）是同一种思路。

---

## 7. 映射文档

### 7.1 结构

| 字段 | 必填 | 说明 |
|------|-----|------|
| `version`、`name` | 是 | |
| `ontology_ref` | 是 | `{name, iri?}`：name 必须等于被引用本体的 `name`；iri 可以是相对路径（相对映射文档自身位置） |
| `semantic_model_ref` | 是 | 同上，指向语义模型 |
| `concept_mappings` | 是 | 按概念分组的映射 |
| `nonportable_extensions` | 否 | 与核心规范相同的厂商扩展机制 |

**文档类型怎么识别**：同时有 `concept_mappings`、`ontology_ref`、`semantic_model_ref` 三个键的就是映射文档。这三个键不会出现在本体或语义模型的根上，所以不需要单独的“kind”字段。

**已弃用的写法**：早期映射嵌入在本体的 `ontology_mappings` 中，每个映射携带一份完整的语义模型。现在仍然接受，只是为了让旧文档继续通过校验。规范同时坦承：*独立映射文档的解析器和转换器支持尚未提供*。Python SDK 目前也只有嵌入式的 `OssieOntologyMapping`，没有 `ontology_ref` 模型，需要工具支持的场景暂时只能用嵌入式写法。

### 7.2 ConceptMapping、ObjectMapping、ReferentMapping

```mermaid
classDiagram
    class ConceptMapping {
      concept
      object_mappings: list (≥1, 与 link_mappings 至少一个)
      link_mappings: list (≥1)
    }
    class ObjectMapping {
      concept?
      expression?  SQL 表达式
      referent_mappings? (≥1)
    }
    class ReferentMapping {
      relationship  标识关系
      expression?
      referent_mappings? (嵌套)
    }
    class LinkMapping {
      object_mapping
      relationship?
      children: list~LinkMapping~
    }
    ConceptMapping --> ObjectMapping
    ConceptMapping --> LinkMapping
    ObjectMapping --> ReferentMapping
    ReferentMapping --> ReferentMapping
    LinkMapping --> ObjectMapping
    LinkMapping --> LinkMapping : children
```

JSON Schema 用 `anyOf` 表达“至少一个”：`ConceptMapping` 要求 object_mappings 和 link_mappings 至少有一个；`ObjectMapping` 和 `ReferentMapping` 要求 expression 和 referent_mappings 至少有一个。SDK 用 model validator 实现同样的约束，`test_any_of_requires_one_alternative` 专门测这一点。

flights 中 `Model`（由型号名 + 制造商标识，制造商又由名字标识）的映射：

```yaml
- concept: Model
  object_mappings:
  - referent_mappings:
    - relationship: name
      expression: AIRCRAFT.model
    - relationship: manufacturer
      referent_mappings:
        - relationship: name
          expression: AIRCRAFT.manufacturer
```

### 7.3 LinkMapping：树形复用

![link_mappings 树](images/06-link-tree.svg)

链接映射组织成树，避免重复书写。每个节点把“父节点的元组 + 自己映射出的对象”拼成新元组；节点所在层级必须等于它所命名关系的元数。flights 中 `Airport` 的链接映射，根节点用 `Airport.code` 标识机场，子节点分别映射 city、serves、longitude、name、latitude。

### 7.4 用过滤表达式映射一元关系

```yaml
- concept: Flight
  link_mappings:
  - object_mapping:
      referent_mappings:
      - relationship: id
        expression: FLIGHT.id WHERE ( FLIGHT.diverted == TRUE )
    relationship: diverted
```

一元关系 `Flight.diverted`（“航班改航了”）只包含满足条件的航班：表达式带一个 `WHERE` 过滤。`people` 和 `sap_business_partner` 示例也用这种写法映射“标志”类关系。

---

## 8. 校验：validate_ontology 与 validate_mapping

![检查清单](images/06-checks.svg)

调用方式：

```bash
uv run --no-project validation/validate.py examples/flights.ontology.yaml --schema ontology/ontology.json
```

```bash
uv run --no-project validation/validate.py examples/flights.mapping.yaml --schema ontology/mapping.json
```

不带 `--schema` 时默认使用核心 schema，本体文档会因为缺少 `datasets` 而报 `[Schema]` 错。本次分析实测：三组示例（flights / people / sap_business_partner）的本体和映射，在指定正确 schema 时全部 PASSED。

### 8.1 一份故意写错的本体

```yaml
version: 0.3.0.dev0
name: bad
prefixes:
  foaf: http://xmlns.com/foaf/0.1/
ontology:
  - concept: Code
    type: ValueType
    extends: [Person]
  - concept: Person
    type: EntityType
    extends: [Employee]
    iri: schema:Person
    identify_by: [ssn]
    relationships:
      - name: nr
        roles: [{concept: Code}]
        multiplicity: OneToOne
        verbalizes: ["{Person} has {Code}"]
      - name: active
        multiplicity: ManyToOne
        verbalizes: ["{Person} is active"]
  - concept: Employee
    type: EntityType
    extends: [Person]
```

实际输出：

```
Validation FAILED with 6 error(s):

  [Reference] Value type 'Code' cannot extend entity type 'Person'
  [Reference] Value type 'Code' does not extend a built-in value type
  [Reference] Concept 'Person' identify_by references unknown relationship 'ssn'
  [Reference] Concept 'Person' iri uses undeclared prefix 'schema'
  [Arity] Relationship 'Person.active' has arity 1; multiplicity 'ManyToOne' needs at least one entry in roles
  [Reference] Concept 'Person' extends itself: Person -> Employee -> Person
```

### 8.2 实现要点

- **重复声明合并后再检查引用**：同名概念被声明两次时，只报一次 `[Unique]`，不会再把对第一个声明的每个引用都报成失败。
- **继承的关系也算**：`inherited_relationships()` 沿 extends 收集关系名，子类型可以用超类型的关系作 `identify_by`。
- **环检测**：`find_extends_cycles()` 用显式栈做迭代 DFS，“active / done” 两种状态，每个环只报一次，以路径形式给出。迭代而非递归，是为了避免极深层级导致 `RecursionError`。
- **值类型顶端只报一次**：一条不以内置值类型结尾的值类型链，只在链顶报错，链下每个值类型不再重复报。
- **嵌入模型也做核心检查**：`embedded_semantic_models()` 遍历已弃用的 `ontology_mappings[i].semantic_model`，跑完整的 12 项语义检查，再用 `_path_prefix_errors` 给每条诊断加上路径前缀，并保留 `ValidationWarning` 类型。

### 8.3 映射的交叉检查

```python
ontology, diagnostics = resolve_document_reference(ontology_ref, base, "ontology_ref")
ontology, diagnostics = schema_checked_document(ontology, "ontology/ontology.json", ...)
model, diagnostics = resolve_document_reference(model_ref, base, "semantic_model_ref")
model, diagnostics = schema_checked_document(model, "core-spec/ossie-schema.json", ...)
# None 表示这半边检查关闭：引用无法跟随，或被引用文档不是它承诺的那种文档
```

**“半边关闭”**是这里的关键设计：

- 本体那边读不到时，就不检查概念和关系；
- 语义模型那边读不到时，就不检查 `dataset.field`；
- 另一半照常检查；
- 引用无法跟随只产生警告，比如没有 iri，或 iri 不是路径而是需要 catalog 解析的 IRI。

字段比较遵循表达式语言的标识符规则：普通标识符不区分大小写，带引号的按原样比较，模型里的名字按 `declared_name` 规范化。名字只差大小写的数据集，对普通标识符来说是同一个数据集，它们的字段会合并。没有声明 `fields` 的数据集不暴露任何字段（spec.md Name Resolution）。

---

## 9. Python SDK 中的本体

| 类 | 对应 schema | 要点 |
|----|------------|------|
| `OssieOntologyModel(OssieDocument)` | 根 | 继承 `from_ossie_yaml/json`、`to_ossie_yaml/json`、`_invalid_below`、UniqueKeyLoader（见 03 篇） |
| `OssieConceptComponent` | OntologyComponent | frozen + extra=forbid |
| `OssieOntologyRelationship` | Relationship | `verbalizes: DistinctNames` 必填 |
| `OssieRole` | Role | |
| `OssieConceptType` / `OssieMultiplicity` | 枚举 | `str, Enum` |
| `OssieOntologyMapping` | OntologyMap（已弃用的嵌入式） | `semantic_model: OssieSemanticModel` |
| `OssieConceptMapping` / `OssieObjectMapping` / `OssieReferentMapping` / `OssieLinkMapping` | 同名 | `min_length=1` + “至少一个”校验 |

`python/tests/test_ontology_models.py` 的主要测试：

- **往返**：flights / sap / people / foaf 本体以及 `flights.yaml`（嵌入式映射）做 `from_ossie_yaml → to_ossie_yaml` 往返，YAML 解析结果必须相等，JSON 往返后对象相等。
- **文档级检查同样适用**：缺 `version`、重复键（UniqueKeyLoader 报 `duplicate`）、`description:` 为 null（`_invalid_below`）都会报错。
- **schema 一致性**：`test_models_mirror_the_schema_properties` 检查每个 SDK 模型的字段集合与 `ontology/ontology.json` 中对应 `$defs` 的 properties 一致；`test_enums_match_the_ontology_schema` 检查枚举值一致；`test_version_matches_the_schema_const` 检查版本常量一致。
- **结构约束**：空字符串（`test_empty_strings_are_rejected`）、重复项（`test_repeated_names_are_rejected`）、非法多重性、嵌套 referent / link 映射、annotations 必须是 JSON 并能往返，都有专门测试。

---

## 10. 一个完整示例：flights

![flights 本体](images/06-flights-graph.svg)

flights 是 Ossie 最完整的本体示例：

- 32 个值类型，构成单位层级：`RunwayLength → NrFeet → Decimal`、`Capacity → NrPounds → Integer`；
- 约束值域：`DegreesLatitude ∈ [-90, 90]`、`CancelationCode ∈ {A, B, C, D}`、`DistanceGroup ∈ [1, 10]`；
- 12 个实体类型，覆盖简单标识（Airport.code、Carrier.code、Flight.id）和复合标识（City、Runway、Model）；
- 一元关系（`canceled`、`diverted`）、二元关系，以及三元的时间序列关系 `registers_latitude_series (Flight, DateTime, DegreesLatitude)`；
- 聚合派生关系（`Airport.average_departure_delay`、`Route.average_arrival_delay`）；
- 全局约束 `COUNT[Airport] > 0`。

配套的 `flights.semantic_model.yaml` 有 RUNWAY、AIRCRAFT、AIRPORT、FLIGHT 等数据集，字段都写成 `expression: {sql: 列名}`；`flights.mapping.yaml` 把两边连起来。

```mermaid
flowchart LR
    subgraph SM[语义模型 Flights semantic model]
      A1[AIRPORT.code]
      A2[AIRPORT.city_nm]
      A3[AIRPORT.state_code]
      A4[AIRPORT.state_nm]
    end
    subgraph ON[本体 Flights]
      Airport -->|city| City
      City -->|state| State
      Airport -->|code| AirportCode
      City -->|name| CityName
      State -->|code| StateCode
      State -->|name| StateName
    end
    A1 -. referent: Airport.code .-> Airport
    A2 -. referent: City.name .-> City
    A3 -. referent: City.state → State.code .-> City
    A3 -. referent: State.code .-> State
    A4 -. link: State.name .-> StateName
```

---

## 11. 设计取舍与开放问题

| 取舍 | Ossie 的选择 | 理由 |
|------|-------------|------|
| 本体与语义模型合一还是分开 | 分开，用映射连接 | 多对多复用；不同团队、不同生命周期 |
| 映射嵌入还是独立 | 独立（嵌入式已弃用） | 一对文档最多一份映射；可以单独版本化 |
| 本体表达式语言 | 先作为不透明字符串 | 规范先定结构，表达式语义后续再标准化；避免过早绑定 |
| 二元化还是 n 元 | n 元 + 角色 | ORM 传统；三元事实（时间序列、价格）不必人为拆成“事件实体” |
| 与 RDF/OWL 的关系 | IRI + annotations，不直接采用 RDF | 本地名对人友好；IRI 用于对齐；annotations 保证可往返 |
| 工具支持 | 规范先行 | 规范明说独立映射文档的解析器和转换器支持还没有；SDK 目前只支持嵌入式映射 |

一句话总结：**语义模型让机器知道“怎么算”，本体让人和 AI 知道“算的是什么”**。映射文档是两者之间唯一的、可校验的桥梁。
