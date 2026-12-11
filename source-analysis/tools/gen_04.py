"""Diagrams for 04-ossie-校验器validate源码分析.md."""

from svgkit import Diagram


def pipeline():
    d = Diagram(1260, 760, "validate.py 执行流水线", "main() → validate_file() → validate_document()；任何阶段出“错误”都会阻止后续阶段，“警告”不会")
    d.box(20, 90, 250, 120, ["main()", "解析参数 --schema --vendor", "--report --help --version --", "OSSIE_SCHEMA（空值 = 错误）", "加载 schema / 厂商校验器"], "dark", 12)
    d.box(20, 240, 250, 140, ["validate_file(path)", "读文本（不存在/不可读 → 失败）", ".json → json.loads（拒绝 NaN）", "其它 → _ValidatingLoader", "（UniqueKeyLoader 子类）"], "teal", 12)
    d.arrow(145, 210, 145, 240)
    stages = [
        ("① validate_schema", "jsonschema：结构 / 类型 / 枚举 / 必填 · 本地 Registry 解析 $ref", "red"),
        ("② validate_extension_data", "data 里的日期 / 时间戳 / NaN / 非字符串键 → [Schema] 错误", "red"),
        ("③ validate_semantic_model（有 datasets 时）", "12 项语义检查：唯一性 · 键 · 引用 · 列数 · 作用域 · AGG · SQL · 漂移", "blue"),
        ("④ validate_ontology（有 ontology 时）", "概念/关系唯一 · extends 规则 · 多重性元数 · IRI 前缀 · 嵌入模型", "purple"),
        ("⑤ validate_mapping（有 concept_mappings 时）", "按 base 目录解析 ontology_ref / semantic_model_ref 并交叉检查", "purple"),
        ("⑥ validate_vendor_extensions（--vendor）", "把对应 vendor_name 的 data 副本交给注册的厂商校验器", "orange"),
    ]
    y = 90
    for i, (a, b, c) in enumerate(stages):
        d.box(330, y, 560, 70, [a, b], c, 13)
        if i < 5:
            d.arrow(610, y + 70, 610, y + 88, "仅当 clean()" if i >= 1 else "", color="#4a5568", label_dx=50, label_dy=4)
        y += 88
    d.arrow(270, 310, 330, 125)
    d.box(940, 90, 300, 150, ["clean() 的含义", "errors 中没有“非警告”项", "ValidationWarning 是 str 子类", "→ 与旧调用方兼容", "→ 严重性不取决于诊断文本"], "yellow", 13)
    d.box(940, 280, 300, 180, ["validate_file 收尾", "分离 warnings / errors", "先打印警告（缩进）", "FAILED with N error(s) / PASSED", "有 [Schema] 错误时提示", "“语义检查已跳过”"], "green", 13)
    d.arrow(890, 560, 940, 400)
    d.box(940, 500, 300, 110, ["--report（schema 通过时）", "portability_report(data)", "Fields/Metrics 最可移植形式", "nonportable_extensions 占比"], "teal", 13)
    d.arrow(1090, 460, 1090, 500)
    d.box(20, 420, 250, 190, ["异常处理", "检查代码抛异常 = 校验器 bug", "→ 打印类型+消息 + traceback", "→ 该文件失败，其余文件继续", "RecursionError → “嵌套过深”", "stdout 使用 backslashreplace"], "white", 12)
    d.box(330, 640, 910, 90, ["退出码：任一文件失败 → 1，否则 0（多文件时打印 “N of M file(s) passed”）", "参数错误 → 打印 USAGE 并退出 1；--help / --version → 0"], "dark", 13)
    d.save("04-pipeline.svg")


def semantic_checks():
    d = Diagram(1260, 700, "validate_semantic_model：12 项语义检查与诊断标签", "按执行顺序排列；红 = 错误为主，黄 = 只产生警告")
    checks = [
        ("1", "validate_unique_names", "[Unique]", "数据集/字段/指标/关系重名；字段与数据集级指标共享命名空间", "red"),
        ("2", "validate_key_declarations", "[Unique]", "主键/唯一键按大小写不敏感重复命名字段；重复唯一键 → 警告", "red"),
        ("3", "validate_references", "[Reference]", "from/to 数据集存在；键与关系列是声明字段；关系“一”侧未覆盖键 → 警告", "red"),
        ("4", "validate_relationship_column_arity", "[Arity]", "from_columns 与 to_columns 长度一致", "red"),
        ("5", "validate_metric_references", "[Reference]", "模型级指标引用 dataset.field / AGG(dataset.metric)；AGG 误用为错误", "red"),
        ("6", "validate_field_shadowing", "[Reference]", "字段表达式里的名字恰好是另一个字段名（可能想引用字段）→ 警告", "yellow"),
        ("7", "validate_metric_scoping", "[Scope]", "数据集级指标：未限定名须为字段；source.column；禁止 dataset.field", "red"),
        ("8", "validate_field_scoping", "[Scope]", "字段表达式不得有限定引用（source. 除外）", "red"),
        ("9", "validate_agg_placement", "[Scope]", "字段里不得有 AGG；数据集级指标只允许 AGG(source.measure)", "red"),
        ("10", "validate_field_aggregates", "[Scope]", "字段表达式不得含无 OVER 的聚合", "red"),
        ("11", "validate_sql", "[SQL]", "sqlglot 解析；拒绝语句类（DROP/INSERT…）与非可移植构造", "red"),
        ("12", "validate_metric_agreement", "[Drift]/[Purity]", "同一指标各方言的签名不一致；NOW()/RANDOM() 等不可复现", "yellow"),
    ]
    y = 90
    for n, fn, tag, what, c in checks:
        d.badge(40, y + 22, n)
        d.box(65, y, 330, 44, [fn], c, 13, first_bold=False, mono=True)
        d.pill(410, y + 11, tag, c, 12)
        d.box(560, y, 680, 44, [what], "white", 12, first_bold=False, align="start")
        y += 50
    d.save("04-semantic-checks.svg")


def drift():
    d = Diagram(1260, 520, "[Drift] 检查：比较同一指标在各方言中的“结构签名”", "validate_metric_agreement · _expression_signature（GitHub issue #279 的启发式）")
    d.box(20, 90, 400, 150, ["metric: revenue", "sql: SUM(amount) FILTER (WHERE status = 'done')", "nonportable_dialects:", "  - SNOWFLAKE: SUM(IFF(status='done', amount, NULL))", "  - DUCKDB:    AVG(amount)"], "white", 12, align="start", mono=True)
    d.arrow(420, 165, 470, 165, "解析")
    d.table(470, 90, [150, 250, 170, 200], [
        ["方言", "聚合函数", "列", "过滤谓词"],
        ["OSSIE_SQL_2026", "SUM", "amount, status", "status = 'done'"],
        ["SNOWFLAKE", "SUM", "amount, status", "status = 'done'"],
        ["DUCKDB", "AVG ✗", "amount ✗", "（无）✗"],
    ], "blue", 12, row_h=32, highlight={3: "red"})
    d.box(470, 240, 770, 60, ["[Drift] Warning: Metric 'revenue' …: aggregate functions differ across dialects (OSSIE_SQL_2026=['SUM'], DUCKDB=['AVG'], …)"], "yellow", 12, first_bold=False)
    d.table(20, 330, [190, 520, 510], [
        ["签名维度", "包含什么", "被视为相同的写法"],
        ["① 聚合函数", "聚合类名 + |DISTINCT（只看本层）", "count_star() 与 COUNT(*) 等方言别名"],
        ["② 引用列", "带限定符的列（dataset / source）", "DATEDIFF(day, …) 的 day 不算列"],
        ["③ 算术常量", "+ - * / % 两侧的常量", "ELSE 0、col = 1 这类“拼过滤”的常量不算"],
        ["④ 过滤谓词", "比较、CASE x WHEN、DECODE、布尔测试", "FILTER ≡ CASE；NVL ≡ COALESCE；比较两侧互换"],
        ["已知盲区", "AND 与 OR 组合同一组比较时无法区分", "这是启发式，不是等价性证明；只产生警告"],
    ], "orange", 12, row_h=30, highlight={5: "red"})
    d.save("04-drift.svg")


def dialect_routing():
    d = Diagram(1260, 420, "表达式按方言分流：哪些会被 sqlglot 检查", None)
    d.box(20, 150, 220, 100, ["Expression", "顶层 sql", "+ nonportable_dialects[]"], "dark", 13)
    d.box(300, 70, 430, 110, ["OSSIE_SQL_2026（顶层 sql）", "按 ANSI 解析 + 可移植性规则", "拒绝 INTERVAL · :: · ? / :name 参数 · ARRAY[…] · x[i]", "无 OVER 的排名函数 · METRIC() · 裸 * / t.*"], "green", 12)
    d.box(300, 200, 430, 90, ["SQL 方言：ANSI_SQL · SNOWFLAKE · DATABRICKS · BIGQUERY", "TRINO · CLICKHOUSE · POSTGRES · REDSHIFT · DUCKDB", "用对应 sqlglot 方言解析：只查语法与语句类"], "blue", 12)
    d.box(300, 310, 430, 90, ["非 SQL 方言：MDX · TABLEAU · MAQL · SIGMA · THOUGHTSPOT", "DAX · HOLISTICS_AQL · SPARQL · PYICEBERG · OMNI", "原样携带，不校验"], "gray", 12)
    d.arrow(240, 180, 300, 125)
    d.arrow(240, 200, 300, 245)
    d.arrow(240, 220, 300, 355)
    d.box(790, 70, 450, 110, ["未知方言名", "difflib 给出相近建议（拼写错误时）", "例如 SNOWFLAK → did you mean SNOWFLAKE?"], "yellow", 12)
    d.box(790, 200, 450, 200, ["所有方言共同拒绝的“语句类”", "DROP · DELETE · INSERT · UPDATE · CREATE · ALTER", "SET · USE · MERGE · GRANT · REVOKE · COPY · PUT", "GET · ATTACH · INSTALL · PRAGMA · SHOW …（37 类）", "表达式只能是表达式 —— 防止把语句塞进模型"], "red", 12)
    d.save("04-dialect-routing.svg")


def vendor_plugins():
    d = Diagram(1260, 430, "厂商校验器插件机制：--vendor NAME", "entry point 组 ossie.vendor_validators；validate.py 不解释任何厂商载荷")
    d.box(20, 90, 330, 140, ["厂商包 pyproject.toml", "[project.entry-points.", " \"ossie.vendor_validators\"]", "THOUGHTSPOT = \"pkg.mod:check\""], "orange", 12, align="start", mono=True)
    d.box(420, 90, 380, 140, ["load_vendor_validators([NAME])", "importlib.metadata.entry_points", "按名字精确匹配（同 vendors.md）", "未安装 → 报错并退出 1"], "blue", 12)
    d.box(870, 90, 370, 140, ["iter_nonportable_extensions", "遍历 model/dataset/field/metric/", "relationship/mapping 上的条目", "+ 本体映射里嵌入的 semantic_model"], "teal", 12)
    d.arrow(350, 160, 420, 160)
    d.arrow(800, 160, 870, 160)
    d.box(640, 270, 600, 130, ["调用 validator(data_copy, ExtensionSite)", "data_copy：该条目 data 的深拷贝", "ExtensionSite(kind, name, dataset, node=去掉扩展的对象副本)", "只交给本文件中匹配 vendor_name 的条目"], "purple", 12)
    d.box(20, 270, 560, 130, ["返回 findings", "str → 错误；{message, severity: error|warning}", "形状不对（空消息/未知键/错误 severity）→ 报错说明", "警告只打印，不使文件失败"], "green", 12)
    d.arrow(1055, 230, 1055, 268)
    d.arrow(640, 335, 580, 335)
    d.save("04-vendor-plugins.svg")


if __name__ == "__main__":
    pipeline()
    semantic_checks()
    drift()
    dialect_routing()
    vendor_plugins()
