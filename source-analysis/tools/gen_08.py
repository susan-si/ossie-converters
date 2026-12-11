"""Diagrams for 08-ossie-问题本质-Looker-LookML与语义层核心概念.md."""

from svgkit import Diagram


def one_kpi():
    d = Diagram(1260, 600, "同一个“销售额”，四个数字", "同一份数据（3 个订单、4 条明细、3 笔退货，见第 1 节），问“EAST 大区的销售额是多少”——本文作者在 DuckDB 中实测")
    d.box(470, 86, 320, 80, ["业务问题", "EAST 大区的销售额是多少？"], "dark", 14)
    outs = [
        (20, "仪表盘 A（有语义层）", "SUM(orders.amount)", "150", "正确：每个订单只算一次", "green"),
        (330, "分析师手写 SQL", "订单 JOIN 明细后 SUM(amount)", "250", "扇出：订单 o1 有 2 条明细，被算了 2 次", "red"),
        (640, "仪表盘 B（顺手连了退货）", "客户 JOIN 订单 JOIN 退货", "450", "鸿沟陷阱：2 个订单 × 3 笔退货", "red"),
        (950, "AI 助手", "SUM(amount) − SUM(refund)", "115", "定义漂移：自作主张“扣掉退款”", "orange"),
    ]
    for x, who, how, num, why, col in outs:
        d.box(x, 220, 290, 230, [""], col, 12)
        d.text(x + 145, 256, who, 14, weight="700")
        d.text(x + 145, 284, how, 12, color="#4a5568", mono=True)
        d.text(x + 145, 360, num, 44, weight="700")
        d.text(x + 145, 420, why, 12, color="#4a5568")
        d.arrow(630, 166, x + 145, 220, color="#9aa3b2")
    d.note(20, 476, 1220, 104, ["这不是虚构的笑话：扇出与鸿沟陷阱是 SQL 聚合跨表时的结构性错误，定义漂移是“每个工具各写一遍”的必然结果。",
                                "Ossie 的回答分三层：① 把“销售额 = SUM(orders.amount)”写成一份所有工具都能读写的定义（L1）；",
                                "② 规定“无论怎么连表、怎么分组，度量都只按自己的源行聚合一次”（L2 的 G2 保证）；",
                                "③ 用 ai_context 与本体把“收入不扣退款”这类业务含义写下来，给人和 AI 读（L1 ai_context + L4）。"], 12)
    d.save("08-one-kpi.svg")


def fanout_chasm():
    d = Diagram(1260, 700, "扇出（fan-out）与鸿沟陷阱（chasm trap）：用数字看清楚", "左：原始数据；中：错误的连接结果；右：正确值。数字均为 DuckDB 实测")
    d.table(20, 84, [80, 90, 80], [["orders", "customer", "amount"], ["o1", "c1", "100"], ["o2", "c1", "50"], ["o3", "c2", "80"]], "blue", 12, row_h=28)
    d.table(20, 214, [80, 80, 60], [["items", "order", "qty"], ["i1", "o1", "1"], ["i2", "o1", "2"], ["i3", "o2", "1"], ["i4", "o3", "4"]], "blue", 12, row_h=28)
    d.table(20, 372, [80, 90, 80], [["returns", "customer", "refund"], ["r1", "c1", "10"], ["r2", "c1", "20"], ["r3", "c1", "5"]], "blue", 12, row_h=28)
    d.table(20, 502, [120, 130], [["customers", "region"], ["c1", "EAST"], ["c2", "WEST"]], "blue", 12, row_h=28)
    d.group(300, 84, 600, 260, "扇出：orders ⋈ order_items（一对多）", "red")
    d.table(320, 124, [80, 80, 80, 80], [["order", "amount", "item", "qty"], ["o1", "100", "i1", "1"], ["o1", "100", "i2", "2"], ["o2", "50", "i3", "1"]], "red", 12, row_h=28)
    d.box(680, 124, 200, 112, ["EAST: SUM(amount)", "= 100 + 100 + 50", "= 250（多算 100）"], "red", 12)
    d.text(600, 320, "“一”侧的数值被“多”侧复制了几行，就被加了几次", 12, color="#7a1d1d")
    d.group(300, 370, 600, 300, "鸿沟：orders 与 returns 经 customers 相连（两个“多”）", "red")
    d.table(320, 410, [70, 80, 80, 80], [["cust", "order", "amount", "refund"], ["c1", "o1", "100", "10"], ["c1", "o1", "100", "20"], ["c1", "o1", "100", "5"], ["c1", "o2", "50", "10"], ["…", "…", "…", "…"]], "red", 12, row_h=28)
    d.box(680, 410, 200, 140, ["EAST：", "SUM(amount) = 450", "（150 × 3 笔退货）", "SUM(refund) = 70", "（35 × 2 个订单）"], "red", 12)
    d.text(600, 640, "两张事实表经共享维度相连 = 笛卡尔积；两个度量同时被放大", 12, color="#7a1d1d")
    d.box(930, 84, 310, 260, ["正确值", "", "EAST  revenue = 150", "EAST  units   = 4", "EAST  refunds = 35", "WEST  revenue = 80", "WEST  units   = 4", "WEST  refunds = NULL"], "green", 13)
    d.box(930, 370, 310, 300, ["两种修法（都实测得到正确值）", "", "Looker：对称聚合", "SUM(DISTINCT 主键哈希 + 值)", " − SUM(DISTINCT 主键哈希)", "", "Ossie L3：每个度量一个分支", "各自只沿“多→一”连到维度、", "分组聚合后再按维度 FULL JOIN 拼接"], "teal", 12)
    d.save("08-fanout-chasm.svg")


def root_causes():
    d = Diagram(1260, 620, "五个根因：数字为什么会不一样", "每个根因都对应 Ossie 规范里的一个明确机制")
    d.table(20, 84, [150, 330, 230, 510], [
        ["根因", "例子", "谁该负责", "Ossie 的机制"],
        ["① 定义漂移", "“销售额”含不含退款、税、取消单", "业务口径——应当只写一次", "L1：metric 定义 + description + ai_context.instructions"],
        ["② 粒度与连接", "扇出、鸿沟陷阱、多路径歧义", "查询生成器——人与 AI 都常犯", "L2：G2 不重复保证；L3：路径选择规则与报错"],
        ["③ 时间语义", "周从周一还是周日开始；时区；日期 vs 时间戳", "方言与引擎", "表达式语言：周从周一开始；Date / DateTime / DateTimeTz 三种类型"],
        ["④ 空值与空集", "COUNT 空集是 0 还是 NULL；NULL 分组", "引擎与改写器", "L3：e_ 空输入 CTE；IS NOT DISTINCT FROM 拼接；合规夹具钉死"],
        ["⑤ 名字与含义", "“客户”是下单人还是付款人；同名不同义", "建模者与消费者之间", "ai_context（同义词、说明、示例）；L4 本体（概念、角色、读法）"],
    ], "dark", 12, row_h=62)
    d.note(20, 472, 1220, 128, ["关键洞察：① 和 ⑤ 是“交流”问题，② ③ ④ 是“计算”问题。",
                                "只有交换格式（像早期很多“指标仓库”）解决不了 ② ③ ④——两个工具读到同一份定义，仍可能算出不同的数；",
                                "只有查询引擎（像单个 BI 的语义层）解决不了 ① ⑤ 的跨工具部分——定义被锁在一个产品里。",
                                "Ossie 同时规定“定义长什么样”（L1）和“定义被查询时必须得到什么结果”（L2 / L3），并用合规套件把结果钉死（第 05 篇）。"], 12)
    d.save("08-root-causes.svg")


def evolution():
    d = Diagram(1260, 620, "语义层：一个被反复发明的答案", "每一代都解决了上一代的问题，同时在自己的产品边界内制造了新的碎片")
    stages = [
        (20, "阶段 1：每张报表写自己的 SQL", ["口径散落在几百条 SQL 里", "扇出 / 鸿沟靠个人经验避免", "改一个口径 = 改几百处"], "red"),
        (330, "阶段 2：BI 内置语义层", ["Business Objects Universe、Looker LookML、", "Power BI 语义模型、Tableau 数据源", "口径集中、SQL 自动生成", "但只对本产品生效"], "orange"),
        (640, "阶段 3：独立 / 无头语义层", ["dbt MetricFlow、Cube、AtScale、", "Snowflake 语义视图、Databricks 指标视图", "多个 BI 共享一处定义", "但各家格式、各家语义又不同"], "yellow"),
        (950, "阶段 4：语义层之间的标准", ["Ossie（原名 OSI）", "交换格式 + 查询语义 + 本体", "33 个转换器在各家之间搬运", "interop 量化“搬运损失”"], "green"),
    ]
    for x, t, rows, col in stages:
        d.box(x, 90, 290, 200, [t, ""] + rows, col, 12)
    for x in (310, 620, 930):
        d.arrow(x, 190, x + 20, 190)
    d.box(20, 320, 600, 260, ["为什么“再发明一个语义层”解决不了问题", "", "一家公司里往往同时有：", "· 业务团队用 Looker 或 Power BI 看报表", "· 数据团队在 dbt 里维护指标", "· 数仓侧开始用 Snowflake / Databricks 的语义对象", "· AI 助手直接读数仓写 SQL", "每个都是“单一事实来源”——于是有了五个事实来源。"], "gray", 12)
    d.box(640, 320, 600, 260, ["Ossie 的定位：不是第 N+1 个语义层", "", "· 不替代 LookML：Looker 仍是查询引擎与界面", "· 规定“交换什么”：L1 模型格式（转换器负责进出）", "· 规定“查出来必须是什么”：L2 / L3 语义 + 合规夹具", "· 规定“这是什么意思”：ai_context 与 L4 本体", "· 星型：N 个工具只需 2N 个转换方向，而不是 N(N−1)"], "blue", 12)
    d.save("08-evolution.svg")


def answers():
    d = Diagram(1260, 600, "Ossie 的三重回答：定义可交换、结果可保证、含义可共享", "每一层给出一个可以被测试的承诺（原文出自 core-spec/spec_layers.md）")
    cols = [
        (20, "定义可交换（L1）", "blue", ["datasets · fields · relationships · metrics", "可移植 SQL 表达式子集", "nonportable_extensions：厂商私有信息", "ai_context：给人和 AI 的说明"], "“expressions in an Ossie model evaluate\nidentically on any conforming engine”"),
        (430, "结果可保证（L2 + L3）", "green", ["L2：SQL + 度量列 + AGG()", "  G1 切片响应、G2 不重复", "L3：只说维度、度量、过滤", "  引擎选择连接路径；歧义则报错"], "“measures are evaluated without duplication\nregardless of how they are queried”"),
        (840, "含义可共享（L4）", "purple", ["概念（实体 / 值类型）与继承", "n 元关系、角色、多重性、读法", "标识（identify_by）、派生（derived_by）", "映射文档：概念 ↔ 数据集"], "“higher-order semantic and knowledge-graph\nconcepts that SQL does not naturally represent”"),
    ]
    for x, t, col, rows, quote in cols:
        d.box(x, 90, 400, 200, [t, ""] + rows, col, 12)
        d.box(x, 310, 400, 90, quote.split("\n"), "white", 11, first_bold=False)
    d.table(20, 430, [300, 920], [
        ["Ossie 刻意不做的", "原因"],
        ["不做查询引擎 / BI 界面", "由实现者（Databricks、Snowflake、各 BI）提供；Ossie 只规定结果"],
        ["不把厂商特性塞进核心", "放进 nonportable_extensions；“核心语义不依赖它”"],
        ["不靠猜", "歧义路径、无法表达的过滤一律报错（E_* 错误码），而不是挑一个看起来合理的"],
    ], "dark", 12, row_h=34)
    d.save("08-answers.svg")


def looker_arch():
    d = Diagram(1260, 640, "Looker 的架构：LookML 是“编译器的输入”，数据库是“执行器”", "Looker 不抽取数据：它把用户在界面上的选择编译成 SQL，在数据库里执行（in-database）")
    d.box(20, 90, 260, 170, ["Git 仓库（LookML 项目）", "*.model.lkml", "*.view.lkml", "manifest.lkml", "开发模式：个人分支", "生产模式：已部署的版本"], "purple", 12)
    d.box(360, 90, 300, 170, ["Looker 实例", "LookML 解析与校验", "SQL 生成器（按所选字段裁剪 join）", "对称聚合、时区换算", "缓存（datagroup）", "权限（角色、用户属性）"], "blue", 12)
    d.cylinder(740, 100, 220, 150, ["数据库", "BigQuery · Snowflake", "Redshift · Postgres …", "PDT：持久化派生表"], "teal", 12)
    d.arrow(280, 175, 360, 175, "部署")
    d.arrow(660, 160, 740, 160, "生成的 SQL")
    d.arrow(740, 210, 660, 210, "结果集", dashed=True)
    cons = [("Explore 界面", "选维度 / 度量 / 过滤 → 运行"), ("Look 与仪表盘", "保存、定时投递、告警"), ("API / SDK / 嵌入", "应用内分析"), ("Open SQL Interface", "JDBC：外部 BI 以 SQL 访问 Explore"), ("Gemini / 对话式分析", "以 LookML 模型为“落地”依据")]
    for i, (t, r) in enumerate(cons):
        d.box(1000, 70 + i * 104, 240, 90, [t, r], "orange", 11)
        d.arrow(960, 175, 1000, 115 + i * 104, color="#9aa3b2")
    d.box(20, 300, 640, 300, ["一次查询的生命周期", "", "① 用户在 Explore 里勾选：customers.region、orders.revenue", "② Looker 找到这两个字段所在的 view，只 join 需要的那几张", "③ 依据 join 的 relationship 判断是否可能扇出；", "    可能扇出就为相关度量改用对称聚合", "④ 拼出 SELECT … GROUP BY …，加上 always_filter、access_filter", "⑤ 查缓存（datagroup 未过期则直接返回）", "⑥ 在数据库执行，返回结果；可看“SQL”标签核对生成的语句"], "white", 12, align="start")
    d.note(680, 300, 300, 300, ["要点：", "LookML 描述的是“可以怎么问”，", "而不是“某张报表怎么算”。", "", "同一个 measure 被成百上千个", "报表复用——口径只写一次。", "", "这正是“语义层”的本义，", "也是 Ossie 想在工具之间", "推广的东西。"], 12)
    d.save("08-looker-arch.svg")


def lookml_objects():
    d = Diagram(1260, 660, "LookML 对象层级与关键参数", "project ⊃ model ⊃ explore ⊃ join → view ⊃ dimension / dimension_group / measure / filter / parameter")
    d.box(20, 84, 230, 120, ["project", "manifest.lkml", "常量、远程依赖、本地化"], "gray", 12)
    d.box(290, 84, 280, 120, ["model（*.model.lkml）", "connection · include", "datagroup · persist_with", "access_grant · explore"], "purple", 12)
    d.box(610, 84, 300, 120, ["explore", "base view（与 explore 同名或 from:）", "join · always_filter · sql_always_where", "access_filter · fields · aggregate_table"], "blue", 12)
    d.box(950, 84, 290, 120, ["join", "sql_on / foreign_key", "relationship（基数）", "type（left_outer 等）· from · fields"], "blue", 12)
    d.arrow(250, 144, 290, 144)
    d.arrow(570, 144, 610, 144)
    d.arrow(910, 144, 950, 144)
    d.box(290, 250, 950, 90, ["view（*.view.lkml）：一张表或一段 SQL 的“语义包装”", "sql_table_name 或 derived_table（sql / explore_source；可持久化为 PDT）· extends · refinements（+view）· set / drill_fields"], "teal", 12)
    d.arrow(1095, 204, 1095, 250, "引用")
    items = [
        (20, "dimension", ["一行一个值：可分组、可过滤", "type: string / number / yesno", "  / tier / zipcode / location …", "primary_key: yes（对称聚合需要）", "sql: ${TABLE}.col 或 ${其他字段}"], "green"),
        (330, "dimension_group", ["一列时间展开成一组维度", "type: time + timeframes", "  → order_date / _week / _month …", "type: duration：时间差", "datatype / convert_tz：时区处理"], "green"),
        (640, "measure", ["聚合：type: sum / average / count", "  / count_distinct / min / max …", "type: number：由其他度量计算", "filters: 带条件的度量", "value_format · drill_fields"], "orange"),
        (950, "filter / parameter", ["filter：只用于过滤的字段", "  （模板过滤 {% condition %}）", "parameter：让用户传值", "  配合 Liquid 改写 SQL", "（Ossie 中没有对应物）"], "yellow"),
    ]
    for x, t, rows, col in items:
        d.box(x, 380, 290, 170, [t] + rows, col, 12)
        d.arrow(x + 145, 340, x + 145, 380, color="#9aa3b2")
    d.note(20, 576, 1220, 66, ["记法：${TABLE} 指本 view 的表；${field} 指本 view 的字段；${view.field} 指其他 view 的字段；SQL 片段以 ;; 结尾。",
                                "dimension 回答“按什么看”，measure 回答“看多少”，explore 回答“从哪里出发、能和什么组合”，join 的 relationship 决定“组合时会不会算重”。"], 12)
    d.save("08-lookml-objects.svg")


def symmetric():
    d = Diagram(1260, 620, "对称聚合（Looker） vs 分支拼接（Ossie L3）：同一个问题的两种正确解法", "问题：按 region 看 revenue、refunds、units；模型里 customers 一对多 orders、returns，orders 一对多 order_items")
    d.group(20, 84, 600, 430, "Looker：一条 SQL + 对称聚合", "blue")
    d.box(40, 124, 560, 150, ["FROM customers", "LEFT JOIN orders      ON …   -- one_to_many", "LEFT JOIN order_items ON …   -- one_to_many", "LEFT JOIN returns     ON …   -- one_to_many", "GROUP BY customers.region"], "white", 12, mono=True, first_bold=False, align="start")
    d.box(40, 290, 560, 120, ["revenue =", " SUM(DISTINCT hash(order_id)·10⁶ + amount)", " − SUM(DISTINCT hash(order_id)·10⁶)"], "blue", 12, mono=True, first_bold=False)
    d.box(40, 424, 560, 76, ["同一个订单无论被复制多少行，“哈希 + 值”都相同，DISTINCT 只留一份；", "再减去哈希部分，剩下的就是每个订单只算一次的和。前提：primary_key 已声明。"], "gray", 11, first_bold=False)
    d.group(640, 84, 600, 430, "Ossie L3：每个度量一个分支，再按维度拼接", "green")
    d.box(660, 124, 560, 186, ["b_orders:      orders ⟶ customers         GROUP BY region", "b_returns:     returns ⟶ customers        GROUP BY region", "b_order_items: order_items ⟶ orders ⟶ customers", "每个分支只沿“多→一”方向连接，", "所以每个度量的源行不会被复制"], "white", 12, mono=True, first_bold=False, align="start")
    d.box(660, 326, 560, 84, ["FULL JOIN … ON region IS NOT DISTINCT FROM region", "缺席的分支取 e_ CTE 的“空输入值”（SUM → NULL，COUNT → 0）"], "green", 12, first_bold=False)
    d.box(660, 424, 560, 76, ["由 ossie-databricks compile-wide-table-query 实际生成（142 行），", "在 Databricks 上以 Metric View + MEASURE() 执行。"], "gray", 11, first_bold=False)
    d.table(20, 534, [300, 300, 300, 320], [["结果（DuckDB 实测）", "revenue", "refunds", "units"], ["EAST / WEST", "150 / 80", "35 / NULL", "4 / 4"]], "dark", 12, row_h=32)
    d.save("08-symmetric.svg")


def lookml_map():
    d = Diagram(1260, 680, "Ossie ⇄ LookML 对照（依据 ossie-converters/bigquery 的实现与实测）", "→ 方向已实现（ossie-bigquery）；← 方向在路线图中（lookml_to_ossie.py，计划复用 lkml 解析器）")
    d.table(20, 84, [250, 330, 640], [
        ["Ossie", "LookML", "转换器的处理细节"],
        ["dataset", "view + sql_table_name", "三段式 source 加反引号；子查询 source → derived_table"],
        ["primary_key（复合）", "隐藏的 primary_key 维度", "CONCAT(CAST(… AS STRING), '|', …)——Looker 文档推荐的复合键写法"],
        ["field（标量类型）", "dimension", "String → string；Integer / Decimal / Float → number；Boolean → yesno"],
        ["field（Date / DateTime / Tz）", "dimension_group type: time", "去掉 _date 等后缀作组名；DateTime 加 convert_tz: no（民用时间不换时区）"],
        ["dimension.is_time 但无类型", "dimension type: string", "不猜类型：dimension_group 会让 Looker 当作 TIMESTAMP 处理"],
        ["metric：SUM / AVG / MIN / MAX", "measure type: sum / average …", "原生类型，保留对称聚合"],
        ["metric：COUNT(x)", "type: sum + IF(x IS NOT NULL,1,0)", "避免被扇出放大"],
        ["metric：聚合的四则运算", "隐藏的辅助 measure + type: number", "跨数据集的辅助度量放到它自己的 view（store 的员工数每店只算一次）"],
        ["metric：窗口函数", "type: number（告警）", "LookML 的 measure 不能是窗口函数，需手工改写"],
        ["relationship", "explore（from 侧）+ join", "cardinality → relationship；一律 left_outer；按图广度优先传递 join"],
        ["ai_context.synonyms / instructions", "description", "其余 ai_context 键、unique_keys、metric datatype、扩展 → 告警丢弃"],
        ["DATE_TRUNC('week', d)", "DATE_TRUNC(d, WEEK(MONDAY))", "Ossie 的周从周一开始，BigQuery 的 WEEK 从周日开始"],
    ], "dark", 11, row_h=38)
    d.note(20, 590, 1220, 70, ["回程（LookML → Ossie）会遇到的难点：Liquid 模板与 parameter、带模板的派生表、access_filter / sql_always_where、",
                                "value_format / drill_fields / html 等展示属性、同一组 view 的多个 explore（Ossie 只有一张全局关系图）——这些都需要扩展或明确的损失报告。"], 11)
    d.save("08-lookml-map.svg")


def explore_vs_l3():
    d = Diagram(1260, 640, "Explore 与 Ossie L3 宽表：都是“选维度和度量，引擎决定怎么连”", "差别在于“连接图从哪里来”和“多个事实表怎么处理”")
    d.table(20, 84, [260, 470, 490], [
        ["", "Looker Explore", "Ossie L3（wide_table_semantics.md）"],
        ["连接图来源", "作者为每个 explore 手写 join 树，以 base view 为根", "模型里的全局关系图；引擎按每个度量的“家”数据集求路径"],
        ["同一组表的多种视角", "可以写多个 explore（如 orders、customers 两个入口）", "一张图；未来扩展里有“显式选择关系 / 角色”"],
        ["多个事实表", "一条 SQL + 对称聚合（需要 primary_key）", "每个度量一个分支，按维度 FULL JOIN 拼接"],
        ["一对多方向的维度", "允许（对称聚合兜底）", "本版只支持“多→一”路径；一对多路径列为未来扩展"],
        ["歧义 / 不支持", "作者在 explore 里消除（from 别名、fields）", "报错：E_UNSUPPORTED_FILTER_PATH 等"],
        ["SQL 入口", "Open SQL Interface：AGGREGATE(`view.measure`)", "L2：AGG(dataset.metric)"],
    ], "dark", 12, row_h=48)
    d.box(20, 440, 600, 180, ["实测：shop 模型经 ossie-bigquery 生成 3 个 explore", "explore: orders      → join customers", "explore: order_items → join orders, customers", "explore: returns     → join customers", "→ 没有一个 explore 同时含 orders 与 returns：", "   “按大区看收入和退款”在生成的 LookML 里问不出来"], "orange", 12)
    d.box(640, 440, 600, 180, ["同一个问题的两种答法", "Looker：手写 explore: customers，", "  join orders / returns（one_to_many），靠对称聚合", "Ossie L3：直接查询", " {\"dimensions\": [\"customers.region\"],", "  \"metrics\": [\"orders.revenue\", \"returns.refunds\"]}"], "green", 12)
    d.save("08-explore-vs-l3.svg")


def concept_layers():
    d = Diagram(1260, 700, "三层概念：本体（是什么）· 语义模型（怎么算）· 物理模型（存在哪）", "上层通过“映射”落到下层；每一层的概念回答一类不同的问题")
    d.group(20, 80, 1220, 170, "L4 本体：业务世界里存在什么、彼此是什么关系", "purple")
    for i, (t, r) in enumerate([("概念 Concept", "EntityType：客户、订单\nValueType：金额、区名"), ("关系 + 角色", "{Customer} places {Order}\n多重性 ManyToOne"), ("标识 identify_by", "订单由订单号标识\n明细由（订单, 行号）标识"), ("派生 / 约束", "BigOrder：Order.amount > 100\nMoney >= 0")]):
        d.box(40 + i * 300, 120, 280, 110, [t] + r.split("\n"), "purple", 12)
    d.group(20, 280, 1220, 220, "L1 语义模型：从表里怎么算出业务数字", "blue")
    for i, (t, r) in enumerate([("数据集 dataset", "一张表的语义包装\n主键 = 粒度（一行是什么）"), ("字段 / 维度", "一行一个值\n按什么分组、过滤"), ("度量 / 指标", "一组行聚合成一个值\nSUM、COUNT DISTINCT、比值"), ("关系 relationship", "等值连接 + 基数\n决定聚合是否会被放大")]):
        d.box(40 + i * 300, 320, 280, 110, [t] + r.split("\n"), "blue", 12)
    d.box(40, 444, 1180, 44, ["查询视角：Looker 的 explore / Ossie L3 的宽表 / L2 的关系——“从哪里出发、能把哪些维度和度量放在一起”"], "white", 12)
    d.group(20, 530, 1220, 150, "物理模型：数据实际存放的样子", "gray")
    for i, (t, r) in enumerate([("表 table", "shop.public.orders"), ("列 column", "amount、order_date"), ("外键 / 约束", "orders.customer_id"), ("SQL 方言", "BigQuery、Snowflake …")]):
        d.box(40 + i * 300, 570, 280, 90, [t, r], "gray", 12)
    for x in (180, 480, 780, 1080):
        d.arrow(x, 250, x, 280, dashed=True, color="#7b4fc9")
        d.arrow(x, 500, x, 530, dashed=True, color="#3b7dd8")
    d.label(1150, 265, "映射文档", 11)
    d.label(1150, 515, "expression / source", 11)
    d.save("08-concept-layers.svg")


def concept_questions():
    d = Diagram(1260, 640, "每个概念回答一个问题", "把它们当成一句分析语言里的词性：名词、形容词、数量词、连词和语境")
    d.table(20, 84, [170, 230, 380, 440], [
        ["概念", "回答的问题", "在“EAST 大区上月销售额”里", "常见误区"],
        ["本体概念", "世界里有什么", "客户、订单、大区", "把“表”当成“实体”：一张宽表可能混了多个实体"],
        ["数据集 / view", "一行代表什么（粒度）", "orders 一行一个订单", "粒度不清：不知道主键，就无法避免重复计数"],
        ["维度 dimension", "按什么分组 / 过滤", "customers.region、order_date 的月", "把可加的数值当维度分组，或把 ID 求和"],
        ["度量 measure / 指标", "看多少（聚合）", "SUM(orders.amount)", "在维度里写聚合；比值的平均 ≠ 平均的比值"],
        ["关系 + 基数", "怎么连、会不会算重", "orders 多 → 一 customers", "基数写错 = 静默错数（扇出 / 鸿沟）"],
        ["Explore / 宽表", "从哪出发、哪些能一起问", "以 orders 或 customers 为起点", "以为“所有字段都能随便组合”"],
        ["过滤 filter", "只看哪些行", "region = 'EAST'，上个月", "过滤加在“一”侧还是“多”侧，结果不同"],
        ["ai_context / 本体读法", "这个词是什么意思", "“销售额”= revenue，不扣退款", "同名不同义、同义不同名"],
    ], "dark", 12, row_h=52)
    d.note(20, 572, 1220, 50, ["一句话：本体给出“名词”，维度给出“按……”，度量给出“多少”，关系与基数决定“能不能放在一起算”，Explore / 宽表给出“在哪个语境里问”。"], 12)
    d.save("08-concept-questions.svg")


def term_matrix():
    d = Diagram(1260, 640, "跨工具术语对照：同一个概念，八种叫法", "粗略对应，不是一一等价；差异处正是转换器要处理（或报告损失）的地方")
    d.table(20, 84, [110, 140, 140, 150, 150, 130, 150, 120, 130], [
        ["概念", "Ossie L1", "Ossie L4", "LookML", "dbt MetricFlow", "Cube", "Power BI", "Tableau", "Snowflake 语义视图"],
        ["实体 / 表", "dataset", "EntityType 概念", "view", "semantic model", "cube", "table", "logical table", "logical table"],
        ["标识 / 粒度", "primary_key", "identify_by", "primary_key: yes", "primary entity", "primary_key", "键列（isKey）", "（无显式主键）", "primary_key"],
        ["行级属性", "field", "关系到 ValueType", "dimension", "dimension", "dimension", "column", "dimension 字段", "dimension / fact"],
        ["时间", "is_time + 类型", "Date 等内置概念", "dimension_group", "time dimension", "time dimension", "日期列 / 日期表", "日期字段", "time_dimension"],
        ["聚合", "metric", "derived_by 中 AVG[…]", "measure", "measure → metric", "measure", "measure（DAX）", "聚合计算", "metric"],
        ["连接", "relationship", "关系 + 角色", "explore 内 join", "entity 匹配", "joins", "relationship", "relationship", "relationships"],
        ["查询入口", "L2 AGG / L3 宽表", "—", "Explore / SQL 接口", "Semantic Layer API", "REST / SQL API", "报表 / DAX 查询", "VizQL", "SEMANTIC_VIEW()"],
        ["表达式语言", "SQL 子集", "公式语言", "SQL + ${} + Liquid", "SQL + Jinja", "SQL + {CUBE}", "DAX", "Tableau 计算", "SQL"],
        ["私有信息", "nonportable_extensions", "annotations", "—", "meta / config", "meta", "annotations", "—", "—"],
    ], "dark", 11, row_h=50)
    d.note(20, 594, 1220, 30, ["最大的语义差异在“聚合”行：MetricFlow 区分 measure（构件）与 metric（对外指标）；Ossie 只有 metric，但在 L2 里把“度量”定义为一种列类型。"], 11)
    d.save("08-term-matrix.svg")


def walkthrough():
    d = Diagram(1260, 640, "一个业务问题走完四层：“按大区看收入和退款”", "每一步都是本文作者实际运行得到的产物")
    steps = [
        ("① 本体（L4）", "purple", ["{Customer} lives in {Region}", "{Customer} places {Order}", "Order totals Money", "shop.ontology.yaml：Validation PASSED"]),
        ("② 语义模型（L1）", "blue", ["orders.revenue = SUM(amount)", "returns.refunds = SUM(refund)", "orders / returns → customers", "shop.ossie.yaml：Validation PASSED"]),
        ("③ 宽表查询（L3）", "green", ["{\"dimensions\": [\"customers.region\"],", " \"metrics\": [\"orders.revenue\",", "   \"returns.refunds\", \"order_items.units\"]}", "q.json"]),
        ("④ 编译成 SQL", "teal", ["ossie-databricks compile-wide-table-query", "3 个分支 b_* + 3 个空输入 e_*", "FULL JOIN … IS NOT DISTINCT FROM", "q.sql：142 行"]),
        ("⑤ 结果", "dark", ["EAST  150   35   4", "WEST   80  NULL  4", "（与对称聚合结果一致）", "DuckDB 实测"]),
    ]
    for i, (t, col, rows) in enumerate(steps):
        x = 20 + i * 248
        d.box(x, 90, 230, 210, [t, ""] + rows, col, 11)
        if i:
            d.arrow(x - 18, 195, x, 195)
    d.box(20, 330, 600, 280, ["同一个问题在 Looker 里", "", "① 建模者写 view：customers / orders / returns / order_items", "② 写 explore: customers，三个 one_to_many 的 join", "③ 声明每个 view 的 primary_key（对称聚合的前提）", "④ 用户在 Explore 勾选 region、revenue、refunds、units", "⑤ Looker 生成一条带对称聚合的 SQL"], "orange", 12, align="start")
    d.box(640, 330, 600, 280, ["由此看出 Ossie 与 Looker 的关系", "", "· 目标一致：口径写一次、算法不出错", "· Ossie 把“可以怎么问”从某个产品里抽出来，", "  变成可交换的文件 + 可测试的语义", "· Looker 仍是很好的“实现者”：", "  ossie-bigquery 已能从 Ossie 生成 LookML；", "  反向导入在路线图中"], "white", 12, align="start")
    d.save("08-walkthrough.svg")
