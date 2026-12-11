"""Diagrams for 07-ossie-工程化-CI-扩展注册表-治理.md."""

from svgkit import Diagram


def repo_map():
    d = Diagram(1260, 700, "apache/ossie 仓库地图：按“角色”而不是按目录看", "规范（文字） · 机器可读契约（schema） · 参考实现 · 测试与夹具 · 注册表 · 治理文档")
    groups = [
        (20, 80, 400, 250, "① 规范（规范性文字）", "blue", [
            "core-spec/spec.md · spec_layers.md",
            "core-spec/expression_language.md",
            "core-spec/relational_semantics.md（L2）",
            "core-spec/wide_table_semantics.md（L3）",
            "core-spec/extended_metadata.md",
            "ontology/ontology.md（L4 + 映射）",
        ]),
        (440, 80, 380, 250, "② 机器可读契约", "purple", [
            "core-spec/ossie-schema.json",
            "core-spec/spec.yaml（枚举，生成）",
            "ontology/ontology.json",
            "ontology/mapping.json",
            "core-spec/grammar/OssieExpression.g4",
        ]),
        (840, 80, 400, 250, "③ 参考实现", "teal", [
            "python/：SDK apache-ossie（pydantic）",
            "validation/validate.py（PEP 723 脚本）",
            "ost/：OST 运行器 + expander + lowering",
            "compliance/portability/grader/grade.py",
            "scripts/generate-spec-types.py",
            "scripts/audit-spec-changes.py",
        ]),
        (20, 350, 400, 200, "④ 测试与夹具", "green", [
            "validation/tests · test_validate.py",
            "python/tests · ost/tests",
            "core-spec/grammar/tests",
            "compliance/query · wide_table",
            "compliance/expressions · portability",
            "examples/*.yaml（规范示例即测试输入）",
        ]),
        (440, 350, 380, 200, "⑤ 社区注册表（非规范）", "orange", [
            "extensions/nonportable_dialects.md",
            "extensions/vendors.md",
            "extensions/function_mappings.md",
            "extensions/nonportable_extensions.md",
            "extensions/dialects/pyiceberg.md",
            "bi-sql-examples/（Tableau / ThoughtSpot）",
        ]),
        (840, 350, 400, 200, "⑥ 治理与工程", "gray", [
            "CONTRIBUTING.md · ROADMAP.md",
            "docs/spec_changes.md · working_groups.md",
            ".github/workflows（13 个）",
            "Makefile · .pre-commit-config.yaml",
            "dev/check-license（Apache RAT）",
            "LICENSE · NOTICE · DISCLAIMER",
        ]),
    ]
    for x, y, w, h, title, color, rows in groups:
        d.group(x, y, w, h, title, color)
        d.lines(x + w / 2, y + h / 2 + 18, rows, 13, "#2d3340")
    d.note(20, 580, 1220, 90, [
        "依赖方向：① 规范 → ② 契约（schema 必须与规范一致）→ ③ 参考实现（必须与 schema 一致）→ ④ 测试（证明一致）。",
        "⑤ 注册表只做“拼写对齐”，不进入规范；⑥ 治理决定“什么能改、怎么改”。",
        "转换器不在本仓库：CONTRIBUTING 明确“main 仓库不接受新转换器”，转换器去 apache/ossie-converters。",
    ], 13)
    d.save("07-repo-map.svg")


def consistency():
    d = Diagram(1260, 700, "“单一事实来源”的一致性网：每条边都有一个自动检查", "改了其中一处而没改另一处，CI 就会失败")
    nodes = {
        "schema": (500, 280, 260, 70, ["ossie-schema.json", "（核心契约）"], "purple"),
        "spec_yaml": (60, 120, 240, 60, ["spec.yaml 枚举"], "blue"),
        "sdk": (960, 120, 240, 60, ["Python SDK 模型"], "teal"),
        "spec_md": (500, 90, 260, 60, ["spec.md 等规范文字"], "blue"),
        "grammar": (60, 460, 240, 60, ["ANTLR 语法 .g4"], "green"),
        "exprs": (60, 300, 240, 60, ["expressions/ valid/invalid"], "green"),
        "validate": (500, 470, 260, 60, ["validate.py"], "red"),
        "examples": (960, 300, 240, 60, ["examples/*.yaml"], "orange"),
        "ost": (960, 470, 240, 60, ["compliance/ 模型与 .ost"], "orange"),
        "history": (500, 610, 260, 60, ["docs/spec_changes.md"], "gray"),
        "converters": (960, 610, 240, 60, ["ossie-converters（子模块）"], "dark"),
    }
    for _, (x, y, w, h, rows, c) in nodes.items():
        d.box(x, y, w, h, rows, c, 13)

    def c(n, side):
        x, y, w, h, _, _ = nodes[n]
        return {"l": (x, y + h / 2), "r": (x + w, y + h / 2), "t": (x + w / 2, y), "b": (x + w / 2, y + h)}[side]

    def e(a, sa, b, sb, label, dashed=False, dx=0, dy=-6):
        (x1, y1), (x2, y2) = c(a, sa), c(b, sb)
        d.arrow(x1, y1, x2, y2, label, dashed=dashed, both=True, label_dx=dx, label_dy=dy, size=11)

    e("schema", "l", "spec_yaml", "b", "generate-spec-types.py --check", dx=-30)
    e("schema", "r", "sdk", "b", "test_*_mirror_the_schema*", dx=30)
    e("spec_md", "b", "schema", "t", "人工评审 + PR 清单", dx=70)
    e("exprs", "b", "grammar", "t", "test_expression_grammar", dx=90)
    e("exprs", "r", "validate", "t", "test_validate 参数化", dy=-10)
    e("schema", "b", "validate", "t", "jsonschema 校验", dx=60)
    d.arrow(960, 340, 760, 490, "make validate", both=True, size=11, label_dy=-10)
    d.arrow(960, 505, 760, 512, "compliance-validate", both=True, size=11, label_dy=-10)
    e("validate", "b", "history", "t", "audit-spec-changes.py", dx=80)
    e("history", "r", "converters", "l", "子模块 pin bump", dy=-10)
    e("sdk", "b", "examples", "t", "往返测试", dx=40)
    d.note(20, 560, 420, 110, ["说明：", "· 实线双向箭头 = 有自动检查的一致性约束", "· spec.md ↔ schema 目前靠人工评审", "  （PR 模板清单项）", "· converters 通过 git 子模块固定 ossie 版本"], 12)
    d.save("07-consistency.svg")


def ci():
    d = Diagram(1260, 720, "apache/ossie 的 GitHub Actions：按路径触发的质量门", "13 个工作流；第三方 Action 全部按 commit SHA 固定，uv 版本固定为 0.12.19")
    d.table(20, 80, [210, 400, 610], [
        ["工作流", "触发路径（push/PR 到 main）", "做什么"],
        ["Validation CI", "validation/ python/ core-spec/ extensions/ ontology/ …", "validate 单测 + pytest；SDK pytest；scripts 单测；spec-check；校验全部示例"],
        ["Python Models CI", "python/**", "uv sync + pytest（SDK 单测）；Python 3.11–3.14 矩阵"],
        ["ost CI", "ost/ compliance/query/ compliance/wide_table/ python/", "OST 单测；ost tests/scripts；全部合规 .ost（query + wide_table）"],
        ["Grammar CI", "core-spec/grammar/ compliance/expressions/", "下载并校验 ANTLR jar（SHA-256）→ 生成解析器 → valid/invalid"],
        ["Pre-commit CI", "全部", "trailing-whitespace · end-of-file-fixer · debug-statements · ruff check/format"],
        ["License Header Check", "全部 PR", "Apache RAT 0.17：所有源文件必须带 ASF 许可证头"],
        ["PR Title Check", "全部 PR", "标题须为 “Area: Description” 或 “type(scope): description”"],
        ["Dependency Review", "全部 PR", "新依赖的许可证与漏洞审查"],
        ["Auto Label PRs / Issues", "pull_request_target / issues", "按改动路径打 spec / ontology / grammar / validation… 标签"],
        ["Community PR Helper", "pull_request_target", "欢迎首次贡献者"],
        ["Remove Awaiting Response", "评论 / review", "作者回复后摘掉 awaiting-response 标签"],
        ["Stale", "定时", "关闭长期无响应的 issue / PR"],
    ], "dark", 12, row_h=40)
    d.note(20, 620, 1220, 76, ["Python 矩阵 3.11 / 3.12 / 3.13 / 3.14，fail-fast: false：一个版本失败不取消其他版本，便于看清是否只是某个版本的问题。", "permissions: contents: read：工作流默认只读。dependabot 每周更新 github-actions 与 python/ 的 uv 依赖。"], 13)
    d.save("07-ci.svg")


def make_targets():
    d = Diagram(1260, 560, "Makefile：本地复现 CI 的入口", "make check = make test + validate + spec-check + compliance-validate")
    d.box(540, 80, 180, 56, ["make check"], "dark", 15)
    top = [
        (40, "make test", "blue"),
        (360, "make validate", "orange"),
        (680, "make spec-check", "purple"),
        (980, "compliance-validate", "green"),
    ]
    for x, label, color in top:
        d.box(x, 190, 240, 50, [label], color, 14)
        d.arrow(630, 136, x + 120, 190)
    d.box(360, 260, 240, 120, ["校验 12 个规范示例", "核心 schema：tpcds、renamed_fields…", "本体 schema：*.ontology.yaml", "映射 schema：*.mapping.yaml"], "white", 12)
    d.box(680, 260, 240, 120, ["generate-spec-types.py --check", "spec.yaml 枚举 ==", "ossie-schema.json $defs", "（--apply 重新生成）"], "white", 12)
    d.box(980, 260, 240, 120, ["validate.py 校验", "portability/m*/*.ossie.yaml", "query/scott/scott_model", "wide_table/*/*.ossie.yaml"], "white", 12)
    subs = [
        ("test-validation", "validate 单测 + pytest"),
        ("test-python", "SDK pytest"),
        ("test-scripts", "scripts/tests unittest"),
        ("compliance-test", "grader test_grade.py"),
    ]
    y = 260
    for name, what in subs:
        d.box(40, y, 240, 48, [name, what], "white", 12)
        y += 56
    d.arrow(160, 240, 160, 260)
    d.table(360, 410, [380, 480], [
        ["其他目标", "作用"],
        ["test-grammar（需 java）", "ANTLR 语法测试"],
        ["test-ost / compliance-query / compliance-wide-table", "OST 单测与合规脚本"],
        ["license（需 java、curl）/ pre-commit", "RAT 许可证头；全部 pre-commit 钩子"],
    ], "gray", 12, row_h=30)
    d.save("07-make-targets.svg")


def spec_process():
    d = Diagram(1260, 560, "规范变更流程：Apache 式的“懒共识”", "CONTRIBUTING.md · Specification Changes / Decision Making and Voting")
    steps = [
        (20, "① 提案", ["GitHub PR", "动机 · 改动 · 对实现的影响", "PR 模板清单"], "blue"),
        (270, "② [DISCUSS]", ["dev@ossie.apache.org", "注明讨论截止时间（UTC）", "≥ 7 天；实质修改后", "重新给出 ≥72h 的截止"], "purple"),
        (520, "③ [LAZY CONSENSUS]", ["截止时无未解决反对", "提案人在线程回复记录", "→ 普通评审合并", "（≥1 binding +1，无 -1）"], "green"),
        (770, "③′ [VOTE]（必要时）", ["未达成共识，或 PPMC 要求", "≥ 72 小时", "≥ 3 个 binding +1", "且无否决"], "orange"),
        (1020, "④ 记录与扩散", ["docs/spec_changes.md 条目", "（同一 PR 内）", "converters 对应 issue/PR", "子模块 pin bump"], "teal"),
    ]
    for x, title, rows, color in steps:
        d.box(x, 90, 220, 40, [title], color, 14)
        d.box(x, 140, 220, 130, rows, "white", 12, first_bold=False)
    for x in (240, 490, 740, 990):
        d.arrow(x, 110, x + 30, 110)
    d.table(20, 310, [260, 960], [
        ["投票", "规则"],
        ["+1 / 0 / -1", "-1 在代码和规范变更上是否决（veto），必须给出技术理由；只能通过解决该问题来消除"],
        ["代码与其他变更", "懒共识：≥1 binding +1，无否决（Review-Then-Commit）"],
        ["规范变更", "讨论期结束时懒共识；若投票：≥72h、≥3 binding +1、无否决"],
        ["Committer / PPMC 提名", "private 列表，72 小时内无 -1"],
        ["程序性投票", "简单多数，不可否决"],
        ["发布（孵化期）", "dev@ ≥3 binding +1（PPMC）→ general@incubator ≥3 binding +1（IPMC）"],
    ], "dark", 12, row_h=32)
    d.save("07-spec-process.svg")


def registry():
    d = Diagram(1260, 630, "扩展注册表：对齐“拼写”，不进入规范", "extensions/：dialect 与 vendor_name 是自由字符串；注册表让生产者与消费者拼法一致")
    d.box(20, 80, 380, 230, ["nonportable_dialects.md", "ANSI_SQL · BIGQUERY · CLICKHOUSE", "DATABRICKS · DAX · DUCKDB", "HOLISTICS_AQL · MAQL · MDX · OMNI", "POSTGRES · PYICEBERG · REDSHIFT", "SIGMA · SNOWFLAKE · SPARQL", "TABLEAU · THOUGHTSPOT · TRINO …", "（OSSIE_SQL_2026 不在其中：它在 sql 里）"], "blue", 12)
    d.box(440, 80, 380, 230, ["vendors.md（vendor_name）", "ATACCAMA · CARTO · DATABRICKS · DBT", "DRIZZLE_CUBE · ELASTICORE · GASP", "GOODDATA · HEX · HONEYDEW · OMNI", "POWER_BI · PRECISELY · RILL", "SALESFORCE · SEMANTIDO · SIGMA", "SNOWFLAKE · THOUGHTSPOT · WISDOM", "没有跨厂商的共享 token"], "orange", 12)
    d.box(860, 80, 380, 230, ["function_mappings.md", "常用函数在各方言中的写法", "DATEDIFF 等价改写", "（按边界计数的固定语义）", "nonportable_extensions.md", "data 中带引号与不带引号的值", "dialects/pyiceberg.md", "布尔字段的 PyIceberg 谓词"], "teal", 12)
    d.table(20, 340, [300, 920], [
        ["注册表规则", "含义"],
        ["不是规范的一部分", "出现在列表中不代表背书；列表不穷尽；任何字符串都合法"],
        ["精确匹配、区分大小写", "注册规范的大写形式（SNOWFLAKE 而不是 snowflake）"],
        ["按 token 字母序排列", "有测试强制排序"],
        ["多个厂商都需要的元数据", "应进入核心规范（extended_metadata 等），不应放进扩展载荷"],
        ["厂商载荷校验", "validate.py --vendor X → entry point 组 ossie.vendor_validators 中名为 X 的 check(payload, site)"],
    ], "dark", 12, row_h=34)
    d.box(20, 566, 1220, 46, ["结果：核心规范保持中立且小；生态的多样性通过“注册表 + 不透明载荷 + 可插拔校验器”容纳。"], "yellow", 13, first_bold=False)
    d.save("07-registry.svg")


def governance():
    d = Diagram(1260, 560, "ASF 孵化项目的角色与决策权", "CONTRIBUTING.md · Roles and Responsibilities · Becoming a Committer")
    tiers = [
        ("Incubator PMC（IPMC）", "批准孵化期发布的第二轮投票", "dark", 240),
        ("Mentors", "ASF 指派的导师，指导 Apache Way", "purple", 340),
        ("Podling PMC（PPMC）", "binding 投票；提名 committer；发布第一轮投票", "red", 440),
        ("Committers", "写权限；评审并合并 PR（RTC）", "orange", 540),
        ("Contributors", "任何人：issue、PR、讨论、文档、转换器", "green", 640),
    ]
    y = 90
    for name, what, color, w in tiers:
        x = 630 - w / 2
        d.box(x, y, w, 56, [name, what], color, 12)
        y += 66
    d.box(20, 430, 600, 110, ["沟通渠道", "dev@ossie.apache.org：决策与投票（公开记录）", "GitHub Discussions：路线图投票信号（ROADMAP.md 据此整理）", "Slack 工作组：Metric Language · Catalog · Ontology · 金融服务"], "blue", 12)
    d.box(640, 430, 600, 110, ["贡献的边界", "ICLA；AI 辅助贡献由提交者本人负责（ASF Generative Tooling）", "第三方依赖：Category A 允许，B 仅依赖，X 禁止", "复制第三方源码需更新 LICENSE / NOTICE"], "gray", 12)
    d.save("07-governance.svg")
