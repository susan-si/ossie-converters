"""Diagrams for 01-ossie-规范体系与核心数据模型.md."""

from svgkit import Diagram


def document_structure():
    d = Diagram(1260, 760, "一份 Ossie 文档的对象结构", "一个文档 = 一个语义模型；红色星号为必填")
    # root
    d.box(20, 100, 250, 270, ["SemanticModel（根）", "version* = 0.3.0.dev0", "name*", "description", "ai_context", "datasets*  [1..n]", "relationships  [0..n]", "metrics  [0..n] 模型级", "nonportable_extensions"], "dark", 13, align="start")
    # dataset
    d.box(330, 100, 270, 250, ["Dataset", "name*", "source*（表/视图/查询）", "primary_key（字段名，各一次）", "unique_keys（二维数组）", "description · ai_context", "fields  [0..n]", "metrics  [0..n] 数据集级", "nonportable_extensions"], "blue", 13, align="start")
    # field
    d.box(660, 100, 280, 270, ["Field", "name*", "expression*", "dimension { is_time }", "label · display_name", "description", "datatype（10 种）", "ai_context", "extended_metadata", "nonportable_extensions"], "green", 13, align="start")
    # expression
    d.box(1000, 100, 240, 150, ["Expression", "sql（OSSIE_SQL_2026，可移植）", "nonportable_dialects[]", "  { dialect, expression }", "二者至少其一"], "orange", 13, align="start")
    d.box(1000, 280, 240, 120, ["extended_metadata", "group_labels · hidden", "default_aggregation（字段）", "default_time_granularity", "desired_direction（指标）"], "yellow", 12, align="start")
    # metric
    d.box(660, 420, 280, 190, ["Metric", "name*", "expression*（聚合）", "display_name · description", "datatype", "ai_context", "extended_metadata", "nonportable_extensions"], "purple", 13, align="start")
    # relationship
    d.box(20, 430, 250, 200, ["Relationship", "name*", "from*  /  to*（数据集名）", "from_columns*（字段名）", "to_columns*（等长、按位对应）", "cardinality", "  ManyToOne(默认)/OneToMany/OneToOne", "ai_context · extensions"], "teal", 12, align="start")
    # extension
    d.box(330, 430, 270, 120, ["NonportableExtension", "vendor_name*（自由字符串）", "data*：任意 JSON 对象（可 {}）", "内部 null 保留；不认识也要保留"], "red", 12, align="start")
    d.box(330, 575, 270, 110, ["ai_context", "字符串，或对象：", "instructions · synonyms · examples", "+ 任意额外键（null 也保留）"], "pink", 12, align="start")

    d.arrow(270, 200, 330, 200, "datasets[]")
    d.arrow(600, 200, 660, 200, "fields[]")
    d.arrow(940, 160, 1000, 160, "expression")
    d.arrow(940, 330, 1000, 330, "")
    d.path([(600, 320), (630, 320), (630, 470), (660, 470)], "metrics[]", label_at=(630, 405))
    d.path([(150, 370), (150, 430)], "relationships[]", label_at=(150, 404))
    d.path([(270, 330), (300, 330), (300, 690), (800, 690), (800, 610)], "metrics[]（模型级）", label_at=(560, 684))
    d.path([(940, 520), (1120, 520), (1120, 400)], "expression", label_at=(1030, 514))
    d.note(990, 600, 250, 120, ["设计要点", "· 字段 = 数据集的公共接口", "· 键/关系/指标只引用字段名", "· 只有顶层 sql 是可移植形式", "· 不支持 bundle / 跨模型引用"], 12)
    d.save("01-document-structure.svg")


def name_resolution():
    d = Diagram(1240, 640, "三级名字解析：源列 → 字段 → 指标", "字段是数据集的公共接口；除数据集自己的字段和数据集级指标外，没有东西能穿透到源列")
    # source columns layer
    d.group(20, 470, 1200, 140, "① 源列（source 中的列，文档不声明）", "gray")
    for i, c in enumerate(["o_orderkey", "o_custkey", "o_totalprice", "total_cents", "total_revenue（measure 列）"]):
        d.box(50 + i * 230, 520, 210 if i < 4 else 230, 50, [c], "white" if i < 4 else "orange", 13, mono=True, first_bold=False)
    # fields layer
    d.group(20, 290, 1200, 150, "② 数据集字段 fields（公共接口）", "blue")
    fields = [("order_id", "sql: o_orderkey"), ("customer_id", "sql: o_custkey"), ("total_amount", "sql: o_totalprice"), ("total_usd", "sql: total_cents / 100.0")]
    for i, (n, e) in enumerate(fields):
        d.box(50 + i * 230, 335, 210, 70, [n, e], "blue", 13)
        d.arrow(155 + i * 230, 518, 155 + i * 230, 407, color="#8a94a6")
    # metrics layer
    d.group(20, 90, 760, 170, "③ 指标 metrics", "purple")
    d.box(40, 130, 350, 110, ["数据集级 orders.metrics", "SUM(total_usd)            ← 单段字段名", "SUM(source.o_totalprice)  ← source.列", "AGG(source.total_revenue) ← 源 measure"], "purple", 12, align="start", mono=True)
    d.box(410, 130, 350, 110, ["模型级 metrics", "SUM(orders.total_usd)     ← dataset.field", "AGG(orders.total_net)     ← dataset.metric", "不能引用源列"], "pink", 12, align="start", mono=True)
    # keys & relationships
    d.box(820, 100, 400, 70, ["primary_key / unique_keys", "→ 同数据集的字段：[order_id]"], "teal", 13)
    d.box(820, 190, 400, 70, ["relationships.from_columns / to_columns", "→ from / to 数据集的字段：[customer_id]"], "teal", 13)
    d.arrow(215, 242, 215, 333, "字段", color="#7b4fc9")
    d.arrow(585, 242, 585, 333, "dataset.field", color="#c64b8c")
    d.path([(60, 242), (30, 242), (30, 455), (1110, 455), (1110, 518)], "source.column / AGG(source.measure)：仅数据集级指标可达", "#e08a1e", dashed=True, label_at=(650, 461))
    d.box(970, 335, 230, 70, ["键与关系只看字段", "[order_id] · [customer_id]"], "teal", 12, dashed=True)
    d.arrow(1085, 262, 1085, 333, "引用字段名", color="#1f9a9a")
    d.save("01-name-resolution.svg")


def metric_scoping():
    d = Diagram(1240, 620, "指标作用域：数据集级 vs 模型级（9 条规则的直观版）", None)
    d.group(20, 70, 590, 530, "数据集级 datasets[].metrics（在 orders 上）", "blue")
    d.group(630, 70, 590, 530, "模型级 metrics（模型根）", "purple")
    ok = [("SUM(net_amount)", "规则1：本数据集字段，单段名"),
          ("SUM(source.quantity)", "规则2：源列须 source. 限定（大小写不敏感）"),
          ("AGG(source.total_revenue) / COUNT(DISTINCT order_id)", "规则7/8：source 是 measure relation 时"),
          ("COUNT(*) FILTER (WHERE status = 'done')", "FILTER 只读同一数据集")]
    bad = [("SUM(net_amount) / COUNT(DISTINCT customers.id)", "✗ 规则1：跨数据集 → 应放到模型级"),
           ("SUM(o_totalprice)", "✗ 规则2：未限定名必须是字段"),
           ("SUM(source.total_revenue)", "✗ 规则7：measure 只能被 AGG 求值"),
           ("AGG(net_amount) / AGG(other_metric)", "✗ 规则7：AGG 只接受 source.measure")]
    y = 110
    for e, why in ok:
        d.box(40, y, 550, 52, [e, why], "green", 12, align="start", mono=False)
        y += 60
    for e, why in bad:
        d.box(40, y, 550, 52, [e, why], "red", 12, align="start")
        y += 60
    ok2 = [("SUM(orders.total_usd)", "规则5：dataset.field 必须限定"),
           ("AGG(orders.total_revenue) / COUNT(DISTINCT customers.id)", "规则6：AGG(dataset.metric) 复用数据集级指标"),
           ("SUM(orders.amount) FILTER (WHERE orders.status='done')", "FILTER 读取与参数相同的数据集"),
           ("引用名：net_per_customer", "外部引用模型级指标只用指标名")]
    bad2 = [("SUM(total_usd)", "✗ 规则5：即使唯一也必须限定"),
            ("orders.total_revenue * 2", "✗ 规则6：裸引用指标"),
            ("AGG(orders.total_revenue) FILTER (WHERE …)", "✗ 规则6：AGG 不能带 FILTER"),
            ("SUM(orders.o_totalprice)", "✗ 规则5：不能引用源列")]
    y = 110
    for e, why in ok2:
        d.box(650, y, 550, 52, [e, why], "green", 12, align="start")
        y += 60
    for e, why in bad2:
        d.box(650, y, 550, 52, [e, why], "red", 12, align="start")
        y += 60
    d.save("01-metric-scoping.svg")


def dialects():
    d = Diagram(1240, 520, "表达式对象与方言选择", "只有顶层 sql 是可移植的；nonportable_dialects 对 Ossie 不透明，但必须保留")
    d.box(20, 110, 360, 200, ["expression:", "  sql: DATE_TRUNC('month', d)", "  nonportable_dialects:", "    - dialect: SNOWFLAKE", "      expression: DATE_TRUNC('month', d)", "    - dialect: BIGQUERY", "      expression: DATE_TRUNC(d, MONTH)"], "white", 13, align="start", mono=True, first_bold=False)
    d.box(440, 100, 330, 90, ["顶层 sql", "OSSIE_SQL_2026 · 所有合规实现必须理解", "portability_report：OSSIE_SQL_2026"], "green", 13)
    d.box(440, 220, 330, 90, ["nonportable_dialects[]", "dialect 为自由字符串 · 实现可忽略", "必须保留；不能顶替顶层 sql"], "orange", 13)
    d.arrow(380, 160, 440, 145)
    d.arrow(380, 240, 440, 265)
    # precedence ladder
    d.group(820, 80, 400, 410, "例：Snowflake 导出时的确定性优先级", "teal", 14)
    steps = ["① SNOWFLAKE 方言条目（原样使用）", "② 顶层 sql（OSSIE_SQL_2026）", "③ ANSI_SQL 方言条目", "④ OSSIE_SQL_2026 方言条目（旧文档）", "⑤ BIGQUERY 条目 → 翻译后使用", "⑥ 都没有 → 报告问题，不静默猜测"]
    y = 120
    for i, s in enumerate(steps):
        d.box(840, y, 360, 46, [s], "teal" if i < 5 else "red", 13, first_bold=False)
        if i < 5:
            d.arrow(1020, y + 46, 1020, y + 58, color="#1f9a9a")
        y += 58
    d.note(20, 350, 750, 130, ["规范要求（expression_language.md · Dialect Extensions）", "· 同一表达式有多个方言时，实现必须“确定性地”选择一个", "· 0.3.0 破坏性变更：dialects → nonportable_dialects；OSSIE_SQL_2026 条目变为不透明", "· 字段表达式只能是标量；指标表达式是聚合；都不能含 SELECT/JOIN/子查询", "· 未知方言默认透传（pass through），由消费者决定是否使用"], 13)
    d.save("01-dialects.svg")


def stash():
    d = Diagram(1240, 500, "nonportable_extensions：可移植 + 私有信息不丢（stash 协议）", None)
    d.box(20, 90, 230, 130, ["厂商 A 原生模型", "可移植部分：表/列/度量", "私有部分 X：", "格式串、文件夹、", "安全策略…"], "orange", 13)
    d.box(320, 90, 200, 130, ["转换器 A", "import"], "green", 14)
    d.box(590, 70, 330, 170, ["Ossie 文档", "datasets / fields / metrics ← 可移植部分", "nonportable_extensions:", "  - vendor_name: A", "    data: { _v: 1, X: … }"], "blue", 13, align="start")
    d.box(990, 90, 230, 130, ["转换器 B", "export", "只用核心字段；", "不认识 A 的 data → 忽略", "但不删除"], "green", 13)
    d.arrow(250, 155, 320, 155)
    d.arrow(520, 155, 590, 155)
    d.arrow(920, 155, 990, 155)
    d.curve(755, 240, 560, 360, 420, 222, "export 回 A：从 data 恢复 X → 无损往返", "#7b4fc9")
    d.table(20, 340, [170, 520, 470], [
        ["铁律", "内容", "转换器中的体现"],
        ["1 核心不依赖扩展", "schema / 合规测试在忽略扩展区时定义可移植行为", "转换器只能把扩展当作“恢复提示”"],
        ["2 扩展行为不可移植", "只经由扩展定义的行为不得宣传为可移植", "portability grader 记为 SURVIVED_VENDOR_ONLY"],
        ["3 优先用核心构造", "能用核心表达就不要放进扩展", "Snowflake / ThoughtSpot 等只 stash 无法映射的属性"],
        ["JSON 可表示", "data 中日期/时间戳/NaN 为错误；YAML 要防御性加引号", "SDK 的 _invalid_below 在读取时拦截"],
    ], "purple", 12, row_h=28)
    d.save("01-stash.svg")


def pinned_semantics():
    d = Diagram(1240, 330, "OSSIE_SQL_2026 被“钉死”的跨引擎语义", "同一指标在不同引擎算出不同数字 → 规范固定语义，并给出等价改写")
    d.table(20, 90, [170, 380, 300, 350], [
        ["项目", "Ossie 规定", "示例", "引擎默认不同时"],
        ["DATEDIFF(part,s,e)", "计数跨越的 part 边界（截断后差）", "month, 12-31 → 01-01 = 1", "生成等价表达式"],
        ["ROUND(x, d)", "四舍五入远离零", "ROUND(2.5,0)=3, ROUND(-2.5,0)=-3", "SIGN·FLOOR·CASE 改写"],
        ["/ 除法", "真除法，保留小数", "5 / 2 = 2.5", "CAST(x AS DECIMAL) / y"],
        ["DAYOFWEEK", "ISO 8601：周一=1 … 周日=7", "EXTRACT(DAYOFWEEK …)", "等价映射"],
        ["ORDER BY 中 NULL", "视为最大：ASC 末尾，DESC 开头", "ROW_NUMBER() OVER (ORDER BY x)", "插入 CASE WHEN x IS NULL 排序键"],
        ["FILTER (WHERE …)", "作用于聚合输入，不删除组", "SUM(a) FILTER (WHERE s='ok')", "改写为 CASE（不加 ELSE）"],
        ["无法等价表达", "必须报错", "如 RANGE 帧不能加排序键", "不得静默给出不同结果"],
    ], "orange", 12, row_h=28, highlight={7: "red"})
    d.save("01-pinned-semantics.svg")


if __name__ == "__main__":
    document_structure()
    name_resolution()
    metric_scoping()
    dialects()
    stash()
    pinned_semantics()
