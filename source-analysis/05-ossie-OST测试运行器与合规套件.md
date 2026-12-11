# 05 · OST 测试运行器与合规套件（compliance/）源码分析

> 对应源码：`ost/`（`apache-ossie-ost` 0.3.0.dev0，包名 `ossie_ost`）与 `compliance/`（`query/`、`wide_table/`、`expressions/`、`portability/`）。
> 前置阅读：[02 · 查询语义 Layer 2 / Layer 3](02-ossie-查询语义-Layer2与Layer3.md)，本篇里的 Section 9、`E_…` 错误码、分支/锚点等概念都在那里定义。

---

## 1. 为什么需要 OST 与合规套件

### 1.1 要解决的问题

在 Ossie 规范里，Layer 2（关系查询接口）和 Layer 3（宽表查询接口）都是用自然语言加例子写成的。光有文字会碰到四个问题：

| 问题 | 具体表现 | 没有合规套件会怎样 |
|------|---------|----------------|
| **规范二义性** | “`AGG(m)` 在扇出连接下按主键去重”这句话，落到 SQL 时有很多种写法 | 不同实现各写各的，结果悄悄不同 |
| **实现正确性无法自证** | 一个厂商说“我们支持 Ossie Layer 2”，用什么证明？ | 只能比宣传，没法比结果 |
| **回归** | 规范在变（0.1 → 0.2 → 0.3），展开器和降级器也在变 | 改一处，扇出/鸿沟陷阱的结果就可能悄悄变 |
| **转换器保真度** | 模型经过 dbt / Tableau / Power BI 转换器“导入再导出”后丢了什么，没人量化 | 用户只能自己逐个对比 YAML |

### 1.2 Ossie 的回答

- **OST（Ossie SQL Test）**：一种纯文本脚本格式，加一个 Python 运行器。脚本里交替出现命令和期望输出，**脚本本身就是测试**。
- **参考实现**：运行器自带 *view expander*（`expander.py`，把 L2 查询展开成纯 SQL）和 *lowering*（`lowering.py`，把 L3 宽表请求降级为 L2）。它们是规范的“可执行注释”。
- **合规套件 `compliance/`**：
  - `query/`：38 个 L2 脚本；
  - `wide_table/`：49 个 L3 脚本；
  - `expressions/`：表达式语法的正例和反例；
  - `portability/`：九级阶梯，加一个往返评分器。

![合规套件全景](images/05-compliance-map.svg)

> **规范性边界**（compliance/query/README.md）：*查询和期望结果是规范性的，展开出来的 SQL 不是*。其他实现可以用任何方式求值，只要结果相同。如果展开结果和规范不一致，以规范为准，用例必须修。错误用例只要求“拒绝”，错误文本不是规范性的；wide_table 例外，它要求错误码前缀一致。

---

## 2. OST 运行器总体架构

![OST 架构](images/05-ost-architecture.svg)

```mermaid
flowchart LR
    A[ost CLI<br/>cli.py] -->|read bytes, UTF-8| B[parser.parse<br/>Script chunks]
    B --> C[runner.run]
    C -->|每个 Command| D[Session.regenerate]
    D --> E{split_call?}
    E -->|函数调用| F[BUILTINS / extra 函数]
    E -->|普通 SQL| G[Session.query]
    F -->|expand/executeExpand| H[expander.expand]
    F -->|lower/executeLower| I[lowering.lower]
    I --> H
    H --> G
    G --> J[(DuckDB :memory:)]
    D --> K[matches / render]
    K --> L[再生脚本 → target/ost/...]
    L --> M{与原脚本相同?}
    M -->|是| N[exit 0]
    M -->|否| O[diff -u + exit 1<br/>--update 覆盖]
```

模块规模：

| 文件 | 行数 | 职责 |
|------|------|------|
| `cli.py` | 285 | 参数、逐文件运行、输出路径、diff、`--update`、退出码 |
| `parser.py` | 503 | 把脚本切成 `Verbatim` 和 `Command`；找命令终止符；解析函数参数 |
| `runner.py` | 956 | `Session`（连接、沙箱、超时）、内置函数、输出格式化、匹配与再生 |
| `expander.py` | 930 | L2 → SQL：把 `AGG(m)` 换成指标表达式；连接时按 Section 9 策略展开 |
| `lowering.py` | 886 | L3 → L2：解析引用、算组件、找路径、建分支、`keys` UNION、错误码 |
| `fixtures/*.sql` | — | 内置数据：`scott`、`retail`、`stores` |

依赖只有两个：`duckdb`（执行引擎）和 `sqlglot`（解析和改写 SQL）。

---

## 3. `.ost` 文件格式

![.ost 剖析](images/05-ost-file-anatomy.svg)

### 3.1 片段（chunk）

`parser.parse(text, path)` 返回 `Script(chunks)`，每个 chunk 是下面两种之一：

- **`Verbatim`**：注释（`#` 开头）和空行，原样保留；
- **`Command`**：
  - 命令正文 `body`，到顶层的 `;` 为止；
  - 后面紧跟的期望输出 `blocks`，由 `>`、`+`、`|` 开头的行组成；
  - 行号 `line`，用于报错。

### 3.2 命令在哪里结束

`Scanner.find_terminator` 从命令起点向后扫描，跳过以下内容里的 `;`：

| 构造 | 例子 | 说明 |
|------|------|------|
| 单引号字符串 | `'a;b'` | SQL 字符串，`''` 转义 |
| 双引号标识符 | `"x;y"` | |
| 括号 | `executeExpand( … ; … )` | `matching_paren` 配对 |
| 原始字符串 | `{|…|}`、`{id|…|id}` | 内容不转义；带 id 的形式可以嵌套包含 `|}` |
| 注释 | `-- …`、`/* … */` | SQL 注释 |

所以 `executeExpand(SELECT …; …)` 这种多语句参数也能完整取出。`check_whitespace` 还会拒绝 BOM、Tab、回车符（`\r`）和行尾空格。这类问题会报 `ScriptError`，退出码 2，保证脚本再生后能逐字节比较。

### 3.3 参数类型（`Kind`）

`split_call(body, functions)` 判断正文是不是“已注册函数名 + `(`”。如果是，`parse_args(text, kinds)` 按函数声明的参数类型逐个读取。`parser.Kind` 只有六种：

| Kind | 读法 | 用在 |
|------|------|------|
| `INT` | 整数字面量 | `plus(1, 2)` |
| `FLOAT`（"double"） | 浮点字面量 | — |
| `BOOLEAN` | `true` / `false` | `set("matchStrict", true)` |
| `STRING` | `"…"` 或原始字符串 `{|…|}` | 名字、路径、`modelInline` 的 YAML 文本 |
| `QUERY` | 一段原样文本，直到函数的右括号 | `executeExpand(SQL)`、`executeLower` 的 JSON 查询体 |
| `ANY` | 除 QUERY 外任一种字面量 | `set(name, value)` 的值 |

参数类型不符会作为该命令的错误输出，例如 `plus(1, "x")` 输出 `> error: ost: plus: expected an integer`。不是函数调用的命令，整段交给 `Session.query()` 当 SQL 执行。

### 3.4 输出块

| 输出种类 | 写法 | 例子 |
|---------|------|------|
| 表（`Table`） | ASCII 表格，数字右对齐 | `| 29025.00 | 14 |` |
| 值（`Value`） | `> 值 : 类型` | `> {_|SELECT …|_} : string`、`> 42 : integer` |
| 错误（`Error`） | `> error: 消息` | `> error: E_NO_PATH: metric … does not reach …` |

`render()` 生成输出。字符串能用原始串表示时（`can_be_raw`）就写成 `{_|…|_}`，这样 SQL 里的引号和换行无须转义，diff 也可读。

### 3.5 单元格格式（`format_cell`）

| 类型族 | 规则 |
|--------|------|
| NULL | 空单元格 |
| BOOLEAN | `true` / `false` |
| DOUBLE | 设置了 `doubleDigits`（≥0）且是有限值时，用 `round_double` 舍入：`decimal.ROUND_HALF_UP`，即 half away from zero，与 SQL `ROUND` 一致；`-0.00` 写成 `0.00`。否则用 `repr` |
| REAL | `format_real`：先转成 float32 精度再输出 |
| DECIMAL(p,s) | 按类型的 scale 输出固定小数位 |
| DATE / TIME / TIMESTAMP | ISO 格式；TIMESTAMPTZ 先换算到 UTC，再加 `+00` |
| INTERVAL | `format_interval` 统一表示 |
| 不支持的类型 | 抛 `OstError("unsupported type …")`，作为该命令的错误输出 |

---

## 4. 内置函数

`runner.py` 末尾的 `BUILTINS` 把函数名映射到 `Function(fn, kinds)`。调用方可以通过 `run(functions=…)` 注入额外函数，这是给其他实现复用同一批脚本留的接口。

| 函数 | 参数 | 输出 | 作用 |
|------|------|------|------|
| `connect(name)` | STRING | 无 | 关闭旧连接；新建内存 DuckDB；加载夹具 `empty`/`scott`/`retail`/`stores` |
| `set(name, value)` | STRING, ANY | 无 | 属性：`matchStrict`（默认 false）、`doubleDigits`（默认 -1，即不取整）；未知属性或值类型与默认值不同都会报错 |
| `modelFile(name, path)` | STRING, STRING | 无 | 读 YAML 模型，注册到 `Catalog`，数据集名为 `name.dataset` |
| `modelInline(name, yaml)` | STRING, STRING | 无 | 同上，模型以（原始）字符串内联在脚本里 |
| `createView(name, sql)` | STRING, QUERY | 无 | 注册一个可以含度量的视图，展开时替换 |
| `expand(sql)` | QUERY | 字符串 | 只展开，不执行 |
| `executeExpand(sql)` | QUERY | 字符串 + 表 | 展开并执行 |
| `lower(model, json)` | STRING, QUERY | 字符串 | L3 → L2，只降级 |
| `executeLower(model, json)` | STRING, QUERY | 字符串 + 表 | 降级、展开、执行 |
| `query` / `queryOrdered` / `queryUnordered` | QUERY | 表 | 显式指定是否按顺序比较行 |
| `skip(reason)` | STRING | 无 | 下一条命令不执行，保留它原有的期望 |
| `ost(script)` | STRING | 字符串 | 在嵌套会话里运行另一个脚本（测试运行器自己用） |
| `plus(a, b)` | INT, INT | 整数 | 文档里演示参数类型和错误输出的小函数 |

普通 SQL 命令的行序规则：语句里有 `ORDER BY`（正则 `ORDER_BY`）就按顺序比较，否则行作多重集比较。

---

## 5. 运行模型：再生 + 比较

![再生循环](images/05-regenerate-loop.svg)

OST 是 **golden file** 风格的测试，和 Quidem、sqllogictest 是同一思路：

1. `run()` 依次处理每个 chunk。Verbatim 原样输出。Command 输出“命令原文 + `Session.regenerate(command)` 的返回值”。
2. 拼起来就是**再生脚本**。
3. 再生脚本和原脚本逐字节相同，就是通过。

```python
# runner.py · Session.regenerate（节选）
if self.skip_next:
    self.skip_next = False
    return command.expected            # 被跳过：保留旧期望
actual = self.execute(command)
for part in parts(actual):
    if isinstance(part, Error) and part.fatal:
        self.fatal_errors.append((command.line, part.fatal))
strict = bool(self.properties["matchStrict"])
if matches(command, actual, strict):
    return command.expected            # 匹配：原文一字不改
actuals = parts(actual)
blocks = command.blocks if not strict and len(command.blocks) == len(actuals) else ()
return render(tuple(reorder(part, blocks[i] if blocks else None) for i, part in enumerate(actuals)))
```

这里有三个关键设计：

- **匹配时写回原文，而不是实际输出**。作者手工调整过的列宽、`{_|…|_}` 写法，或别的等价排版，都不会因为运行一次就被改掉。只有真正不同的命令才会出现在 diff 里。
- **不匹配时用 `reorder`**。宽松模式下，实际行会尽量按期望块里的行序排列。一个无序结果只差一行时，diff 只显示那一行，而不是整张表重排。
- **致命错误永不匹配**。数据库错误、超时、嵌套脚本失败都算致命：它们会被写进输出给作者看，同时记入 `fatal_errors`，`Result.passed` 为 False。

### 5.1 匹配规则

```python
def matches(command, actual, strict):
    if any(isinstance(p, Error) and p.fatal for p in parts(actual)):
        return False
    if strict:
        return command.expected == render(actual)
    actuals = parts(actual)
    return len(actuals) == len(command.blocks) and all(
        _matches(block, part) for block, part in zip(command.blocks, actuals, strict=True))

def _matches(block, actual):
    expected = parse_block(block)
    if isinstance(actual, Table) and isinstance(expected, Table):
        if [c.lower() for c in actual.columns] != [c.lower() for c in expected.columns]:
            return False
        if actual.ordered:
            return actual.rows == expected.rows
        return sorted(actual.rows, key=_row_key) == sorted(expected.rows, key=_row_key)
    ...
```

- 列名比较不分大小写，因为不同引擎对未加引号标识符的大小写处理不同。
- 无序结果按多重集比较。`_row_key` 把 `None` 排在前面，避免 `None` 和字符串无法比较。
- 单元格按文本精确比较。DOUBLE 已经按 `doubleDigits` 格式化，所以 0.1+0.2 这类误差不会造成误报。
- `Value` 匹配时，字符串必须带引号或写成原始串，避免 `42` 和 `'42'` 混淆。

### 5.2 `Result`

```python
@dataclass(frozen=True)
class Result:
    path: str; text: str; output: str; fatal_errors: tuple[tuple[int, str], ...]
    @property
    def passed(self) -> bool:
        return not self.fatal_errors and self.output == self.text
```

---

## 6. Session：连接、沙箱与超时

![Session 沙箱](images/05-session-sandbox.svg)

```python
def connect(self, name):
    ...
    self._connection = duckdb.connect(":memory:")
    self._connection.execute("set TimeZone = 'UTC'")
    # 规范：ORDER BY 未写 NULLS FIRST/LAST 时 NULL 视为最大值
    self._connection.execute("set default_null_order = 'nulls_last_on_asc_first_on_desc'")
    root = _sql_string(str(self.root))
    self._connection.execute(f"set allowed_directories = [{root}]")
    self._connection.execute("set enable_external_access = false")
    if self.script_dir is not None:
        self._connection.execute(f"set file_search_path = {_sql_string(str(self.script_dir))}")
    if sql:
        self._connection.execute(sql)          # 加载夹具
```

这段代码说明了两件事：

1. **规范语义被直接钉进引擎**。例如 01 篇讲的“NULL 在排序中视为最大值”，DuckDB 默认是 `NULLS_LAST`，所以会话里显式改成 `nulls_last_on_asc_first_on_desc`。`compliance/query/dayofweek_iso.ost` 用同样的思路检查 ISO 星期约定。
2. **脚本被当成不可信输入**：
   - 先设 `allowed_directories`，再关 `enable_external_access`。DuckDB 保证关闭后不能重新打开，脚本里的 `SET` 改不回来。
   - Python 侧的 `read_file` 单独拒绝 `..` 和 root 之外的路径。

### 6.1 超时

DuckDB 会忽略落在两条语句之间的 `interrupt()`。所以 `Session.query` 用一个定时器线程，在超时后**循环**中断，直到查询结束，并用锁保证查询结束后不会再发中断：

```python
def interrupt():
    timed_out.set()
    while True:
        with lock:
            if finished.is_set():
                return
            con.interrupt()
        finished.wait(0.01)
timer = threading.Timer(self.timeout, interrupt)
```

超时会抛 `Timeout`（`OstError` 的子类），这是致命错误。

### 6.2 自动展开

```python
def query(self, sql, ordered=None):
    if ordered is None:
        ordered = bool(ORDER_BY.search(sql))
    if references(sql, self.catalog):      # SQL 里引用了模型或视图？
        sql = expand(sql, self.catalog)
```

这意味着即使不写 `executeExpand`，直接写 `SELECT AGG(sum_sal) FROM scott_model.emp;` 也能运行：查询会被自动展开，只是不会输出展开后的 SQL。

---

## 7. 两条执行链：executeExpand 与 executeLower

![执行链](images/05-execute-chain.svg)

```python
def _execute_expand(session, sql):
    expanded = _expand(session, sql)
    try:
        # 行序是否有意义，看的是原查询（而不是展开后）有没有 ORDER BY
        table = session.query(expanded, bool(ORDER_BY.search(sql)))
    except Exception as e:  # 每种失败都是输出
        table = _to_error(e)
    return expanded, table

def _execute_lower(session, model, query):
    lowering = _lower(session, model, query)
    # 用 lowering 追加了度量的模型来展开
    catalog = Catalog({**session.catalog.models, model.lower(): lowering.model}, session.catalog.views)
    try:
        expanded = expand(lowering.sql, catalog)
        table = session.query(expanded, False)
    except Exception as e:
        table = _to_error(e)
    return lowering.sql + "\n", table
```

注意 `executeLower` 输出的第一块是 **L2 SQL**，仍然带 `AGG(...)`，而不是最终的 DuckDB SQL。这样 wide_table 用例审阅的是“降级结果”本身：分支 CTE、`keys` UNION、`IS NOT DISTINCT FROM` 连接、空输入值 `CASE WHEN present IS NULL THEN 0`。展开到 DuckDB 那一步已由 query/ 用例覆盖。

`lowering.model` 是一个**追加了度量的模型**。例如 `COUNT` 类组件需要的 `present` 标记会以合成度量的形式加入，所以展开时用的是这个临时模型，而不是会话里注册的原模型。

---

## 8. expander.py：Layer 2 的参考展开器

### 8.1 入口

```python
def expand(sql: str, catalog: Catalog) -> str:
    tree = _parse(sql)
    _replace_views(tree, catalog, [])
    outputs = {id(q): _QueryOutput(_output_names(q)) for q in tree.find_all(exp.Query)}
    for select in _selects_inner_first(tree):            # 内层先展开
        outputs[id(select)].measures = _expand_select(select, catalog, _ctes_in_scope(select), outputs)
    for node in tree.walk():
        if _measure_ref(node) is not None:
            raise ValueError(f"cannot evaluate {node.sql(dialect=Sql)}")
    return tree.sql(dialect=Sql, pretty=True)
```

- **内层先展开**。子查询或 CTE 的输出可能“携带度量”，例如 `a10_cte_passes_measures_through`，外层要先知道子查询输出了哪些度量。
- **最后兜底**。如果还有 `AGG(...)` 没有被求值，就报 `cannot evaluate`，不会生成一条语义不明的 SQL。

### 8.2 `_expand_select` 的三种情况

```python
inputs = [(r, m) for r in relations if (m := _measures(r, catalog, ctes, outputs))]
if joins:
    _expand_implicit_joins(...)               # 模型关系隐含的连接
if not inputs or not _uses_measures(...):
    for relation in relations: _replace_dataset(relation, catalog)
    return {}                                  # ① 不涉及度量：只把数据集换成源表
if len(relations) > 1:
    _expand_join(select, relations, ...)       # ② 多关系：Section 9 策略
    return {}
# ③ 单关系：AGG(m) 直接替换为 m 的表达式；若没有 AGG 而是投影了度量列，
#    则 _project_measures 把度量“透传”给外层
```

| 情况 | 例子 | 展开结果 |
|------|------|---------|
| ① 无度量 | `join_without_measures.ost` | 只替换 `scott_model.emp` → `scott.emp` |
| ② 单关系求值 | `a01_grand_total` | `AGG(sum_sal)` → `SUM(sal)` |
| ②′ 单关系透传 | `a10_cte_passes_measures_through` | CTE 投影度量需要的列，外层再求值 |
| ③ 多关系 | `b08_many_to_many_chasm_trap` | `joined` CTE + `spine` + 每个度量一个相关子查询 |

### 8.3 Section 9 展开的真实输出（b08 鸿沟陷阱）

问题是：每个部门的工资总额，以及同部门同事数（`emp` 自连接）。如果直接写 `SUM(e.sal)`，每个员工的工资会按同部门人数重复累加。展开器输出如下：

```sql
WITH joined AS (
  SELECT e.deptno AS deptno, e.empno AS e_k, e.sal AS e_sal, c.empno AS c_k
  FROM scott.emp AS e JOIN scott.emp AS c ON e.deptno = c.deptno
), spine AS (SELECT DISTINCT deptno FROM joined)
SELECT g.deptno,
  (SELECT SUM(x.sal) FROM (
     SELECT ANY_VALUE(j.e_sal) AS sal FROM joined AS j
     WHERE j.e_k IS NOT NULL AND j.deptno IS NOT DISTINCT FROM g.deptno
     GROUP BY j.e_k) AS x) AS sum_sal,
  (SELECT COUNT(*) FROM (
     SELECT j.c_k FROM joined AS j
     WHERE j.c_k IS NOT NULL AND j.deptno IS NOT DISTINCT FROM g.deptno
     GROUP BY j.c_k) AS x) AS colleagues
FROM spine AS g ORDER BY g.deptno
```

结果是 `10 → 8750 / 3`、`20 → 10875 / 5`、`30 → 9400 / 6`，与 SCOTT 表各部门真实工资总额一致。要点：

- **`e_k` / `c_k`**：每个度量所属关系的主键，按别名生成列名。
- **`GROUP BY j.e_k` + `ANY_VALUE`**：每个主键只留一行，这就是 02 篇的 G2“每行只计一次”。
- **`IS NOT DISTINCT FROM`**：NULL 分组键也能配对。
- **`j.e_k IS NOT NULL`**：外连接补出来的 NULL 行不参与聚合。

### 8.4 已知限制（ost.md 列出）

- 字段表达式和字段名不同的字段，在连接里还不支持。
- 连接里不支持：子查询中的度量、普通聚合与度量混用、`GROUP BY ALL` / `ROLLUP` / `CUBE` / `GROUPING SETS`。
- 度量穿过连接但没有被求值：报 `view expander does not support measures through a join yet`。

这些限制都会**显式报错**，不会算出一个错误的结果。这和 validate.py 的哲学一致：宁可拒绝，也不静默出错。

---

## 9. lowering.py：Layer 3 的参考降级器（概要）

详细语义见 02 篇第二部分。从源码组织看，`lower(model, query)` 由 `_Lowerer` 按固定顺序执行以下步骤，**每一步可能抛出的错误码顺序与规范 Section 8 的表格一致**：

1. `parse_query`：校验 JSON 形状（`E_INVALID_QUERY`）。
2. 解析每个引用：`E_NAME_NOT_FOUND`、`E_METRIC_IN_DIMENSIONS`、`E_FIELD_IN_METRICS`、`E_NAME_COLLISION`……
3. 检查指标和过滤：不得有窗口、不得在过滤里聚合、不得跨数据集过滤……
4. 计算组件与度量粒度（`E_MEASURE_GRAIN_*`）。
5. `Model.paths / reaches`：找路径（`E_NO_PATH`、`E_AMBIGUOUS_PATH`、`E_PARTIAL_DIMENSION_REACHABILITY`）。
6. 选锚点（`E_NO_ANCHOR`），过滤路径（`E_FILTER_PATH_FROM_*`）。
7. 生成分支 CTE、`keys` UNION、最终 SELECT；为空输入值追加 `present` 度量。

`wide_table/e20_order_invalid_before_name` 和 `e21_order_name_before_filter` 专门测试“同时有两种错误时先报哪一个”，保证不同实现的错误码可比。

---

## 10. CLI 与 Python API

### 10.1 命令行

```bash
uv run --project ost ost -d compliance compliance/query/*.ost
```

| 选项 | 含义 |
|------|------|
| `-d DIR` | 根目录：脚本只能访问它下面的文件；输出路径也相对它计算 |
| `--output-dir DIR` | 再生脚本的输出根目录，默认 `target/ost` |
| `--update` | 失败时用再生脚本**覆盖**原脚本，方便批量更新期望 |
| `--timeout SEC` | 每个查询的超时，默认 60 |
| 位置参数 | 脚本文件；目录（运行其下所有 `.ost`）；或 `-`（从 stdin 读，`run_stdin`） |

`output_path()` 把 `compliance/query/a01.ost` 映射到 `target/ost/query/a01.ost`。脚本不在 `-d` 下时，输出写到临时目录（`outside_dir`），不污染仓库。输出文件和脚本是同一个文件时直接判失败，防止误覆盖。

**退出码**：0 表示全部通过，1 表示有失败，2 表示脚本格式错误（`ScriptError`）。失败时打印：

```
ost: there were failures
compliance/query/b08.ost:120: Binder Error: ...
diff -u compliance/query/b08.ost target/ost/query/b08.ost
--- ...
+++ ...
```

### 10.2 Python API

```python
import ossie_ost
result = ossie_ost.run(text, "my.ost", timeout=60, functions={...}, root=".", script_dir=".")
assert result.passed, result.output
```

`functions` 让另一个实现，例如某厂商的 L2 引擎，注册自己的 `executeExpand`，就能跑同一批合规脚本：这就是“用别人的实现跑 Ossie 的期望”。

---

## 11. query/：Layer 2 合规用例

所有用例共用 `scott/scott.sql`（dept、emp、bonus、salgrade、pet）和 `scott/scott_model.ossie.yaml`（带数据集级指标）。每个脚本都以三条命令开头：`connect("scott")`、`set("doubleDigits", 2)`、`modelFile(...)`。

### 11.1 A 组：单关系基础

| 用例 | 测什么 |
|------|-------|
| a01_grand_total | 无 GROUP BY → 一行 |
| a02_measure_per_group | 分组求值 |
| a03_where_before_measure | WHERE 在求值前过滤行 |
| a04_having_on_unselected_measure | HAVING 可用未投影的度量 |
| a05_scalar_ops_on_measure_values | 对 AGG 结果做标量运算 |
| a06_nulls_follow_aggregate | NULL 遵循聚合语义 |
| a07_empty_input_set | 空输入：SUM → NULL，COUNT → 0 |
| a08_group_by_all_skips_measures | GROUP BY ALL 不把度量当分组列 |
| a09_rollup_not_average_of_averages | ROLLUP 小计不是“平均的平均” |
| a10 / a13 | CTE（含嵌套）透传度量 |
| a11 / a14 | AGG 在 WHERE 子查询 / 相关子查询里 |
| a12_aggregate_over_agg_values | 对 AGG 结果再聚合 |
| a15_null_measure_propagates | NULL 度量值传播 |

### 11.2 B 组：连接（扇出、鸿沟陷阱、外连接）

| 用例 | 测什么 |
|------|-------|
| b01 many_to_one_no_fan_out | 多对一不扇出 |
| b02 filter_on_joined_relation | 在被连接表上过滤 |
| b03 top_n_join_as_filter | 连接当过滤用 |
| b04 / b05 one_side_counted_once | “一”侧只计一次（含自连接经理） |
| b06 range_join_fan_out | 范围连接（salgrade）扇出 |
| b07 three_way_join_fan_out | 三路连接 |
| b08 many_to_many_chasm_trap | 多对多鸿沟陷阱（B8、B8a、B8b） |
| b09–b13 | INNER / LEFT / RIGHT / FULL / CROSS 各种连接下每行只计一次 |
| b14 / b15 | 跨关系比率；LEFT JOIN 改变比率 |
| b16 on_filter_keeps_left_rows | ON 里的过滤保留左行 |
| b17 left_join_empty_group | 外连接空组取空输入值 |
| b18–b20 | 过滤只限制一侧度量；非唯一过滤不扇出；HAVING 用单侧度量 |

### 11.3 其他

- `e01_semantic_model_not_a_relation`：模型本身不是关系，`FROM scott_model` 必须报错。
- `dayofweek_iso`：`DAYOFWEEK` 采用 ISO 约定（周一 = 1）。
- `join_without_measures`：不涉及度量的连接原样执行。

---

## 12. wide_table/：Layer 3 合规用例

数据来自规范附录：`retail`（B.1/B.2/B.4/B.5）和 `stores`（B.3，含“主表行无匹配”）。`stores_ambiguous_model` 在 `stores_model` 基础上多一条 `store → date_dim (closing_date_id)` 关系，用来制造歧义路径。

- **a01–a23**：正例。覆盖共享维度、COUNT 空输入、三分支、维度过滤、锚点、别名、只有维度、`OneToMany` 步进（a22）等。
- **e01–e26**：错误例。e01–e19 按 Section 8 表格顺序；e20/e21 测错误优先级；e22–e25 在 stores 上重复，其中 e24/e25 是 `E_AMBIGUOUS_PATH`；e26 测 `OneToMany` 无法从“一”侧出发。

a03 三分支的降级结果（节选，已在第 7 节说明）：

```sql
WITH b_orders AS (...), b_returns AS (...), b_visits AS (
  SELECT customers.region, 1 AS present, AGG(visits.visit_count) AS visit_count ...
), keys AS (SELECT region FROM b_orders UNION SELECT region FROM b_returns UNION SELECT region FROM b_visits)
SELECT keys.region, b_orders.total_revenue, b_returns.total_returns,
  CASE WHEN b_visits.present IS NULL THEN 0 ELSE b_visits.visit_count END AS visit_count
FROM keys
LEFT JOIN b_orders  ON b_orders.region  IS NOT DISTINCT FROM keys.region
LEFT JOIN b_returns ON b_returns.region IS NOT DISTINCT FROM keys.region
LEFT JOIN b_visits  ON b_visits.region  IS NOT DISTINCT FROM keys.region
```

结果里 `EAST` 的 `visit_count` 是 0 而不是 NULL：COUNT 类指标的空输入值是 0，靠 `present` 标记区分“分支里没有这个键”和“有键但值为 NULL”。

e15 的期望输出只有一行错误：

```
> error: E_NO_PATH: metric customers.customer_count does not reach orders, the dataset of dimension orders.order_id, and nor does any other metric
```

---

## 13. expressions/：表达式语言的语法边界

- `valid.txt`：每行一个必须被接受的表达式，覆盖聚合、`COUNT(*)`、`DISTINCT`、`WITHIN GROUP`、`FILTER`、`CASE`、`CAST`、`EXTRACT`、`POSITION`、窗口、类型字面量等。
- `invalid.txt`：每行一个必须被拒绝的表达式，例如混入 `SELECT`、链式比较 `a = b = c`。

它们有两个消费者：

1. **`core-spec/grammar/`**：ANTLR 4 语法 `OssieExpression.g4` 的测试。第一次运行会从 Maven Central 下载 ANTLR 4.13.2 jar 并校验 SHA-256，然后生成 Python 解析器（生成物不入库）。
2. **`validation/tests/test_validate.py`**：用同一批行参数化测试 validate.py 的 sqlglot 路径。

语法有两处“超出规范文字”的决定：`||` 被接受，和 `+`/`-` 同级；比较运算不能链式。

---

## 14. portability/：转换器往返保真度

### 14.1 阶梯 M0–M8

![可移植性阶梯](images/05-portability-ladder.svg)

`manifest.yaml` 的核心思想是**每一级只增加一个构造**。转换器在哪一级第一次出问题，就能定位到具体是哪种构造出了问题。所有 fixture 都用可移植形式（`ANSI_SQL` 条目或顶层 `sql`）书写，这样每个转换器都能跑，且都能通过 validate.py。

| 级 | 被测元素 | 变体 |
|----|---------|------|
| M0 | `total_amount = SUM` | ANSI 限定（主）· OSSIE_SQL 限定（tag 敏感性）· 裸名（数据集级指标） |
| M1 | 字段 `sales.amount_with_tax = amount * 1.1` | 单一 |
| M2 | SUM/COUNT/COUNT DISTINCT/AVG/MIN/MAX | 限定 · 裸名 |
| M3 | 条件聚合 | CASE 形式 × 限定/裸名；FILTER 形式 × 限定/裸名 |
| M4 | 跨关系的模型级指标 | 单一 |
| M5 | 组合指标 | 内联 `SUM/NULLIF(COUNT,0)` · `AGG(sales.x)/NULLIF(AGG(sales.y),0)` |
| M6 | YEAR、DATE_TRUNC、DATEDIFF(part, start, end) | 单一 |
| M7 | LAG、带 ROWS 框的累计 SUM、RANK（依赖默认 NULL 位置） | OSSIE_SQL_2026 |
| M8 | `x / SUM(x) OVER ()` 与 `OVER (PARTITION BY …)` | 单一 |

每个变体都带 `tag`、`reference_form`（qualified / bare / intra-dataset）、`role`（primary / tag-sensitivity / reference-form-variant / filter-clause-form / composition-form），可选 `metrics_in`。

### 14.2 结局词表

| 结局 | 含义 | 典型来源 |
|------|------|---------|
| PORTABLE | 可移植形式原样返回 | — |
| ↳ TAG_PRESERVED | 子标志：顶层 `sql` 仍以 `sql` 返回 | — |
| REWRITTEN | 可移植 tag 还在，文本变了；按规范化语法树区分 cosmetic 和 review | cube、dbt、omni 等的重新限定 |
| SURVIVED_VENDOR_ONLY | 只以厂商方言返回 | — |
| PLACEHOLDER | 被合法的占位符替换（带诊断） | microsoft 输出 `BLANK()` |
| ADDED | 输出里多出来的元素 | — |
| RELABELED | 文本相同但 tag 变了 | — |
| DROPPED_DIAGNOSED | 被丢弃，但有警告 | — |
| DROPPED_SILENT | 被丢弃，没有任何诊断 | 最糟的一种 |
| REJECTED | 整份文档被拒 | thoughtspot 任一元素无法翻译即非零退出 |

### 14.3 grader：逐元素判定

![grader 判定流程](images/05-grader-flow.svg)

`grade(input, output, diagnostics_text, converter)` 的骨架：

```python
if not isinstance(output_document, dict) or not output_document:
    report.rejected = True                      # 整体拒绝
    ...
owners = _field_owners(input_document)          # 列 → 所属数据集
metric_owners = _metric_owners(input_document)
aliases = _dataset_aliases(input_document, output_document)
for key, element in input_elements.items():
    if key in output_elements:
        present[key] = _classify_present(element, output_elements[key], ...)
    else:
        dropped.append(element)
added_elements = [...]
repaired = _repair_by_expression(dropped, added_elements, ...)   # 改名 ≠ 丢失
```

设计上有三个亮点：

1. **改名修复**。有的转换器（如 orionbelt）把字段表达式当作名字写出。直接按名字配对的话，会被算成“一个丢失 + 一个新增”。`_repair_by_expression` 用“新名 == 原表达式 / 文本相同 / 树等价”把它们重新配对，判为 `REWRITTEN (identity not preserved)`。
2. **语法树等价，而不是文本等价**。`_equivalent_tree` 用 sqlglot 规范化后比较：
   - 每个列先解析到它所属的数据集。`sales.amount` 改成 `amount` 是 cosmetic；改成 `customers.amount` 需要 review。
   - `AGG(ds.metric)` 同理。
   - NULL 排序位置按“写作时的 tag”补全默认值：sqlglot 基础方言把 NULL 视为最小值，与 OSSIE_SQL_2026 相反。
3. **没有 sqlglot 也能跑**。这时所有改写都标记为 review，评分器只依赖标准库。

`test_grade.py` 为每种结局各写一个最小用例。converters 仓库的 interop 框架（见第 11 篇）驱动每个转换器，再调用这个评分器，最后汇总成互操作矩阵。

---

## 15. OST 自身的测试

| 测试文件 | 行数 | 覆盖 |
|---------|------|------|
| `test_parser.py` | 449 | 终止符、原始字符串、注释、空白检查、参数解析 |
| `test_runner.py` | 447 | 输出格式、匹配、reorder、skip、致命错误、沙箱 |
| `test_cli.py` | 345 | 退出码、输出路径、`--update`、stdin、diff 输出 |
| `test_expander.py` | 332 | 单关系展开、CTE 透传、视图 |
| `test_expander_joins.py` | 501 | Section 9 连接展开的各种拓扑 |
| `tests/scripts/` | — | 端到端 .ost 脚本：`example`、`functions`、`lowering`、`matching`、`null_order`、`quoted_strings`、`types`、`cte_shadowing` |

---

## 16. 动手实践

```bash
# 运行全部 L2 + L3 合规用例（本次分析中实测：全部通过，exit=0）
cd ossie && uv run --project ost ost -d compliance compliance/query/*.ost compliance/wide_table/*.ost
```

```bash
# 只看一个用例展开出来的 SQL
uv run --project ost ost -d compliance compliance/query/b08_many_to_many_chasm_trap.ost && echo PASS
```

```bash
# 故意改坏期望，然后观察 diff，再用 --update 恢复
uv run --project ost ost -d compliance --update compliance/query/a01_grand_total.ost
```

```bash
# 评分一次往返
python compliance/portability/grader/grade.py --input compliance/portability/m3/m3_filtered_agg_qualified.ossie.yaml \
  --returned returned.ossie.yaml --converter dbt --json
```

自己写一个最小脚本 `my.ost`（本次分析中实测可运行）：

```
connect("empty");
CREATE TABLE t AS SELECT * FROM (VALUES (1, 10.0), (2, NULL)) v(k, x);
modelInline("m", {|
version: 0.3.0.dev0
name: m
datasets:
  - name: t
    source: t
    primary_key: [k]
    fields:
      - name: k
        expression:
          sql: k
      - name: x
        expression:
          sql: x
    metrics:
      - name: total
        expression:
          sql: SUM(x)
|});
executeExpand(SELECT AGG(total) AS total FROM m.t);
```

第一次运行时 `executeExpand` 后面没有期望块，所以失败（exit=1），运行器打印的 diff 正好是它算出来的结果：

```
ost: there were failures
diff -u my.ost target/ost/my.ost
@@ -20,3 +20,13 @@
 executeExpand(SELECT AGG(total) AS total FROM m.t);
+> {_|
+SELECT
+  SUM(x) AS total
+FROM t
+|_} : string
++-------+
+| total |
++-------+
+|  10.0 |
++-------+
```

确认结果正确（NULL 被 SUM 忽略，所以是 10.0）后，用 `--update` 写回脚本，新测试就固化下来了。这就是 golden file 测试的工作流。

---

## 17. 小结

```mermaid
mindmap
  root((OST 与合规))
    脚本即测试
      Verbatim + Command + 期望块
      再生脚本 == 原脚本 即通过
      --update 固化期望
    参考实现
      expander：L2 → SQL（Section 9）
      lowering：L3 → L2（错误码有序）
    确定性
      UTC 时区
      NULL 最大
      doubleDigits 取整
      多重集比较
    安全
      -d 根目录
      禁止 ..
      关闭外部访问
      超时中断
    合规套件
      query 38
      wide_table 49
      expressions valid/invalid
      portability M0–M8 + grader
```

一句话总结：**规范告诉你“应该是什么”，OST 和合规套件告诉你“是不是”**。前者靠人读，后者靠机器跑；Ossie 把两者放在同一个仓库里一起演进，每次规范修改都必须同时修改对应的 `.ost` 期望。
