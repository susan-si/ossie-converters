"""Diagrams for 12-converters-语义层与BI转换器剖析.md."""

from svgkit import Diagram


def landscape():
    d = Diagram(1260, 730, "语义层 · BI · 数仓：16 个转换器的“形状”", "方向 · 原生格式形态 · 实现风格 · 损失报告方式（Snowflake 见第 10 篇；Tableau / ThoughtSpot / Microsoft / Salesforce 见第 13 篇）")
    head = ["转换器", "方向", "原生形态", "风格", "专有信息去处", "损失报告"]
    rows = [
        ["dbt", "⇄", "semantic_manifest.json", "SDK + metricflow", "DBT 扩展（meta / time_spines）", "ConverterIssue（14 类）"],
        ["cube", "⇄", "目录：cubes/ + views/", "dict（~1 万行）", "CUBE stash ⇄ meta.ossie", "issues（结构化）"],
        ["lightdash", "⇄", "原生 model 文件 或 dbt meta", "SDK", "LIGHTDASH 扩展", "issues"],
        ["omni", "⇄", "目录：views/ topics/ …", "dict", "OMNI stash", "warnings + ConversionError"],
        ["honeydew", "⇄", "workspace 目录", "dict（单文件）", "—", "warnings"],
        ["orionbelt", "⇄", "OBML YAML", "dict + jsonschema", "ORIONBELT 扩展", "warnings（warning 块）"],
        ["slayer", "⇄", "Ossie 本身", "无代码（登记）", "—", "—"],
        ["semantido", "⇄", "Python 代码（SQLAlchemy 装饰器）", "SDK + 代码生成", "概念注册表 → 模型级扩展", "issues"],
        ["solid", "⇄", "Solid 语义模型 YAML", "dict", "SOLID stash（编辑优先）", "warnings"],
        ["sigma", "⇄", "数据模型 spec JSON", "SDK + 公式解析器", "SIGMA 方言 + 扩展", "issues"],
        ["hex", "→", "Hex 语义项目目录", "SDK + hex-sl-utils", "—", "日志"],
        ["holistics", "⇄*", "AML 源 / 编译后 JSON", "dict", "HOLISTICS_AQL 方言 + stash", "issues"],
        ["gooddata", "⇄", "声明式 LDM JSON", "dict（Python API）", "MAQL 方言 + GOODDATA 扩展", "warnings"],
        ["bigquery", "→", "LookML", "dict + sqlglot", "—", "warnings"],
        ["databricks", "⇄ + 编译", "Ossie 本身 / Metric View", "dict + sqlglot", "—", "notices"],
        ["wisdom / -semantic-view", "⇄", "域导出 JSON 1.0", "SDK / dict", "—", "stderr 告警"],
    ]
    highlight = {1: "blue", 2: "blue", 6: "purple", 9: "orange", 15: "teal"}
    d.table(20, 84, [190, 90, 250, 170, 270, 250], [head] + rows, "dark", 12, row_h=34, highlight=highlight)
    d.note(20, 676, 1220, 40, ["⇄ 双向；→ 只导出；⇄* Holistics 回读生成的 AML 需要 Holistics 编译器；高亮行是本文重点剖析对象"], 12)
    d.save("12-landscape.svg")


def directory_shapes():
    d = Diagram(1260, 600, "一份 Ossie 文档 ↔ 一个“目录形”的厂商模型", "Cube / Omni / Honeydew / Hex / Lightdash 的原生模型是多文件项目，转换器负责“拆”与“合”")
    d.box(20, 220, 250, 170, ["Ossie 文档（单文件）", "version / name", "datasets[]", "relationships[]", "metrics[]", "nonportable_extensions"], "blue", 13)
    targets = [
        (360, 80, "Cube", ["model/cubes/<dataset>.yml  × N", "model/views/<model>.yml  ← 模型边界", "导入接受任意布局，原路径存入 stash"], "orange"),
        (360, 215, "Omni", ["model.yaml · relationships.yaml", "views/<name>.view.yaml × N", "topics/<name>.topic.yaml（以事实表为根）"], "teal"),
        (360, 350, "Honeydew", ["workspace.yml", "schema/<entity>/<entity>.yml", "schema/<entity>/datasets/<dataset>.yml"], "green"),
        (360, 485, "Lightdash / Hex", ["Lightdash：type: model 文件，或 dbt schema.yml + meta", "Hex：语义项目目录（只导出）"], "purple"),
    ]
    for x, y, name, rows, color in targets:
        d.box(x, y, 420, 100, [name] + rows, color, 12)
        d.arrow(270, 305, x, y + 50, both=True, color="#9aa3b2")
    d.box(840, 80, 400, 200, ["“模型”映射到哪里？", "", "Cube：模型 = 一个 view", "（Cube 的 AI 代理只读 view / 成员上的 meta.ai_context）", "Omni：模型 = 一个生成的 topic", "Honeydew：模型 = workspace", "Lightdash：模型 = 项目"], "white", 12)
    d.box(840, 300, 400, 250, ["拆合时的共同难题", "", "· 文件路径：导入时记下原路径，导出时还原", "· 标识符：Cube 成员区分大小写，Ossie 不区分", "  → 大小写不同的冲突直接报错，绝不静默合并", "· 模板：Cube 的 Jinja / .js 模型无法静态解析", "  → 整个文件原样 stash", "· 多关系：Cube 的 joins 按目标作键，", "  同一对数据集两条关系 → 拒绝"], "gray", 12)
    d.save("12-directory-shapes.svg")


def cube_roundtrip():
    d = Diagram(1260, 640, "Cube：两个方向都“无损”的秘密", "import 把 Cube 独有的东西放进 CUBE stash；export 把 Ossie 独有的东西放进 meta.ossie（Cube 每一层都有 meta）")
    d.box(20, 100, 300, 200, ["Cube 模型", "cubes: pre_aggregations, segments,", "refresh_key, access_policy …", "dimensions: format, granularities …", "measures: drill_members, public …", "views（模型边界）"], "orange", 12)
    d.box(480, 100, 300, 200, ["Ossie 文档", "datasets / fields / metrics", "relationships / ai_context", "unique_keys / datatype", "", "nonportable_extensions[CUBE]", "（Cube-only 属性）"], "blue", 12)
    d.box(940, 100, 300, 200, ["Cube 模型（导出）", "meta.ai_context（Cube 代理可读）", "meta.ossie.unique_keys", "meta.ossie.datatype（指标）", "meta.ossie.expression + signature", "meta.ossie.nonportable_extensions", "（他厂商扩展）"], "orange", 12)
    d.arrow(320, 170, 480, 170, "import：stash")
    d.arrow(780, 170, 940, 170, "export：stash 还原 + meta.ossie")
    d.arrow(940, 260, 780, 260, "import：读回 meta.ossie", dashed=True)
    d.arrow(480, 260, 320, 260, "export：还原 Cube-only", dashed=True)
    d.box(20, 340, 600, 140, ["“改了就要知道”：expression_signature", "export 停放多方言表达式时，同时记下原生 sql/type/filters… 的 SHA-256", "import 时若 Cube 侧定义已变：", "→ 仍还原停放的 Ossie 表达式，但报 STALE_PARKED_EXPRESSION", "→ 提示“确认它包含你的修改，或删掉 meta.ossie.expression”"], "yellow", 12)
    d.box(640, 340, 600, 140, ["实测：ossie-cube export TPC-DS", "Wrote 6 file(s)：model/cubes/{store_sales,customer,item,store,date_dim}.yml", "               + model/views/tpcds_retail_model.yml", "20 conversion issue(s)：DROPPED_NO_CUBE_EQUIVALENT（关系 ai_context）", "APPROXIMATED（跨数据集指标依赖隐式 join 路径）……"], "white", 12)
    d.note(20, 510, 1220, 100, ["设计原则（README 原话的意思）：", "· 任何违反前置条件的输入都抛 ConversionError——“never silently drops a field or produces an invalid result”", "· 能吸收的损失作为结构化 issues 返回，而不是打印后就忘", "· --view sales --project：把一个 view 的公开面“投影”成 Ossie，用于发布给其他工具（而非往返）"], 12)
    d.save("12-cube-roundtrip.svg")


def fanout():
    d = Diagram(1260, 560, "Cube 的 fan-out：运行时重写 vs 静态 SQL", "Cube 在 join 放大行数时用“先按主键去重再聚合”的运行时改写；一条静态 Ossie 表达式无法继承它")
    d.box(20, 90, 380, 170, ["Cube 运行时", "measure 所在 cube 处于 join 的“多”侧时：", "SELECT DISTINCT <pk> FROM <join>", "再与 measure 自己的 cube 连接后聚合", "→ 每个源行只算一次", "若多个 measure 跨越放大的 cube → 拒绝查询"], "orange", 12)
    d.box(440, 90, 380, 170, ["Ossie 第 02 篇的同一思想", "L2 参考策略：按行身份 k 去重后聚合", "（ANY_VALUE … GROUP BY k）", "L3：每个家数据集一个分支，", "分支内只沿“多→一”方向 join", "→ 不会在聚合前复制事实行"], "blue", 12)
    d.box(860, 90, 380, 170, ["转换器的策略", "能给出“放大安全”的形式就给", "给不出的不假装安全", "安全性按“完全内联后的表达式、", "逐个聚合、逐个数据集”判断", "而不是按 measure 的 Cube type"], "green", 12)
    d.table(20, 290, [260, 360, 600], [
        ["Cube measure", "Ossie 表达式", "放大下是否安全"],
        ["bare count", "COUNT(DISTINCT <pk>)", "是：复合键用 CAST + CONCAT 拼接，与 Cube 相同"],
        ["count_distinct / _approx", "COUNT(DISTINCT x) / APPROX_COUNT_DISTINCT(x)", "是：天然安全"],
        ["min / max", "MIN(x) / MAX(x)", "是：重复不改变结果"],
        ["sum / avg / count + sql", "SUM(x) / AVG(x) / COUNT(x)", "否"],
        ["number（计算型）", "表达式原样", "否：SUM({CUBE}.ltv) / 100 的类型是 number，值仍是 sum"],
    ], "dark", 12, row_h=34)
    d.note(20, 510, 1220, 36, ["教训：判断依据必须是“真正被聚合的东西”，不是声明的类型，也不是 measure 挂在哪个 cube 上——源码注释说这三种捷径都错过。"], 12)
    d.save("12-fanout.svg")


def dbt_mapping():
    d = Diagram(1260, 640, "dbt MetricFlow ⇄ Ossie：结构更丰富的一方", "MSI（semantic_manifest.json）有 entity / measure / metric 类型 / time spine；Ossie 只有 dataset / field / metric 表达式")
    d.box(20, 90, 360, 250, ["MSI（dbt parse 的产物）", "semantic_models[]", "  node_relation（database/schema/alias）", "  entities：PRIMARY / UNIQUE / FOREIGN / NATURAL", "  dimensions：categorical / time（granularity）", "  measures：agg + expr + agg_time_dimension", "metrics[]：SIMPLE / RATIO / DERIVED /", "  CUMULATIVE / CONVERSION", "project_configuration.time_spines"], "orange", 12)
    d.box(450, 90, 360, 250, ["Ossie", "datasets[]：source、primary_key、unique_keys", "fields[]：expression、dimension.is_time", "metrics[]：一条聚合表达式", "relationships[]：from/to + 列", "", "DBT 扩展：", "  {meta: {...}}、{time_spines: [...]}", "  {defaults: {agg_time_dimension}}"], "blue", 12)
    d.arrow(380, 170, 450, 170, "msi-to-ossie")
    d.arrow(450, 260, 380, 260, "ossie-to-msi")
    d.box(880, 90, 360, 250, ["export 的关键改写", "SUM(col) → SIMPLE（metric_aggregation_params）", "COUNT(*) → count，expr: '1'", "(a) / NULLIF(b, 0) → RATIO +", "  <m>_numerator / <m>_denominator", "AGG(CASE WHEN …) → SIMPLE，expr = 标量部分", "关系基数决定哪一侧是 FOREIGN entity", "时间维度一律 TimeGranularity.DAY"], "white", 12)
    d.table(20, 370, [330, 890], [
        ["拒绝 / 损失", "原因"],
        ["复合主键 / 唯一键 → 报错", "MSI entity 无法表达“成组的键”（实测 TPC-DS 的 store_sales 失败）"],
        ["CONVERSION / PRIVATE / NATURAL", "Ossie 没有漏斗指标、可见性修饰、自然键 entity → *_DROPPED"],
        ["CUMULATIVE / 窗口 / offset", "表达式字符串表达不了窗口与粒度语义 → 保留基础聚合或丢弃"],
        ["TIME_SPINE_LOSS / AGG_TIME_DIMENSION_LOSS", "转换器“从不猜”时间维度：宁可报损失，也不编造"],
        ["COUNT → SUM(CASE …)（MetricFlow 规则）", "第 11 篇执行检查：空表时 0 变 NULL（DIFFERENT）"],
    ], "dark", 12, row_h=34)
    d.save("12-dbt-mapping.svg")


def databricks():
    d = Diagram(1260, 700, "Databricks：不只是转换器，而是 L3 查询编译器", "compile_ossie_wide_table_query(model, query)：每个数据集一个 Metric View，再按第 02 篇的降级规则组合")
    d.box(20, 90, 300, 150, ["输入", "Ossie 模型（compliance 的 retail_model）", "宽表查询（JSON 绑定，第 3.7 节）：", "dimensions: [customers.region]", "metrics: [revenue_per_customer,", "          returns.return_count]"], "blue", 12)
    d.box(380, 90, 400, 150, ["① 每个被读的数据集 → 临时 Metric View", "CREATE OR REPLACE TEMPORARY VIEW", "  retail_model__orders WITH METRICS", "  LANGUAGE YAML AS $$ version: '1.1' …", "字段 → dimension；数据集级指标 → measure", "模型级指标的组件 → c1、c2 …"], "orange", 12)
    d.box(840, 90, 400, 150, ["② 拆组件（第 5.2 节）", "revenue_per_customer =", "  CAST(SUM(orders.amount) AS DOUBLE)", "  / COUNT(DISTINCT customers.customer_id)", "→ c1 = SUM(amount)       家：orders", "→ c2 = COUNT(DISTINCT …) 家：customers"], "purple", 12)
    d.arrow(320, 165, 380, 165)
    d.arrow(780, 165, 840, 165)
    d.box(20, 280, 600, 250, ["③ 分支：每个家数据集一个 b_<dataset>", "b_orders    = orders LEFT JOIN customers → MEASURE(orders.c1)", "b_customers = customers                 → MEASURE(customers.c2)", "b_returns   = returns LEFT JOIN customers → MEASURE(returns.return_count)", "每个分支：SELECT 维度, 1 AS present, MEASURE(…) … GROUP BY 维度", "", "④ 空输入值：e_<dataset> = … WHERE FALSE", "分支在某个键上没有行 → 取 e_ 的值：SUM → NULL，COUNT → 0"], "white", 12, align="start")
    d.box(640, 280, 600, 250, ["⑤ 合并", "SELECT COALESCE(b_orders.region, b_customers.region, b_returns.region),", "  CAST(CASE WHEN b_orders.present IS NULL THEN e_orders.c1", "            ELSE b_orders.c1 END AS DOUBLE)", "  / CASE WHEN b_customers.present IS NULL … END,", "  CASE WHEN b_returns.present IS NULL … END", "FROM b_orders FULL JOIN b_customers", "  ON … IS NOT DISTINCT FROM …", "FULL JOIN b_returns ON COALESCE(…) IS NOT DISTINCT FROM …", "CROSS JOIN e_orders, e_customers, e_returns"], "green", 12, align="start", mono=False)
    d.arrow(620, 405, 640, 405)
    d.note(20, 560, 1220, 110, ["为什么值得单独一节：", "· 它把第 02 篇的 L3 降级（分支、present 标记、IS NOT DISTINCT FROM、空输入值）落到了一个真实引擎上，产物可以在 Databricks 上执行；", "· tests/fixtures/expected/query/ 保存了 compliance 每个案例的期望语句；多视图分支需要 Databricks Runtime 19.12+；", "· 其余子命令：to-databricks（原样）、from-databricks（补全可移植表达式）、deploy（写入 Unity Catalog）、wrap（把一个 Metric View 包成 Ossie 模型）。"], 12)
    d.save("12-databricks.svg")


def dialects():
    d = Diagram(1260, 600, "“非 SQL 表达式语言”怎么进 Ossie：双写策略", "原文进 nonportable_dialects（保证自己往返无损），能翻译的再写一份 SQL（让别的辐条能用）")
    rows = [
        ("Sigma", "SIGMA", "Sum([Orders/Amount])、If([Status] = \"closed\", 1, 0)", "递归下降解析器 → sqlglot 语法树 → SQL；反向从语法树写回公式", "RunningSum 等表计算不翻译", "blue"),
        ("GoodData", "MAQL", "{label/orders.region}、{fact/orders.amount}", "字段同时写 ANSI_SQL + MAQL；导出时用 MAQL 判断是 fact 还是 attribute", "指标 MAQL 不翻译成 SQL", "teal"),
        ("Holistics", "HOLISTICS_AQL", "AML 的 @sql 体（{{ … }} 插值）", "AQL 原样携带；Holistics SQL 与 Ossie SQL 是“两种 SQL”", "不把 AQL 翻译成 SQL，也不跨方言改写", "orange"),
        ("Microsoft（第 13 篇）", "DAX", "Revenue = SUM(Sales[Amount])", "DAX 解析器 / 目录；可选 --translate-dax", "translate 是 opt-in 模式", "purple"),
        ("ThoughtSpot（第 13 篇）", "THOUGHTSPOT", "TML 公式", "#351 注册方言", "—", "pink"),
    ]
    y = 90
    for name, tok, ex, how, lim, color in rows:
        d.box(20, y, 180, 80, [name, tok], color, 13)
        d.box(210, y, 330, 80, ["原生写法", ex], "white", 11)
        d.box(550, y, 420, 80, ["转换器做法", how], "white", 11)
        d.box(980, y, 260, 80, ["边界", lim], "gray", 11)
        y += 92
    d.note(20, 560, 1220, 30, ["对照第 10 篇：dbt 这类“位置回退”的辐条会把第一个可用条目拿来用，而 SQL 系辐条只会用 SQL 条目（dbt 的 _sql_dialect 显式排除 DAX/MDX/MAQL/TABLEAU/SIGMA/THOUGHTSPOT）。"], 11)
    d.save("12-dialects.svg")


def code_native():
    d = Diagram(1260, 520, "semantido 与 SLayer：两种“没有文件格式”的辐条", "源头是代码（semantido）或源头就是 Ossie（SLayer）")
    d.group(20, 80, 600, 400, "semantido：语义层写在 SQLAlchemy 模型的装饰器上", "purple")
    d.box(40, 120, 260, 120, ["models.py", "@semantic_table(...)", "class Order(Base): …", "concept= / <col>_concept", "CONCEPT_REGISTRY"], "white", 12, mono=False)
    d.box(340, 120, 260, 120, ["semantido-to-ossie", "import 模块", "sync_semantic_layer()", "→ apache-ossie 类型化对象", "→ Ossie YAML"], "purple", 12)
    d.arrow(300, 180, 340, 180)
    d.box(40, 280, 560, 170, ["ossie-to-semantido：反方向是“代码生成”", "Ossie YAML → generated_model_<name>.py", "（带 @semantic_table 装饰的模型 + build_registry() 函数）", "", "概念注册表（定义、关系、外部映射、粒度）", "作为模型级扩展随 Ossie 往返"], "white", 12)
    d.group(660, 80, 580, 400, "SLayer：原生格式就是 Ossie", "teal")
    d.box(680, 120, 540, 110, ["slayer/ 目录里没有 src", "pyproject.toml：motley-slayer==2.0.0", "命令：slayer ossie-roundtrip in.yaml out.yaml", "（导入到临时 SLayer 存储再导出，不碰用户的存储）"], "teal", 12)
    d.box(680, 250, 540, 200, ["interop 里的登记", "native_format: ossie", "import 与 export 都是同一个往返命令", "", "测试：TPC-DS 与 Flights 往返后，", "每个 dataset / field / metric / relationship", "都以同名回来", "", "→ “登记而不实现”：让第三方的原生支持也进入矩阵"], "white", 12)
    d.save("12-code-native.svg")
