# 07 · 工程化：仓库结构、CI、一致性网、扩展注册表与治理

> 对应文件：
> - `Makefile`、`.github/workflows/*.yml`（13 个）、`.pre-commit-config.yaml`、`dev/check-license`；
> - `scripts/generate-spec-types.py`、`scripts/audit-spec-changes.py`；
> - `extensions/`、`bi-sql-examples/`；
> - `CONTRIBUTING.md`、`ROADMAP.md`、`docs/spec_changes.md`、`docs/working_groups.md`、`.github/PULL_REQUEST_TEMPLATE.md`。
>
> 前面几篇讲“规范说了什么、代码怎么实现”。本篇讲**一个标准项目怎样保证规范、schema、实现、测试、生态始终一致**。这是 Ossie 作为“开放标准”能否被信任的工程基础。

---

## 1. 为什么一个“规范仓库”需要这么多工程设施

普通应用仓库只需要“代码对、测试过”。规范仓库面对的风险更多：

| 风险 | 例子 | 后果 |
|------|------|------|
| 文字与 schema 漂移 | spec.md 说新增了 `cardinality`，`ossie-schema.json` 没改 | 规范写的东西实际上不能用 |
| schema 与 SDK 漂移 | schema 加了字段，pydantic 模型没加（`extra="forbid"`） | SDK 拒绝合法文档 |
| 示例过时 | 改名 `dialects → nonportable_dialects` 后示例没改 | 新人照抄示例就报错 |
| 生态滞后 | 转换器还在写旧字段 | 用户在不同工具间互通失败 |
| 变更不可追溯 | 为什么 DATEDIFF 按边界计数？ | 实现者无从判断 |
| 治理不透明 | 谁能决定改规范？ | 厂商不敢投入 |

Ossie 的解决办法是：**每一条“应当一致”的关系，都配一个自动检查**；**每一次规范变更，都走公开、可追溯的流程**。

---

## 2. 仓库地图

![仓库地图](images/07-repo-map.svg)

```
ossie/
├── core-spec/            # ① 规范文字 + ② 核心 schema、spec.yaml、grammar/
├── ontology/             # ① 本体规范 + ② ontology.json、mapping.json
├── python/               # ③ SDK（apache-ossie）
├── validation/           # ③ validate.py + tests/
├── ost/                  # ③ OST 运行器（apache-ossie-ost）
├── compliance/           # ④ query/ wide_table/ expressions/ portability/
├── examples/             # ④ 规范示例（同时是测试输入）
├── extensions/           # ⑤ 社区注册表
├── bi-sql-examples/      # ⑤ BI 工具真实生成的 SQL（研究 L2 需要覆盖的查询形状）
├── scripts/              # ③ generate-spec-types.py、audit-spec-changes.py
├── docs/                 # ⑥ index.md、spec_changes.md、working_groups.md
├── dev/check-license     # ⑥ Apache RAT
├── .github/              # ⑥ workflows、PR 模板、labeler、dependabot
├── Makefile              # ⑥ 本地入口
└── CONTRIBUTING.md / ROADMAP.md / LICENSE / NOTICE / DISCLAIMER
```

有一个**刻意的缺席**：主仓库没有转换器。CONTRIBUTING.md 写明 *“The main Ossie repository does not accept new converters”*，转换器统一放在 `apache/ossie-converters`。这样规范仓库保持小而中立，不会因为某个厂商转换器的依赖、许可证或发布节奏被拖累。

---

## 3. 一致性网：单一事实来源

![一致性网](images/07-consistency.svg)

| 边 | 自动检查 | 位置 |
|----|---------|------|
| `ossie-schema.json` ↔ `spec.yaml` 枚举 | `generate-spec-types.py --check`：不一致就以 diff 形式失败；`--apply` 原地重写 | `make spec-check`、Validation CI |
| schema ↔ Python SDK | `test_models_mirror_the_schema_properties`、`test_enums_match_*`、`test_version_matches_the_schema_const` | python/tests |
| schema ↔ validate.py | validate.py 直接用 jsonschema 加载 schema，没有第二份规则 | — |
| `compliance/expressions` ↔ ANTLR 语法 | `test_expression_grammar.py`：valid 必须解析，invalid 必须拒绝 | Grammar CI |
| `compliance/expressions` ↔ validate.py | `test_validate.py` 用同一批行做参数化测试 | Validation CI |
| examples ↔ schema / 语义检查 | `make validate` 校验 12 个规范示例 | Validation CI |
| examples ↔ SDK | 示例做 `from_ossie_yaml → to_ossie_yaml` 往返 | python/tests |
| examples ↔ 语法 | `test_example_models_parse` 用 ANTLR 解析每个示例顶层的 `sql` | Grammar CI |
| compliance 模型 ↔ validate.py | `make compliance-validate` | — |
| compliance .ost ↔ expander/lowering | `ost -d compliance compliance/query compliance/wide_table` | ost CI |
| 规范变更 ↔ 变更史 | `audit-spec-changes.py`：列出 `core-spec/` 或 `ontology/` 下有 PR 编号、但 `spec_changes.md` 里还没有记录的提交 | 人工运行（advisory） |
| 注册表 ↔ 排序约定 | `test_extension_registries.py`：token 必须按字母序排列，文件里必须写明“Rows are sorted alphabetically” | Validation CI |
| ossie ↔ converters | converters 用 **git 子模块**固定某个 ossie commit，规范变更通过 “pin bump” 传播 | converters CI |

### 3.1 generate-spec-types.py：用 schema 生成文档

`core-spec/spec.yaml` 是给人看的“规范 YAML 速查”，里面的枚举（数据类型、方言、多重性……）**由 schema 生成**，不手写：

```python
SECTIONS = [
    {
        "key": "datatypes",
        "schema_path": ["$defs", "DataType", "enum"],
        "comment_col": 28,
        "header": "# Supported logical data types for fields and metrics",
        "descriptions": {"String": "Variable-length Unicode character data", ...},
    },
    ...
]
```

`--check` 模式渲染出期望文本，与现有文件做 `difflib` 比较，不同就退出 1。这是“生成物入库 + CI 校验生成物是最新的”这一常见模式。

### 3.2 audit-spec-changes.py：防止变更史漏记

```python
PR_IN_LOG = re.compile(r"\(#(\d+)\)$|^Merge pull request #(\d+)\b")
HISTORY_ENTRY = re.compile(r"^\|\s*\d{4}-\d{2}-\d{2}\s*\|.*?\[#(\d+)\]", re.MULTILINE)

def candidate_prs(git_log):        # 从 git log 的提交标题里抓 PR 编号
    ...
def recorded_prs(history):         # 从 spec_changes.md 表格里抓已记录的 PR 编号
    return set(HISTORY_ENTRY.findall(history))
```

它只依赖标准库，离线运行，结果是**建议性**的：编辑性 PR 可以故意不记，没有 PR 编号的提交也发现不了。最终由评审者判断哪些变更真正影响互操作性。

```bash
python scripts/audit-spec-changes.py --since 2026-09-01 --git-ref origin/main
```

---

## 4. CI：按路径触发的质量门

![CI 工作流](images/07-ci.svg)

### 4.1 设计要点

1. **路径过滤**。只改 `ost/` 不会跑 Grammar CI，只改 `docs/` 不会跑 OST。代价是要维护触发路径的正确性。例如 ost CI 也监听 `python/**`，因为 expander 依赖 SDK 加载模型。
2. **Python 3.11–3.14 矩阵 + `fail-fast: false`**。
3. **供应链安全**：
   - 第三方 Action 全部固定到 commit SHA，比如 `actions/checkout@3d3c42e…  # v7.0.1`，而不是可变的 tag；
   - uv 版本固定为 `0.12.19`；
   - `permissions: contents: read`；
   - Dependency Review 审查新依赖；
   - Grammar CI 下载 ANTLR jar 时校验 SHA-256。
4. **PR 卫生**：
   - 标题格式检查（正则 `^(Revert ")?[A-Za-z]…: .+`，例如 `Converter/dbt: Add metric support`、`fix(dbt): …`）；
   - 自动按路径打标签（labeler.yml：spec / ontology / docs / grammar / validation…）；
   - 首次贡献者欢迎；
   - 长期无响应的 issue 和 PR 自动关闭。
5. **ASF 合规**：Apache RAT 检查所有文件的许可证头。

### 4.2 Validation CI 的步骤（最核心的一个）

```yaml
- run: uv run validation/test_validate.py                       # 自带的单元测试
- run: uv run --with pytest --with pyyaml --with jsonschema --with sqlglot -m pytest validation/tests/
- run: uv run --with pytest --with jsonschema --with ./python -m pytest python/tests/
- run: uv run --with pytest -m pytest scripts/tests/
- run: uv run scripts/generate-spec-types.py --check
- run: uv run validation/validate.py examples/tpcds_semantic_model.yaml
- run: uv run validation/validate.py examples/flights.yaml --schema ontology/ontology.json
- ...
```

注意 `uv run --with …`：validate.py 是 PEP 723 单文件脚本（见 04 篇），CI 不需要任何 requirements 文件。依赖临时注入，跑完即丢。

### 4.3 pre-commit

`.pre-commit-config.yaml` 只有两组钩子：

- `pre-commit-hooks`：trailing-whitespace、end-of-file-fixer、debug-statements；
- `ruff-pre-commit`：ruff-check、ruff-format。

Pre-commit CI 在每次 push 和 PR 上执行 `make pre-commit`。

---

## 5. Makefile：本地复现 CI

![Makefile 目标](images/07-make-targets.svg)

```bash
make help          # awk 解析 “target: ## 说明” 生成帮助
make check         # test + validate + spec-check + compliance-validate
make test-ost      # OST 单测与 tests/scripts
make compliance-query compliance-wide-table
make test-grammar  # 需要 java
make license       # 需要 java、curl
```

Makefile 有几处细节值得学习：

- 每个目标用 `check_deps` 宏先检查依赖命令（`uv`、`git`、`java`）是否存在，缺失时给出明确错误，而不是一串难懂的 shell 报错；
- `SHELL = /usr/bin/env bash -o pipefail` 加上 `.SHELLFLAGS = -ec`，管道中任一环节失败都会让目标失败；
- `make version` 从 `python/pyproject.toml` 里读出规范版本和要求的 uv 版本，与本机 uv 对照显示。

---

## 6. 扩展注册表：对齐拼写，不进入规范

![扩展注册表](images/07-registry.svg)

### 6.1 为什么需要注册表

核心规范只定义一种表达式语言 `OSSIE_SQL_2026`，写在 `sql` 里。其他方言写在 `nonportable_dialects[].dialect` 里，厂商扩展写在 `nonportable_extensions[].vendor_name` 里。这两个值都是**自由字符串**，规范**不解释**它们。

问题在于：dbt 转换器写 `SNOWFLAKE`，另一个工具读 `snowflake`，两边就对不上。注册表的作用就是让大家**拼法一致**：

- 精确匹配、区分大小写，统一注册大写形式；
- 按字母序排列，由测试强制；
- **不代表背书，也不穷尽**：任何字符串都合法；
- **没有跨厂商的共享 token**：多个厂商都需要的元数据应该进入核心规范（例如 `extended_metadata` 里的 `display_name`、`hidden`），而不是放进扩展载荷。

### 6.2 vendor 校验器插件

注册表里的 vendor token 同时也是 `validate.py --vendor X` 的插件名。厂商在自己的包里注册 entry point：

```toml
[project.entry-points."ossie.vendor_validators"]
THOUGHTSPOT = "my_pkg.validator:check"
```

```python
def check(payload, site):
    # payload：data 对象的副本
    # site.kind ∈ {model, dataset, field, metric, relationship, mapping}
    # site.name / site.dataset / site.node（宿主对象副本，已去掉 nonportable_extensions）
    if site.kind == "dataset":
        source = site.node["source"]
        if payload.get("source", source) != source:
            return {"message": "written for another source", "severity": "warning"}
```

返回值可以是：一条消息字符串（错误），一个 `{"message", "severity"}` 字典，一个列表，或者 `None`、`""`、`{}`（表示没有问题）。详细流程见 04 篇。这让 Ossie **不必理解任何厂商的载荷，也能为厂商载荷提供校验**。

### 6.3 function_mappings.md

这份文档列出常用函数在各方言中的写法，最重要的是**固定语义的等价改写**。例如 `DATEDIFF` 在 Ossie 中按“边界计数”（#816），在“按完整单位计数”的引擎上，要改写成对 `DATE_TRUNC` 之后的值再求差。转换器作者把这份文档当作翻译表使用。

### 6.4 bi-sql-examples：用真实 SQL 倒逼规范

`bi-sql-examples/tableau/` 和 `thoughtspot/` 收集了这些 BI 工具在“通过 SQL 查询外部定义的指标”时**真实生成的 SQL 形状**：Top-N 过滤、LOD 两阶段聚合、集合、多表关系、同比环比、公式与参数等。目的是检验 Layer 2 关系查询接口能否完整、安全地覆盖这些复杂情况。示例里的 `MEASURE()` 只是示意，任何提案都需要 BI 工具提供某个查询度量的函数。

---

## 7. 规范变更流程

![规范变更流程](images/07-spec-process.svg)

### 7.1 流程

1. **提案**：开 GitHub PR，写明动机、改动和对现有实现的影响。
2. **[DISCUSS]**：在 `dev@ossie.apache.org` 开讨论线程，链接 PR，**写明 UTC 截止时间**。讨论期至少 7 天。提案有实质修改时，重新给出至少 72 小时后的截止时间。反对意见必须在邮件线程里提出，只在 PR 上提的意见要搬到线程里。
3. **[LAZY CONSENSUS]**：截止时没有未解决的反对，提案人在线程里回复记录这一结果，然后按普通评审流程合并：至少一个 binding +1，没有 -1。
4. **[VOTE]（仅在需要时）**：讨论没有达成共识，或者 PPMC 成员要求正式投票时才发起。投票至少 72 小时，需要至少 3 个 binding +1 且没有否决。**投票不能推翻有效的否决**，被否决的问题必须得到解决。
5. **记录**：对重要变更，在**同一个 PR** 里给 `docs/spec_changes.md` 加一行，写明动机、兼容性影响和迁移动作；编辑性修改需要说明为什么不用记。
6. **扩散**：影响转换器的变更，要在 ossie-converters 开对应的 issue 或 PR（PR 模板中有这一项），转换器随下一次子模块 pin bump 跟进。

### 7.2 变更史是怎么写的

`docs/spec_changes.md` 的每一行有四列：**合并日期 | 领域与 PR | 变更与理由 | 对生产者和消费者的影响**。以 0.3.0.dev0 中几条代表性变更为例：

| PR | 变更 | 类别 |
|----|------|------|
| #383 | 一份文档只含一个模型，模型属性提到根 | Breaking（未发布 schema 内） |
| #486 | 名字解析：键、关系、指标引用的是**字段**而不是源列 | Breaking |
| #591 / #633 | 数据集级指标；可以用 `source.column` 引用源列 | 新增 |
| #617 → #817 → #868 | `expression.sql` 成为可移植形式；`dialects` 改名为 `nonportable_dialects`；其中的 `OSSIE_SQL_2026` 条目变为不透明 | 逐步 Breaking |
| #687 / #816 / #848 / #587 | ROUND 远离零舍入、真除法；DATEDIFF 按边界计数；DAYOFWEEK 用 ISO；NULL 视为最大值 | 固定语义 |
| #354 / #653 | Layer 2 / Layer 3 查询接口 | 新增规范文档 |
| #705 | 键与本体列表里的每一项只能出现一次 | 校验更严格 |
| #794 | 关系的 `cardinality` 显式化 | 新增（缺省为 ManyToOne） |
| #458 / #823 | 本体、模型、映射三份文档分离；每对“模型 × 本体”至多一份映射 | 新增 / 规则 |

这张表是理解“规范为什么长成现在这样”的最佳入口。每一条都链接到 PR 和 dev@ 讨论，**可以追溯决策过程**。

### 7.3 PR 模板

`.github/PULL_REQUEST_TEMPLATE.md` 把上面的要求变成清单：

- Specification：有 `[DISCUSS]` 线程；Breaking 变更写在摘要里；已更新 `spec_changes.md`。
- Ontology：与规范变更一致。
- Converters：有对应的 issue 或 PR。
- Validation：规则和测试已更新。
- Documentation、Examples、Tests。
- Compliance：新文件带 ASF 许可证头。

---

## 8. 治理：ASF 孵化项目

![角色与决策权](images/07-governance.svg)

| 角色 | 权利与职责 |
|------|-----------|
| Contributors | 任何人：issue、PR、讨论、文档、转换器 |
| Committers | 写权限；评审并合并（RTC：先评审后提交） |
| PPMC | binding 投票；提名 committer；发布第一轮投票 |
| Mentors | ASF 指派，指导 Apache Way |
| IPMC | 批准孵化期发布（第二轮投票） |

**投票规则**：+1 赞成，0 弃权，-1 反对。在代码和规范变更上，-1 是带技术理由的**否决**。

**发布**：孵化期每次发布要两轮投票：先在 dev@ 上获得至少 3 个 PPMC binding +1，再在 general@incubator 上获得至少 3 个 IPMC binding +1。只发布源码，遵循 ASF 发布政策。0.3.0.dev0 是**未发布、可变**的开发版本，计划中的下一次发布是 `0.3.0-incubating`，不会有 0.2.0。

**依赖许可证**：Category A（Apache-2.0、MIT、BSD）允许；Category B（EPL、MPL）只能作为依赖，不能复制源码；Category X（GPL 系、SSPL、BSD-4）禁止。

**AI 辅助贡献**：提交者本人对所提交的全部内容负责（ASF Generative Tooling Guidance）。

**工作组**（docs/working_groups.md），通过 Slack 频道和共享日历协作：

1. Metric Language and Relationships；
2. Catalog（Atlan 牵头）；
3. Ontology（RelationalAI 牵头）；
4. Financial Services Common Semantics（Snowflake 牵头）。

---

## 9. 路线图（ROADMAP.md 摘要）

路线图由 GitHub Discussions 的投票信号整理而来，分三层：

```mermaid
mindmap
  root((ROADMAP))
    当前工作组
      指标语义与核心模型
        粒度/实体一等公民
        派生与累计指标
        显式关系基数
        语义过滤器
      Catalog 集成
        Polaris 等目录
        独立语义服务/注册中心
      本体与语义互操作
        本体层
        概念↔数据集映射
        非表格数据
    未来工作
      数据集抽象与逻辑建模
      语义查询语言与参考引擎
      方言/表达式/执行边界
      维度/层级/时间语义
      AI 原生语义层
      治理/身份/校验
      行业领域模型
    增量增强
      命名与术语
      数据类型与字段语义
      扩展元数据
      开发者体验与文档
      工具与生态
```

对照已经完成的工作，可以看到路线图在逐步落地：

| 路线图条目 | 已落地的形式 |
|-----------|-------------|
| 显式关系基数 | #794 `cardinality` |
| 本体层与映射 | ontology.md、mapping.json（06 篇） |
| 语义查询语言与参考引擎 | Layer 2 / Layer 3 规范 + OST 中的 expander / lowering（02、05 篇） |
| 扩展元数据 | extended_metadata.md（#287） |
| 方言与执行边界 | `sql` 与 `nonportable_dialects` 分离、固定语义系列 PR |

---

## 10. 小结

```mermaid
flowchart LR
    A[规范文字] -->|人工评审 + PR 清单| B[schema]
    B -->|生成 + --check| C[spec.yaml]
    B -->|镜像测试| D[SDK]
    B -->|直接加载| E[validate.py]
    F[expressions 夹具] --> G[ANTLR 语法]
    F --> E
    H[examples] --> E
    H --> D
    I[compliance .ost] --> J[expander / lowering]
    K[PR] --> L[DISCUSS 7天] --> M[懒共识 / VOTE] --> N[合并 + spec_changes] --> O[converters pin bump]
```

Ossie 的工程化可以概括为三句话：

1. **能自动检查的一致性，全部自动检查**：schema、SDK、spec.yaml、语法、示例、合规夹具、注册表排序。
2. **不能自动检查的，变成流程**：规范文字与 schema 靠 PR 清单，变更史靠审计脚本提醒，生态靠子模块 pin。
3. **决策公开、可追溯、可否决**：dev@ 邮件线程、懒共识、带理由的否决、两轮发布投票。这是一个“开放标准”获得厂商信任的前提。
