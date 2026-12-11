"""Diagrams for 11-converters-interop互操作测试框架.md."""

from svgkit import Diagram


def overview():
    d = Diagram(1260, 700, "interop 矩阵：一条命令跑完所有“辐条 × 辐条”", "python -m interop：manifest.yaml → Runner.run() → report.md + results.json + 全部证据")
    d.box(20, 90, 250, 130, ["manifest.yaml（version: 1）", "canonical：TPC-DS、Flights", "converters：33 项登记", "document_regressions：12 个", "regressions：{}（当前为空）", "portability：M0–M8 + modes"], "yellow", 12)
    d.box(20, 250, 250, 110, ["manifest.py", "UniqueLoader：拒绝重复键", "路径必须在仓库内、目录须存在", "命令含 {input} {output}，无 shell"], "white", 12)
    d.arrow(145, 220, 145, 250)
    d.box(330, 90, 260, 270, ["Runner.run()", "", "① prepare：每个转换器一次", "② source：canonical 直接复制；", "    原生夹具先 import + 校验", "③ acceptance（Tier A）", "④ pair（Tier B）", "⑤ binding_regression", "⑥ document_regression", "⑦ portability_case", "    + portability_execution"], "blue", 13)
    d.arrow(270, 160, 330, 160)
    d.arrow(270, 300, 330, 300, dashed=True)
    stages = [
        ("① 准备", "uv sync --locked --no-dev / mvn package", "gray"),
        ("② 源导入", "import → validate.py → inventory", "teal"),
        ("③ Tier A 导出", "每个源 → 每个转换器（含自己）", "blue"),
        ("④ Tier B 回读", "导出物 → 目标转换器 re-import → 比对", "purple"),
        ("Tier C 原生闸门", "--native：如 Cube 编译器（可选）", "orange"),
        ("文档回归", "dialect / portable-sql / keys / sources", "green"),
        ("可移植性评分", "核心 grade.py 逐元素判定", "pink"),
        ("执行检查", "DuckDB 跑 authored vs returned", "red"),
    ]
    y = 90
    for a, b, color in stages:
        d.box(650, y, 300, 40, [a, b], color, 11)
        y += 48
    d.arrow(590, 225, 650, 225)
    d.box(1010, 90, 230, 170, ["输出目录（运行前不得存在）", "interop/.runs/<时间戳>/", "report.md", "results.json", "manifest.yaml 快照", "preparations/ sources/", "cases/ document-regressions/", "portability/"], "dark", 12)
    d.arrow(950, 225, 1010, 190)
    d.box(1010, 290, 230, 90, ["退出码", "0：只报告（默认）", "1：--strict 下的阻断结果", "2：配置 / 夹具 / 报告错误"], "white", 12)
    d.table(20, 470, [220, 1000], [
        ["规模（全量注册）", "含义"],
        ["源 = 2 个 canonical + 各转换器原生夹具", "每个源都先经 ossie/validation/validate.py 校验（schema + 语义检查）"],
        ["Tier A：源 × 全部转换器", "包括“导出到自己”；导出物必须有实际模型成员（空文件、日志、只有 source 的视图都不算）"],
        ["Tier B：原生源 × 其他转换器", "canonical 源不做 Tier B；回读后的文档再校验，并与源做命名结构比对"],
        ["文档回归：12 个夹具 × 指定目标", "3 dialect + 4 keys + 3 sources（README 所说的“十个”）+ 2 portable-sql；按 category 断言"],
        ["可移植性：16 个变体 × 可往返的转换器", "来自主仓库 compliance/portability/manifest.yaml；只报告，从不影响退出码"],
    ], "dark", 12, row_h=34)
    d.save("11-overview.svg")


def case_flow():
    d = Diagram(1260, 640, "一个 Tier A + Tier B 案例的生命周期", "source → acceptance(source, data, converter) → pair(source, before, converter, acceptance)")
    steps = [
        (20, "源文档", "sources/<id>/model.yaml", "teal"),
        (230, "export", "converter.export_command", "blue"),
        (440, "native_content", "按 native_format 数成员", "blue"),
        (650, "re-import", "converter.import_command", "purple"),
        (860, "validate", "pinned validate.py", "purple"),
        (1070, "compare_inventory", "before vs after", "purple"),
    ]
    for x, a, b, color in steps:
        d.box(x, 100, 170, 64, [a, b], color, 12)
    for i in range(len(steps) - 1):
        d.arrow(steps[i][0] + 170, 132, steps[i + 1][0], 132)
    d.pill(230, 72, "Tier A", "blue", 12)
    d.pill(650, 72, "Tier B", "purple", 12)
    outcomes = [
        (230, "FAIL", "命令非 0 退出 / 超时", "red"),
        (230, "LOSSY", "诊断中有 warning/error 级损失", "orange"),
        (440, "EMPTY", "没有文件或没有成员", "gray"),
        (650, "SKIP", "Tier A 不是 OK/LOSSY|或声明了 roundtrip_skip / import_skip", "yellow"),
        (860, "FAIL / EMPTY", "校验错误|或没有字段和指标", "red"),
        (1070, "LOSSY", "removed / added 非空|诊断降级；校验警告", "orange"),
    ]
    used = {}
    for x, g, why, color in outcomes:
        k = used.get(x, 0)
        d.box(x, 200 + k * 76, 170, 64, [g] + why.split("|"), color, 11)
        if k == 0:
            d.arrow(x + 85, 164, x + 85, 200, dashed=True)
        used[x] = k + 1
    d.box(20, 200, 170, 140, ["source 的分级", "canonical：复制后校验", "原生夹具：import 后校验", "导入有降级或校验警告", "→ 源本身记 LOSSY", "源失败 → 下游全部 SKIP"], "white", 11)
    d.table(20, 380, [250, 970], [
        ["compare_inventory 比较的“命名结构”", "细节"],
        ["dataset", "(dataset, 名称, source)：改了物理表名也算变化"],
        ["field / metric", "(field, 数据集, 名称)；模型级指标 (metric, 名称)；数据集级 (metric, 数据集, 名称)"],
        ["primary_key / unique_key", "列名排序后比较：列顺序无关，但拆分复合键会被发现"],
        ["relationship", "(relationship, from, to, a=b …)：列对排序后比较"],
        ["extension", "(extension, 所属对象…, vendor_name, data 的 JSON)：把同一载荷挪到别的对象也算损失"],
        ["明确不比较", "SQL 表达式等价、物理指标绑定、元数据、数据类型、ai_context（写在 unchecked 字段里）"],
    ], "dark", 12, row_h=30)
    d.save("11-case-flow.svg")


def grades():
    d = Diagram(1260, 560, "分级与退出码：为什么“默认只报告”", "runner.exit_code(report, strict)")
    rows = [
        ("OK", "适用的检查都通过，没有检测到降级（≠ 完全语义等价）", "green"),
        ("LOSSY", "诊断或命名结构变化显示有损失；可报告，不自动阻断", "orange"),
        ("EMPTY", "命令成功但没有产出有意义的模型成员", "gray"),
        ("FAIL", "准备、转换、解析或校验失败", "red"),
        ("SKIP", "命名的前置条件或上游结果阻止了执行", "yellow"),
    ]
    y = 90
    for g, why, color in rows:
        d.box(20, y, 120, 44, [g], color, 14)
        d.box(150, y, 470, 44, [why], "white", 12, first_bold=False)
        y += 54
    d.group(660, 80, 580, 280, "exit_code 的决策", "blue")
    d.box(690, 120, 230, 50, ["harness_errors 非空？"], "white", 13)
    d.box(990, 120, 220, 50, ["返回 2"], "red", 14)
    d.arrow(920, 145, 990, 145, "是")
    d.box(690, 200, 230, 50, ["--strict？"], "white", 13)
    d.box(990, 200, 220, 50, ["否 → 返回 0（只报告）"], "green", 12)
    d.arrow(805, 170, 805, 200, "否", label_dx=14)
    d.arrow(920, 225, 990, 225, "否")
    d.box(690, 280, 520, 64, ["是：准备 / 源 / 案例 / 回归中出现 FAIL、EMPTY、", "未声明的 SKIP，或已尝试的原生闸门 FAIL → 返回 1；否则 0"], "orange", 12)
    d.arrow(805, 250, 805, 280, "是", label_dx=14)
    d.table(20, 400, [300, 920], [
        ["“声明的” SKIP（expected_skip: true）", "不阻断 strict：skip / import_skip / roundtrip_skip 写在 manifest 里，依赖它的下游继承标记"],
        ["“未声明的” SKIP", "阻断 strict：缺工具链、缺前置文件、上游失败——这些是环境或回归问题"],
        ["LOSSY 与可移植性评分", "从不改变退出码；它们是证据，供人分析"],
        ["CI 用的是默认模式", "interop-ci 不加 --strict 也不加 continue-on-error：只有框架自身出错才让 job 失败"],
    ], "dark", 12, row_h=34)
    d.save("11-grades.svg")


def real_matrix():
    d = Diagram(1260, 640, "实测：--converters snowflake,dbt,cube 的结果", "2026-12 本地运行；Ossie 子模块 0d83b6dc；case 计数 OK 0 · LOSSY 22 · FAIL 3 · SKIP 1")
    d.text(20, 92, "Tier B 有序矩阵（行 = 源夹具，列 = 经过的转换器）", 14, anchor="start", weight="700")
    cols = ["源夹具", "snowflake", "dbt", "cube"]
    data = [
        ["snowflake--cortex", "—", "LOSSY", "LOSSY"],
        ["dbt--orders", "LOSSY", "—", "LOSSY"],
        ["cube--tpcds", "LOSSY", "SKIP（A 失败）", "—"],
        ["cube--metric-bindings", "LOSSY", "LOSSY", "—"],
    ]
    colors = {"LOSSY": "orange", "—": "gray", "SKIP（A 失败）": "yellow"}
    x0, y0, cw, rh = 20, 110, [190, 130, 130, 130], 40
    xx = x0
    for c, h in enumerate(cols):
        d.box(xx, y0, cw[c], rh, [h], "dark", 12, rx=2, shadow=False)
        xx += cw[c]
    for r, row in enumerate(data):
        xx = x0
        for c, v in enumerate(row):
            color = "white" if c == 0 else colors.get(v, "white")
            d.box(xx, y0 + (r + 1) * rh, cw[c], rh, [v], color, 12, rx=2, shadow=False, first_bold=False)
            xx += cw[c]
    d.box(620, 100, 620, 260, ["三个 FAIL 的真实原因（来自 stderr 证据）", "", "canonical--tpcds → dbt：", "  ValueError: Dataset 'store_sales' has composite primary key", "  ['ss_item_sk', 'ss_ticket_number']; MetricFlow entities cannot", "  represent composite keys losslessly", "", "cube--tpcds → dbt：同上（复合主键）", "", "canonical--flights → cube：", "  Error: Model 'Flights semantic model': 6 datasets but no", "  relationships; name the view's base cube with --base-cube."], "white", 12, align="start")
    d.text(20, 345, "Tier B 的 LOSSY 是什么样（snowflake--cortex → dbt）", 14, anchor="start", weight="700")
    d.box(20, 360, 580, 120, ["inventory_changes", "removed: field orders.AMOUNT / ORDER_DATE / ORDER_ID，primary_key ORDER_ID", "added:   field orders.amount / order_date / order_id / AMOUNT_input，", "         primary_key order_id", "→ 大小写变化 + 新增 AMOUNT_input：名字变了就“保守地记为变化”"], "orange", 12, align="start", mono=False)
    d.box(620, 380, 620, 100, ["诊断（dbt 的 typed warnings）", "TIME_SPINE_LOSS：Ossie 模型不携带 DBT time spine", "AGG_TIME_DIMENSION_LOSS：TOTAL_AMOUNT 没有唯一的聚合时间维度", "→ 被 has_degradation 判为降级"], "orange", 12)
    d.table(20, 510, [260, 140, 140, 140, 140, 140, 140], [
        ["可移植性（指标，28 个）", "portable", "review", "vendor", "dropped", "rejected", "round trips"],
        ["snowflake", "14", "12", "2", "0", "0", "LOSSY 16"],
        ["dbt", "11", "4", "0", "13", "0", "LOSSY 16"],
        ["cube", "28", "0", "0", "0", "0", "LOSSY 16"],
    ], "dark", 12, row_h=28)
    d.save("11-real-matrix.svg")


def regressions():
    d = Diagram(1260, 640, "文档回归：用独立断言锁定“最容易丢”的四类信息", "document_regressions：输入先过校验器与断言 → 导出 → 检查原生内容 → 回读 → 校验 → 再断言")
    cats = [
        ("dialect（3）", "DATABRICKS-only / SNOWFLAKE-only / OSSIE_SQL_2026-only", "每个表达式只有声明的方言；字段、计算表达式、指标都要幸存", "cube databricks dbt omni sigma（OSSIE_SQL_2026-only 另加 thoughtspot）", "blue"),
        ("portable-sql（2）", "只有 sql / sql 与冲突的 OSSIE_SQL_2026 条目", "以权威 sql 为准；模型级指标必须在 SQL 中写明数据集", "bigquery（直接解析 LookML）cube databricks dbt honeydew omni sigma", "green"),
        ("keys（4）", "单键 / 复合主键 / 复合唯一键 / 事实-维度连接键", "主键与唯一键的角色必须完全保留；拆分复合键 = 失败", "cube databricks dbt", "purple"),
        ("sources（3）", "两段 / 三段 / 含点号的带引号标识符", "解析后的标识符各段一致；dbt 的 catalog/schema/alias 逐槽检查", "cube databricks dbt", "orange"),
    ]
    y = 90
    for a, b, c, t, color in cats:
        d.box(20, y, 180, 84, [a], color, 14)
        d.box(210, y, 1030, 84, [b, c, "目标：" + t], "white", 12)
        y += 96
    d.text(20, 488, "实测发现（source-quoted-parts → dbt）：重新拼出来的字符串一样，但槽位切错了", 14, anchor="start", weight="700")
    d.table(20, 500, [420, 230, 570], [
        ["断言路径", "期望", "实际"],
        ["semantic_models.orders.node_relation.database", "analytics.prod", "`analytics  （Error tokenizing '`analytic'）"],
        ["semantic_models.orders.node_relation.schema_name", "sales.area", "prod`  （Error tokenizing 'prod'）"],
        ["semantic_models.orders.node_relation.alias", "Orders", "`sales.area`.`Orders`  （槽位不是一个标识符）"],
    ], "red", 12, row_h=30)
    d.save("11-regressions.svg")


def execution():
    d = Diagram(1260, 640, "可移植性执行检查：在 DuckDB 上比结果，而不是比语法树", "portability_execution.check(input, returned, converter=…, graded=report)")
    flow = [
        ("grade.py 判定", "REWRITTEN 的指标\n（cosmetic 的跳过，除非 --all-rewrites）", "pink"),
        ("构造测试数据", "按 datatype 选值：NULL、全 NULL 组、0、\n重复、负数、小数、字面量邻居、空表", "yellow"),
        ("两边各自执行", "authored 与 returned 各跑一次；\n一边失败 = 不同；两边同失败 = 一致", "blue"),
        ("比较 + 收缩", "|a−b| ≤ 1e-9·max(|a|,|b|,1)；\n不同则贪心删行到最小反例", "purple"),
    ]
    x = 20
    for a, b, color in flow:
        d.box(x, 90, 285, 100, [a] + b.split("\n"), color, 12)
        if x < 900:
            d.arrow(x + 285, 140, x + 310, 140)
        x += 310
    d.box(20, 220, 390, 90, ["SAME_ON_TEST_DATA", "所有测试组与空表结果一致", "是证据，不是证明"], "green", 12)
    d.box(435, 220, 390, 90, ["DIFFERENT", "结果不同，或恰好一边失败", "附最小行集与两边结果"], "red", 12)
    d.box(850, 220, 390, 90, ["NOT_RUN", "无法执行并给出原因", "如厂商方言、跨数据集、窗口函数、改名"], "gray", 12)
    d.box(20, 340, 600, 150, ["DuckDB 连接被锁定（LOCKED）", "enable_external_access = false", "autoinstall / autoload_known_extensions = false", "lock_configuration = true（表达式里改不了配置）", "ieee_floating_point_ops = false + error_on_division_by_zero = false", "→ x / 0 为 NULL：只多加了 NULLIF(…, 0) 的改写判为一致"], "dark", 12)
    d.box(640, 340, 600, 150, ["实测抓到的真实差异（M5.metric_ref → dbt）", "authored：order_count = COUNT(sales.order_id)", "returned：SUM(CASE WHEN sales.order_id IS NOT NULL THEN 1 ELSE 0 END)", "→ DIFFERENT：authored gives 0, returned gives NULL on an empty table", "语法树比较只能标“review”；执行检查给出了最小反例：0 行"], "red", 12)
    d.note(20, 520, 1220, 90, ["范围限制（README 原文要点）：单数据集上的模型级/数据集级指标；sql 形式或 ANSI_SQL / OSSIE_SQL_2026 条目；", "不覆盖：字段改写、跨数据集或引用其他指标的指标、窗口函数、DateTimeTz / Opaque、仅大小写不同的字段名。", "结果是 DuckDB 的，不代表每个数仓；与评分一样从不改变退出码。"], 12)
    d.save("11-execution.svg")


def isolation():
    d = Diagram(1260, 520, "为什么要这么“偏执”：子进程隔离与证据保全", "execution.run_command + Runner.__init__ 的设计取舍")
    items = [
        ("每个转换器用自己的环境", "cwd = 转换器目录；uv run --no-sync；\n去掉 VIRTUAL_ENV、UV_PROJECT_ENVIRONMENT", "防止 harness 的虚拟环境“串”进转换器", "blue"),
        ("PYTHONSAFEPATH=1", "适配器以脚本运行在 interop/ 下", "防止 checks.py / report.py 等模块名\n遮蔽转换器的依赖", "purple"),
        ("独立进程组 + 超时", "start_new_session；超时 killpg(SIGKILL)", "uv / Maven 的子进程一起被杀掉，不留孤儿", "red"),
        ("日志直接写文件", "stdout.txt / stderr.txt", "不在内存里缓冲无限输出；每步都有证据", "teal"),
        ("输出目录必须不存在", "--output 已存在 → 报错", "旧输出不能造成“假通过”，也不会覆盖证据", "orange"),
        ("记录源码状态", "commit id + dirty 标记（仓库与子模块）", "报告可追溯到确切的代码版本", "green"),
    ]
    y = 90
    for a, b, c, color in items:
        d.box(20, y, 300, 60, [a], color, 13)
        d.box(330, y, 440, 60, b.split("\n"), "white", 12, first_bold=False)
        d.box(780, y, 460, 60, c.split("\n"), "gray", 12, first_bold=False)
        y += 70
    d.save("11-isolation.svg")
