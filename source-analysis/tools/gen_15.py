"""Diagrams for 15-学习路线与动手实践.md."""

from svgkit import Diagram


def roadmap():
    d = Diagram(1260, 620, "按目标选路线：四条阅读路径", "数字是本系列文档编号；每条路径的终点都是一次“亲手跑通”的实验")
    lanes = [
        ("想理解 Ossie 是什么", "blue", ["00 总览", "01 规范与 L1", "06 本体", "10 第 1 节（为什么要转换器）"], "实验 1 · 2"),
        ("想写 / 审 Ossie 模型", "green", ["01 L1 模型", "04 validate.py", "02 L2 / L3 语义", "05 OST 合规"], "实验 1 · 3 · 4"),
        ("想接入一个 BI / 语义层", "orange", ["10 转换器原型", "12 语义层与 BI", "13 重型转换器", "11 interop"], "实验 5 · 6 · 7"),
        ("想做本体 / 知识图谱", "purple", ["06 本体层", "14 本体族", "03 SDK（DTO）", "02 第 5 节（宽表）"], "实验 8 · 9"),
    ]
    y = 90
    for title, col, steps, lab in lanes:
        d.box(20, y, 220, 100, [title], col, 13)
        x = 270
        for i, s in enumerate(steps):
            d.box(x, y + 20, 190, 60, [s], "white", 12)
            if i:
                d.arrow(x - 30, y + 50, x, y + 50)
            x += 220
        d.arrow(240, y + 50, 270, y + 50)
        d.box(1150, y + 20, 90, 60, [lab], col, 11)
        d.arrow(1130, y + 50, 1150, y + 50)
        y += 125
    d.note(20, 590 - 10, 1220, 26, ["建议所有人先读 00，再挑一条路径；遇到不熟的名词查 00 的术语表。"], 12)
    d.save("15-roadmap.svg")


def env():
    d = Diagram(1260, 540, "环境搭建：三层工具，按需安装", "离线即可跑通绝大多数内容；只有少数“真产品校验”需要账号或服务")
    d.box(20, 90, 390, 230, ["第 1 层：必须", "git（含子模块）", "uv（版本见 python/pyproject.toml）", "Python 3.11–3.14", "", "git clone --recurse-submodules …/ossie-converters", "或：git submodule update --init ossie"], "green", 12)
    d.box(435, 90, 390, 230, ["第 2 层：按转换器", "每个转换器目录：uv sync（独立 .venv）", "Java 21 + Maven：salesforce、polaris", "Java：ossie 的 ANTLR 语法测试 / license", "DuckDB：interop --group execution（可选）", "neverblink-linkml：owl / rdfs / shacl / linkml", "（PyPI 原生 wheel）"], "blue", 12)
    d.box(850, 90, 390, 230, ["第 3 层：真产品（可选，均不进 CI）", "Microsoft engine.py：Fabric 工作区", "Ataccama：OAuth2 服务账号", "Polaris：Iceberg REST 端点 + 凭据", "RelationalAI：[relationalai] extra", "  + Snowflake Native App（需申请）", "Salesforce：手动下载 schema JSON"], "orange", 12)
    d.table(20, 350, [300, 920], [
        ["常见问题", "原因与处理"],
        ["snowflake 测试 1 个失败", "子模块没初始化：git submodule update --init ossie（本文作者实测：初始化后 442 passed）"],
        ["uv 提示 UV_NATIVE_TLS 已弃用", "无害的环境变量告警；输出里过滤掉即可"],
        ["测试在中文 / emoji 上失败", "test_support/cli_encoding.py 在 LC_ALL=C 下跑 CLI：输出必须显式按 UTF-8 写"],
        ["不要提交 .venv 与子模块指针", "子模块指针只在“bump ossie”的专门 PR 里改（CONTRIBUTING）"],
    ], "dark", 12, row_h=34)
    d.save("15-env.svg")


def labs():
    d = Diagram(1260, 740, "十个实验：从读一份模型到跑一次跨工具互操作", "每个实验都在本系列中真实跑过；括号里是对应文档")
    items = [
        ("1", "校验一份模型", "uv run --no-project validation/validate.py examples/tpcds_semantic_model.yaml", "（04）", "blue"),
        ("2", "故意写错再校验", "SUM 写进字段表达式 → [Scope] 错误与修复建议", "（04）", "blue"),
        ("3", "跑查询合规套件", "uv run --project ost ost -d compliance compliance/query/*.ost", "（05）", "green"),
        ("4", "编译宽表查询", "ossie-databricks compile-wide-table-query … --query q.json", "（02 · 12）", "green"),
        ("5", "Snowflake 往返", "snowflake-to-ossie → ossie-to-snowflake；观察 stash 与告警", "（10）", "orange"),
        ("6", "跨辐条", "同一份 Ossie → dbt / Cube / Power BI / ThoughtSpot / Tableau", "（12 · 13）", "orange"),
        ("7", "interop 矩阵", "python -m interop --converters snowflake,dbt,cube", "（11）", "orange"),
        ("8", "本体往返", "retail.yaml → OWL → Ossie；数一数丢了什么", "（14）", "purple"),
        ("9", "三份文档", "nvidia export / import --ontology-output --mapping-output", "（14）", "purple"),
        ("10", "读一个 PyRel 快照", "对照 derived_by 与生成的 m.where(...).define(...)", "（14）", "purple"),
    ]
    y = 84
    for n, t, cmd, ref, col in items:
        d.badge(40, y + 25, n, col)
        d.box(70, y, 230, 50, [t], col, 13)
        d.box(310, y, 820, 50, [cmd], "white", 11, mono=True, first_bold=False, align="start")
        d.text(1190, y + 30, ref, 12, color="#6b7280")
        y += 60
    d.note(20, y + 8, 1220, 740 - y - 22, ["顺序建议：1 → 2 → 5 → 6 → 7 是“最短闭环”：先会写模型，再看一个转换器，再看多个转换器之间的损失。"], 12)
    d.save("15-labs.svg")


def new_converter():
    d = Diagram(1260, 700, "写一个新转换器：从提案到长期维护", "左列是 ossie 仓库里要做的事，右侧是 ossie-converters 仓库里要做的事")
    d.group(20, 80, 300, 560, "ossie（规范仓库）", "blue")
    d.box(40, 120, 260, 110, ["① 登记厂商 token", "extensions/vendors.md", "（大写、按字母序）"], "blue", 12)
    d.box(40, 250, 260, 110, ["② 需要自有方言时", "登记 nonportable_dialects", "如 THOUGHTSPOT（ossie#351）"], "blue", 12)
    d.box(40, 380, 260, 110, ["③ 可选：vendor 校验插件", "validate.py --vendor X", "（entry point）"], "blue", 12)
    d.box(40, 510, 260, 110, ["④ 规范变化时", "converters 的子模块 pin", "随后 bump"], "blue", 12)
    steps = [
        (360, 80, "⑤ 脚手架", ["<name>/pyproject.toml", "apache-ossie = { path = \"../ossie/python\" }", "src/ossie_<name>/  cli.py  tests/", "README：方向、映射表、覆盖矩阵"], "gray"),
        (360, 230, "⑥ 读 Ossie（导出）", ["版本守门：拒绝 semantic_model 包装、未知版本", "方言优先级：自有方言 > sql > ANSI_SQL > OSSIE_SQL_2026", "被取代的条目不当回退", "翻不了：报告，不猜"], "orange"),
        (360, 380, "⑦ 写 Ossie（导入）", ["只有“确定可移植”的形状才写 sql / ANSI_SQL", "其余写自有方言条目 + issue", "带不走的 → nonportable_extensions[VENDOR]", "stash：白名单 + _v + 见证"], "orange"),
        (360, 530, "⑧ 损失报告", ["稳定的 code / kind + severity + remedy", "写到文件或 stderr，不混入输出", "--strict：何时让退出码失败"], "red"),
        (820, 80, "⑨ 测试", ["单元 + 往返 + 夹具快照", "test_support/cli_encoding（LC_ALL=C）", "性质测试（Hypothesis）可选", "离线：网络守卫，假 provider"], "green"),
        (820, 230, "⑩ CI 与“四处同步”", ["labeler.yml · dependabot.yml", "converter-<name>-ci.yml（paths 含 ossie）", "两个 issue 模板的下拉框", "dev/check-issue-templates 检查"], "green"),
        (820, 380, "⑪ interop", ["interop/manifest.yaml 登记命令", "Tier A 验收 → Tier B 成对 → Tier C 原生门", "看 LOSSY / FAIL 的原因"], "teal"),
        (820, 530, "⑫ 长期维护", ["子模块 bump：读 ossie 变更史", "#868 一类的变化：OSSIE_SQL_2026 → 不透明", "覆盖矩阵随实现更新"], "teal"),
    ]
    for x, y, t, rows, col in steps:
        d.box(x, y, 420, 120, [t] + rows, col, 11)
    for a, b in [((570, 200), (570, 230)), ((570, 350), (570, 380)), ((570, 500), (570, 530)), ((1030, 200), (1030, 230)), ((1030, 350), (1030, 380)), ((1030, 500), (1030, 530))]:
        d.arrow(a[0], a[1], b[0], b[1])
    d.path([(780, 590), (800, 590), (800, 140), (820, 140)])
    d.arrow(300, 175, 360, 140, dashed=True)
    d.arrow(300, 305, 360, 290, dashed=True)
    d.note(20, 656, 1220, 30, ["参考实现：snowflake（原型，第 10 篇）· thoughtspot（读序与目录，第 13 篇）· tableau（损失目录）· cube（双向无损 + 签名）"], 12)
    d.save("15-new-converter.svg")


def pitfalls():
    d = Diagram(1260, 640, "十个常见坑（每一个都在源码或实测中出现过）", "左：现象；中：根因；右：在哪里能看到正确做法")
    rows = [
        ["把字段名当列名", "名字是映射叫它的，表达式才是它读的", "ontology expr/sql；snowflake 列限定"],
        ["按位置取“第一个”方言", "落选的厂商方言被当成可移植 SQL", "dbt 曾把 SNOWFLAKE 的 IFF 带进 MetricFlow（第 10 篇）"],
        ["sql 翻不了就退回 ANSI_SQL", "文档标明非权威的条目悄悄生效", "thoughtspot：superseded sibling is not a fallback"],
        ["COUNT(DISTINCT) → DISTINCTCOUNT", "DAX 把空值算作一个值（+1）", "microsoft：DISTINCTCOUNTNOBLANK"],
        ["COUNT 在空表上的结果", "SQL 返回 0，DAX / MetricFlow 改写可能返回 NULL / BLANK", "interop DuckDB 执行核验：DIFFERENT（第 11 篇）"],
        ["窗口指标直接翻译", "BI 的 measure 层多半无法表达二阶聚合", "第 13 篇横向对比：BLANK() / 不写 / 失败"],
        ["stash 无条件还原", "文档被编辑后旧 stash 套到错的对象上", "thoughtspot / tableau 见证；cube expression_signature"],
        ["静默丢弃厂商扩展", "回程无法恢复，且无人知道", "thoughtspot INFO、microsoft unsupported_vendor"],
        ["把 warning 也算失败", "脚本学会忽略退出码", "thoughtspot：只有 ERROR 退出 1；tableau --strict-kinds"],
        ["文件名 / 标识符大小写冲突", "Cube 区分大小写、Ossie 不区分；Snowflake 折大写", "cube 冲突即报错；relationalai warehouse_table"],
    ]
    d.table(20, 84, [300, 470, 450], [["现象", "根因", "正确做法在哪里"]] + rows, "dark", 12, row_h=48)
    d.save("15-pitfalls.svg")


def capstone():
    d = Diagram(1260, 640, "一张图收尾：规范、工具与转换器如何组成一个系统", "上层定义“意思”，中层验证“意思没变”，下层在各工具之间搬运“意思”并报告损失")
    d.group(20, 80, 1220, 170, "ossie：规范与参考实现", "blue")
    for i, (t, r) in enumerate([("L1 语义模型", "数据集 · 字段 · 关系 · 指标"), ("L2 / L3 查询语义", "AGG · 行身份 · 宽表 lowering"), ("L4 本体 + 映射", "概念 · 角色 · derived_by"), ("扩展注册表", "vendors · dialects")]):
        d.box(40 + i * 300, 120, 280, 70, [t, r], "blue", 12)
    d.pill(40, 205, "SDK（ossie.models）", "blue")
    d.pill(240, 205, "validate.py（4.5 千行）", "blue")
    d.pill(470, 205, "OST 运行器 + 合规套件", "blue")
    d.pill(720, 205, "可移植性阶梯 M0–M8", "blue")
    d.group(20, 280, 1220, 120, "验证：意思有没有变？", "green")
    d.box(40, 315, 370, 70, ["Tier A 验收", "每个转换器对规范示例"], "green", 12)
    d.box(445, 315, 370, 70, ["Tier B 成对", "A → Ossie → B：库存比较 + 评级"], "green", 12)
    d.box(850, 315, 370, 70, ["执行核验（DuckDB）", "SAME_ON_TEST_DATA / DIFFERENT"], "green", 12)
    d.group(20, 430, 1220, 190, "ossie-converters：33 个转换器（子模块固定规范版本）", "orange")
    fams = [("语义层", "dbt · cube · omni · lightdash …"), ("BI 重型", "thoughtspot · microsoft · tableau · salesforce"), ("数仓", "snowflake · databricks · bigquery"), ("本体族", "ontology · palantir · relationalai · owl …"), ("目录", "atlan · ataccama · polaris")]
    for i, (t, r) in enumerate(fams):
        d.box(40 + i * 240, 470, 225, 80, [t, r], "orange", 11)
    d.box(40, 565, 1180, 40, ["共同协议：版本守门 · 方言读序 · stash（_v + 见证）· 结构化损失报告 · 不猜"], "white", 12)
    d.arrow(630, 250, 630, 280)
    d.arrow(630, 400, 630, 430)
    d.save("15-capstone.svg")
