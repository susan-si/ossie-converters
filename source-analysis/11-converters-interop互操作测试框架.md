# 11 · ossie-converters：interop 互操作测试框架

> 第 10 篇结尾留下一个问题：33 个辐条各自“看起来都对”，但 **A → Ossie → B** 这条路究竟丢了什么？
> `interop/` 就是回答这个问题的仓库级测试框架。本文基于 `interop/` 源码（约 4.6 千行实现 + 3.9 千行测试）。
> 所有结果都来自本地实际运行：`--converters snowflake,dbt,cube`，Ossie 子模块 `0d83b6dc`。

---

## 1. 为什么需要它

单个转换器的单元测试只能证明“**我**把 Ossie 转成了我的格式”，证明不了下面这些事：

1. **我的输出能被别人读回来**。例如 dbt 读不读得懂 Snowflake 导入后的 Ossie。
2. **读回来的东西还是原来的样子**。字段、键、关系、扩展有没有在路上消失或变形。
3. **SQL 的意思没变**。语法变了没关系，结果变了才是问题。
4. **损失是“看得见”的**。告警了的丢弃与悄悄的丢弃，性质完全不同。

中心辐条架构的承诺是“任意两个厂商经由 Ossie 互通”。这个承诺只能**由测试兑现**，不能靠约定。`interop/README.md` 开宗明义：矩阵最初**不指望全绿**，失败是“要调查的证据，而不是悄悄加进 harness 的豁免”。

![interop 总览](images/11-overview.svg)

---

## 2. 代码结构

| 文件 | 行数 | 职责 |
|---|---:|---|
| `__main__.py` | 163 | CLI：`--manifest`、`--converters`、`--output`、`--timeout`、`--no-prepare`、`--native`、`--strict` |
| `manifest.py` | 600 | 加载并**严格校验** `manifest.yaml`：`UniqueLoader` 拒绝重复键、路径限制在仓库内、命令占位符检查 |
| `runner.py` | 900 | `Runner`：prepare / source / acceptance（Tier A）/ pair（Tier B）/ native_gate / 各类回归 / portability_case；`exit_code` |
| `execution.py` | 218 | `run_command`（子进程隔离、超时、日志落盘）；解析各转换器的诊断，`has_degradation` |
| `checks.py` | 362 | `Validator`（调用固定版本的 `validate.py`）、`inventory`、`native_content`（按原生格式数成员）、`compare_inventory` |
| `contracts.py` | 481 | 文档回归的断言：表达式（sqlglot 归一化）、键、source 标识符 |
| `bindings.py` | 315 | Cube 原生指标绑定的血缘/粒度检查（`CubeBindings`） |
| `portability.py` | 153 | 载入核心 grader，汇总 portable / review / vendor / dropped …… |
| `portability_execution.py` | 824 | DuckDB 执行检查：构造测试数据、两边执行、比较、收缩反例 |
| `adapters.py` | 118 | 没有合适 CLI 的转换器走 Python API：gooddata、thoughtspot、wisdom-semantic-view、salesforce |
| `report.py` / `ci_summary.py` | 355 / 129 | 生成 `report.md`；生成 GitHub Actions job summary |

```mermaid
flowchart LR
    M[manifest.yaml] --> L[manifest.load_manifest]
    L --> R[runner.Runner]
    R -->|run_command| X[execution.py<br/>子进程 / 超时 / 日志]
    R --> C[checks.py<br/>validate · inventory · native_content]
    R --> K[contracts.py<br/>文档回归断言]
    R --> B[bindings.py<br/>Cube 绑定]
    R --> P[portability.py<br/>核心 grader]
    P --> E[portability_execution.py<br/>DuckDB]
    R --> O[report.py → report.md<br/>results.json]
    O --> S[ci_summary.py → Actions summary]
    X -.调用.-> A[adapters.py<br/>gooddata / thoughtspot / …]
```

---

## 3. manifest.yaml：把“能力”写成数据

```yaml
version: 1
canonical:
  tpcds: ossie/examples/tpcds_semantic_model.yaml
  flights: ossie/examples/flights.semantic_model.yaml
converters:
  snowflake:
    cwd: snowflake
    toolchain: uv
    prepare: [uv, sync, --locked, --no-dev]
    import: [uv, run, --no-sync, ossie-snowflake, snowflake-to-ossie, -i, '{input}', -o, '{output}']
    export: [uv, run, --no-sync, ossie-snowflake, ossie-to-snowflake, -i, '{input}', -o, '{output}']
    native_format: snowflake
    output: file
    fixtures:
      cortex: interop/fixtures/snowflake/cortex_sales.yaml
  bigquery:
    ...
    import: null                  # 只能导出；必须配 import_skip 说明原因
  ontology:
    cwd: ontology
    skip: Converts Ossie ontology documents rather than the core semantic-model schema; requires a separate ontology matrix.
regressions: {}
document_regressions: { ... 12 个 ... }
portability:
  fixtures: ossie/compliance/portability/manifest.yaml
  modes:
    microsoft-translate-dax: { converter: microsoft, import: [..., --translate-dax, ...] }
```

设计要点：

- **命令是参数数组，不经过 shell**。
  - 占位符 `{input}`、`{output}`、`{root}`。
  - 原生闸门额外有 `{files}`，展开为所有原生文件。
  - 没有 shell 注入，也没有引号转义问题。
- **能力缺口必须写明理由**，不能留空：
  - `import: null` 必须配 `import_skip`；
  - `roundtrip_skip` 说明缺少哪座格式桥；
  - `skip` 停用整个登记，并写明原因；
  - `import_requires_files` 列出可能缺失的前置文件，例如 Salesforce 的 schema JSON。
- **严格加载**：
  - `UniqueLoader` 拒绝重复键，避免 YAML 后者覆盖前者；
  - 路径必须留在仓库内；
  - 工作目录和夹具必须存在；
  - 标识符只允许 `[a-z0-9_-]`。
- **登记的完整性由测试守住**：
  - `interop-ci.yml` 的触发路径包含 `*/pyproject.toml`，新增 Python 转换器一定会触发矩阵；
  - `test_registration.py` 检查登记项。

登记表里的“能力形状”（README 的 Registered adapters 表，精简版）：

| 类别 | 转换器 |
|---|---|
| 现成 CLI import + export | Atlan、Honeydew、Lightdash、Microsoft、NVIDIA、Omni、OrionBelt、Sigma、Wisdom、Snowflake、Cube、dbt |
| Ossie 原生格式（`native_format: ossie`） | Databricks（`to-databricks` 原样传递）、SLayer（`slayer ossie-roundtrip`） |
| 走 Python API 适配器 | GoodData、ThoughtSpot（导入时把目录展开为排序后的完整 TML 集合）、Wisdom Semantic View |
| 只导出 | BigQuery（LookML）、Hex |
| 需外部工具 | Holistics（回读生成的 AML 需要 Holistics 编译器）、Salesforce（Java 21 + Maven；导入需另行获取 schema） |
| 明确跳过 | Ataccama、Polaris（需要在线 REST 目录）；Ontology、Palantir、RelationalAI（本体域，需要单独的矩阵） |

---

## 4. 四层检查：Tier A / B / C + 回归

### 4.1 准备（prepare）

- 每个转换器只准备一次：
  - Python 转换器：`uv sync --locked --no-dev`；
  - Java 转换器：`mvn -B -DskipTests package`。
- 从不重新生成锁文件。
- 准备前先探测工具链：
  - 缺 `uv`、`mvn`、`java` → SKIP，并写明缺什么；
  - **uv 版本低于转换器 `tool.uv.required-version`** → SKIP。理由写在注释里：不然每个转换器都会以同一个“uv 拒绝”失败，看起来像整个矩阵坏了，其实只是环境问题；
  - Java 版本 < 21 → SKIP。

### 4.2 源（source）

```python
if owner == "canonical":
    shutil.copyfile(path, target)               # TPC-DS / Flights 直接作为 Ossie 源
else:
    stage = self.command(result, expand(converter.import_command, self.root, path, target), ...)
data = self.validate(result, target)            # 固定版本的 validate.py：schema + 语义检查
if data is not None and (has_degradation(result["diagnostics"]) or result["validation"]["warnings"]):
    result.update(grade="LOSSY", reason="source import or validation reported degradation; see diagnostics")
```

源失败时，它下游所有案例都记为 SKIP，并带上原因（`because=source`）。这样做是为了不把同一个根因在报告里重复成几十个失败。

### 4.3 Tier A：导出到每个转换器（包括自己）

![案例生命周期](images/11-case-flow.svg)

`acceptance()` 的关键是 `native_content()`：导出“成功”不算数，**导出物里必须有实际的模型成员**。

- 每种 `native_format` 都有专门的检查器，例如：
  - LookML 数 `dimension`、`dimension_group`、`measure` 声明；
  - AML 只数成员声明；
  - Snowflake 也数顶层 metrics。
- 空文件、嵌套的空目录、日志、只有 source 的 Metric View，都**不能**证明成功。

`test_registration.py` 里有相应测试：

- `test_metadata_and_logs_do_not_establish_native_content`
- `test_lookml_inspection_counts_declared_fields_not_comments`

### 4.4 Tier B：交给“别人”读回

`pair()` 的流程：

1. 用目标转换器的 `import_command` 把 Tier A 的导出物读回 Ossie；
2. 校验；
3. 用 `compare_inventory(before, after)` 做**命名结构**比较。

```python
if (changes["removed"] or changes["added"]
        or has_degradation(result["diagnostics"])
        or result["validation"]["warnings"]):
    result.update(grade="LOSSY", reason="structural changes or degradation detected; see evidence")
```

`compare_inventory` 把文档拆成一个个**可计数的元组**，然后做多重集差：

```python
result[("dataset", name, ds["source"])] += 1
result[("field", name, field["name"])] += 1
result[("primary_key", name, *sorted(ds["primary_key"]))] += 1
result[("relationship", rel["from"], rel["to"], *[f"{a}={b}" for a, b in pairs])] += 1
result[("extension", *owner, extension["vendor_name"], json.dumps(extension["data"], sort_keys=True))] += 1
...
return {"removed": ..., "added": ...,
        "unchecked": ["SQL expression equivalence and physical metric bindings (...)",
                      "metadata, data types, and AI context"]}
```

几个设计选择：

- **键排序后比较**：键内列的顺序无关紧要，但把复合键拆成多个单列键会被发现。
- **扩展连同“所属对象”一起比较**：同一个载荷从字段挪到数据集，也算损失。
- **结果里写明不比较什么**：`unchecked` 字段随结果一起保存，读报告的人不会把 OK 误解为“完全等价”。
- **改名也算变化**：注释原话是“Names alone can change with no semantic loss. Report differences conservatively as changes”。

### 4.5 Tier C：原生闸门（可选）

- 加 `--native` 后，在成功的导出上运行厂商自己的编译器。目前登记的是 Cube 编译器，需要设置 `OSSIE_CUBE_REPO` 指向已构建的 Cube。
- 闸门的结果单独记录：
  - 编译器不存在时记 SKIP，不影响 A/B 的证据；
  - 闸门失败也从不覆盖 Tier A/B 的分级。

### 4.6 分级与退出码

![分级与退出码](images/11-grades.svg)

```python
def exit_code(report, strict=False):
    if report["harness_errors"]:
        return 2
    if strict:
        ...
        if any(result["grade"] in ("FAIL", "EMPTY")
               or (result["grade"] == "SKIP" and not result.get("expected_skip", False))
               for result in results):
            return 1
        if any(case.get("native_gate", {}).get("grade") == "FAIL" for case in ...):
            return 1
    return 0
```

为什么 CI 用默认（只报告）模式？

- 33 个转换器由不同的人维护，矩阵一开始就“不可能全绿”；
- 如果一个转换器的问题让所有 PR 都红，大家很快就会学会忽视红色。
- 因此：
  - 转换器的失败、空输出、损失、前置条件缺失，都**只报告**；
  - **框架自身**的错误（配置、测试失败、报告发布失败）才让 job 失败；
  - 默认模式是“观测”，`--strict` 是“门禁”。

---

## 5. 实测：三个转换器的矩阵

```bash
git submodule update --init
uv sync --project interop --locked --python 3.12
uv sync --project interop --locked --group execution          # DuckDB，可选
uv run --project interop --locked --group execution python -m interop \
    --converters snowflake,dbt,cube --output <scratch>/interop-run
```

![实测矩阵](images/11-real-matrix.svg)

报告头部（原文）：

```text
Commit: `e5449313…`; Ossie: `0d83b6dc…`.
Dirty checkout: repository=False, Ossie=False.
Case counts: OK: 0, LOSSY: 22, EMPTY: 0, FAIL: 3, SKIP: 1
```

### 5.1 三个 FAIL：都有确切原因

| 案例 | stderr 证据 | 解读 |
|---|---|---|
| canonical--tpcds → dbt | `Dataset 'store_sales' has composite primary key ['ss_item_sk', 'ss_ticket_number']; MetricFlow entities cannot represent composite keys losslessly` | dbt MetricFlow 的 entity 不支持复合键；转换器选择**报错**，而不是悄悄取第一列 |
| cube--tpcds → dbt | 同上 | 同一个 TPC-DS 模型经 Cube 导入后仍是复合键 |
| canonical--flights → cube | `6 datasets but no relationships; name the view's base cube with --base-cube.` | Flights 示例没有关系，Cube 视图无法确定基础 cube；需要人工给参数 |

第三个 FAIL 之后，下游的 `cube--tpcds → dbt` Tier B 自动记为 SKIP（“depends on Tier A FAIL”）。这就是第 4.2 节说的“同一根因不重复计数”。

### 5.2 为什么一个 OK 都没有

LOSSY 多数是“诚实的损失”，例如：

- **dbt**：每次导出都报 `TIME_SPINE_LOSS`（Ossie 模型没有 dbt time spine，MetricFlow 无法加载）和 `AGG_TIME_DIMENSION_LOSS`。
- **大小写变化**：`snowflake--cortex → dbt` 的 Tier B 中，`ORDER_ID` 回来变成了 `order_id`，还多了一个 `AMOUNT_input` 字段。按命名比较，就是 removed 4 项、added 5 项。
- **Cube 导出**：TPC-DS 有 21 条诊断。

这说明 LOSSY 不等于“坏”。它表示：

- 有可以说清楚的差异；
- 每一条都有证据文件可查（`cases/<id>/tier-B.json`）。

### 5.3 文档回归的真实发现

![文档回归](images/11-regressions.svg)

在 `source-quoted-parts → dbt` 中，源是带引号且**内含点号**的三段标识符：

- `"analytics.prod"`
- `"sales.area"`
- `"Orders"`

dbt 导出后，把 `node_relation` 的 database / schema / alias 三个槽位切错了。但“重新拼起来的字符串”仍然一样。断言逐槽检查，所以抓到了这个问题：

```text
native_assertions: semantic_models.orders.node_relation.database     期望 "analytics.prod"  实际 "`analytics"
native_assertions: semantic_models.orders.node_relation.schema_name  期望 "sales.area"      实际 "prod`"
native_assertions: semantic_models.orders.node_relation.alias        期望 "Orders"          实际 "`sales.area`.`Orders`"
```

这正是 README 里“Initial findings remain visible as incompatibilities rather than pass allowances”提到的两个已知问题：

- dbt 拒绝复合键；
- 含点号的带引号 source 被切错槽位。

另外 `keys-composite → dbt` 和 `keys-unique-only → dbt` 都是 FAIL，与 5.1 节的复合键问题同源。

---

## 6. 可移植性评分：复用主仓库的 grader

主仓库的可移植性阶梯（`ossie/compliance/portability/`，第 05 篇）定义了 16 个变体，覆盖 M0–M8：

- 聚合；
- 过滤聚合；
- 跨数据集；
- 指标引用；
- 日期标量；
- 窗口；
- 占比。

interop 对每个“能从命令行往返”的转换器执行：导出 → 回读。然后调用**子模块里固定版本的** `grade.py`，逐元素判定。可能的结果：

| 结局 | 含义 |
|---|---|
| PORTABLE | 原样保留 |
| RELABELED | 只改了方言标签 |
| REWRITTEN | 改写了表达式 |
| SURVIVED_VENDOR_ONLY | 只以厂商方言幸存 |
| PLACEHOLDER | 被占位表达式替代 |
| DROPPED_DIAGNOSED | 丢了，但有诊断 |
| DROPPED_SILENT | 悄悄丢了 |
| ADDED | 转换器自己加的 |
| REJECTED | 被拒绝 |

报告按转换器汇总成几栏：

- `portable`：PORTABLE、改成另一个可移植标签的 RELABELED、被证明只是外观变化的 REWRITTEN；
- `review`：不能证明只是外观变化的 REWRITTEN，或者换了名字回来的元素；
- `vendor`、`placeholder`、`dropped`、`rejected`、`added`、`other`。

实测（指标，每个转换器 28 个）：

| 转换器 | portable | review | vendor | dropped |
|---|---:|---:|---:|---:|
| snowflake | 14 | 12 | 2 | 0 |
| dbt | 11 | 4 | 0 | 13 |
| cube | 28 | 0 | 0 | 0 |

逐项来看：

- **cube 全部 portable**：Cube 的 SQL 表达式模型与 Ossie 最接近。
- **snowflake 有 12 个 review**，原因在第 10 篇第 3.4 节：Snowflake 导入时把数据集级指标**提升**为模型级并加限定，所以名字和形状都变了。执行检查对这些指标给出 `NOT_RUN: not returned under the same name`。
- **dbt 有 13 个 dropped**：
  - `M2.aggregates.bare` 有 6 个 `DROPPED_SILENT`；
  - `M0.sum.bare` 的 `sales.total_amount` 也是 `DROPPED_SILENT`；
  - 裸列名（未限定）形式的数据集级指标在 dbt 往返中悄悄消失。这是一条值得提给维护者的发现。

评分**从不改变退出码**（即使加了 `--strict`）。它是证据，不是门禁。

---

## 7. 执行检查：语法树之外的最后一道关

![执行检查](images/11-execution.svg)

grader 比较的是 sqlglot 归一化后的语法树。树一旦不同，它只能说“REWRITTEN，请人工 review”。`portability_execution.py` 往前多走了一步：**在 DuckDB 上把原始表达式和回来的表达式各跑一遍，比较结果**。

### 7.1 测试数据怎么来

- 列来自数据集字段及其 `datatype`；没有 datatype 的按 `Decimal` 处理（`DEFAULT_DATATYPE`）。
- `TEST_VALUES` 为每种类型准备“普通值 + 边界值”，例如：
  - `Integer`：`[1, 0, -1, 2]`；
  - `Decimal`：`[1, 0, -1, 2.5, 1.234567]`；
  - 日期取年初和年末。
- 再加上：
  - NULL；
  - 全 NULL 的组；
  - 什么都不匹配的过滤；
  - 重复值；
  - **表达式中每个字面量的“邻居”**（`_near_numbers`、`_near_moments`）；
  - 空表。

### 7.2 怎么判

- 两边各自执行：
  - 恰好一边失败，或一边没有返回单行 → 不同；
  - 两边在同样的行上都失败 → 算一致。
- 数值容差为 `|a − b| ≤ 1e-9 · max(|a|, |b|, 1)`。
- 一旦不同，`_shrink` 贪心地一行一行删，直到删不动为止，得到**最小反例**。

### 7.3 DuckDB 被“锁死”

```python
LOCKED = {
    "enable_external_access": False,        # 不能读文件、不能联网
    "ieee_floating_point_ops": False,       # x / 0 → NULL 而不是 inf
    "autoinstall_known_extensions": False,
    "autoload_known_extensions": False,
    "lock_configuration": True,             # 表达式里无法改回配置
}
NULL_ON_DIVISION_BY_ZERO = {"error_on_division_by_zero": False}   # DuckDB 2 需要；1.5 不认识，回退
```

除零为 NULL 是有意的：转换器常给除法加 `NULLIF(…, 0)` 保护，这种改写应当判为一致。被测表达式来自外部文档，所以要关掉文件和网络访问，也不允许它改回配置。

### 7.4 实测抓到的真实差异

在 `M5.metric_ref → dbt` 中：

```yaml
# authored（夹具）
order_count: COUNT(sales.order_id)
# returned（dbt 往返后）
order_count: SUM(CASE WHEN sales.order_id IS NOT NULL THEN 1 ELSE 0 END)
```

```json
{"name": "order_count", "outcome": "DIFFERENT",
 "detail": "authored gives 0, returned gives NULL on an empty table",
 "rows": [], "authored_result": 0, "returned_result": null}
```

- 有数据时两者相等。
- **空表时** `COUNT` 返回 0，而 `SUM` 返回 NULL。
- 最小反例是“0 行”。
- 依赖它的 `avg_order_value` 用了 `NULLIF(…, 0)`，两边都是 NULL，所以判为 `SAME_ON_TEST_DATA`（“same result on 15 test groups and an empty table”）。

这正是第 02 篇所说“空输入值”语义的实际后果：**COUNT 的空输入值是 0，SUM 的是 NULL**。语法树比较看不出这一点，执行检查可以。

### 7.5 范围与免责

- 只覆盖单数据集上的模型级或数据集级指标，表达式形式为 `sql`、`ANSI_SQL` 或 `OSSIE_SQL_2026`。
- 不覆盖：
  - 字段改写；
  - 跨数据集的指标，或引用其他指标的指标；
  - 窗口函数；
  - `DateTimeTz` / `Opaque`；
  - 只有大小写不同的字段名。
- `SAME_ON_TEST_DATA` 是“证据，不是证明”，而且结果是 DuckDB 的，不代表每个数仓。
- 可以单独检查一对文档：

```bash
uv run --project interop --locked --group execution python -m interop.portability_execution \
  --input ossie/compliance/portability/m2/m2_aggregates_qualified.ossie.yaml \
  --returned path/to/returned.yaml --converter dbt --json
```

---

## 8. 工程细节：为什么这么“偏执”

![隔离与证据](images/11-isolation.svg)

```python
environment = os.environ.copy()
for name in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"):
    environment.pop(name, None)          # harness 自己可能跑在 uv 里，不能串进转换器
environment["PYTHONSAFEPATH"] = "1"      # interop/ 下的 checks.py、report.py 不能遮蔽转换器依赖
process = subprocess.Popen(argv, cwd=cwd, stdout=stdout, stderr=stderr, env=environment,
                           start_new_session=(os.name == "posix"))
...
except subprocess.TimeoutExpired:
    os.killpg(process.pid, signal.SIGKILL)   # 连同 uv / Maven 的子进程一起杀
```

每一行都对应一个踩过的坑：

- 环境串了，会出现莫名其妙的警告，甚至装错依赖；
- 模块名冲突时，转换器导入的是 harness 的 `checks`；
- 超时只杀父进程，会留下孤儿 Maven；
- 输出在内存里缓冲，会把内存撑爆。

另外两条约束：

- `--output` 指定的目录**必须不存在**，防止旧结果造成“假通过”。
- 报告记录仓库和子模块的 commit 以及 dirty 标记，让证据可以追溯。

### 8.1 CI 发布

`interop-ci.yml` 的触发与执行：

- 触发路径：
  - 任意转换器目录；
  - `interop/**`；
  - `ossie`（子模块 pin）；
  - `.gitmodules`；
  - `*/pyproject.toml`。
- Ubuntu 上准备 Python 3.12、uv、Java 21 和 Maven 缓存。
- 先跑 harness 自己的测试，再跑：

```bash
uv run --project interop --locked python -m interop --native --output interop/.runs/ci
```

- 两个 `always()` 步骤保证即使 runner 出错，也能上传证据并生成 job summary。summary 里有：
  - 各层分级计数；
  - “声明的跳过”与“被前置条件阻断”的区分。
- 证据作为 artifact `interop-<run-id>-<attempt>` 保留 14 天。
- job 只需要 `contents: read` 权限，fork 的 PR 也能跑，不需要服务凭据。

### 8.2 harness 自己的测试

```bash
uv run --project interop --locked pytest interop/tests
OSSIE_INTEROP_INTEGRATION=1 uv run --project interop --locked pytest interop/tests -m integration
```

- 默认测试用“受控的转换器替身”穿过真实的子进程边界，覆盖：
  - 超时；
  - 准备失败；
  - 源失败、导出失败；
  - 悄悄丢键；
  - 空产物；
  - 无效的返回文档；
  - 环境隔离；
  - strict 退出码；
  - 报告持久化。
- 绑定变异测试覆盖：
  - 错误的表归属（两个表都有同名列）；
  - 错误的聚合粒度；
  - 改了函数或键；
  - 缺失 measure；
  - 不支持的 SQL。

---

## 9. 与主仓库测试体系的关系

```mermaid
flowchart TB
    subgraph ossie["apache/ossie（规范仓库）"]
      V[validation/validate.py<br/>schema + 语义检查]
      G[compliance/portability<br/>M0–M8 夹具 + grade.py]
      O[ost + compliance/query/wide_table<br/>查询语义金标准]
    end
    subgraph conv["ossie-converters"]
      U[各转换器单元测试<br/>uv run pytest]
      I[interop 矩阵<br/>Tier A/B/C + 回归]
      PE[portability_execution<br/>DuckDB]
    end
    V -->|子模块固定版本| U
    V -->|每个源与回读文档| I
    G -->|夹具 + grader| I
    I --> PE
    O -. 定义“正确结果”的语义 .-> PE
```

- 主仓库定义**什么是对的**：
  - schema 与语义校验；
  - 查询语义的金标准（第 05 篇）；
  - 可移植性阶梯与 grader。
- 转换器仓库回答**谁做到了，丢了什么**：
  - 单元测试；
  - interop 矩阵；
  - 执行检查。
- 两边通过**子模块固定的同一份** validator 和 grader 连接，所以“对”的标准在两个仓库里完全一致。

---

## 10. 小结

| 问题 | interop 的回答 |
|---|---|
| A 的输出 B 能读吗？ | Tier A（导出物有实际成员）+ Tier B（B 能回读且通过校验） |
| 读回来还是原样吗？ | `compare_inventory`：命名结构的多重集差，并写明不比较什么 |
| SQL 意思变了吗？ | grader 的语法树比较 + DuckDB 执行检查（附最小反例） |
| 损失看得见吗？ | 解析各转换器的诊断；DROPPED_DIAGNOSED vs DROPPED_SILENT |
| 最容易丢的信息呢？ | 12 个文档回归：方言、可移植 sql、键角色、source 标识符 |
| 会不会因为一个转换器拖垮所有 PR？ | 默认只报告；`--strict` 才做门禁；声明的跳过不阻断 |

下一篇：[12 · 语义层与 BI 转换器剖析](12-converters-语义层与BI转换器剖析.md)。
