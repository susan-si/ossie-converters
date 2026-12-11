# 10 · ossie-converters：总体架构与公共模式

> 本文回答四个问题：**ossie-converters 是什么、为什么要单独一个仓库、33 个转换器共享哪些套路、怎样读懂（以及写出）一个转换器**。
> 所有结论均来自 `susan-si/ossie-converters` 源码，示例命令在本地实际跑过（Ossie 子模块固定在 `0d83b6dc`）。
> 文中的规范章节一律写作“第 N 节”。

---

## 1. 它解决什么问题

### 1.1 问题：每个工具都有自己的“语义层方言”

一家公司常常同时用 dbt、Snowflake Cortex Analyst、Power BI、Tableau、Looker 等工具。它们都有“语义模型”：

- 哪些表；
- 表之间怎么 join；
- “收入”“毛利”怎么算。

但每家的文件格式都不同：

| 工具 | 原生格式 | 定义“收入”的写法（示意） |
|---|---|---|
| Snowflake Cortex Analyst | 语义模型 YAML | `metrics: - name: revenue  expr: SUM(amount)` |
| dbt MetricFlow | `semantic_manifest.json` | `measures` + `metrics.type_params` |
| Power BI | TMDL / PBIP | DAX：`Revenue = SUM(Sales[Amount])` |
| Tableau | `.tds` / `.twb` XML | 计算字段 `SUM([Amount])` |
| Looker / BigQuery | LookML | `measure: revenue { type: sum sql: ${amount} ;; }` |

同一个“收入”要维护 N 份。任何一处改了而别处没改，数字就对不上。这就是第 02 篇讲的“指标漂移”在**工具层面**的表现。

### 1.2 Ossie 的回答：一个中立格式 + 一圈转换器

Ossie 主仓库（第 01–07 篇）定义了中立的语义模型格式，以及它的查询语义和本体层。光有格式还不够，还要有人把各家格式**翻译进来、翻译出去**。这就是 ossie-converters 的职责。

![ossie-converters 中心辐条架构](images/10-hub.svg)

README 里的原话：

> With N vendors, a point-to-point strategy would require N*(N-1) converters. With Ossie as the hub, only 2*N converters are needed (one import and one export per vendor), and interoperability with all other vendors comes for free.

按 33 个转换器计算：

- 点对点需要 33 × 32 = **1056** 个单向转换器；
- 中心辐条只要 33 × 2 = **66** 个方向（每个辐条一个 import、一个 export）。

```mermaid
flowchart LR
    subgraph P2P["点对点：N·(N−1)"]
        A1[dbt] <--> B1[Snowflake]
        A1 <--> C1[Tableau]
        B1 <--> C1
        A1 <--> D1[Power BI]
        B1 <--> D1
        C1 <--> D1
    end
    subgraph HUB["中心辐条：2N"]
        H((Ossie))
        A2[dbt] <--> H
        B2[Snowflake] <--> H
        C2[Tableau] <--> H
        D2[Power BI] <--> H
    end
```

### 1.3 为什么需要一个**单独的**仓库

主仓库 `CONTRIBUTING.md` 写明：**主仓库不接收新转换器**。原因有四点：

1. **依赖爆炸**：
   - 转换器各自依赖厂商 SDK：`metricflow`、`motley-slayer==2.0.0`、`sqlglot`、Java 21 + Maven 等；
   - 这些不应进入规范仓库。
2. **节奏不同**：
   - 规范按 DISCUSS / VOTE 流程演进（第 07 篇）；
   - 转换器要跟着厂商格式频繁变动。
3. **责任边界**：
   - 转换器是“参考实现”，不是规范；
   - 规范的权威性不应被某个转换器的 bug 稀释。
4. **一致的跨转换器测试**：
   - 所有辐条放在一起，才能跑 interop 矩阵（第 11 篇），系统地测出“A → Ossie → B”的损失。

---

## 2. 仓库布局

![仓库布局](images/10-layout.svg)

```text
ossie-converters/
├── ossie/                 ← git 子模块，固定 commit（gitlink，不是版本文件）
├── <33 个转换器目录>/     ← 31 个 Python（pyproject.toml + uv.lock）+ 2 个 Java（salesforce、polaris：pom.xml）
├── interop/               ← 跨转换器矩阵 + 可移植性执行（第 11 篇）
├── test_support/          ← 共享测试工具：在非 UTF-8 区域设置下跑真实 CLI
├── dev/                   ← check-issue-templates、check-license
├── docs/                  ← 设计与计划文档
└── .github/workflows/     ← converter-<name>-ci.yml × 34 + interop-ci + 治理类工作流
```

数字核对（`for d in */` 统计）：

- 32 个目录有 `pyproject.toml`。其中 `interop` 不是转换器，因此 Python 转换器是 31 个。
- 2 个目录有 `pom.xml`：`salesforce`、`polaris`。
- 31 + 2 = **33 个转换器项目**，与 `interop/manifest.yaml` 里登记的 33 项一致。
- `slayer` 目录里**没有 src**，只有 `pyproject.toml`（依赖 `motley-slayer==2.0.0`）和一个往返测试。
  - 原因：SLayer 原生就存 Ossie 文档，转换就是它自带的命令 `slayer ossie-roundtrip`。
  - 这是“登记而不实现”的特例。

### 2.1 转换器按领域分族

| 族 | 转换器 | 典型输入/输出 |
|---|---|---|
| 语义层 / 指标层（9） | dbt、cube、lightdash、omni、honeydew、orionbelt、slayer、semantido、solid | YAML / JSON 模型文件 |
| BI / 分析（9） | tableau、thoughtspot、microsoft（Power BI）、sigma、hex、holistics、gooddata、bigquery（LookML）、salesforce | XML、TML、TMDL/PBIP、LookML、Java 模型 |
| 数仓 / 查询（4） | snowflake、databricks、wisdom、wisdom-semantic-view | Cortex Analyst YAML、Metric View、领域导出 JSON |
| 目录（3） | atlan、ataccama、polaris | 目录 API 记录 |
| 本体族（9） | ontology（共享包）、owl、rdfs、shacl、linkml、palantir、relationalai、nvidia、celonis | RDF/Turtle、LinkML、Foundry 本体、本体 YAML |

第 12–14 篇按这个分族逐一剖析。

### 2.2 子模块：为什么用 git submodule 固定 Ossie

```bash
git ls-tree HEAD ossie
# 160000 commit 0d83b6dcdb5e958756524e91cdc99176821d365f	ossie
```

子模块的作用：

- 规范是 `0.3.0.dev0`：未发布，仍在做“不兼容变更”（见第 4 节的 #617 → #817 → #868）。
- `apache-ossie` 包还没上 PyPI，只能从源码引用：

```toml
# dbt/pyproject.toml
[tool.uv.sources]
# apache-ossie is not yet published to PyPI; resolve it from the in-repo
# package for now. Remove this block once apache-ossie published to PyPI.
apache-ossie = { path = "../ossie/python", editable = true}
```

- **固定 commit = 所有转换器面对同一版规范**。规范变了，就开一个“pin bump” PR。这个 PR 包含：
  - 一行 gitlink 变更；
  - 由此需要的转换器修改。
- Dependabot 每周提一次 bump。急需新规范特性时手工 bump，步骤见 `CONTRIBUTING.md`：

```bash
git checkout -b bump-ossie-<shortsha>
git submodule update --init ossie
git -C ossie fetch origin && git -C ossie checkout <new-sha>
git add ossie                              # 只暂存一行 gitlink
git -C ossie log --oneline <old>..<new>    # 审阅要引入的变化
```

> 动手提示：clone 时要 `--recurse-submodules`。我第一次在未初始化子模块时跑 Snowflake 测试，有 1 个用例失败：它要读 `ossie/core-spec` 的 schema 来校验输出。执行 `git submodule update --init ossie` 后，442 个用例全部通过。

两种引用 Ossie 的方式：

| 方式 | 谁在用 | 说明 |
|---|---|---|
| path 依赖 `../ossie/python` | ataccama、celonis、dbt、hex、lightdash、ontology、semantido、sigma、tableau、wisdom（10 个） | 运行时导入 `ossie` Pydantic 模型 |
| 间接经 `apache-ossie-ontology`（`../ontology`） | owl、rdfs、shacl、linkml 等本体族 | 共享本体包再依赖 SDK |
| 不依赖 SDK | snowflake、cube、omni、solid、thoughtspot …… | 只在**测试**里读子模块的 schema / validate.py |

---

## 3. 一个转换器的解剖：以 Snowflake 为原型

Snowflake 转换器（`snowflake/src/ossie_snowflake/`，约 2 千行）结构最规整，可以当作“标准件”来读：

| 文件 | 行数 | 职责 |
|---|---|---|
| `_common.py` | 476 | 常量（`OSSIE_VERSION = "0.3.0.dev0"`、`VENDOR = "SNOWFLAKE"`、`STASH_VERSION = 1`）、数据类型映射、stash 协议、`is_portable_sql` |
| `ossie_to_snowflake.py` | 781 | export：Ossie → Cortex Analyst YAML |
| `snowflake_to_ossie.py` | 695 | import：Cortex Analyst YAML → Ossie |
| `cli.py` | 104 | `ossie-snowflake` 命令行 |

![转换器通用流水线](images/10-pipeline.svg)

### 3.1 export：入口与“守门”

```python
def convert_ossie_to_snowflake(ossie_yaml_str):
    root = yaml.safe_load(ossie_yaml_str)
    if not isinstance(root, dict):
        raise OssieConversionError("Invalid Ossie YAML: expected a mapping at the root")

    version_str = str(root.get("version", ""))
    if version_str != SUPPORTED_VERSION:                 # 版本闸门：只认 0.3.0.dev0
        raise OssieConversionError(...)

    if "semantic_model" in root:                         # 拒绝旧的包装形状
        raise OssieConversionError("Legacy 'semantic_model' wrappers are not supported; ...")

    if "dialects" in root or "vendors" in root:          # 拒绝旧的根级字段
        raise OssieConversionError("Root dialects and vendors are not supported by the Ossie spec")

    model = {key: value for key, value in root.items() if key != "version"}
    snowflake_model = _convert_model(model)
    return yaml.dump(snowflake_model, default_flow_style=False, sort_keys=False, allow_unicode=True)
```

设计要点：

- **严格版本匹配**：
  - 用 `!=` 而不是“≥”。dev 版本之间允许不兼容，宽松匹配只会把错误推迟到更难排查的地方。
  - 19 个转换器的 src 中显式出现 `0.3.0.dev0`。
- **拒绝旧形状**而不是“尽量兼容”：
  - 根 README 要求先迁移旧的 `semantic_model` 包装，再转换。
  - 唯一例外是 Microsoft：它接受 Snowflake Semantic View 返回的单模型 `0.1.1` 数组。
- `sort_keys=False`：保持字段声明顺序。README 的“Round-Trip Fidelity”一节要求保序，因为有些厂商对声明顺序敏感。
- `allow_unicode=True`：中文、韩文、emoji 原样输出。`test_support` 专门测这一点（见第 6 节）。

`_convert_model` 依次处理：

1. `name`：缺失就报错；
2. `description`：字符串形式的 `ai_context` 拼进描述；
3. `datasets → tables`；
4. `relationships`；
5. 模型级 `metrics`；
6. 最后调用 `_warn_dropped_fields(ossie, "model", ...)` 报告丢失的内容。

### 3.2 export：方言选择（中心辐条的“生死线”）

Ossie 表达式有两部分：

- 可移植的 `sql`（OSSIE_SQL_2026）；
- 一组 `nonportable_dialects`。

export 时必须选出一个目标仓库能执行的表达式：

```python
def _extract_expression(expression, field_name):
    portable_sql = expression.get("sql")
    dialects = expression.get("nonportable_dialects") or []
    ...
    if snowflake_expr is not None:  return snowflake_expr        # ① 本厂商方言
    if portable_sql is not None:    return portable_sql          # ② 可移植 sql（权威）
    if ansi_expr is not None:       return ansi_expr             # ③ ANSI_SQL 条目
    if ossie_sql_expr is not None:  return ossie_sql_expr        # ④ OSSIE_SQL_2026 条目
    if bigquery_expr is not None:                                # ⑤ 可翻译的方言
        translated = _translate_bigquery_expression(bigquery_expr)   # sqlglot bigquery → snowflake
        warnings.warn("... SQL translation can change results ... Review the generated expression.")
        return translated
    warnings.warn("Skipping field/metric ...: no Snowflake-compatible expression ...")
    return None                                                  # ⑥ 跳过并告警
```

![方言选择与可移植性标注](images/10-dialect.svg)

**第 ⑤ 步的翻译很克制**（`_translate_bigquery_expression`）：

- 只接受**单个**标量或聚合表达式；
- 出现 `exp.Query / Command / DDL / DML` 就拒绝；
- 出现 `exp.Anonymous`（sqlglot 不认识、只能原样输出的函数）也拒绝；
- 渲染时使用 `unsupported_level=ErrorLevel.RAISE`，有任何不支持的语法就抛错；
- 翻译成功后**仍然告警**：翻译可能改变结果，例如 cast 失败和 NULL 处理。

### 3.3 import：保守的“可移植性”判定

反方向更微妙。Snowflake 的 `expr` 是 Snowflake SQL，导入 Ossie 时要给它打标签：

- 标 `ANSI_SQL`：其他辐条都会采用它；
- 标 `SNOWFLAKE`：只读 ANSI_SQL 的辐条会**丢掉**这个字段。

源码注释说得很直白：

```python
# Ossie is a hub, and every exporter picks its own dialect, then ANSI_SQL,
# then OSSIE_SQL_2026, dropping any field labelled with none of them. A
# SNOWFLAKE-only label therefore does not merely lose fidelity downstream, it
# deletes the field from every other spoke, so expressions that are provably
# standard SQL are labelled ANSI_SQL and the label is narrowed only for SQL
# this converter cannot vouch for.
if is_portable_sql(expr):
    dialect = DIALECT_ANSI
else:
    dialect = DIALECT_SNOWFLAKE
    warnings.warn(f"[{kind} '{name}'] expression uses Snowflake-specific SQL; ...")
```

`is_portable_sql` 是一个**白名单**检查。它基于 sqlglot 的 Snowflake **分词器**，不做完整解析：

- 每个 token 必须属于允许的种类（`_PORTABLE_TOKENS`）；
- 每个函数调用必须在 `_ANSI_FUNCTIONS` 里，例如 ABS、AVG、CAST、COALESCE、COUNT、EXTRACT、LAG、LEAD；
- `CEIL/FLOOR` 的第二参数、`EXTRACT` 的部件等，还要过 `_call_is_portable`；
- 出现以下任一情况，直接判为不可移植：
  - 注释（分词器会把注释“搬走”）；
  - 反斜杠转义；
  - `::` 强转；
  - `IFF`、`ZEROIFNULL`；
  - variant 路径；
  - 被当作函数调用的类型名（如 `DATE(ts)`）。

为什么宁可保守：注释原话是“把 Snowflake 专有 SQL 误标为可移植，会在别的数仓里执行失败，这比保守标签更糟”。

> 两个方向的不对称值得体会：
>
> - **export**：尽量找到可用表达式，找不到就丢并告警；
> - **import**：只有“能证明”可移植才标 ANSI_SQL。
>
> 两边都是“宁可显式损失，也不输出错误的 SQL”。

`is_portable_sql` 的同类实现出现在 dbt、microsoft、snowflake 三个转换器里。

### 3.4 import：列限定与指标“提升”

Cortex Analyst 的指标可以写在表上（`tables[].metrics`），表达式里是裸列名 `SUM(amount)`。导入时 Snowflake 转换器把它**提升**为模型级指标，并加上数据集限定。实测：

```yaml
# 输入（Snowflake）
tables:
  - name: orders
    metrics:
      - name: revenue
        expr: SUM(amount)
```

```yaml
# 输出（Ossie）
metrics:
- name: revenue
  expression:
    nonportable_dialects:
    - dialect: ANSI_SQL
      expression: SUM(orders.amount)
```

`_qualify_columns` 处理几种边界情况：

- 同表兄弟指标的引用保持不限定；
- 重名指标要改名（`sibling_renames`）；
- 列名是保留字时要加引号（`is_reserved_word`）。

### 3.5 数据类型

| 方向 | 规则 |
|---|---|
| import | `parse_snowflake_datatype`：`NUMBER(10,2)` → `Decimal`、`NUMBER(38,0)` → `Integer`、`TIMESTAMP_TZ` → `DateTimeTz`；无法映射的 → `Opaque`，原始类型写进 stash 的 `data_type` |
| export | `_convert_datatype`：`Decimal` → `NUMBER`、`Integer` → `NUMBER(38,0)`…… |

实测 `NUMBER(10,2)` 经往返变成了 `NUMBER`，精度和小数位丢失：

- Ossie 的 `Decimal` 按定义“精度与小数位未指定”，这是**规范层面的有意取舍**；
- 源码注释也承认，`Opaque` 的原始类型“`ossie-to-snowflake` does not restore it yet”。

---

## 4. 公共模式之一：stash——把带不走的东西装进扩展

![stash 协议](images/10-stash.svg)

Ossie 核心没有对应、但厂商往返需要的属性，例如 Cortex Analyst 的：

- `sample_values`
- `cortex_search_service`
- `is_enum`
- `verified_queries`

它们会被放进 `nonportable_extensions`，并以 `vendor_name` 区分厂商：

```python
def write_stash(obj, data):
    if not data:
        return                                   # 没东西就不写：保持模型干净
    payload = {"_v": STASH_VERSION}               # 版本号，便于将来改结构
    payload.update(data)
    payload = json.loads(json.dumps(payload, sort_keys=True, default=str))   # date → str，只留 JSON 值
    extensions = obj.setdefault("nonportable_extensions", [])
    for extension in extensions:
        if extension.get("vendor_name") == VENDOR:
            extension["data"] = payload          # 同名 vendor 合并
            return
    extensions.append({"vendor_name": VENDOR, "data": payload})
```

stash 什么由**显式白名单**决定，而不是“没映射的全塞进去”：

```python
_MODEL_STASH_KEYS = ("verified_queries", "module_custom_instructions")
_TABLE_STASH_KEYS = ("filters",)
_FIELD_STASH_KEYS = ("sample_values", "cortex_search_service", "is_enum")
```

为什么要白名单？`write_stash` 的文档字符串说：“每条 stash 都是**下一个辐条**要告警并丢弃的东西”。

- 中心辐条里，Ossie 文档会流向别的辐条；
- 那些辐条不认识 SNOWFLAKE 扩展，只能忽略或告警；
- stash 越多，下游噪声越大。

**谁在导出时读回 stash？**

- 带 `_v` 版本号的同类协议出现在 9 个转换器：cube、holistics、microsoft、omni、snowflake、solid、tableau、thoughtspot、wisdom。
- 导出时用 `read_stash` 恢复原生属性的，有 Cube（`VENDOR = "CUBE"`）、Solid（`SOLID`）、Omni（`OMNI`）、Microsoft（`POWER_BI`）、ThoughtSpot 等。
- **Snowflake 自己的 export 目前不读回 stash**：`nonportable_extensions` 会进入 `_warn_dropped_fields` 并告警。实测往返（第 7 节）中 `sample_values` 就是这样丢失的。
- 读源码时别想当然：`read_stash` 定义了，不等于被调用了。

---

## 5. 公共模式之二：让损失“看得见”

![四种去向](images/10-loss.svg)

Snowflake import 把每个源属性分为四类：

```python
_FIELD_MAPPED_KEYS  = ("name", "expr", "description", "synonyms", "data_type", "unique")
_FIELD_STASH_KEYS   = ("sample_values", "cortex_search_service", "is_enum")
_FIELD_DROPPED_KEYS = ("tags", "labels", "access_modifier")
_RELATIONSHIP_DROPPED_KEYS = ("join_type", "relationship_type")

def _warn_dropped(source, context, mapped_keys, stash_keys, dropped_keys):
    known = set(mapped_keys) | set(stash_keys) | set(dropped_keys)
    dropped = [key for key in dropped_keys if source.get(key)]
    if dropped:
        warnings.warn(f"Dropped from {context} (no Ossie counterpart): " + ", ".join(dropped))
    unknown = sorted(key for key in source if key not in known)
    if unknown:
        warnings.warn(f"Dropped from {context} (not recognized by this converter): " + ", ".join(unknown))
```

区分“已知丢弃”和“未识别”很有价值：

- **已知丢弃**：映射作者评估过，确实没有对应，属于“设计内损失”。
- **未识别**：厂商格式新增了字段，而转换器还不知道。这是“映射过时”的信号。实测输入里放一个 `shiny_new_key: true`，得到：

```text
UserWarning: Dropped from table 'orders' (not recognized by this converter): shiny_new_key
```

其他转换器的风格：

- 18 个转换器的 src 用 `warnings.warn` 报告损失。
- 9 个转换器用结构化的 `ConverterResult(output, issues)`：atlan、cube、dbt、holistics、lightdash、semantido、sigma、thoughtspot、wisdom。
- 例如 dbt 的 `ConverterIssueType` 枚举有 14 种损失，包括：
  - `TIME_SPINE_LOSS`
  - `AGG_TIME_DIMENSION_LOSS`
  - `CUMULATIVE_SEMANTICS_LOSS`
  - `CONVERSION_METRIC_DROPPED`
  - ……
- 第 11 篇的 interop 矩阵会解析这些告警。有“降级”诊断的案例记为 LOSSY，而不是 OK。这与 Ossie 主仓库可移植性评分的“DROPPED_DIAGNOSED 好于 DROPPED_SILENT”（第 05 篇）是同一个理念。

---

## 6. 公共模式之三：CLI、编码与 CI

### 6.1 CLI 约定

```python
def _run(convert, error_type, input_path, output_path):
    try:
        with open(input_path, encoding="utf-8-sig") as f:   # 容忍 BOM
            source = f.read()
        converted = convert(source)
        with open(output_path, "w", encoding="utf-8") as f:  # 总是写 UTF-8
            f.write(converted)
    except (error_type, OSError, UnicodeDecodeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

def _normalize(argv):
    """Keep the pre-subcommand invocation working as an export alias."""
    if argv and argv[0].startswith("-") and argv[0] not in ("-h", "--help"):
        return [OSSIE_TO_SNOWFLAKE, *argv]
    return argv
```

- **子命令**风格统一：`<a>-to-<b>` / `import` / `export`，参数为 `-i/--input`、`-o/--output`。
  - 例如 `ossie-snowflake snowflake-to-ossie`、`ossie-dbt msi-to-ossie`。
- **向后兼容**：旧的“无子命令”调用方式被当作 export 的别名。
- **编码独立于系统区域设置**：读用 `utf-8-sig`，写用 `utf-8`。根 README 列出了已保证这一点的 CLI：BigQuery、Snowflake、dbt、OrionBelt、Sigma、Honeydew、Omni。

### 6.2 test_support：在 `LC_ALL=C` 下跑真实 CLI

`test_support/cli_encoding.py` 用子进程运行转换器 CLI，环境设置如下：

```python
environment = {**os.environ, "LC_ALL": "C", "LANG": "C",
               "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "utf-8"}
TEXT = "주문 매출 😀"
```

- 关掉 Python 的 UTF-8 模式和区域强制，让 `open()` 的默认编码变成 ASCII。
- 如果哪个 CLI 忘了写 `encoding=`，读到“주문 매출 😀”就会崩。
- 平台无法切到非 UTF-8 区域时，以退出码 77 → `pytest.skip`。
- 每个转换器的 `pyproject.toml` 里有 `pythonpath = [".."]`，用来导入仓库级的 `test_support`（注释明确写了“no runtime dependency”）。

### 6.3 CI：路径触发 + Python 版本矩阵

以 `converter-snowflake-ci.yml` 为例：

```yaml
on:
  push:          { branches: ["main"], paths: ['snowflake/**', 'test_support/**', 'ossie', '.github/workflows/converter-snowflake-ci.yml'] }
  pull_request:  { branches: ["main"], paths: [ ...同上... ] }
jobs:
  build:
    strategy: { fail-fast: false, matrix: { python-version: ["3.11", "3.12", "3.13", "3.14"] } }
    steps:
      - uses: actions/checkout@<sha> # v7.0.1
        with: { submodules: true }
      - uses: actions/setup-python@<sha>
      - uses: astral-sh/setup-uv@<sha>   # uv 0.12.19
      - run: uv sync          # working-directory: snowflake
      - run: uv run pytest
```

```mermaid
flowchart LR
    PR[PR 修改 snowflake/**] --> T{paths 过滤}
    T -- 命中 --> SF[converter-snowflake-ci]
    T -- 未命中 --> SKIP[其他 32 个 CI 不跑]
    BUMP[pin bump 修改 ossie] --> ALL[所有转换器 CI 都跑]
    SF --> M[3.11 / 3.12 / 3.13 / 3.14]
    M --> U[uv sync → uv run pytest]
```

要点：

- `paths` 包含 `'ossie'`（子模块 gitlink）。因此 **pin bump 会触发全部转换器的 CI**，相当于一次规范变更的回归测试。
- Action 用 commit SHA 固定（`@3d3c42e…  # v7.0.1`）。这是 ASF 的供应链安全要求。
- 仓库级工作流还有：
  - `interop-ci`；
  - `license-check`（`dev/check-license`）；
  - `issue-template-check`（`dev/check-issue-templates`）；
  - `pr-title-check`、`dependency-review`、`auto-label-*`、`stale`。

### 6.4 新增转换器的“四处同步”

`CONTRIBUTING.md` 要求新增转换器时同时修改四处：

1. `.github/labeler.yml` 加 `converter/<name>` 路径；
2. `.github/dependabot.yml` 加目录；
3. 新建 `.github/workflows/converter-<name>-ci.yml`；
4. 两个 issue 模板（bug_report、feature_request）的 **Converter** 下拉框加 `<name>`。

`dev/check-issue-templates` 在 CI 中检查这四处是否同步。

---

## 7. 实测：一次完整的往返，以及“跨辐条”

下面是实际执行的命令（在 `snowflake/`、`dbt/` 目录下 `uv sync` 之后）。

### 7.1 Snowflake → Ossie

输入 `sf_in.yaml`（节选）：

```yaml
name: shop
tables:
  - name: orders
    base_table: {database: DB, schema: PUBLIC, table: ORDERS}
    primary_key: {columns: [order_id]}
    dimensions:
      - {name: order_id, expr: order_id}
      - {name: region, expr: region, synonyms: [area], sample_values: [N, S], tags: [geo]}
      - {name: flag, expr: "IFF(amount > 100, 'big', 'small')"}
    facts:
      - {name: amount, expr: amount, data_type: "NUMBER(10,2)"}
    metrics:
      - {name: revenue, expr: SUM(amount)}
    shiny_new_key: true
```

```bash
uv run ossie-snowflake snowflake-to-ossie -i sf_in.yaml -o sf_out.ossie.yaml
```

告警（3 条，正好对应三种“去向”）：

```text
Dropped from field 'region' (no Ossie counterpart): tags
[field 'flag'] expression uses Snowflake-specific SQL; labelled SNOWFLAKE, so converters that read only ANSI_SQL will drop this field
Dropped from table 'orders' (not recognized by this converter): shiny_new_key
```

输出要点：

- `region`：
  - 标为 `ANSI_SQL`；
  - `synonyms` → `ai_context.synonyms`；
  - `sample_values` 进入 `nonportable_extensions[SNOWFLAKE].data`，带 `_v: 1`。
- `flag`：标为 `SNOWFLAKE`。
- `amount`：`datatype: Decimal`。
- `revenue`：提升为模型级，表达式为 `SUM(orders.amount)`。

> 第一次实验时我漏写了 `order_id` 维度。转换器照常输出，但规范校验器报错：
>
> `[Reference] Dataset 'orders' in model 'shop': primary_key references undeclared field 'order_id'.`
>
> 这说明转换器**不替代**校验器。这正是“Writing a Converter”第 9 步“Validate output”的意义。补上之后：
>
> ```bash
> uv run python ../ossie/validation/validate.py sf_out.ossie.yaml
> # Validation PASSED: sf_out.ossie.yaml
> ```

### 7.2 Ossie → Snowflake（回到原厂商）

```bash
uv run ossie-snowflake ossie-to-snowflake -i sf_out.ossie.yaml -o back.sf.yaml
# UserWarning: Dropped from field 'region' (no Snowflake counterpart): nonportable_extensions
```

| 属性 | 往返结果 |
|---|---|
| name / expr / synonyms / primary_key / base_table | ✅ 保留 |
| `flag` 的 `IFF(...)` | ✅ 保留（SNOWFLAKE 方言是本厂商的首选） |
| 表级指标 `revenue` | ⚠ 变成模型级 `metrics: - expr: SUM(orders.amount)` |
| `NUMBER(10,2)` | ⚠ 变成 `NUMBER`（Decimal 不带精度） |
| `sample_values` | ❌ 在 stash 里，但 export 不读回，告警后丢弃 |
| `tags` / `shiny_new_key` | ❌ import 时已告警丢弃 |

### 7.3 Ossie → dbt（跨辐条）

```bash
cd ../dbt && uv run ossie-dbt ossie-to-msi -i sf_out.ossie.yaml -o dbt_msi.json
# [WARNING] TIME_SPINE_LOSS: shop was converted with loss ... MetricFlow cannot load it; add a time spine ...
# [WARNING] AGG_TIME_DIMENSION_LOSS: revenue was converted with loss ...
```

结果中，维度 `flag` 的 `expr` 是 **`IFF(amount > 100, 'big', 'small')`**：Snowflake 专有表达式被原样带进了 dbt。

原因在 dbt 的 `_get_dialect_expression`。它的偏好顺序是：

1. 自己的方言；
2. `sql`；
3. OSSIE_SQL_2026；
4. **第一个可用条目**（位置回退）。

如果 dbt 项目恰好跑在 Snowflake 上，这没问题；跑在 BigQuery 上就会执行失败。

![两种实现风格](images/10-styles.svg)

这个实验说明了 ossie-converters 的一个现实：

- **各辐条的回退策略并不统一**。Snowflake export 宁可丢弃，dbt export 宁可采用。
- 规范只规定 `sql` 是唯一的可移植形式，`nonportable_dialects` 对其他实现是“不透明的，可以忽略”。至于“忽略”还是“照搬”，由转换器自己决定。
- 正因为如此，仓库需要 interop 矩阵和可移植性执行（第 11 篇），用测试把这些差异暴露出来。

---

## 8. 规范演进如何波及转换器

`docs/spec_changes.md`（主仓库）记录了与表达式相关的三次变更：

| 日期 | 变更 | 对转换器的影响 |
|---|---|---|
| 2026-10-26 | #617 新增 `expression.sql`，方言名改为开放集合 | 写入端优先写 `sql`；读取端遇到重复时 `sql` 优先；必须容忍未知方言名 |
| 2026-12-01 | #817 `dialects` 改名 `nonportable_dialects` | **不兼容**：没有别名；转换器读写的键都要改 |
| 2026-12-09 | #868 `nonportable_dialects` 里的 `OSSIE_SQL_2026` 条目变为不透明 | `sql` 是唯一的可移植形式；“Converters follow with their next pin bump.” |

所以在当前转换器代码里还能看到：

- 把 `OSSIE_SQL_2026` 条目当作 ANSI 等价物读取（Snowflake 第 ④ 步、dbt 的偏好链）；
- import 时写 `ANSI_SQL` 条目而不是 `sql`（Snowflake）；
- Microsoft 的注释 `# 0.1.1 names the list 'dialects'; apache/ossie#817 renames it.`。

这些都是“子模块固定 + 随 pin bump 跟进”模式的痕迹。读转换器代码时要带着这条时间线。

```mermaid
timeline
    title 表达式形状的演进与转换器跟进
    2026-09-22 : #439 注册 OSSIE_SQL_2026 方言
    2026-10-26 : #617 expression.sql 成为首选可移植形式
    2026-12-01 : #817 dialects → nonportable_dialects（不兼容）
    2026-12-09 : #868 OSSIE_SQL_2026 条目变为不透明
    下一次 pin bump : 转换器去掉对 OSSIE_SQL_2026 条目的特殊处理
```

---

## 9. 读 / 写一个转换器的清单

根 README 的“Writing a Converter”给出了 9 步。结合源码，整理成下面这张检查表：

| # | 步骤 | 在 Snowflake 中的落点 | 常见陷阱 |
|---|---|---|---|
| 1 | 校验输入 | 版本闸门、拒绝旧形状、`require_mappings` | 宽松版本匹配会掩盖不兼容 |
| 2 | 解析为一个模型 | `yaml.safe_load` + 根必须是 mapping | 目录导出要拆成多个文档，不要包成一个 |
| 3 | 映射 datasets | `_convert_dataset`、`_parse_source`（`db.schema.table`，支持带引号的标识符、子查询 source） | 大小写：未加引号的 Snowflake 标识符要大写 |
| 4 | 字段 + 方言选择 | `_extract_expression` | 位置回退会带入别家方言 |
| 5 | 关系 | `_convert_relationship`：`from/to` + `from_columns/to_columns` → `relationship_columns` | 复合键要保持列顺序 |
| 6 | 指标 | `_convert_metrics`、`_table_metric_expr`、`_model_metric_expr` | 数据集级与模型级的限定规则不同 |
| 7 | 非可移植扩展 | `write_stash` / `read_stash` | 只读自己 `vendor_name` 的；别人的保留或告警 |
| 8 | ai_context | synonyms ↔ `ai_context.synonyms`；字符串 ai_context 拼进 description | 结构化 ai_context 无对应时要告警 |
| 9 | 校验输出 | 测试中用子模块的 schema / `validate.py` | 转换器不替代校验器 |

```mermaid
flowchart TD
    subgraph 新转换器
      S1[选 vendor_name<br/>登记到 extensions/vendors.md] --> S2[定义 stash 白名单<br/>与 _v]
      S2 --> S3[export：方言偏好链]
      S3 --> S4[import：可移植性判定]
      S4 --> S5[四类去向 + 告警]
      S5 --> S6[CLI：子命令、utf-8-sig]
      S6 --> S7[测试：TPC-DS 基线 + 往返 + test_support]
      S7 --> S8[四处同步：labeler / dependabot / workflow / issue 模板]
      S8 --> S9[在 interop/manifest.yaml 登记]
    end
```

---

## 10. 小结

- **问题**：每个工具一套语义层格式，同一指标要维护 N 份，必然漂移。
- **目的**：以 Ossie 为中心，用 2N 个方向换来 N 个工具之间的互通；把“厂商格式 ↔ 中立格式”的知识沉淀为可测试的参考实现。
- **为什么单独成仓**：依赖、节奏、责任边界都与规范不同；放在一起才能跑跨转换器矩阵。
- **共同骨架**：
  - 版本闸门；
  - 方言偏好链；
  - 保守的可移植性判定；
  - stash 白名单 + `_v`；
  - 四类去向 + 告警；
  - UTF-8 CLI；
  - 路径触发的多版本 CI；
  - 子模块固定规范。
- **现实差异**：回退策略、stash 是否读回、损失的报告方式，各辐条并不一致。这正是第 11 篇 interop 矩阵要解决的问题。

下一篇：[11 · interop 互操作测试框架](11-converters-interop互操作测试框架.md)。
