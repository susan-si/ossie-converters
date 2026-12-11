"""Diagrams for 05-ossie-OST测试运行器与合规套件.md."""

from svgkit import Diagram


def architecture():
    d = Diagram(1260, 780, "OST 运行器（apache-ossie-ost）模块架构", "ost/src/ossie_ost：cli → parser → runner(Session) → expander / lowering → 内存 DuckDB")
    d.group(20, 80, 1220, 120, "cli.py（285 行）· 命令行入口 `ost`", "dark")
    d.box(40, 115, 220, 70, ["build_parser()", "--update -d --output-dir --timeout"], "white", 12)
    d.box(280, 115, 200, 70, ["run_main(argv)", "逐个脚本，汇总退出码"], "white", 12)
    d.box(500, 115, 220, 70, ["run_file / run_stdin", "读取 → run() → 写输出"], "white", 12)
    d.box(740, 115, 230, 70, ["output_path()", "target/ost/<相对路径>"], "white", 12)
    d.box(990, 115, 230, 70, ["_diff() / --update", "diff -u 原脚本 新脚本"], "white", 12)
    d.arrow(260, 150, 280, 150)
    d.arrow(480, 150, 500, 150)
    d.arrow(720, 150, 740, 150)
    d.arrow(970, 150, 990, 150)

    d.group(20, 225, 380, 290, "parser.py（503 行）", "teal")
    d.box(40, 260, 340, 60, ["parse(text) → Script(chunks)", "chunks = Verbatim | Command"], "teal", 12)
    d.box(40, 330, 340, 70, ["_Parser.scan_command / scan_block", "Scanner.find_terminator：跳过引号、", "括号、{|…|} 原始串，找到 `;`"], "white", 12)
    d.box(40, 410, 340, 90, ["split_call(body, functions)", "parse_args(text, kinds)", "Kind：STRING/SQL/JSON/YAML/", "NUMBER/BOOLEAN…"], "white", 12)

    d.group(420, 225, 470, 290, "runner.py（956 行）", "blue")
    d.box(440, 260, 430, 60, ["run(text) → Result(path, text, output, fatal_errors)", "for chunk: Session.regenerate(command)"], "blue", 12)
    d.box(440, 330, 210, 80, ["Session.execute", "函数调用 → Function", "否则 → query(SQL)"], "white", 12)
    d.box(660, 330, 210, 80, ["matches(strict?)", "宽松：表头不分大小写", "行多重集 / 单元格精确"], "white", 12)
    d.box(440, 420, 210, 80, ["BUILTINS 函数表", "connect set modelFile", "expand executeLower …"], "white", 12)
    d.box(660, 420, 210, 80, ["render / reorder", "Table · Value · Error", "按期望行序重排实际行"], "white", 12)

    d.group(910, 225, 330, 290, "语义引擎", "purple")
    d.box(930, 260, 290, 110, ["expander.py（930 行）", "Catalog(models, views)", "expand(sql)：AGG(m) → 指标表达式", "跨连接 → Section 9 策略", "（joined CTE + spine + 相关子查询）"], "purple", 12)
    d.box(930, 385, 290, 115, ["lowering.py（886 行）", "lower(model, L3 JSON)", "→ Lowering(sql, model)", "路径/分支/键 UNION/空输入值", "LoweringError(E_…)"], "purple", 12)

    d.arrow(610, 185, 210, 260, "parse()")
    d.arrow(610, 185, 655, 260, "run()")
    d.arrow(870, 370, 930, 315, "expand")
    d.arrow(870, 460, 930, 442, "lower")
    d.arrow(380, 455, 440, 455, "参数类型", label_dy=-8)

    d.cylinder(440, 560, 430, 130, ["内存 DuckDB（:memory:）", "fixtures：scott.sql · retail.sql · stores.sql", "SET TimeZone='UTC'", "default_null_order = nulls_last_on_asc_first_on_desc", "enable_external_access=false · allowed_directories=[root]"], "teal", 12)
    d.arrow(545, 500, 545, 560, "Session.query()")
    d.arrow(1075, 500, 800, 570, "展开后的纯 SQL", dashed=True)
    d.box(40, 560, 360, 130, ["超时机制（Session.query）", "threading.Timer(timeout, interrupt)", "超时后循环 con.interrupt()", "直到查询结束（加锁防竞态）", "→ Timeout 错误：致命、永不匹配"], "red", 12)
    d.box(910, 560, 330, 130, ["输出 → target/ost/…", "通过：输出 == 原脚本", "失败：打印 path:line 致命错误", "+ diff -u；--update 覆盖原脚本", "退出码 0 通过 / 1 失败 / 2 格式错"], "green", 12)
    d.note(40, 715, 1200, 46, ["设计内核：脚本自身就是“期望结果”。运行器把每条命令的实际输出重新写回，得到“再生脚本”；再生脚本与原脚本一致即通过（Quidem / sqllogictest 风格的 golden file 测试）。"], 13)
    d.save("05-ost-architecture.svg")


def file_anatomy():
    d = Diagram(1260, 700, ".ost 脚本剖析：Verbatim 片段、命令与期望输出", "以 compliance/query/a01_grand_total.ost 为例（省略许可证头）")
    code = [
        "# The \"scott\" fixture has tables dept, emp, ...",
        "connect(\"scott\");",
        "set(\"doubleDigits\", 2);",
        "modelFile(\"scott_model\", \"scott/scott_model.ossie.yaml\");",
        "",
        "# A1. Grand total.",
        "executeExpand(",
        "  SELECT AGG(sum_sal) AS sum_sal,",
        "         AGG(emp_count) AS emp_count",
        "  FROM scott_model.emp);",
        "> {_|",
        "> SELECT",
        ">   SUM(sal) AS sum_sal,",
        ">   COUNT(*) AS emp_count",
        "> FROM scott.emp",
        "> |_} : string",
        "+----------+-----------+",
        "| sum_sal  | emp_count |",
        "+----------+-----------+",
        "| 29025.00 |        14 |",
        "+----------+-----------+",
    ]
    d.raw('<rect x="20" y="80" width="640" height="600" rx="10" fill="#1f2430" stroke="#1f2430"/>')
    colors = []
    for i, line in enumerate(code):
        if line.startswith("#"):
            c = "#8a93a6"
        elif line.startswith(">"):
            c = "#ffd479"
        elif line.startswith(("+", "|")):
            c = "#7ee0b5"
        else:
            c = "#e6edf7"
        colors.append(c)
        d.text(40, 110 + i * 26.5, line, 14, c, "start", mono=True)
    # brackets and callouts
    callouts = [
        (110, 135, "① Verbatim：注释与空行原样保留（# 开头的行）", "gray"),
        (137, 216, "② 配置命令：连接夹具、设置属性、注册模型；无输出即无期望块", "blue"),
        (243, 349, "③ 被测命令：以顶层 `;` 结束（引号、括号、{|…|} 内的 ; 不算）", "purple"),
        (375, 508, "④ 值输出：`>` 前缀 + {_|…|_} 原始字符串 + `: string` 类型", "orange"),
        (534, 640, "⑤ 表输出：DuckDB 结果按 doubleDigits 取整后渲染为 ASCII 表", "green"),
    ]
    for y1, y2, text, color in callouts:
        d.path([(668, y1 - 16), (684, y1 - 16), (684, y2 - 4), (668, y2 - 4)], color="#8a93a6", head=False)
        d.box(700, (y1 + y2) / 2 - 32, 540, 44, [text], color, 13, first_bold=False)
    d.note(700, 640, 540, 40, ["NULL 显示为空单元格；DOUBLE 取 2 位小数（half away from zero）"], 12)
    d.save("05-ost-file-anatomy.svg")


def regenerate_loop():
    d = Diagram(1260, 640, "“再生 + 比较”循环：Session.regenerate 的判定逻辑", "每条命令独立判定；任何致命错误（数据库错误、超时、嵌套脚本失败）都使脚本失败")
    d.box(20, 100, 200, 70, ["Command", "body + blocks(期望)"], "dark", 13)
    d.box(270, 100, 220, 70, ["skip_next ?", "上一条是 skip()"], "yellow", 13)
    d.arrow(220, 135, 270, 135)
    d.box(270, 230, 220, 70, ["execute(command)", "→ actual: Output"], "blue", 13)
    d.arrow(380, 170, 380, 230, "否")
    d.box(560, 100, 300, 70, ["原样返回 command.expected", "（被跳过的命令保留旧期望）"], "gray", 12)
    d.arrow(490, 135, 560, 135, "是")
    d.box(270, 360, 220, 80, ["有 fatal Error？", "数据库错误 / 超时", "/ 嵌套 ost() 失败"], "red", 12)
    d.arrow(380, 300, 380, 360)
    d.box(20, 360, 200, 80, ["记入 fatal_errors", "(line, message)", "→ Result.passed=False"], "red", 12)
    d.arrow(270, 400, 220, 400, "是")
    d.box(560, 360, 300, 80, ["matches(command, actual, strict)", "matchStrict=true → 文本完全相等", "否则逐块宽松比较"], "purple", 12)
    d.arrow(490, 400, 560, 400, "否")
    d.box(940, 250, 300, 90, ["匹配 → 返回 command.expected", "原文一字不改写回", "（作者的排版/列宽都保留）"], "green", 12)
    d.arrow(860, 385, 940, 300, "匹配")
    d.box(940, 400, 300, 110, ["不匹配 → render(actual)", "宽松模式下 reorder()：", "让实际行尽量按期望行的顺序排", "→ diff 只显示真正不同的行"], "orange", 12)
    d.arrow(860, 415, 940, 450, "不匹配")
    d.table(20, 480, [250, 640], [
        ["宽松比较 _matches", "规则"],
        ["Table vs Table", "列名不区分大小写；无 ORDER BY → 行作多重集比较；有 → 按序比较；单元格精确"],
        ["Value vs Value", "类型相同且文本相同（字符串必须带引号或原始串）"],
        ["Error vs Error", "消息逐字相同（`error: E_NO_PATH: …`）"],
        ["块数", "实际输出的部分数必须等于期望块数（executeExpand 输出 2 块：SQL + 表）"],
    ], "purple", 12, row_h=28)
    d.save("05-regenerate-loop.svg")


def execute_chain():
    d = Diagram(1260, 560, "executeExpand 与 executeLower：从查询到结果的两条执行链", "executeLower = lower（L3→L2）+ expand（L2→SQL）+ DuckDB；两者都输出“生成的 SQL + 结果表”两块")
    d.pill(20, 90, "executeExpand(sql)", "blue", 14)
    d.box(20, 130, 230, 100, ["Layer 2 查询", "SELECT AGG(sum_sal) …", "FROM scott_model.emp"], "blue", 12, mono=False)
    d.box(320, 130, 260, 100, ["expander.expand(sql, catalog)", "_replace_views → _expand_select", "（内层 SELECT 先展开）", "AGG(m) → 指标表达式"], "purple", 12)
    d.box(650, 130, 250, 100, ["纯 SQL（无度量）", "SELECT SUM(sal) …", "FROM scott.emp"], "white", 12)
    d.cylinder(970, 130, 270, 100, ["DuckDB", "Session.query(expanded)"], "teal", 13)
    d.arrow(250, 180, 320, 180)
    d.arrow(580, 180, 650, 180)
    d.arrow(900, 180, 970, 180)

    d.pill(20, 280, "executeLower(model, json)", "orange", 14)
    d.box(20, 320, 230, 120, ["Layer 3 查询（JSON）", "dimensions: [customers.region]", "metrics: [orders.total_revenue, …]", "filter / order / limit"], "orange", 12)
    d.box(320, 320, 260, 120, ["lowering.lower(model, query)", "解析引用 → 计算组件", "→ 路径 / 分支 / keys UNION", "错误：LoweringError(E_…)"], "purple", 12)
    d.box(650, 320, 250, 120, ["Lowering", ".sql：带 AGG 的 L2 查询", ".model：追加了度量的模型", "（例如 present 标记）"], "white", 12)
    d.box(970, 320, 270, 120, ["expand(lowering.sql, Catalog(", "  {…models, model: lowering.model}))", "→ DuckDB 执行", "异常 → Error 输出"], "teal", 12)
    d.arrow(250, 380, 320, 380)
    d.arrow(580, 380, 650, 380)
    d.arrow(900, 380, 970, 380)
    d.table(20, 470, [300, 920], [
        ["输出块", "内容"],
        ["第 1 块 · 字符串", "executeExpand：展开后的 SQL；executeLower：lowering 产生的 L2 SQL（仍含 AGG，便于审阅）"],
        ["第 2 块 · 表或错误", "执行结果表；或 `error: …`（LoweringError 时只有错误一块，合规用例只要求错误码前缀）"],
    ], "dark", 12, row_h=28)
    d.save("05-execute-chain.svg")


def compliance_map():
    d = Diagram(1260, 720, "compliance/ 合规套件全景", "四类夹具 × 各自的执行器：OST 运行器、表达式语法测试、validate 测试、可移植性评分器")
    d.box(500, 80, 260, 56, ["compliance/", "合规测试的单一来源"], "dark", 14)
    cols = [
        (20, "query/", "blue", ["38 个 .ost（L2 关系查询接口）", "scott/scott_model.ossie.yaml", "a01–a15 单关系基础", "b01–b20 连接 · 扇出 · 鸿沟陷阱", "e01 错误 · dayofweek_iso", "join_without_measures"], "ost 运行器 · executeExpand"),
        (330, "wide_table/", "orange", ["49 个 .ost（L3 宽表接口）", "retail/ 与 stores/ 模型+夹具", "a01–a23 正例（分支/锚点/过滤）", "e01–e26 错误（17 种错误码）", "stores_ambiguous_model", "→ 歧义路径用例"], "ost 运行器 · executeLower"),
        (640, "expressions/", "green", ["valid.txt：必须被接受", "invalid.txt：必须被拒绝", "每行一个表达式", "覆盖聚合/CASE/CAST/窗口", "/FILTER/WITHIN GROUP…", "任何解析器都可复用"], "ANTLR 语法测试 + validate 测试"),
        (950, "portability/", "purple", ["m0–m8 九级阶梯（16 个模型）", "manifest.yaml：变体与结局词表", "grader/grade.py（672 行）", "逐元素 diff → 10 种结局", "test_grade.py：每种结局一测", "转换器往返保真度"], "grader + converters 侧 interop"),
    ]
    for x, title, color, rows, runner in cols:
        d.box(x, 180, 290, 50, [title], color, 15)
        d.box(x, 240, 290, 200, rows, "white", 12, first_bold=True)
        d.box(x, 460, 290, 50, [runner], color, 12, first_bold=False)
        d.arrow(x + 145, 440, x + 145, 460)
        d.path([(630, 136), (630, 158), (x + 145, 158), (x + 145, 180)], color="#6b7385")
    d.table(20, 540, [300, 920], [
        ["夹具", "要回答的问题"],
        ["query/（Layer 2）", "带度量的 SQL 查询在任何连接拓扑下都给出“同一行集上的指标值”吗？扇出、鸿沟陷阱下不重复计数？"],
        ["wide_table/（Layer 3）", "只给“维度+指标+过滤”的宽表请求，降级为 L2 后结果对吗？非法请求给出正确的错误码吗？"],
        ["expressions/", "OSSIE_SQL_2026 表达式语言的语法边界在哪里？"],
        ["portability/", "模型经过某个转换器“导入再导出”后，每个指标/字段还剩多少？丢失是否被诊断？"],
    ], "dark", 12, row_h=30)
    d.save("05-compliance-map.svg")


def portability_ladder():
    d = Diagram(1260, 640, "可移植性阶梯 M0–M8：每一级只多一个难点", "compliance/portability/m*/：用“最先失败的一级”定位转换器的能力边界")
    rungs = [
        ("M0", "基线", "一个 SUM 指标：ANSI / OSSIE_SQL × 限定 / 裸名变体", "gray"),
        ("M1", "标量字段", "字段表达式 amount * 1.1（不含聚合）", "blue"),
        ("M2", "核心聚合", "SUM / COUNT / COUNT DISTINCT / AVG / MIN / MAX", "blue"),
        ("M3", "条件聚合", "SUM(CASE WHEN … THEN x END) 与 FILTER (WHERE …)", "teal"),
        ("M4", "跨数据集", "两数据集 + 关系，模型级指标跨连接", "teal"),
        ("M5", "指标组合", "SUM/NULLIF(COUNT) 内联 或 AGG(ds.m)/AGG(ds.m)", "orange"),
        ("M6", "日期标量", "YEAR / DATE_TRUNC / DATEDIFF(part, start, end)", "orange"),
        ("M7", "窗口排序", "LAG、累计 SUM（ROWS 框）、RANK 默认 NULL 位置", "red"),
        ("M8", "占总比", "x / SUM(x) OVER () 与 OVER (PARTITION BY …)", "red"),
    ]
    base_y = 590
    for i, (code, name, what, color) in enumerate(rungs):
        y = base_y - (i + 1) * 56
        x = 40 + i * 30
        d.box(x, y, 150, 46, [f"{code} · {name}"], color, 14)
        d.box(x + 160, y, 480, 46, [what], "white", 12, first_bold=False, align="start")
    d.arrow(30, 590, 30, 90, "难度", color="#c0392b", label_dx=18)
    d.box(960, 90, 280, 230, ["设计规则", "① 只用可移植方言（sql 字段）", "② 以限定形式为主，", "   bare 形式作变体", "③ conformance 只是地板：", "   validate 通过≠往返无损", "④ 每个变体带 tag /", "   reference_form / role"], "yellow", 13)
    d.box(960, 340, 280, 200, ["用法", "转换器跑完整条阶梯", "grader 给每个元素打结局", "→ “能到第几级”", "→ 哪类构造被改写 / 丢弃", "结果汇总成互操作矩阵"], "green", 13)
    d.save("05-portability-ladder.svg")


def grader_flow():
    d = Diagram(1260, 780, "grade()：逐元素判定可移植性结局", "compliance/portability/grader/grade.py · 元素 = 指标 + 字段表达式；键 = 名称或 dataset.name")
    d.box(20, 90, 260, 70, ["grade(input, output,", "diagnostics, converter)"], "dark", 13)
    d.box(340, 90, 280, 70, ["output 为空 / 非 dict / {}？"], "yellow", 13)
    d.arrow(280, 125, 340, 125)
    d.box(680, 90, 260, 70, ["REJECTED", "（整份文档被拒）"], "red", 13)
    d.arrow(620, 125, 680, 125, "是")
    d.box(340, 200, 280, 70, ["_collect() 两侧元素", "按键配对"], "blue", 13)
    d.arrow(480, 160, 480, 200, "否")

    d.box(20, 320, 280, 70, ["输入有、输出无", "→ dropped"], "gray", 13)
    d.box(340, 320, 280, 70, ["两侧都有", "→ _classify_present"], "blue", 13)
    d.box(660, 320, 280, 70, ["输出有、输入无", "→ added"], "gray", 13)
    d.arrow(420, 270, 160, 320)
    d.arrow(480, 270, 480, 320)
    d.arrow(540, 270, 800, 320)
    d.box(990, 200, 250, 190, ["_repair_by_expression", "把“丢弃+新增”配对：", "新名 == 原表达式，", "或表达式文本相同，", "或规范化语法树等价", "→ REWRITTEN", "（identity not preserved）"], "orange", 12)
    d.path([(160, 390), (160, 410), (1115, 410), (1115, 390)], color="#e67e22", dashed=True)
    d.arrow(940, 355, 990, 330, dashed=True, color="#e67e22")

    d.box(20, 450, 280, 90, ["未被修复的 dropped", "诊断文本提到其名字？", "是 → DROPPED_DIAGNOSED", "否 → DROPPED_SILENT"], "red", 12)
    d.arrow(160, 390, 160, 450)
    d.box(660, 450, 280, 60, ["未被配对的 added → ADDED"], "gray", 12)
    d.arrow(800, 390, 800, 450)

    steps = [
        ("可移植形式文本变了？", "REWRITTEN（树等价 → cosmetic，否则 review）", "orange"),
        ("可移植形式原样返回？", "PORTABLE（返回为 sql → TAG_PRESERVED）", "green"),
        ("原文出现在别的 tag 下？", "RELABELED", "purple"),
        ("还有可移植 tag？", "REWRITTEN", "orange"),
        ("仅剩厂商方言且为占位符？", "PLACEHOLDER（如 BLANK()）", "yellow"),
        ("仅剩厂商方言 / 无表达式", "SURVIVED_VENDOR_ONLY", "teal"),
    ]
    y = 560
    d.arrow(480, 390, 480, y - 4)
    for i, (q, a, c) in enumerate(steps):
        d.box(340, y, 280, 32, [q], "white", 12, first_bold=False, rx=6)
        d.arrow(620, y + 16, 680, y + 16)
        d.box(680, y, 560, 32, [a], c, 12, first_bold=False, rx=6)
        y += 36
    d.note(20, 580, 290, 150, ["_equivalent_tree：", "sqlglot 规范化后比较", "· 列先解析到所属数据集", "· AGG(ds.metric) 同理", "· NULL 位置按方言默认补全", "无 sqlglot → 一律 review"], 12)
    d.save("05-grader-flow.svg")


def session_sandbox():
    d = Diagram(1260, 470, "Session 的沙箱与确定性设置", "测试脚本可能来自 PR：文件访问、外部访问、时区、NULL 排序、超时都被钉死")
    rows = [
        ["设置", "位置", "目的"],
        ["-d 目录作为 root", "Session.__init__ / read_file", "脚本只能读写 root 下的文件；相对路径先查 cwd 再查脚本目录"],
        ["拒绝含 `..` 的路径", "read_file", "防止路径穿越"],
        ["allowed_directories=[root]", "connect()", "DuckDB 自身的文件访问也限制在 root"],
        ["enable_external_access=false", "connect()", "一旦关闭，脚本无法再打开或改目录（DuckDB 保证）"],
        ["file_search_path=脚本目录", "connect()", "SQL 中的相对文件名与 modelFile 规则一致"],
        ["TimeZone='UTC'", "connect()", "时间戳输出与机器时区无关"],
        ["default_null_order", "connect()", "ASC 时 NULL 最后、DESC 时最前 = 规范“NULL 最大”约定"],
        ["timeout（默认 60s）", "query() 定时器", "超时 → 中断 DuckDB → 致命错误，脚本失败"],
        ["脚本外的输出目录", "cli.output_path", "脚本不在 -d 下时输出写入临时目录，不污染仓库"],
    ]
    d.table(20, 80, [260, 260, 700], rows, "teal", 13, row_h=36)
    d.save("05-session-sandbox.svg")
