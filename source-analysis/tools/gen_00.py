"""Diagrams for 00-总览与导读.md."""

import math

from svgkit import Diagram


def hub_vs_mesh():
    d = Diagram(1120, 600, "点对点 vs 星型：为什么需要 Ossie", "同样 6 个工具，转换器数量从 N×(N−1)=30 降到 2N=12")
    tools = ["dbt", "Tableau", "Power BI", "Snowflake", "Looker", "AI Agent"]
    colors = ["orange", "blue", "yellow", "teal", "purple", "pink"]

    # left: mesh
    d.group(20, 90, 520, 470, "没有 Ossie：两两之间写适配器", "red")
    cx, cy, r = 280, 320, 160
    pts = []
    for i in range(6):
        a = -math.pi / 2 + i * 2 * math.pi / 6
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    for i in range(6):
        for j in range(i + 1, 6):
            (x1, y1), (x2, y2) = pts[i], pts[j]
            d.arrow(x1, y1, x2, y2, color="#d64545", width=1.4, both=True, head=True)
    for (x, y), t, c in zip(pts, tools, colors):
        d.box(x - 52, y - 20, 104, 40, [t], c, size=14)
    d.text(280, 530, "15 对 × 2 个方向 = 30 个转换器；加入第 7 个工具要再写 12 个", 13, "#7a1d1d")

    # right: hub
    d.group(580, 90, 520, 470, "有 Ossie：每家只写 import + export", "green")
    cx, cy, r = 840, 320, 170
    pts = []
    for i in range(6):
        a = -math.pi / 2 + i * 2 * math.pi / 6
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    for (x, y) in pts:
        dx, dy = cx - x, cy - y
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        d.arrow(x + ux * 30, y + uy * 30, cx - ux * 62, cy - uy * 62, color="#2f9e5b", both=True, width=2)
    d.circle(cx, cy, 60, ["Ossie", "语义模型"], "green", 16)
    for (x, y), t, c in zip(pts, tools, colors):
        d.box(x - 52, y - 20, 104, 40, [t], c, size=14)
    d.text(840, 530, "6 × 2 = 12 个转换器；加入第 7 个工具只写 2 个", 13, "#145a32")
    d.save("00-hub-vs-mesh.svg")


def four_problems():
    d = Diagram(1120, 330, "语义层碎片化带来的四个问题", "docs/index.md 中列出的四个问题与 Ossie 的对应答案")
    items = [
        ("指标漂移", "Metric Drift", "同一 KPI 在各工具里公式不同", "可移植表达式 + 查询语义", "red"),
        ("手工翻译", "Manual Translation", "迁移时逐个手写 DAX/LookML", "标准交换格式 + 转换器", "orange"),
        ("AI 幻觉", "AI Hallucination", "Agent 拿到冲突/残缺的定义", "ai_context + 统一定义", "purple"),
        ("集成债", "Integration Debt", "N×(N−1) 个点对点适配器", "星型：2N 个转换器", "blue"),
    ]
    x = 30
    for zh, en, prob, ans, c in items:
        d.box(x, 100, 245, 90, [zh, en, prob], c, size=13)
        d.arrow(x + 122, 192, x + 122, 228, color="#4a5568")
        d.box(x + 10, 232, 225, 60, ["Ossie 的答案", ans], "green", size=13)
        x += 268
    d.save("00-four-problems.svg")


def two_repos():
    d = Diagram(1240, 700, "两个仓库的分工与依赖", "ossie：规范与公共基础设施；ossie-converters：各厂商的参考转换器与互操作测试")
    # ossie repo
    d.group(20, 90, 560, 590, "susan-si/ossie（规范 + 公共基础）", "blue", 16)
    d.box(45, 130, 250, 110, ["core-spec/", "spec.md · expression_language.md", "relational / wide_table 语义", "ossie-schema.json · grammar/"], "blue", 12)
    d.box(310, 130, 245, 110, ["ontology/", "ontology.md", "ontology.json", "mapping.json"], "purple", 12)
    d.box(45, 260, 250, 80, ["python/  (apache-ossie)", "Pydantic v2 模型 SDK"], "teal", 12)
    d.box(310, 260, 245, 80, ["validation/validate.py", "Schema + 语义 + 可移植性报告"], "red", 12)
    d.box(45, 360, 250, 90, ["ost/  (Ossie SQL Test)", "DuckDB 运行器", "expander(L2) · lowering(L3)"], "orange", 12)
    d.box(310, 360, 245, 90, ["compliance/", "expressions · query(38) ·", "wide_table(49) · portability M0–M8"], "yellow", 12)
    d.box(45, 470, 250, 70, ["examples/", "tpcds · flights · people · sap …"], "gray", 12)
    d.box(310, 470, 245, 70, ["extensions/", "厂商/方言注册表 · 函数映射"], "gray", 12)
    d.box(45, 560, 510, 90, ["工程化：Makefile · 13 个 GitHub Actions 工作流", "scripts/generate-spec-types.py · pre-commit · license-check", "docs/ · ROADMAP.md · CONTRIBUTING.md（不接收新转换器）"], "white", 12)
    d.arrow(170, 240, 170, 258, color="#3b7dd8")
    d.arrow(295, 300, 308, 300, color="#3b7dd8")
    d.arrow(170, 340, 170, 358, color="#3b7dd8")
    d.arrow(295, 405, 308, 405, color="#3b7dd8")

    # converters repo
    d.group(660, 90, 560, 590, "susan-si/ossie-converters（参考转换器）", "green", 16)
    d.box(685, 130, 510, 60, ["ossie/  ← git submodule（固定 commit 0d83b6dc）"], "gray", 13, dashed=True)
    d.box(685, 210, 510, 200, [], "green", 12)
    d.text(940, 236, "40+ 个转换器目录（每个独立构建 / 独立 CI）", 14, "#145a32", weight="700")
    names = ["cube", "dbt", "snowflake", "databricks", "thoughtspot", "microsoft", "tableau",
             "salesforce(Java)", "polaris(Java)", "lightdash", "omni", "sigma", "gooddata", "honeydew",
             "holistics", "atlan", "ataccama", "linkml/owl/shacl", "ontology", "relationalai", "nvidia", "…"]
    x, y = 700, 256
    for n in names:
        w = d.pill(x, y, n, "white", 12)
        x += w + 8
        if x > 1120:
            x, y = 700, y + 32
    d.box(685, 430, 245, 110, ["interop/", "两两组合互操作矩阵", "OK / LOSSY / EMPTY / FAIL / SKIP"], "orange", 12)
    d.box(950, 430, 245, 110, ["44 个 workflow", "converter-<name>-ci.yml", "Python 3.11–3.14 矩阵"], "blue", 12)
    d.box(685, 560, 510, 90, ["test_support/cli_encoding.py：非 UTF-8 locale 测试", "每个转换器：import(厂商→Ossie) + export(Ossie→厂商)", "私有信息写入 nonportable_extensions（stash 协议）"], "white", 12)

    # cross arrows
    d.path([(685, 160), (620, 160), (620, 185), (580, 185)], "固定版本引用", "#555", dashed=True, label_at=(620, 150))
    d.path([(685, 330), (610, 330), (610, 300), (582, 300)], "import ossie SDK", "#1f9a9a", label_at=(625, 345))
    d.path([(685, 470), (600, 470), (600, 320), (582, 320)], "调用 validate.py", "#d64545", label_at=(625, 485))
    d.path([(685, 510), (595, 510), (595, 420), (582, 420)], "grader / 夹具", "#c9a400", label_at=(625, 525))
    d.save("00-two-repos.svg")


def four_layers():
    d = Diagram(1240, 660, "Ossie 四层规范架构", "每层可独立实现与合规；上层建立在下层之上")
    layers = [
        ("L4 本体层 Ontology", ["ontology/ontology.md", "ontology/mapping.json"],
         ["Concept（EntityType / ValueType）· 关系（角色 / 多重性）", "独立映射文档把概念映射到 L1 语义模型"], "OWL · LinkML · SHACL · RelationalAI · NVIDIA", "purple"),
        ("L3 宽表查询 Wide Table", ["core-spec/", "wide_table_semantics.md"],
         ["{dimensions, metrics, filter} → 路径 → 组件 → 分支 → 合并键", "定义为一个等价的 L2 查询（lowering）· 17 个有序错误码"], "AI Agent · Cube · Databricks 编译器", "orange"),
        ("L2 关系查询 Relational", ["core-spec/", "relational_semantics.md"],
         ["T measure 类型 · METRIC() 定义 · AGG() 求值 · 行身份", "保证 G1 切片切块 · G2 不重复计数 · 闭包"], "Snowflake · Databricks · DuckDB 参考实现", "teal"),
        ("L1 模型定义 Model", ["core-spec/spec.md", "expression_language.md · schema"],
         ["datasets · fields · relationships · metrics · 扩展", "OSSIE_SQL_2026 可移植表达式（ANSI SQL:2003 + FILTER）"], "全部转换器 · 数据目录 · validate.py", "blue"),
    ]
    y = 95
    for i, (name, files, content, impl, c) in enumerate(layers):
        d.box(30, y, 270, 100, [name] + files, c, 13)
        d.box(320, y, 580, 100, content, c, 13, shadow=False, first_bold=False)
        d.box(920, y, 290, 100, ["典型实现者", impl], "white", 12)
        if i < 3:
            d.arrow(165, y + 122, 165, y + 102, color="#4a5568")
            d.text(180, y + 118, ["映射到 L1", "降级为 L2", "数据集即 measure relation"][i], 11, "#5b6475", "start")
        y += 125
    d.note(320, 600, 580, 34, ["注意：L3 宽表不是 L2 的 measure relation —— 返回的组随所选指标变化，不满足闭包"], 12)
    d.save("00-four-layers.svg")


def end_to_end():
    d = Diagram(1300, 600, "端到端工作流：从厂商 A 到厂商 B，再到可信的查询结果", None)
    y = 90
    d.box(20, y, 160, 80, ["厂商 A", "原生模型", "(LookML / TMDL…)"], "orange", 12)
    d.box(220, y, 170, 80, ["转换器 A", "import", "厂商 → Ossie"], "green", 12)
    d.box(430, y, 190, 80, ["Ossie 文档", "YAML / JSON", "+ nonportable_extensions"], "blue", 12)
    d.box(660, y, 180, 80, ["validate.py", "schema → 语义 →", "本体 → 厂商校验"], "red", 12)
    d.box(880, y, 170, 80, ["转换器 B", "export", "Ossie → 厂商"], "green", 12)
    d.box(1090, y, 180, 80, ["厂商 B", "原生模型", "(Cube / Snowflake…)"], "teal", 12)
    for x1, x2 in [(180, 220), (390, 430), (620, 660), (840, 880), (1050, 1090)]:
        d.arrow(x1, y + 40, x2, y + 40)
    d.curve(965, 170, 700, 260, 525, 172, "round trip：从 A 的扩展区恢复私有属性", "#7b4fc9", dashed=True)

    # interop
    d.group(20, 290, 600, 280, "ossie-converters/interop：持续验收", "orange")
    d.box(40, 330, 260, 70, ["manifest.yaml", "每个转换器的命令与夹具"], "white", 12)
    d.box(330, 330, 270, 70, ["Runner", "prepare → validate → pair"], "orange", 12)
    d.box(40, 420, 260, 70, ["契约检查 contracts", "方言 / 可移植 SQL / 键 / 源"], "white", 12)
    d.box(330, 420, 270, 70, ["portability grader", "M0–M8 + DuckDB 执行比对"], "yellow", 12)
    d.box(40, 505, 560, 50, ["结果：OK · LOSSY · EMPTY · FAIL · SKIP  → CI 汇总"], "gray", 12)
    d.arrow(300, 365, 330, 365)
    d.arrow(465, 400, 465, 420)
    d.arrow(330, 455, 300, 455)

    # query side
    d.group(660, 290, 620, 280, "查询侧：同一模型、同一数字", "teal")
    d.box(680, 330, 180, 70, ["BI 工具", "L2：SQL + AGG()"], "blue", 12)
    d.box(680, 420, 180, 70, ["AI Agent", "L3：JSON 宽表查询"], "pink", 12)
    d.box(900, 370, 170, 80, ["合规引擎", "G1 · G2 · S1–S6"], "teal", 12)
    d.cylinder(1110, 360, 150, 100, ["数据仓库", "Snowflake / DuckDB…"], "gray", 12)
    d.box(680, 505, 580, 50, ["ossie/ost + compliance：参考实现与 87 个查询合规用例，给出可比对的“正确答案”"], "yellow", 12)
    d.arrow(860, 365, 900, 395)
    d.arrow(860, 455, 900, 425)
    d.arrow(1070, 410, 1110, 410)
    d.path([(525, 170), (525, 250), (985, 250), (985, 368)], "模型被部署到引擎", "#1f9a9a", label_at=(760, 244))
    d.save("00-end-to-end.svg")


if __name__ == "__main__":
    hub_vs_mesh()
    four_problems()
    two_repos()
    four_layers()
    end_to_end()
