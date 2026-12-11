"""Diagrams for 10-converters-总体架构与公共模式.md."""

import math

from svgkit import Diagram


FAMILIES = [
    ("语义层 / 指标层", "blue", ["dbt", "cube", "lightdash", "omni", "honeydew", "orionbelt", "slayer", "semantido", "solid"]),
    ("BI / 分析", "orange", ["tableau", "thoughtspot", "microsoft", "sigma", "hex", "holistics", "gooddata", "bigquery(LookML)", "salesforce"]),
    ("数仓 / 查询", "teal", ["snowflake", "databricks", "wisdom", "wisdom-semantic-view"]),
    ("目录", "purple", ["atlan", "ataccama", "polaris"]),
    ("本体族", "green", ["ontology", "owl", "rdfs", "shacl", "linkml", "palantir", "relationalai", "nvidia", "celonis"]),
]


def hub():
    d = Diagram(1260, 900, "ossie-converters：一个中心、33 个辐条", "每个辐条只需实现“厂商格式 ↔ Ossie”，任意两个厂商之间经由 Ossie 互通（2N 而不是 N·(N−1)）")
    cx, cy = 630, 480
    d.circle(cx, cy, 92, ["Apache Ossie", "0.3.0.dev0", "（git 子模块）"], "dark", 15)
    names = []
    for fam, color, items in FAMILIES:
        for it in items:
            names.append((it, color))
    n = len(names)
    rx, ry = 520, 340
    for i, (name, color) in enumerate(names):
        a = -math.pi / 2 + 2 * math.pi * i / n
        k = 1.0 if i % 2 == 0 else 0.80
        x, y = cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)
        x1, y1 = cx + 96 * math.cos(a), cy + 96 * math.sin(a)
        x2, y2 = x - 66 * math.cos(a), y - 16 * math.sin(a)
        d.arrow(x1, y1, x2, y2, color="#9aa3b2", width=1.1, both=True)
        d.box(x - 66, y - 14, 132, 28, [name], color, 11, first_bold=False, rx=14)
    ly = 80
    for fam, color, items in FAMILIES:
        d.pill(20, ly, f"{fam}（{len(items)}）", color, 12)
        ly += 28
    d.note(1010, 800, 230, 90, ["35 个目录 = 33 个转换器项目", "+ interop/（矩阵）", "+ test_support/（共享测试）", "slayer 只登记、不写代码"], 12)
    d.save("10-hub.svg")


def layout():
    d = Diagram(1260, 700, "仓库布局：一个 monorepo，33 个独立构建的子项目", "每个转换器自带 pyproject.toml / uv.lock / tests / README / 独立 CI；通过 git 子模块读取 Ossie")
    d.group(20, 80, 560, 590, "ossie-converters/", "gray")
    tree = [
        ("ossie/  ← git 子模块（固定 commit）", "dark"),
        ("  python/ → apache-ossie SDK（path 依赖）", "white"),
        ("  validation/validate.py → 测试中校验输出", "white"),
        ("  examples/ · compliance/portability/", "white"),
        ("snowflake/ dbt/ cube/ … （每个转换器一个目录）", "blue"),
        ("  pyproject.toml · uv.lock · README.md", "white"),
        ("  src/ossie_<name>/  cli.py · <a>_to_<b>.py · _common.py", "white"),
        ("  tests/  fixtures/ · test_*.py", "white"),
        ("salesforce/ polaris/  ← Java（Maven, pom.xml）", "orange"),
        ("ontology/  ← 本体族共享包 apache-ossie-ontology", "green"),
        ("interop/   ← 跨转换器矩阵 + 可移植性评分", "purple"),
        ("test_support/  ← 非 UTF-8 区域设置下的 CLI 测试", "teal"),
        (".github/workflows/  ← converter-<name>-ci.yml × 33 + interop-ci", "gray"),
        ("docs/  ← 计划与设计文档", "white"),
    ]
    y = 115
    for text, color in tree:
        d.box(40, y, 520, 34, [text], color, 12, first_bold=False, align="start", rx=6)
        y += 39
    d.box(620, 90, 620, 150, ["为什么是 monorepo + 独立子项目", "· 一处 CI、一处 issue，方便协调规范变更的跟进", "· 每个转换器依赖不同（metricflow、hex-sl-utils、", "  neverblink-linkml、motley-slayer、Java 21…）", "  → 独立 uv.lock，互不污染", "· 路径触发：只改 dbt/ 只跑 dbt CI"], "blue", 12)
    d.box(620, 260, 620, 150, ["为什么用 git 子模块固定 Ossie", "· 规范是 0.3.0.dev0（未发布、可变），SDK 未上 PyPI", "· 固定 commit = 所有转换器面对同一版规范", "· 规范变更 → 一次 pin bump PR → 所有 CI 重新验证", "· pyproject：[tool.uv.sources] apache-ossie =", "  { path = \"../ossie/python\", editable = true }"], "dark", 12)
    d.box(620, 430, 620, 120, ["每个转换器 CI（converter-<name>-ci.yml）", "触发：<name>/** · test_support/** · ossie（子模块指针）", "checkout submodules: true → uv sync → uv run pytest", "Python 3.11 / 3.12 / 3.13 / 3.14 矩阵"], "teal", 12)
    d.box(620, 570, 620, 100, ["约定（CONTRIBUTING）", "主仓库 apache/ossie 不接受新转换器 → 都放这里", "PR 标题：Converter/dbt: … 或 fix(dbt): …", "README：方向、映射表、已知损失、CLI 用法"], "yellow", 12)
    d.save("10-layout.svg")


def pipeline():
    d = Diagram(1260, 900, "转换器的通用流水线（以 Snowflake Cortex Analyst 为原型）", "export：Ossie → 厂商；import：厂商 → Ossie。几乎所有 Python 转换器都长这样")
    def _snake(items, y0, color):
        w, gap = 226, 22
        for i, (a, b) in enumerate(items):
            row, col = divmod(i, 5)
            x = 20 + col * (w + gap)
            y = y0 + row * 92
            d.box(x, y, w, 64, [f"{i + 1}. {a}", b], "white" if i % 2 else color, 12)
            if col < 4 and i < len(items) - 1:
                d.arrow(x + w, y + 32, x + w + gap, y + 32)
        last_x = 20 + 4 * (w + gap) + w / 2
        d.path([(last_x, y0 + 64), (last_x, y0 + 78), (20 + w / 2, y0 + 78), (20 + w / 2, y0 + 92)], width=1.4)
    d.pill(20, 80, "export  convert_ossie_to_snowflake(yaml_str)", "blue", 13)
    ex = [
        ("yaml.safe_load", "根必须是 mapping"),
        ("版本闸门", "version == 0.3.0.dev0"),
        ("拒绝旧形状", "semantic_model 包装 / 根 dialects"),
        ("_convert_model", "name · description+ai_context"),
        ("_convert_dataset", "source 拆分 · 字段分类"),
        ("_extract_expression", "按优先级选方言"),
        ("_convert_relationship", "from/to 列"),
        ("_convert_metrics", "模型级 / 数据集级"),
        ("_warn_dropped_fields", "无对应 → warnings"),
        ("yaml.dump", "sort_keys=False"),
    ]
    _snake(ex, 116, "blue")
    d.pill(20, 306, "import  convert_snowflake_to_ossie(yaml_str)", "orange", 13)
    im = [
        ("yaml.safe_load", "UTF-8-sig 读入"),
        ("_convert_model", "tables → datasets"),
        ("_convert_table", "base_table → source"),
        ("_convert_named_expr", "dimension/fact/metric"),
        ("_qualify_columns", "表级指标提升时加限定"),
        ("is_portable_sql", "ANSI_SQL 还是 SNOWFLAKE"),
        ("parse_datatype", "→ datatype / Opaque"),
        ("write_stash", "白名单键 → 扩展"),
        ("_warn_dropped", "已知无对应 / 未识别"),
        ("yaml.dump", "Ossie 文档"),
    ]
    _snake(im, 346, "orange")
    d.table(20, 548, [250, 970], [
        ["公共约定", "说明（出现于多数转换器）"],
        ["错误类型", "每个方向一个异常类（OssieConversionError / SnowflakeConversionError），CLI 捕获后 exit 1"],
        ["损失告警", "warnings.warn 报告每一处损失（18 个转换器）；Snowflake 还区分“已知无对应”和“未识别”的键"],
        ["stash 协议", "write_stash / read_stash：白名单键存入本厂商 nonportable_extensions，带 _v 版本号（9 个转换器）"],
        ["可移植性标注", "import 时只有可证明是标准 SQL 的表达式才标 ANSI_SQL，否则标厂商方言并告警"],
        ["版本闸门", "拒绝非 0.3.0.dev0 文档与旧 semantic_model 包装（19 个转换器显式检查版本）"],
        ["sqlglot", "解析/改写/方言翻译/列限定（16 个转换器的 src 使用）"],
        ["CLI", "argparse 子命令 <a>-to-<b> / import / export；-i/-o；utf-8-sig 读、utf-8 写；旧调用方式保留别名"],
        ["测试", "往返测试；用 ossie/validation/validate.py 或 schema 校验输出；test_support 的非 UTF-8 区域测试"],
    ], "dark", 12, row_h=36)
    d.save("10-pipeline.svg")


def dialect():
    d = Diagram(1260, 640, "方言选择与可移植性标注：中心辐条模型的“生死线”", "export 时选哪个表达式？import 时给表达式打什么标签？")
    d.group(20, 80, 590, 420, "export：_extract_expression 的优先级（Snowflake 为例）", "blue")
    steps = [
        ("① 目标方言条目", "nonportable_dialects 中的 SNOWFLAKE", "green"),
        ("② 可移植 sql", "顶层 expression.sql（OSSIE_SQL_2026）", "green"),
        ("③ ANSI_SQL 条目", "被视为可移植的退路", "teal"),
        ("④ OSSIE_SQL_2026 条目", "旧写法（#868 后应视为不透明）", "yellow"),
        ("⑤ 可翻译的方言", "BIGQUERY → sqlglot.transpile → 告警", "orange"),
        ("⑥ 都没有", "跳过该字段/指标 + 告警", "red"),
    ]
    y = 120
    for a, b, c in steps:
        d.box(40, y, 200, 52, [a], c, 13)
        d.box(250, y, 340, 52, [b], "white", 12, first_bold=False)
        y += 62
    d.group(640, 80, 600, 420, "import：给厂商表达式打标签", "orange")
    d.box(660, 120, 560, 70, ["is_portable_sql(expr)", "白名单：标准函数 + 允许的 token 种类；保守判定"], "orange", 13)
    d.box(660, 230, 270, 90, ["是 → ANSI_SQL", "其他辐条都能读", "（不会被当作“看不懂”而丢弃）"], "green", 12)
    d.box(950, 230, 270, 90, ["否 → SNOWFLAKE", "+ 告警：只读 ANSI_SQL 的", "转换器会丢掉它"], "red", 12)
    d.arrow(860, 190, 795, 230)
    d.arrow(1000, 190, 1085, 230)
    d.box(660, 350, 560, 130, ["为什么“保守”", "把 Snowflake 专有 SQL 误标为可移植 → 别的数仓执行失败（更糟）", "把可移植 SQL 标为 SNOWFLAKE → 其他辐条直接丢弃该字段", "折中：只有能“证明”是标准 SQL 的才标 ANSI_SQL"], "white", 12)
    d.note(20, 520, 1220, 96, ["规范演进对转换器的影响（#617 → #817 → #868）：", "· expression.sql 成为唯一的可移植形式；nonportable_dialects 中的 OSSIE_SQL_2026 条目变为不透明。", "· 转换器“随下一次 pin bump 跟进”：所以当前代码里仍能看到对 ANSI_SQL / OSSIE_SQL_2026 条目的兼容读取。", "· 规范方向：import 时可证明可移植的表达式写进 sql；export 时先厂商方言、再 sql（Snowflake import 目前仍写 ANSI_SQL 条目）。"], 12)
    d.save("10-dialect.svg")


def stash():
    d = Diagram(1260, 640, "stash 协议：用 nonportable_extensions 保住厂商专有信息", "write_stash / read_stash（snowflake/_common.py）；9 个转换器使用带 _v 版本号的同类协议")
    d.box(20, 90, 300, 190, ["Snowflake YAML（import 输入）", "dimensions:", "  - name: region", "    expr: region", "    synonyms: [area]", "    sample_values: [N, S]", "    cortex_search_service: …", "    tags: [geo]"], "orange", 12, align="start", mono=True)
    d.box(400, 90, 500, 220, ["Ossie 字段（import 输出）", "name: region", "expression: [ANSI_SQL: region]  ← is_portable_sql", "ai_context: {synonyms: [area]}  ← 映射", "nonportable_extensions:", "  - vendor_name: SNOWFLAKE", "    data: {_v: 1,", "           cortex_search_service: …,", "           sample_values: [N, S]}   ← stash", "（tags → 告警：Dropped … no Ossie counterpart）"], "blue", 12, align="start", mono=True)
    d.arrow(320, 185, 400, 185, "import")
    d.box(980, 90, 260, 220, ["export 时谁读回 stash？", "Cube（CUBE）、Solid（SOLID）", "Omni（OMNI）、Microsoft（POWER_BI）", "ThoughtSpot……", "→ read_stash 只认自己的 vendor_name，", "恢复原生属性", "", "Snowflake 当前的 export：", "nonportable_extensions 进入", "_warn_dropped_fields 告警，不回写"], "white", 12)
    d.arrow(900, 200, 980, 200, "export", dashed=True)
    d.box(400, 350, 500, 100, ["Ossie → dbt / Cube / …（其他辐条）", "SNOWFLAKE 扩展不是它们的 vendor_name", "→ 不应用；要么原样保留，要么告警后丢弃", "源码注释：每条 stash 都是下一个辐条要告警并丢弃的东西"], "gray", 12)
    d.arrow(650, 310, 650, 350, dashed=True)
    d.table(20, 480, [300, 920], [
        ["协议要点", "原因"],
        ["只 stash 显式白名单中的键", "_MODEL/_TABLE/_FIELD_STASH_KEYS；模型里没有厂商特有内容时保持干净"],
        ["_v 版本号（STASH_VERSION = 1）", "stash 结构变化时，导出端可识别旧载荷；read_stash 返回前去掉 _v"],
        ["json.loads(json.dumps(…, default=str))", "YAML 会把未加引号的日期读成 date；核心 schema 只允许 JSON 值"],
        ["合并到已有的同名 vendor 条目", "同一对象上只保留一个 SNOWFLAKE 扩展"],
    ], "dark", 12, row_h=30)
    d.save("10-stash.svg")


def loss():
    d = Diagram(1260, 520, "每个源属性的四种去向：映射 · stash · 已知丢弃 · 未识别", "_warn_dropped(source, context, mapped_keys, stash_keys, dropped_keys)")
    cats = [
        ("MAPPED", "有 Ossie 对应", "name、expr、description|synonyms → ai_context", "green"),
        ("STASH", "无对应但需往返", "sample_values、is_enum…|→ nonportable_extensions", "blue"),
        ("DROPPED（已知）", "无对应且不保留", "→ warnings：Dropped from …|(no Ossie counterpart)", "orange"),
        ("UNKNOWN（未识别）", "转换器不认识", "→ warnings：…|(not recognized by this converter)", "red"),
    ]
    x = 20
    for a, b, c, color in cats:
        d.box(x, 90, 290, 60, [a], color, 15)
        d.box(x, 160, 290, 110, [b] + c.split("|"), "white", 12)
        x += 310
    d.note(20, 300, 1220, 110, ["为什么要区分“已知丢弃”和“未识别”：", "· 已知丢弃：映射作者已经评估过，确实没有对应——用户看到的是“设计内的损失”。", "· 未识别：厂商格式新增了字段而转换器还不知道——这是“映射过时”的信号，提醒维护者更新。", "interop 矩阵把这些告警解析为 diagnostics，有“降级”诊断的案例记为 LOSSY 而不是 OK。"], 13)
    d.box(20, 430, 1220, 60, ["原则：损失必须被看见（DROPPED_DIAGNOSED 好于 DROPPED_SILENT）——这与 Ossie 侧 portability grader 的结局词表完全对应"], "yellow", 13, first_bold=False)
    d.save("10-loss.svg")


def styles():
    d = Diagram(1260, 560, "两种实现风格：直接操作 dict vs 基于 apache-ossie SDK", "同一个 Ossie 文档，不同辐条对“没有我的方言”时的处理并不相同")
    d.group(20, 80, 600, 300, "风格 A：yaml.safe_load → dict（Snowflake、Cube、Omni、Solid …）", "orange")
    d.box(40, 120, 560, 110, ["特点", "· 依赖少：PyYAML + sqlglot，不依赖 apache-ossie 包", "· 自己做版本闸门与形状检查（拒绝 semantic_model 包装、根 dialects）", "· 输出前可用 ossie/validation/validate.py 校验"], "white", 12)
    d.box(40, 245, 560, 115, ["Snowflake 的方言回退（_extract_expression）", "SNOWFLAKE → sql → ANSI_SQL → OSSIE_SQL_2026 → BIGQUERY 翻译", "都没有：warnings.warn 后跳过该字段/指标", "→ “宁可丢弃并告警，也不输出可能跑不通的 SQL”"], "orange", 12)
    d.group(640, 80, 600, 300, "风格 B：apache-ossie Pydantic 模型（dbt、Tableau、Sigma、Hex …）", "blue")
    d.box(660, 120, 560, 110, ["特点", "· [tool.uv.sources] apache-ossie = { path = \"../ossie/python\" }", "· 类型化：OssieExpression、OssieDialect 枚举，校验随 SDK 走", "· 损失以 ConverterResult(output, issues) 结构化返回（9 个转换器）"], "white", 12)
    d.box(660, 245, 560, 115, ["dbt 的方言回退（_get_dialect_expression）", "自己的方言 → sql → OSSIE_SQL_2026 → 第一个可用条目", "→ 位置回退：即使只有 SNOWFLAKE 条目也会被采用", "实测：IFF(...) 这类 Snowflake 专有表达式原样写进了 dbt 维度"], "blue", 12)
    d.table(20, 400, [300, 920], [
        ["对比项", "含义"],
        ["14 个用 SDK，其余直接用 dict", "ataccama celonis dbt hex lightdash linkml ontology owl rdfs semantido shacl sigma tableau wisdom 的 src 导入 ossie 包"],
        ["回退策略不统一", "这正是 interop 矩阵与可移植性评分存在的原因：靠测试暴露差异，而不是靠约定"],
        ["共同点", "都读 0.3.0.dev0 扁平文档；都通过告警或 issues 报告损失；都在 CI 里对 Python 3.11–3.14 测试"],
    ], "dark", 12, row_h=30)
    d.save("10-styles.svg")
