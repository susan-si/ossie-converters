"""Diagrams for 02-ossie-查询语义-Layer2与Layer3.md."""

from svgkit import Diagram


def fanout_chasm():
    d = Diagram(1260, 640, "两个经典陷阱：扇出（fan-out）与断层（chasm trap）", "纯 SQL 在 JOIN 后直接聚合会静默多算；L2 的 measure 按源行身份去重")
    # fan-out
    d.group(20, 90, 600, 530, "扇出：订单 JOIN 更细粒度的明细", "red")
    d.table(40, 130, [90, 90], [["orders", "amount"], ["o1", "100"], ["o2", "50"]], "blue", 12)
    d.table(240, 130, [90, 90], [["items", "order_id"], ["i1", "o1"], ["i2", "o1"], ["i3", "o1"], ["i4", "o2"]], "teal", 12)
    d.arrow(420, 180, 450, 180, "JOIN")
    d.table(455, 130, [70, 70], [["order", "amount"], ["o1", "100"], ["o1", "100"], ["o1", "100"], ["o2", "50"]], "gray", 12)
    d.box(40, 300, 270, 90, ["纯 SQL：SUM(amount)", "= 100+100+100+50 = 350", "❌ o1 被算了 3 次"], "red", 13)
    d.box(330, 300, 270, 90, ["L2：AGG(orders.revenue)", "按 orders 主键 k 去重后求和", "= 100 + 50 = 150 ✅"], "green", 13)
    d.note(40, 410, 560, 190, ["为什么会这样？", "· JOIN 让一个源行（o1）出现在多个结果行中", "· 普通聚合只看“到达它的行”，无法区分复制品", "· measure 记住了源行身份 k（来自 primary_key），", "  每个源行在每组只贡献一次 → 规范保证 G2", "· 对应示例：relational_semantics.md 附录 A.5"], 13)

    # chasm
    d.group(640, 90, 600, 530, "断层：两个独立事实表经共享维度相连", "orange")
    d.table(660, 130, [80, 80], [["orders", "cust"], ["100", "C1"], ["200", "C1"]], "blue", 12)
    d.table(860, 130, [80, 80], [["returns", "cust"], ["10", "C1"], ["20", "C1"], ["30", "C1"]], "purple", 12)
    d.table(1060, 130, [80, 80], [["customers", "region"], ["C1", "EAST"]], "teal", 12)
    d.box(660, 270, 560, 50, ["orders ⋈ customers ⋈ returns：2 × 3 = 6 行笛卡尔积"], "gray", 13)
    d.box(660, 340, 270, 100, ["纯 SQL", "SUM(orders) = 900（应为 300）", "SUM(returns) = 120（应为 60）", "❌ 两边都被放大"], "red", 13)
    d.box(950, 340, 270, 100, ["L2：AGG 各自去重", "AGG(orders.total) = 300", "AGG(returns.total) = 60", "✅ 每个 measure 只看自己的源行"], "green", 13)
    d.note(660, 460, 560, 140, ["工具各有运行时补救：Cube 主键 DISTINCT、Looker symmetric", "aggregates、Power BI 过滤上下文……但它们写不进一个静态", "SQL 字符串，也无法跨工具一致。Ossie 把“不重复计数”写进", "查询语义（G2），并由 OST 参考实现给出可执行的标准答案。"], 13)
    d.save("02-fanout-chasm.svg")


def l2_evaluation():
    d = Diagram(1260, 600, "L2 measure 求值：参考策略（relational_semantics.md 第 9 节）", "每个 measure 在自己的源行上“先按行身份 k 去重，再聚合”")
    d.box(20, 90, 260, 120, ["① 定义 measure", "METRIC(SUM(amount))", "AS total_revenue", "源行 = 定义处 FROM 的行", "行身份 k = primary_key"], "purple", 12)
    d.box(320, 90, 300, 120, ["② 消费者查询（任意 SQL）", "SELECT c.region,", "  AGG(o.total_revenue)", "FROM orders o JOIN items i …", "LEFT JOIN customers c … GROUP BY 1"], "blue", 12, mono=False)
    d.arrow(280, 150, 320, 150)
    d.table(660, 90, [70, 90, 90], [["k", "region", "amount"], ["1", "EAST", "100"], ["1", "EAST", "100"], ["2", "EAST", "50"], ["3", "WEST", "70"], ["NULL", "NORTH", "—"]], "gray", 12, highlight={2: "red", 5: "orange"})
    d.text(785, 270, "joined：JOIN + WHERE 之后的行", 12, "#5b6475")
    d.arrow(620, 150, 660, 150)
    d.text(930, 140, "← JOIN 复制的行（同 k）", 12, "#7a1d1d", "start")
    d.text(930, 228, "← 外连接补空行（k 为 NULL）", 12, "#7a4300", "start")

    d.box(20, 310, 360, 120, ["③ spine = SELECT DISTINCT D FROM joined", "{EAST, WEST, NORTH}", "组由 JOIN/过滤/分组决定（标准 SQL）", "measure 永不增删组"], "teal", 12)
    d.box(420, 300, 420, 150, ["④ 每个分组行：相关标量子查询", "SELECT SUM(e) FROM (", "  SELECT ANY_VALUE(amount) AS e FROM joined", "  WHERE k IS NOT NULL", "    AND joined.D IS NOT DISTINCT FROM spine.D", "  GROUP BY k )"], "orange", 12, align="start", mono=True)
    d.table(880, 310, [110, 120, 120], [["region", "去重后的行", "AGG 结果"], ["EAST", "k1:100, k2:50", "150"], ["WEST", "k3:70", "70"], ["NORTH", "（空）", "NULL"]], "green", 12)
    d.arrow(380, 370, 420, 370)
    d.arrow(840, 370, 880, 370)
    d.path([(800, 238), (800, 280), (630, 280), (630, 300)], None, "#8a94a6")
    d.note(20, 470, 1220, 110, ["要点", "· ANY_VALUE 安全：聚合参数在函数上依赖于 k（规范 第 3.2 节 行身份定义）；COUNT(*) 也先缩减为每 k 一行，因此数的是“不同源行”", "· 输入集为空的组保留，取聚合的空输入值：SUM/AVG → NULL，COUNT → 0（NORTH 行）", "· 参考实现：ost/src/ossie_ost/expander.py::_expand_join 读取数据集 primary_key 作为 k，生成 joined CTE + spine + 相关子查询，在 DuckDB 上执行"], 13)
    d.save("02-l2-evaluation.svg")


def l2_types():
    d = Diagram(1260, 470, "T measure 类型的生命周期与类型纪律（R1 / R2）", None)
    d.box(20, 110, 200, 80, ["聚合表达式 e", "SUM(o_totalprice)", "类型 T"], "gray", 13)
    d.box(290, 110, 230, 80, ["METRIC(e) AS m", "未聚合 SELECT 的完整选择项", "→ 类型 T measure"], "purple", 13)
    d.box(590, 90, 300, 120, ["传播（类型 + 行身份保持）", "投影 / 改名 / SELECT *", "WHERE（过滤其输入行）", "JOIN（各自保留行身份）", "子查询 · CTE · 视图"], "teal", 12)
    d.box(960, 110, 280, 80, ["AGG(m)", "聚合上下文：SELECT/HAVING/ORDER BY", "→ 类型 T（普通值）"], "green", 13)
    d.arrow(220, 150, 290, 150, "定义")
    d.arrow(520, 150, 590, 150)
    d.arrow(890, 150, 960, 150, "求值")
    d.curve(760, 212, 760, 260, 620, 214, "派生：METRIC(AGG(m)/COUNT(…))", "#7b4fc9")
    d.group(20, 270, 1220, 180, "R1：SQL 运算符与函数对 T measure 未定义 —— 必须在分析时拒绝", "red")
    bad = [("m + 1", "标量运算"), ("GROUP BY m", "按 measure 分组"), ("JOIN … ON v.m = w.m", "连接条件"),
           ("WHERE m > 0", "谓词"), ("AGG(a + b)", "AGG 参数不是 measure 列"), ("SELECT DISTINCT m / UNION", "集合运算")]
    x, y = 40, 310
    for i, (e, why) in enumerate(bad):
        d.box(x, y, 380, 54, [e, why], "red", 12, mono=False)
        x += 400
        if i == 2:
            x, y = 40, 380
    d.save("02-l2-types.svg")


def l3_lowering():
    d = Diagram(1260, 720, "L3 宽表查询的降级（lowering）流程", "wide_table_semantics.md 第 5 节；参考实现 ost/src/ossie_ost/lowering.py")
    d.box(20, 90, 300, 140, ["宽表查询（JSON 绑定）", '{ "dimensions": ["customers.region"],', '  "metrics": ["orders.total_revenue",', '              "returns.total_returns"],', '  "filter": "customers.segment = \'SMB\'" }'], "dark", 12, align="start", mono=True)
    steps = [("第 3 节 校验", "错误码 1–9：格式、名字、过滤、别名"), ("第 5.2 节 拆组件", "数据集级指标 = 1 个组件；模型级：每个聚合 1 个"),
             ("第 5.3 节 可达性", "维度/过滤数据集须从每个家数据集可达"), ("第 5.4 节 分支", "同一家数据集的组件 = 一个分支"),
             ("第 5.5 节 合并", "keys = 各分支维度元组 UNION；缺失 → 空输入值")]
    y = 90
    for i, (a, b) in enumerate(steps):
        d.box(370, y, 360, 52, [a, b], ["blue", "purple", "teal", "orange", "green"][i], 12)
        if i < 4:
            d.arrow(550, y + 52, 550, y + 62)
        y += 62
    d.arrow(320, 160, 370, 116)
    # branches
    d.box(780, 90, 460, 120, ["分支 b_orders（家 = orders）", "SELECT c.region, AGG(o.total_revenue) AS c1", "FROM orders o LEFT JOIN customers c ON …", "WHERE c.segment = 'SMB'  GROUP BY c.region"], "orange", 12, align="start", mono=True)
    d.box(780, 225, 460, 120, ["分支 b_returns（家 = returns）", "SELECT c.region, AGG(r.total_returns) AS c2", "FROM returns r LEFT JOIN customers c ON …", "WHERE c.segment = 'SMB'  GROUP BY c.region"], "orange", 12, align="start", mono=True)
    d.arrow(730, 271, 780, 150)
    d.arrow(730, 271, 780, 285)
    d.box(780, 370, 460, 120, ["合并 keys", "WITH keys AS (SELECT region FROM b_orders", "              UNION SELECT region FROM b_returns)", "SELECT k.region, o.c1, r.c2 FROM keys k", "LEFT JOIN b_orders o ON o.region IS NOT DISTINCT FROM k.region …"], "green", 11, align="start", mono=True)
    d.arrow(1010, 345, 1010, 370)
    d.table(780, 520, [130, 150, 150], [["region", "total_revenue", "total_returns"], ["EAST", "350", "25"], ["WEST", "300", "NULL（SUM 空输入）"], ["NORTH", "NULL", "10"]], "green", 12)
    d.arrow(1010, 490, 1010, 520)
    d.note(20, 420, 710, 270, ["为什么每个组件在“自己的分支”里求值？", "模型级 revenue_per_customer = SUM(orders.amount) / COUNT(DISTINCT customers.id)", "  · 组件 c1 家在 orders，c2 家在 customers，各自独立 → 650 / 4 = 162.5 ✅", "  · 若在一个 orders ⋈ customers 查询里同时算 → 只数到有订单的 3 个客户 → 650 / 3 ❌", "", "关键细节", "  · 分支一律 LEFT JOIN：未匹配家行进入 NULL 组（S1）", "  · 每个分支 SELECT 1 AS present：区分“分支缺这个键”与“值在 NULL 组”", "  · 缺失分支的组件取空输入值：SUM → NULL，COUNT(*) → 0", "  · 无维度时每个分支一行，合并退化为 CROSS JOIN", "  · 产物是 L2 SQL（含 AGG），再交给 expander 展开到 DuckDB"], 13)
    d.save("02-l3-lowering.svg")


def l3_paths():
    d = Diagram(1260, 520, "L3 路径规则：只能沿“多对一 / 一对一”方向走，歧义即报错", None)
    d.group(20, 70, 600, 430, "示例 1：E_AMBIGUOUS_PATH", "red")
    d.box(60, 130, 160, 56, ["store_sales"], "blue", 14)
    d.box(400, 130, 160, 56, ["store"], "teal", 14)
    d.box(230, 330, 160, 56, ["date_dim"], "orange", 14)
    d.arrow(220, 158, 400, 158, "ManyToOne（store_sk）")
    d.arrow(140, 186, 260, 330, "sold_date_sk", label_dx=-40)
    d.arrow(480, 186, 360, 330, "closed_date_sk", label_dx=40)
    d.note(40, 410, 560, 74, ["store_sales → date_dim 有两条路径：直接 / 经 store", "→ 即使一条更短也必须报 E_AMBIGUOUS_PATH（附录 B.3）", "→ 改用 L2 查询显式选择 JOIN"], 12)
    d.group(640, 70, 600, 430, "示例 2：方向与可达性", "blue")
    d.box(680, 120, 160, 56, ["orders"], "blue", 14)
    d.box(1040, 120, 160, 56, ["customers"], "teal", 14)
    d.box(680, 300, 160, 56, ["returns"], "purple", 14)
    d.arrow(840, 148, 1040, 148, "ManyToOne ✅ 可走")
    d.arrow(840, 328, 1060, 178, "ManyToOne ✅", label_dx=30)
    d.arrow(1040, 166, 842, 166, color="#d64545", dashed=True)
    d.label(940, 186, "反向 to→from ❌ 本版不支持", 12, "#7a1d1d")
    d.note(660, 390, 560, 94, ["· customers.region × orders 指标：orders → customers 可达 ✅", "· orders.status 过滤 + returns 指标：returns 到不了 orders", "  → E_UNSUPPORTED_FILTER_PATH", "· 一对多路径（movies ← appearances → actors）：L3 报 E_NO_PATH，用 L2"], 12)
    d.save("02-l3-paths.svg")


def l3_errors():
    d = Diagram(1260, 610, "L3 错误码：按优先级排序（先命中者为准）", "错误码顺序是规范性的，合规用例 compliance/wide_table/e01–e26 精确断言")
    rows = [["#", "错误码", "触发条件", "阶段"],
            ["1", "E_INVALID_QUERY", "格式错误 / 不支持的部分或属性 / null", "校验"],
            ["2", "E_EMPTY_AGGREGATION_QUERY", "既无维度也无指标", "校验"],
            ["3", "E_NAME_NOT_FOUND", "引用无法解析", "解析"],
            ["4", "E_METRIC_IN_DIMENSIONS", "dimensions 里写了指标", "解析"],
            ["5", "E_FIELD_IN_METRICS", "metrics 里写了字段", "解析"],
            ["6", "E_AGGREGATE_IN_WHERE", "过滤含聚合或指标", "过滤"],
            ["7", "E_WINDOW_IN_WHERE", "过滤含窗口函数", "过滤"],
            ["8", "E_CROSS_DATASET_FILTER", "过滤读取多个数据集", "过滤"],
            ["9", "E_NAME_COLLISION", "输出名重复（规范化后）", "别名"],
            ["10", "E_UNAGGREGATED_FINER_GRAIN_REFERENCE", "模型级指标含聚合外字段", "组件"],
            ["11", "E_DEFERRED_WINDOWED_METRIC", "模型级指标含窗口（暂缓）", "组件"],
            ["12", "E_AMBIGUOUS_MEASURE_GRAIN", "聚合参数跨数据集 / FILTER 读别处 / 不读数据集", "组件"],
            ["13", "E_NO_PATH", "某维度数据集没有任何指标能到达", "路径"],
            ["14", "E_PARTIAL_DIMENSION_REACHABILITY", "只有部分指标能到达某维度数据集", "路径"],
            ["15", "E_NO_ANCHOR", "无指标查询找不到锚点", "路径"],
            ["16", "E_UNSUPPORTED_FILTER_PATH", "过滤数据集不可达", "路径"],
            ["17", "E_AMBIGUOUS_PATH", "两条以上路径 / 多个锚点", "路径"]]
    hl = {i: "blue" for i in (1, 2)}
    hl.update({i: "teal" for i in (3, 4, 5)})
    hl.update({i: "orange" for i in (6, 7, 8, 9)})
    hl.update({i: "purple" for i in (10, 11, 12)})
    hl.update({i: "red" for i in (13, 14, 15, 16, 17)})
    d.table(20, 80, [50, 380, 640, 150], rows, "dark", 13, row_h=29, highlight=hl, mono=True)
    d.save("02-l3-errors.svg")


if __name__ == "__main__":
    fanout_chasm()
    l2_evaluation()
    l2_types()
    l3_lowering()
    l3_paths()
    l3_errors()
