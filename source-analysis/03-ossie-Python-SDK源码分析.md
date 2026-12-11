# 03 · Ossie Python SDK（`apache-ossie`）源码分析

> 本篇对应源码：`python/pyproject.toml`、`python/src/ossie/__init__.py`、`python/src/ossie/models.py`（843 行）、`python/src/ossie/_loading.py`、`python/tests/*`（7 个测试文件共 3138 行）。
>
> SDK 是整个生态的"**公共数据结构**"：ossie 仓库自己的 OST 测试运行器（`ossie_ost`）、校验器的部分逻辑，以及 ossie-converters 中几乎所有 Python 转换器，都 `from ossie import OssieSemanticModel, ...` 来读写 Ossie 文档。理解 SDK = 理解所有转换器的"中间表示（IR）"。

---

## 1. 包定位与依赖

| 项 | 值 |
|---|---|
| 包名 | `apache-ossie`，版本 `0.3.0.dev0`（与规范版本一致） |
| 构建 | hatchling，wheel 只打包 `src/ossie` |
| Python | `>=3.11`（使用 `typing.Self`） |
| 运行依赖 | `pydantic>=2.0`、`PyYAML>=6.0`（**仅两个**） |
| 开发依赖 | `pytest>=8.0`；`uv>=0.9.0` 管理 |
| 公开 API | `__init__.py` 的 `__all__` 导出 33 个名字；`__version__` 来自已安装包的元数据，未安装时为 `"unknown"` |

**为什么只依赖 pydantic + PyYAML？** SDK 要被几十个转换器引用，依赖越少越不容易与厂商 SDK（如 pythonnet、Snowflake connector、neverblink-linkml）冲突。`jsonschema`、`sqlglot` 等更重的依赖被放在独立的 `validation/validate.py`（PEP 723 内联依赖）里。

## 2. 模块结构

![SDK 分层结构](images/03-sdk-architecture.svg)

```mermaid
flowchart TB
    subgraph pkg["python/src/ossie"]
        INIT["__init__.py<br/>导出 33 个公开名字 + __version__"]
        MODELS["models.py<br/>枚举 · 核心模型 · 本体模型 · 文档读写"]
        LOAD["_loading.py<br/>UniqueKeyLoader（YAML）<br/>unique_json_object（JSON）"]
    end
    INIT --> MODELS
    MODELS --> LOAD
    MODELS --> PYD["pydantic v2<br/>BaseModel / Field / validators / serializers"]
    LOAD --> YAML["PyYAML SafeLoader"]
    subgraph users["下游使用者"]
        OST["ost/ossie_ost（Catalog、lowering）"]
        CONV["ossie-converters 各转换器"]
        TESTS["python/tests"]
    end
    users --> INIT
```

`models.py` 内部按区域划分：

| 行号区间（约） | 内容 |
|---|---|
| 1–172 | 导入、常量（`_MAX_REPORTED=20`、错误文案）、`_invalid_below` 递归检查器、`_listed`、`_invalid_properties` |
| 173–300 | 7 个枚举：`OssieDialect`、`OssieDataType`、`OssieCardinality`、`OssieVendor`、`OssieDesiredDirection`、`OssieDefaultAggregation`、`OssieTimeGranularity` |
| 303–440 | 叶子模型：`OssieAIContextObject`、`OssieNonportableExtension`、`OssieDialectExpression`、`OssieExpression`、`OssieDimension`、扩展元数据、`OssieField`、`OssieMetric` |
| 440–520 | `_distinct`、`OssieDataset`、`_DOCUMENT_INPUT`、`OssieRelationship` |
| 520–650 | `OssieVersion`、`OssieDocument`（读写入口）、`OssieSemanticModel` |
| 650–843 | 本体：`OssieConceptType`、`OssieMultiplicity`、`OssieRole`、`OssieOntologyRelationship`、`OssieConceptComponent`、映射类、`OssieOntologyModel` |

## 3. 类层次图

```mermaid
classDiagram
    direction TB
    class BaseModel { <<pydantic>> }
    class OssieDocument {
        +version: Literal["0.3.0.dev0"]
        +to_ossie_yaml(**kw) str
        +to_ossie_json(**kw) str
        +from_ossie_yaml(text)$ Self
        +from_ossie_json(text)$ Self
        #_embedded_documents(data)$
        #_from_document(data)$
    }
    class OssieSemanticModel {
        +name
        +description
        +ai_context
        +datasets: list~OssieDataset~ (min 1)
        +relationships
        +metrics
        +nonportable_extensions
    }
    class OssieOntologyModel {
        +name
        +ontology: list~OssieConceptComponent~ (min 1)
        +ontology_mappings (deprecated)
        +requires / annotations / prefixes
        #_embedded_documents() 产出 ontology_mappings[i].semantic_model
    }
    BaseModel <|-- OssieDocument
    OssieDocument <|-- OssieSemanticModel
    OssieDocument <|-- OssieOntologyModel
    BaseModel <|-- OssieDataset
    BaseModel <|-- OssieField
    BaseModel <|-- OssieMetric
    BaseModel <|-- OssieRelationship
    BaseModel <|-- OssieExpression
    BaseModel <|-- OssieDialectExpression
    BaseModel <|-- OssieDimension
    BaseModel <|-- OssieNonportableExtension
    BaseModel <|-- OssieAIContextObject
    OssieSemanticModel *-- OssieDataset
    OssieSemanticModel *-- OssieRelationship
    OssieSemanticModel *-- OssieMetric
    OssieDataset *-- OssieField
    OssieDataset *-- OssieMetric
    OssieField *-- OssieExpression
    OssieMetric *-- OssieExpression
    OssieExpression *-- OssieDialectExpression
    OssieOntologyModel *-- OssieConceptComponent
    OssieOntologyModel *-- OssieOntologyMapping
    OssieOntologyMapping *-- OssieSemanticModel : 嵌入完整核心文档
```

## 4. 通用设计约定（所有模型共享）

### 4.1 `frozen=True`：不可变

所有模型都是 `ConfigDict(frozen=True, ...)`。原因：
- 转换器常常在多个地方共享同一个字段/指标对象，不可变能防止"一个转换步骤悄悄改了另一个步骤依赖的对象"；
- 可哈希，便于做缓存与集合运算；
- 修改需要 `model_copy(update=...)`，让变换显式化。

### 4.2 `extra="forbid"`：拒绝未知键

除了 `OssieAIContextObject`（`extra="allow"`），所有模型禁止额外键。这与 JSON Schema 的 `additionalProperties: false` 对齐——拼错一个键（如 `primary_keys`）会立即报错，而不是被静默丢弃。**这正是"宁可报错不静默"原则在 SDK 中的体现**。

### 4.3 "None 即省略"与序列化

- 可选属性默认 `None`；
- `to_ossie_yaml/json` 默认 `by_alias=True, exclude_none=True`：输出使用别名（`from`），并省略值为 `None` 的可选属性，使往返（round trip）不会凭空多出键；
- 例如 `OssieRelationship.cardinality` 默认 `None` 而不是 `MANY_TO_ONE`：注释写明"省略时为 None，往返不会添加该键；None 表示 MANY_TO_ONE"。

### 4.4 与 schema 对齐的"镜像校验器"

| schema 约束 | pydantic 实现 |
|---|---|
| `minLength: 1` | `Field(min_length=1)`（名字、source、方言等） |
| `minItems: 1` | `Field(min_length=1)`（datasets、primary_key、unique_keys、关系列数组） |
| `uniqueItems` | `AfterValidator(_distinct)`（主键、每个唯一键定义、本体名字列表） |
| `anyOf required` | `_require_any(model, *names)`（本体映射）/ `OssieExpression` 的 model_validator |
| `const` 版本号 | `OssieVersion = Literal["0.3.0.dev0"]` |
| 枚举 | `str, Enum` 子类 |
| 严格布尔 | `StrictBool`（`dimension.is_time`、`hidden`） |

## 5. 枚举详解

```mermaid
mindmap
  root((枚举))
    OssieDialect（开放：字段接受任意字符串）
      ANSI_SQL SNOWFLAKE MDX MAQL TABLEAU
      DATABRICKS BIGQUERY SIGMA THOUGHTSPOT DAX
      HOLISTICS_AQL SPARQL TRINO CLICKHOUSE
      POSTGRES REDSHIFT PYICEBERG OMNI DUCKDB
    OssieVendor（开放）
      SNOWFLAKE SALESFORCE DBT DATABRICKS GOODDATA
      SEMANTIDO HONEYDEW WISDOM POWER_BI SIGMA
      THOUGHTSPOT HEX ATACCAMA OMNI PRECISELY
      GASP CARTO DRIZZLE_CUBE ELASTICORE RILL
    OssieDataType（封闭）
      String Integer Decimal Float Boolean
      Date Time DateTime DateTimeTz Opaque
    OssieCardinality（封闭）
      ManyToOne OneToOne OneToMany
    扩展元数据（封闭）
      DesiredDirection
      DefaultAggregation
      TimeGranularity
```

注意 **`OssieDialect` 与 `OssieVendor` 只是"知名值"列表**：`OssieDialectExpression.dialect` 和 `OssieNonportableExtension.vendor_name` 的类型是 `str`（非空），而不是枚举——这与规范"方言/厂商是自由字符串"完全一致。枚举只用于代码里引用常量、避免拼写错误。`OssieDataType` 等则是封闭的，未知值会校验失败。

`OssieDialect`/`OssieVendor` 的取值与 `spec.yaml`、`extensions/*.md` 中的目录同步，由 `scripts/generate-spec-types.py` 与 CI 检查保障（见第 07 篇）。

## 6. 核心模型逐个解析

### 6.1 `OssieExpression`

```python
class OssieExpression(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    sql: str | None = Field(default=None, min_length=1)          # OSSIE_SQL_2026
    nonportable_dialects: list[OssieDialectExpression] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def _require_sql_or_nonportable_dialects(self):
        if self.sql is None and not self.nonportable_dialects:
            raise ValueError("expression requires at least one of 'sql' or 'nonportable_dialects'")
        return self
```

实现了规范"至少一个、任一可单独存在"。空字符串 `sql: ""` 被 `min_length=1` 拒绝；空数组 `nonportable_dialects: []` 被 `min_length=1` 拒绝。

### 6.2 `OssieField.is_time_dimension()`

```python
def is_time_dimension(self) -> bool:
    if self.dimension is None:
        return False                          # 没有 dimension 块就不是维度
    if self.dimension.is_time is not None:
        return self.dimension.is_time         # 显式值优先
    return self.datatype in _TEMPORAL_DATA_TYPES   # Date/Time/DateTime/DateTimeTz
```

这是规范"`is_time` 默认值推导"的**唯一权威 Python 实现**，转换器判断"是否时间维度"时应调用它，而不是自己读 `dimension.is_time`。注意一个细节：**没有 `dimension` 块的字段永远不是时间维度**，即使 `datatype: Date`。

### 6.3 `OssieDataset` 与 `_distinct`

```python
primary_key: Annotated[list[str], AfterValidator(_distinct)] | None = Field(default=None, min_length=1)
unique_keys: list[Annotated[list[str], Field(min_length=1), AfterValidator(_distinct)]] | None = Field(default=None, min_length=1)
```

- `_distinct` 镜像 schema 的 `uniqueItems`，**按书写形式比较**（大小写敏感），所以 `[email, email]` 在 SDK 层被拒；
- 规范说字段名大小写不敏感，因此 `[email, EMAIL]` 这种"大小写不同的重复"由 `validate.py` 的语义阶段检查（schema 关键字无法表达）；
- 两个唯一键定义相同**不是错误**（冗余而非错误），`validate.py` 只给警告，包括重新排序/改变大小写的情况。

### 6.4 `OssieRelationship`：`from` 关键字问题

```mermaid
flowchart LR
    Y["YAML: from: orders"] -->|"alias='from'"| P["Python 属性 from_dataset"]
    PY["Python: OssieRelationship(from_dataset='orders', ...)"] -->|"populate_by_name=True"| P
    BAD["YAML: from_dataset: orders"] -->|"context=_DOCUMENT_INPUT<br/>mode='before' 校验器"| ERR["❌ use 'from' instead of<br/>the Python field name 'from_dataset'"]
    P -->|"to_ossie_yaml(by_alias=True)"| OUT["输出 from: orders"]
```

- `_DOCUMENT_INPUT = object()` 是一个哨兵对象，只有经 `from_ossie_yaml/json` 读取文档时才作为 `context` 传入；Python 代码构造对象时不受限制；
- pydantic 会把 context 传递到嵌套模型，所以本体映射中嵌入的语义模型里的关系也会被检查；
- `_require_equal_column_arity`：两侧列数必须相等，错误信息给出关系名与两侧数量。

### 6.5 `OssieAIContextObject`：保留 null 额外键

```python
class OssieAIContextObject(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")
    instructions: str | None = None
    synonyms: tuple[str, ...] | None = None      # tuple：配合 frozen 可哈希
    examples: tuple[str, ...] | None = None

    @model_serializer(mode="wrap")
    def _serialize_context(self, handler, info):
        data = handler(self)
        if info.exclude_none and self.model_extra:
            null_extras = {k: v for k, v in self.model_extra.items() if v is None}
            data.update(_AI_CONTEXT_EXTRAS.dump_python(null_extras, include=info.include, exclude=info.exclude))
        return data
```

问题背景：`exclude_none=True` 会把所有 `None` 都删掉，但规范规定 `ai_context` 对象形式 `additionalProperties: true`，用户写的 `custom_key: null` 是**合法数据**，不应在往返中丢失。解决：在包装序列化器里把值为 `None` 的额外键加回来，并尊重 include/exclude。`test_ai_context_serialization.py`（144 行）专门测这个行为。

### 6.6 `OssieNonportableExtension`

```python
vendor_name: str = Field(min_length=1)
data: dict[str, Any]       # 必须是对象；{} 合法；内部 null 保留
```

`data` 内的值由 `_invalid_below` 在**文档读取时**检查：必须是 JSON 值（bool/int/float/str/dict/list/None）。YAML 日期、时间戳、集合、bytes、`!!omap`/`!!pairs`、非字符串键都会被拒。

## 7. 文档读写：`OssieDocument`

### 7.1 为什么要单独的 `from_ossie_yaml/json`，而不是直接 `model_validate`？

docstring 解释得很清楚：`model_validate` **故意保持宽松**——Python 代码构造模型时常常写 `label=dim.label`（可能是 None），意思是"省略"。而**文档**是 schema 管辖的工件，必须严格。于是两条入口：

```mermaid
flowchart TB
    subgraph strict["严格入口：from_ossie_yaml / from_ossie_json"]
        T["文本"] --> LD["YAML: yaml.load(Loader=UniqueKeyLoader)<br/>JSON: json.loads(object_pairs_hook=unique_json_object)"]
        LD -->|"重复键 → 报错"| CHK["_invalid_properties(data)<br/>递归检查"]
        CHK -->|"null / 非有限数 / 非 JSON / 非字符串键"| E1["ValueError（按原因分组，最多列 20 个路径）"]
        CHK --> VER["检查 version 存在<br/>（根 + 嵌入文档）"]
        VER -->|"缺失"| E2["ValueError: missing the required property"]
        VER --> MV["model_validate(data, context=_DOCUMENT_INPUT)"]
    end
    subgraph lenient["宽松入口：model_validate / 构造函数"]
        PY["Python dict / kwargs"] --> MV2["model_validate(data)<br/>None = 省略；version 有默认值"]
    end
    MV --> OBJ["不可变模型对象"]
    MV2 --> OBJ
    OBJ --> OUT["to_ossie_yaml / to_ossie_json<br/>by_alias + exclude_none<br/>version 排第一"]
```

![严格与宽松入口](images/03-load-pipeline.svg)

### 7.2 `_invalid_below`：一个精巧的递归检查器

签名：`_invalid_below(node, path, active, walked, free_form, ai_context, extension_data)`

| 参数 | 作用 |
|---|---|
| `path` | 当前 JSONPath 风格路径（如 `datasets[0].fields[2].label`），用于诊断 |
| `active` | 当前分支上的容器 `id` 元组：**再次遇到 = 循环别名**（YAML `&a [*a]`），抛 `_cyclic` |
| `walked` | 已走过的 `(id, free_form, ai_context, extension_data)`：同一锚点在兄弟分支复用时**只检查一次**，避免 `[*prev, *prev]` 链导致 2^n 级展开（"十亿笑声"类攻击） |
| `free_form` | 在 `ai_context` 额外键或 `data`/`annotations` 下，`null` 合法 |
| `ai_context` | 位于 `ai_context` 对象中：推荐键（instructions/synonyms/examples）不能为 null，其它键可以 |
| `extension_data` | 位于 `nonportable_extensions.data` 或本体 `annotations` 下：必须严格 JSON |

检查顺序与规则：

```mermaid
flowchart TD
    N["节点"] --> F{"float 且非有限？"}
    F -- "是" --> R1["报告：_NON_FINITE"]
    F -- "否" --> X{"extension_data 且<br/>不是 JSON 类型？"}
    X -- "是" --> R2["报告：_NOT_JSON（YAML 日期/集合/bytes…）"]
    X -- "否" --> C{"是 dict/list？"}
    C -- "否" --> OK["无问题"]
    C -- "是" --> CY{"id 在 active 中？"}
    CY -- "是" --> R3["抛出：cyclic alias"]
    CY -- "否" --> W{"已在 walked 中？"}
    W -- "是" --> OK
    W -- "否" --> REC["遍历子项：<br/>dict 键非字符串（扩展区）→ _NOT_STRING_KEY<br/>值为 None 且非合法 null → _NULL<br/>否则递归（更新 free_form/ai_context/extension_data）"]
```

为什么要拒绝非有限数？`yaml.safe_load` 能读出 `.nan`、`.inf`，`json.loads` 接受非标准的 `NaN`/`Infinity`，但 JSON 无法表示它们——一个 `NaN` 经过 `to_ossie_json` 会变成 `null`，往返被破坏。

为什么要拒绝 null？`ossie-schema.json` 中**没有任何属性可为 null**。YAML 中写 `label:`（空值）在宽松模式下被当成"省略"，但在文档中它是一个错误，必须提示用户删掉。

诊断按原因分组，每组最多列出 `_MAX_REPORTED = 20` 条路径，其余计数（"and N more"）——"修好列出的那些，下次运行可能暴露更多"。

![_invalid_below 示例](images/03-invalid-below.svg)

### 7.3 `version` 的双重身份

- Python 构造时 `version` 有默认值 `"0.3.0.dev0"`，方便代码创建模型；
- 但 schema 要求 `version` 必填，所以**文档**缺少 `version` 必须报错——包括**嵌入文档**（本体映射中的 `semantic_model`），否则它们会在写回时被默认值"偷偷补上"；
- `_embedded_documents` 是钩子方法：`OssieDocument` 返回空，`OssieOntologyModel` 产出每个 `ontology_mappings[i].semantic_model`；
- 序列化器 `_serialize_document` 把 `version` 移到输出的第一位，保证生成文件的可读性与稳定 diff。

## 8. `_loading.py`：YAML/JSON 加载的安全细节

### 8.1 `UniqueKeyLoader(yaml.SafeLoader)`

PyYAML 默认行为：重复键时**后者静默覆盖前者**。在语义模型里这非常危险——两个 `expression:` 键，只有一个生效，作者却毫无察觉。

```mermaid
sequenceDiagram
    participant Caller as from_ossie_yaml
    participant L as UniqueKeyLoader
    participant S as SafeLoader（父类）
    Caller->>L: yaml.load(text, Loader=UniqueKeyLoader)
    L->>L: construct_document(node)
    L->>L: _check_unique_keys(node, visited)<br/>在合并（<<）展开前检查原始映射
    Note over L: 合并键 <<：只递归检查其来源，不计为重复<br/>"=" 值键：按字符串读取但不修改共享节点的 tag<br/>集合型键：直接报 unhashable（避免构造时提前展开合并）
    L->>S: super().construct_document(node)
    S->>L: flatten_mapping(node)（被覆写）
    Note over L: 修复 PyYAML 6.0.4 的序列合并优先级回归<br/><<: [first, second] 中 first 应覆盖 second<br/>从右侧去重相同 key 节点，防止重复锚点指数膨胀
    S-->>Caller: Python 对象
```

两个关键点：

1. **先检查后展开**：SafeLoader 展开合并时会就地修改共享的别名节点，所以必须在 `construct_document` 一开始、展开之前检查重复键；
2. **修复上游回归**：PyYAML 6.0.4 去掉了序列合并的 `submerge.reverse()`，导致 YAML 1.1 规定的"`<<: [first, second]` 中前者优先"被反转。SDK 覆写 `flatten_mapping`，手动反转合并源，并对相同 key 节点从右去重。YAML 合并覆盖（`<<: *base` 后再写同名键覆盖）依然支持。

![UniqueKeyLoader](images/03-unique-loader.svg)

### 8.2 `unique_json_object`

作为 `json.loads(object_pairs_hook=...)`，遇到重复键抛 `ValueError("document contains duplicate key ...")`。标准库 `json` 默认也是"后者覆盖前者"。

## 9. 本体模型（Layer 4 的 Python 表示）

```mermaid
classDiagram
    class OssieOntologyModel {
        +version
        +name
        +description
        +ai_context
        +requires: DistinctNames
        +ontology: OssieConceptComponent[1..*]
        +ontology_mappings: OssieOntologyMapping[] «deprecated»
        +annotations: dict
        +prefixes: dict~str,IRI~
    }
    class OssieConceptComponent {
        +concept
        +type: EntityType|ValueType
        +extends / derived_by / identify_by / requires
        +relationships: OssieOntologyRelationship[]
        +annotations
        +iri
    }
    class OssieOntologyRelationship {
        +name
        +roles: OssieRole[] «第一个角色隐式=所属概念»
        +multiplicity: ManyToOne|OneToOne
        +derived_by / requires
        +verbalizes: DistinctNames «必填»
        +annotations / iri
    }
    class OssieRole {
        +concept
        +name? «同一概念扮演多个角色时需要»
        +annotations
    }
    class OssieOntologyMapping {
        +semantic_model: OssieSemanticModel «完整核心文档»
        +concept_mappings: OssieConceptMapping[]
    }
    class OssieConceptMapping {
        +concept
        +object_mappings? / link_mappings? «至少一个»
    }
    class OssieObjectMapping {
        +concept?
        +expression? / referent_mappings? «至少一个»
    }
    class OssieReferentMapping {
        +relationship
        +expression? / referent_mappings? «递归»
    }
    class OssieLinkMapping {
        +relationship?
        +object_mapping
        +children: OssieLinkMapping[] «树深度=关系元数»
    }
    OssieOntologyModel *-- OssieConceptComponent
    OssieConceptComponent *-- OssieOntologyRelationship
    OssieOntologyRelationship *-- OssieRole
    OssieOntologyModel *-- OssieOntologyMapping
    OssieOntologyMapping *-- OssieConceptMapping
    OssieConceptMapping *-- OssieObjectMapping
    OssieConceptMapping *-- OssieLinkMapping
    OssieObjectMapping *-- OssieReferentMapping
    OssieReferentMapping *-- OssieReferentMapping
    OssieLinkMapping *-- OssieLinkMapping
    OssieLinkMapping *-- OssieObjectMapping
```

注意命名区分：`OssieOntologyRelationship`（概念间关系，带角色与多重性）≠ `OssieRelationship`（数据集间 JOIN）。`OssieConceptComponent` 在 schema 中叫 `OntologyComponent`。嵌入式 `ontology_mappings` 已被 schema 标为弃用，只为旧文档继续通过校验；新映射是独立文档（`ontology/mapping.json`）。本体语义详见第 06 篇。

## 10. 测试体系

| 文件 | 行数 | 覆盖 |
|---|---|---|
| `test_models.py` | 964 | 各模型字段、必填、枚举、`is_time_dimension`、主键去重、关系列数、frozen、extra=forbid |
| `test_serialization.py` | 807 | YAML/JSON 往返、别名、`exclude_none`、version 排序、扩展 data 中 null 保留 |
| `test_ontology_models.py` | 513 | 本体与映射模型、`_require_any`、嵌入文档 version |
| `test_loading.py` | 331 | 重复键（含合并、序列合并优先级、锚点去重、循环别名）、JSON 重复键 |
| `test_validation.py` | 316 | 缺失必填（数据集/字段/关系/指标/扩展/方言）、表达式至少一种形式 |
| `test_ai_context_serialization.py` | 144 | AI 上下文 null 额外键保留、include/exclude 交互 |
| `conftest.py` | 63 | `make_expression` 工厂、`document_data` 夹具（带 `DateTimeTz` 字段、模型级指标） |

运行：`cd python && uv run pytest`（或仓库根 `make test`）。`python-ci.yml` 工作流在 PR 上运行。

## 11. 典型用法

```python
from ossie import (OssieSemanticModel, OssieDataset, OssieField, OssieExpression,
                   OssieMetric, OssieRelationship, OssieNonportableExtension)

# 1) 严格读取文档
model = OssieSemanticModel.from_ossie_yaml(open("examples/tpcds_semantic_model.yaml").read())

# 2) 遍历：找出时间维度
for ds in model.datasets:
    for f in ds.fields or []:
        if f.is_time_dimension():
            print(ds.name, f.name)

# 3) 构造（宽松入口），frozen → 用 model_copy 修改
orders = OssieDataset(
    name="orders", source="sales.public.orders", primary_key=["order_id"],
    fields=[OssieField(name="order_id", expression=OssieExpression(sql="o_orderkey"))],
    nonportable_extensions=[OssieNonportableExtension(vendor_name="MYTOOL", data={"_v": 1, "x": None})],
)
model2 = model.model_copy(update={"datasets": [*model.datasets, orders]})

# 4) 写回（别名 from、省略 None、version 在首位、data 中的 null 保留）
print(model2.to_ossie_yaml())
```

> 注意：`model_copy(update=...)` 不会重新校验；要确保结果合法，可 `OssieSemanticModel.model_validate(model2.model_dump(by_alias=True))` 或直接用 `validate.py` 校验输出文件。

## 12. 转换器如何依赖 SDK

```mermaid
flowchart LR
    subgraph import["导入方向（厂商 → Ossie）"]
        V1["厂商原生格式"] --> P1["转换器解析"] --> B1["构造 OssieSemanticModel<br/>（私有信息 → OssieNonportableExtension）"] --> W1["to_ossie_yaml()"]
    end
    subgraph export["导出方向（Ossie → 厂商）"]
        R2["from_ossie_yaml()<br/>（严格读取）"] --> T2["遍历 datasets/fields/metrics<br/>选择方言、读取自己的扩展"] --> G2["生成厂商格式"]
    end
    W1 --> DOC[("Ossie 文档")] --> R2
```

在 ossie-converters 仓库中，绝大多数 Python 转换器通过 git 子模块或 PyPI 依赖使用这个 SDK（见第 10 篇），所以 SDK 的每一次 breaking change（例如 `custom_extensions` → `nonportable_extensions`）都会传导到所有转换器——这也是为什么 converters 仓库有一个统一的 `interop` 框架来持续验证它们。

## 13. 小结

| 设计决策 | 解决的问题 |
|---|---|
| 两个依赖 | 不与转换器的厂商依赖冲突 |
| frozen + forbid | 防止共享对象被意外修改；拼写错误立即暴露 |
| 严格/宽松双入口 | 文档严格对齐 schema；Python 构造保持易用 |
| `_invalid_below` | null、NaN、非 JSON、循环别名、指数膨胀全部在入口拦截 |
| `UniqueKeyLoader` | 消灭 YAML/JSON "后者静默覆盖"的重复键问题，并修复 PyYAML 回归 |
| `is_time_dimension()` | 规范默认值推导的唯一实现 |
| `_DOCUMENT_INPUT` 哨兵 | 文档中只能写 `from`，代码中可用 `from_dataset` |
| null 额外键保留 | ai_context/扩展 data 往返无损 |
