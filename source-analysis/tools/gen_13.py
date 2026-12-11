"""Diagrams for 13-converters-重型转换器-ThoughtSpot-Microsoft-Tableau-Salesforce.md."""

from svgkit import Diagram


def overview():
    d = Diagram(1260, 560, "四个“重型”转换器：体量、语言与立场", "它们面对的不是“另一种 YAML”，而是带自有公式语言、自有对象模型、自有部署形态的成熟 BI 产品")
    head = ["", "ThoughtSpot", "Microsoft（Power BI）", "Tableau", "Salesforce"]
    rows = [
        ["实现语言 / 规模", "Python · 约 1.5 万行 · 45 个测试文件", "Python · 约 7.4 千行 · 19 个测试文件", "Python · 约 4.8 千行 · 22 个测试文件", "Java 21 + Maven · 约 5.7 千行"],
        ["原生格式", "TML：1 个 model + N 个 table / sql_view", "TMSL model.bim · TMDL · PBIP 目录", ".tds / .twb / .tdsx / .twbx（XML）", "Semantic Model JSON（Data Cloud）"],
        ["厂商公式语言", "TML 公式（sum ( [t::c] )）", "DAX", "Tableau 计算（LOD / 表计算）", "Tua（Tableau 系公式）"],
        ["方言名", "THOUGHTSPOT", "DAX 方言条目 + POWER_BI 扩展", "TABLEAU", "TABLEAU（导入时打标）"],
        ["表达式立场", "146 个构造逐一编目：原生 / 透传 / 无形式", "“表达式从不被改写”：不能精确翻译 → BLANK()", "能译则译，不能则 parked / dropped", "按方言优先级选；首选无效即失败"],
        ["损失报告", "IssueLog：code + severity + remedy", "UserWarning + --report JSON", ".loss.json：63 种 kind，4 类 category", "异常 + 退出码 0–4"],
        ["严格模式", "ERROR 即退出码 1", "--strict：有构造无法忠实转换即非零退出", "--strict / --strict-kinds", "Schema 校验失败即失败"],
    ]
    d.table(20, 84, [170, 260, 260, 260, 270], [head] + rows, "dark", 12, row_h=46)
    d.note(20, 470, 1220, 70, ["共同点：每一个都把“丢了什么”变成结构化、可机读的记录（code / kind / severity / remedy），并把“猜”列为禁止事项。",
                                "差异点：它们对“翻译不了的表达式”给出了四种截然不同的处理——正是本文要逐一拆解的设计取舍。"], 12)
    d.save("13-overview.svg")


def ts_docs():
    d = Diagram(1260, 600, "ThoughtSpot：一个 Ossie 模型 ⇄ 1 + N 份 TML 文档", "to-tml 先写表、后写模型；to-ossie 读入 model TML 以及它引用的 table / sql_view TML")
    d.box(20, 200, 260, 190, ["Ossie 语义模型", "datasets[]（N 个）", "fields / metrics", "relationships[]", "unique_keys（主键）", "ai_context"], "blue", 13)
    d.box(380, 80, 330, 120, ["<dataset>.table.tml  × N", "table: db / schema / db_table", "columns: db_column_properties.data_type", "（INT64 / DOUBLE / VARCHAR …）"], "orange", 12)
    d.box(380, 230, 330, 110, ["<dataset>.sql_view.tml", "source 是 SQL 查询的数据集", "sql_view: sql_query + 列"], "orange", 12)
    d.box(380, 370, 330, 170, ["<model>.model.tml  × 1", "model_tables: 每表 joins（with / on / type）", "columns: column_type ATTRIBUTE / MEASURE", "formulas: id / name / expr", "synonyms（来自 ai_context）"], "orange", 12)
    d.arrow(280, 260, 380, 140, "to-tml")
    d.arrow(280, 295, 380, 285)
    d.arrow(280, 330, 380, 440)
    d.box(800, 80, 440, 200, ["TML 没有、而 Ossie 有的", "· 主键：TML 没有 key 概念", "  → 导入时从“对一”的 join 反推键", "  → 导出时键无处可写：TS-MODEL-DATASET-KEY-UNUSED", "· join 类型：Ossie 关系没有该字段", "  → 导出假定 LEFT_OUTER（TS-JOIN-TYPE-ASSUMED）", "· ai_context：只有 synonyms 能落地"], "yellow", 12)
    d.box(800, 300, 440, 240, ["TML 有、而 Ossie 没有的（覆盖矩阵 L1–L6）", "L1 guid / obj_id：不携带，回程即新对象", "L2 RLS 规则：安全相关 → ERROR", "L3 Answers / Liveboards：超出语义模型范围", "L4 Spotter coaching：需在目标端重建", "L5 aggregated_models：查询路由失效（仅 issue 提示）", "L6 Worksheet / View / Alias：转换其指向的 Model", "其余 TML 独有属性 → THOUGHTSPOT 扩展（带见证的 stash）"], "gray", 12)
    d.note(20, 556, 1220, 32, ["CLI：ossie-thoughtspot to-tml <ossie.yaml> -o <dir> [--issues f.json]；ossie-thoughtspot to-ossie <tml>... -o <out.yaml>；没有 --force 时绝不覆盖已有文件"], 12)
    d.save("13-ts-docs.svg")


def ts_expr():
    d = Diagram(1260, 660, "ThoughtSpot 表达式：读的顺序、写的形态、146 个构造的编目", "THOUGHTSPOT 方言由 apache/ossie#351（2026-09-01）注册；读取顺序遵循 converters#79：先读两处（sql 与 nonportable_dialects），再谈写新形式")
    d.group(20, 80, 600, 290, "导出（to-tml）：从 Ossie 表达式中选哪一条？", "blue")
    steps = [("① THOUGHTSPOT 条目", "原样作为 TML 公式（最权威）", "green"),
             ("② sql 条目", "存在即取代其余所有条目", "blue"),
             ("③ 被取代的兄弟条目", "不作为回退使用——避免语义静默漂移", "red")]
    for i, (a, b, c) in enumerate(steps):
        d.box(40, 120 + i * 80, 560, 64, [a, b], c, 12)
    d.group(640, 80, 600, 290, "导入（to-ossie）：TML 公式写成什么？", "orange")
    d.box(660, 120, 560, 64, ["总是写一条 THOUGHTSPOT 条目", "TML 公式原文，回程无损"], "orange", 12)
    d.box(660, 200, 560, 64, ["仅当整条公式是“裸列引用”时", "额外写 ANSI_SQL 兄弟条目，并同时写顶层 sql"], "green", 12)
    d.box(660, 280, 560, 64, ["其余形状一律只写 THOUGHTSPOT + 一条 issue", "函数、运算、参数、公式互引都不“翻”成 SQL"], "red", 12)
    d.table(20, 392, [300, 140, 780], [
        ["表达式目录 expressions/catalog.py", "数量", "含义"],
        ["原生（native）", "108", "有对应的 TML 函数 / 运算符，直接渲染"],
        ["透传（sql_*_op）", "37", "用 sql_string_op / sql_int_op … 把 SQL 片段交给数据库执行，记 WARNING"],
        ["无形式（EXISTS_IN）", "1", "ThoughtSpot 没有任何可导入的写法，记 ERROR"],
        ["合计", "146", "Ossie 表达式语法的全部构造都被显式编目——没有“未知”分支"],
    ], "dark", 12, row_h=34, highlight={4: "yellow"})
    d.note(20, 572, 1220, 70, ["实测（TPC-DS）：SUM(a)/COUNT(DISTINCT b) → (sum ( [store_sales::ss_ext_sales_price] )) / (unique count ( [customer::c_customer_sk] ))",
                                "SUM(a)/NULLIF(SUM(b),0) → … / (if ( (sum ( [store::s_number_employees] )) = 0 ) then null else (sum ( … )))；三个窗口指标 → TS-MODEL-METRIC-UNTRANSLATABLE（ERROR）"], 12)
    d.save("13-ts-expr.svg")


def ts_issues():
    d = Diagram(1260, 600, "实测：ossie-thoughtspot to-tml TPC-DS → 43 条 issue", "输出 6 个文件（5 个 table.tml + 1 个 model.tml）；有 ERROR 时进程退出码为 1，但文件照常写出")
    data = [
        ("TS-MODEL-METRIC-DATATYPE-UNWRITABLE", 6, "WARNING"),
        ("TS-DATASET-CONNECTION-MISSING", 5, "WARNING"),
        ("TS-DATASET-AI-CONTEXT-UNSUPPORTED", 5, "WARNING"),
        ("TS-MODEL-METRIC-AGGREGATION-CONVENTION", 4, "INFO"),
        ("TS-JOIN-AI-CONTEXT-UNSUPPORTED", 4, "WARNING"),
        ("TS-JOIN-TYPE-ASSUMED", 4, "WARNING"),
        ("TS-FIELD-IS-TIME-DROPPED", 3, "INFO"),
        ("TS-EXPR-ANSI-UNMATCHED", 3, "WARNING"),
        ("TS-MODEL-METRIC-UNTRANSLATABLE", 3, "ERROR"),
        ("TS-MODEL-DATASET-KEY-UNUSED", 3, "WARNING"),
        ("TS-VENDOR-EXTENSIONS-DROPPED", 1, "INFO"),
        ("TS-MODEL-AI-CONTEXT-UNSUPPORTED", 1, "WARNING"),
        ("TS-MODEL-FIELD-DATATYPE-UNWRITABLE", 1, "WARNING"),
    ]
    col = {"WARNING": "orange", "INFO": "blue", "ERROR": "red"}
    y = 84
    for code, n, sev in data:
        d.text(330, y + 21, code, 12, anchor="end", mono=True)
        d.box(340, y + 4, n * 70, 26, [str(n)], col[sev], 12, rx=4, shadow=False)
        d.text(340 + n * 70 + 10, y + 21, sev, 11, anchor="start", color="#6b7280")
        y += 34
    d.box(880, 84, 360, 150, ["按严重度", "WARNING 32 条", "INFO 8 条", "ERROR 3 条（三个窗口指标）"], "white", 13)
    d.box(880, 250, 360, 200, ["读法", "INFO：约定性调整，不改结果", "（如“公式已聚合，列聚合方式设为一致”）", "WARNING：信息丢失或被假定", "（join 类型、连接、datatype、ai_context）", "ERROR：输出缺少消费者需要的内容", "（指标整条不写入模型）"], "gray", 12)
    d.note(20, 556, 1220, 30, ["每条 issue = {code, severity, message, object_ref（如 metric:cumulative_sales）, remedy}；写到 --issues 文件，否则写 stderr，绝不混入文档输出"], 12)
    d.save("13-ts-issues.svg")


def ms_arch():
    d = Diagram(1260, 640, "Microsoft 转换器的模块架构", "两条方向 + 两个窄翻译器 + 三种容器格式 + 一个可选的真引擎校验")
    d.box(20, 90, 230, 110, ["输入：Ossie YAML", "（也接受 Snowflake", "Semantic View 0.1.1 数组）"], "blue", 12)
    d.box(20, 400, 230, 130, ["输入：Power BI", "model.bim（TMSL JSON）", "PBIP 文件夹", "（*.SemanticModel）"], "orange", 12)
    d.box(330, 90, 300, 110, ["ossie_to_semantic_model.py", "1352 行", "数据集 → 表 · 字段 → 列", "指标 → measure · 关系 → relationship"], "purple", 12)
    d.box(330, 400, 300, 130, ["semantic_model_to_ossie.py", "1146 行", "表 / 列 / measure / 关系 → Ossie", "未建模的 TMSL 属性 → POWER_BI 扩展", "（deny-list 式保留）"], "purple", 12)
    d.box(700, 90, 250, 110, ["_sql_to_dax.py（272）", "“刻意狭窄”的 SQL→DAX", "单聚合 · 比值 DIVIDE", "字符串拼接 &"], "green", 12)
    d.box(700, 400, 250, 130, ["--translate-dax（可选）", "_dax_parser.py（369）", "_dax_catalog.py（518）", "_dax_to_sql.py（1548）", "只做精确翻译"], "green", 12)
    d.box(1020, 60, 220, 60, ["tom.py（261）", "TMSL / TMDL 对象模型 + 离线结构校验"], "teal", 11)
    d.box(1020, 150, 220, 150, ["engine.py（570，可选）", "validate_with_engine：", "① 分区改写为样例 M 字面量", "② 发布到 Fabric 工作区", "③ 刷新 = 真正编译 DAX", "④ 逐个求值 measure ⑤ 删除"], "red", 11)
    d.box(1020, 320, 220, 60, ["pbip_export.py（171）", "写 PBIP 文件夹"], "teal", 12)
    d.box(20, 250, 230, 70, ["pbip.py（215）", "读 PBIP 文件夹 → TMSL"], "teal", 12)
    d.arrow(250, 145, 330, 145)
    d.arrow(630, 145, 700, 145, "表达式")
    d.arrow(950, 115, 1020, 90)
    d.arrow(950, 190, 1020, 330)
    d.arrow(1130, 120, 1130, 150)
    d.arrow(250, 465, 330, 465)
    d.arrow(630, 465, 700, 465, "DAX")
    d.arrow(135, 320, 135, 400)
    d.box(330, 240, 600, 120, ["共享：_common.py · _report.py · cli.py", "CLI：ossie-microsoft import | export  [--strict] [--report r.json] [--pbip] [--translate-dax] [--source-bindings]", "数据类型：Decimal → decimal（定点 4 位小数，记警告）；只有 dateTime 一种时间类型",
                                  "--source-bindings：为 Snowflake Import 模式生成真实的 M 分区"], "gray", 12)
    d.note(20, 560, 1220, 60, ["“损失”的报告方式：Python UserWarning 指明对象与原因（调用方可用 warnings.catch_warnings + simplefilter(\"error\") 升级为异常），",
                                "--report 再把同一批事件写成 JSON：{kind, status, reason}，例如 status = unsupported_vendor 表示他厂商扩展被丢弃"], 12)
    d.save("13-ms-arch.svg")


def ms_never_rewrite():
    d = Diagram(1260, 620, "“表达式从不被改写”：Microsoft 导出时一条指标的命运", "能被“唯一无歧义”地翻成 DAX 才翻；否则写一个 BLANK() measure，把原文与方言放进 annotations")
    d.box(20, 90, 260, 90, ["Ossie 指标", "expression 的若干方言条目"], "blue", 13)
    d.box(360, 90, 300, 90, ["有 DAX 方言条目？", "优先级：DAX > sql > ANSI_SQL > OSSIE_SQL_2026"], "white", 12)
    d.box(360, 230, 300, 90, ["SQL 是否落在窄翻译器的范围？", "单列单聚合 · 聚合之比 · 拼接"], "white", 12)
    d.box(760, 90, 480, 90, ["原样作为 DAX measure", "（从 Power BI 导入的模型回程时走这里）"], "green", 12)
    d.box(760, 230, 480, 90, ["精确翻译（实测）", "SUM('store_sales'[ss_ext_sales_price])", "DIVIDE(SUM(…), DISTINCTCOUNTNOBLANK('customer'[c_customer_sk]))", "NULLIF(x,0) 的分母 → DIVIDE 天然返回 BLANK"], "green", 11)
    d.box(760, 370, 480, 140, ["BLANK() measure（实测：3 个窗口指标）", "expression: BLANK()", "annotations:", "  OssieExpressionDialect = OSSIE_SQL_2026", "  OssieExpression = SUM(SUM(…)) OVER (ORDER BY …)", "  OssieAIContext = {\"synonyms\": […]}"], "yellow", 11)
    d.arrow(280, 135, 360, 135)
    d.arrow(660, 135, 760, 135, "是")
    d.arrow(510, 180, 510, 230, "否")
    d.arrow(660, 275, 760, 275, "是")
    d.path([(510, 320), (510, 440), (760, 440)], "否：不猜", label_at=(600, 432))
    d.box(20, 370, 400, 140, ["为什么不“尽量翻”？", "Power BI 只把 measure 当 DAX 求值。", "一个“差不多对”的 DAX 会产生", "看起来合理但错误的数字；", "BLANK() 则一眼可见，且原文", "完整保留，回程可以原样还原。"], "gray", 12)
    d.note(20, 530, 1220, 72, ["细节：COUNT(DISTINCT x) 翻成 DISTINCTCOUNTNOBLANK 而不是 DISTINCTCOUNT——后者会把空值算作一个额外的值（+1），与 SQL 语义不同。",
                                "反向 --translate-dax 同理：STDEV.P / VAR.P 等无法精确对应的函数拒绝翻译；定点小数的舍入行为不被复刻，而是记录为已知差异。"], 12)
    d.save("13-ms-never-rewrite.svg")


def tableau_loss():
    d = Diagram(1260, 640, "Tableau：63 种损失 kind，按“信息去哪了”分成 4 类", "losses.py 的 CATALOG 为每个 kind 固定 category、默认 severity 与 remedy；--strict 在 error 时失败，--strict-kinds 可按 kind 精确指定")
    cats = [
        ("preserved（12）", "stash 后由 to-tds 原样写回，往返无损", ["group · set · hierarchy", "parameters · initial_sql"], "green"),
        ("parked（14）", "停放在 TABLEAU 扩展，可还原但 Ossie 不可用", ["lod · table_calc · rawsql", "parameter_ref · folder"], "teal"),
        ("approximated（25）", "转成“接近但不完全相同”的东西", ["lod_translated · bin · union", "datatype_defaulted"], "orange"),
        ("dropped（12）", "不转换，只留下损失记录", ["row_level_security · blend", "dataset_metric · untranslatable_expression"], "red"),
    ]
    for i, (a, b, c, col) in enumerate(cats):
        x = 20 + i * 307
        d.box(x, 90, 290, 150, [a, b, ""] + c, col, 12)
    d.table(20, 266, [180, 160, 880], [
        ["严重度", "数量", "含义（模块文档字符串）"],
        ["info", "22", "无害的记账信息"],
        ["warning", "34", "信息丢失或被改变"],
        ["error", "7", "输出缺少消费者很可能需要的内容（--strict 因此失败）"],
    ], "dark", 12, row_h=32)
    d.box(20, 410, 590, 140, ["每条损失记录（*.loss.json）", "{kind, name, detail, category, severity, remedy, stashed}", "remedy 是给人的“下一步怎么办”，例如：", "“Provide a TABLEAU-dialect expression or", " simplify the SQL expression.”"], "white", 12)
    d.box(650, 410, 590, 140, ["实测：to-tds TPC-DS（Snowflake）→ losses=6，退出码 0", "dataset_metric × 1：total_quantity（数据集级、非 COUNT(*)）", "untranslatable_expression × 3：三个窗口指标", "datatype_defaulted × 2：d_quarter_name / d_moy", "（未加 --strict，所以 error 级损失不改变退出码）"], "yellow", 12)
    d.note(20, 570, 1220, 50, ["stash 带“见证”（witness）：模型被改过后 stash 不再匹配 → 忽略 stash、使用当前值，并记 stash_stale；",
                                "RAWSQL 默认 parked；仅当它只引用单数据集可解析列且不含聚合时，才把内层 SQL 作为仓库表达式（rawsql_translated，approximated）"], 12)
    d.save("13-tableau-loss.svg")


def tableau_flow():
    d = Diagram(1260, 560, "Tableau 转换器的两条路径", "convert：Tableau 文件 → Ossie；to-tds：Ossie → Tableau 逻辑层 TDS（仅 Snowflake / BigQuery 两种仓库）")
    d.box(20, 90, 230, 130, ["输入", ".tds / .twb", ".tdsx / .twbx（zip）", "或一个目录"], "orange", 12)
    d.box(300, 90, 260, 130, ["安全读入", "归档在内存中读取", "拒绝 DOCTYPE / ENTITY（XXE）", "拒绝 >256 MiB 的成员"], "red", 12)
    d.box(610, 90, 300, 130, ["convert.py（1955 行）", "每个 <datasource> → 一份 Ossie 文档", "warehouse.py：按连接类识别仓库", "calc_parser.py（1116）：公式 → AST"], "purple", 12)
    d.box(960, 90, 280, 130, ["输出", "<name>.ossie.yaml", "<name>.loss.json", "OK / WARN / SKIP / FAIL 一行摘要"], "blue", 12)
    d.arrow(250, 155, 300, 155)
    d.arrow(560, 155, 610, 155)
    d.arrow(910, 155, 960, 155)
    d.box(20, 290, 230, 130, ["输入", "Ossie YAML", "+ --server / --warehouse", "+ --database / --schema"], "blue", 12)
    d.box(300, 290, 260, 130, ["表达式选择", "TABLEAU 方言条目优先", "否则把 SQL 译成 Tableau 计算", "（calc_catalog.py 190 行）"], "teal", 12)
    d.box(610, 290, 300, 130, ["tds_writer.py（779 行）", "<object> 逻辑表 + <relationship>", "<calculation class=tableau formula=…>", "还原 stash（层级、集合、参数…）"], "purple", 12)
    d.box(960, 290, 280, 130, ["输出", "<name>.tds", "<name>.tds.loss.json"], "orange", 12)
    d.arrow(250, 355, 300, 355)
    d.arrow(560, 355, 610, 355)
    d.arrow(910, 355, 960, 355)
    d.note(20, 450, 1220, 90, ["实测公式：SUM(a)/COUNT(DISTINCT b) → SUM([ss_ext_sales_price]) / COUNTD([c_customer_sk])；拼接 → [c_first_name] + ' ' + [c_last_name]",
                                "NULLIF 分母 → IF SUM([s_number_employees]) = 0 THEN NULL ELSE SUM([s_number_employees]) END",
                                "LOD 的整式 {FIXED : AGG(x)} 会同时产出 TABLEAU 形式与窗口 SQL 形式（lod_translated）；Snowflake 语义视图拒绝窗口指标，所以那里只保留 TABLEAU 形式"], 12)
    d.save("13-tableau-flow.svg")


def sf_pipeline():
    d = Diagram(1260, 640, "Salesforce（Java）：可配置的处理器流水线 + 映射表", "ossie-salesforce-converter-config.yaml 为两个方向各列出同样顺序的五个 Handler；mappings.yaml 只放“直通”的属性映射")
    d.box(20, 90, 220, 100, ["OssieSalesforceConverter", "java -jar … toOssie | toSF", "退出码 0–4"], "dark", 12)
    d.box(280, 90, 220, 100, ["SchemaValidator", "输入先过 JSON Schema", "（Salesforce schema 需手动下载）"], "red", 12)
    d.box(540, 90, 220, 100, ["PipelineConfigLoader", "HandlerFactory", "DirectionConfig"], "gray", 12)
    d.arrow(240, 140, 280, 140)
    d.arrow(500, 140, 540, 140)
    hs = [("DatasetMappingHandler", "180 行"), ("FieldMappingHandler", "905 行"), ("RelationshipMappingHandler", "457 行"),
          ("MetricMappingHandler", "222 行"), ("SemanticModelMappingHandler", "162 行")]
    for i, (n, l) in enumerate(hs):
        x = 20 + i * 246
        d.box(x, 240, 226, 70, [n, l], "purple", 12)
        if i:
            d.arrow(x - 20, 275, x, 275)
    d.arrow(650, 190, 650, 240)
    d.box(20, 340, 380, 130, ["GenericMappingEngine + mappings.yaml", "name → apiName", "datasets → semanticDataObjects", "metrics → semanticCalculatedMeasurements"], "teal", 12)
    d.box(430, 340, 380, 130, ["CustomExtensionHandler（347 行）", "SALESFORCE 扩展 ⇄ 无 Ossie 对应的属性", "导入时 HTML 转义的公式先解码", "导入的表达式打上 TABLEAU 方言"], "orange", 12)
    d.box(840, 340, 400, 130, ["MetricExpressionTranslator（331 行）", "方言优先级：TABLEAU > SNOWFLAKE", "  > ANSI_SQL > OSSIE_SQL_2026", "首选条目无效 → 失败（不静默降级）"], "blue", 12)
    d.table(20, 496, [300, 340, 580], [
        ["SQL", "Tua", "说明"],
        ["COUNT(DISTINCT x)", "COUNTD(x)", "Tableau 系专有聚合"],
        ["CASE WHEN … THEN … END", "IF … THEN … ELSEIF … END", "逐分支改写"],
        ["COALESCE(a, b, c) / NULLIF", "IFNULL(a, IFNULL(b, c)) / IF … THEN NULL", "嵌套展开；CEIL → CEILING"],
    ], "dark", 12, row_h=30)
    d.save("13-sf-pipeline.svg")


def compare():
    d = Diagram(1260, 640, "同一份 TPC-DS，四种目标语言：同一条指标被怎样写出来", "左列是 Ossie 原文（sql 条目），其余各列是本次真实运行的输出")
    head = ["Ossie（sql）", "ThoughtSpot TML", "Power BI DAX", "Tableau 计算"]
    rows = [
        ["SUM(ss_ext_sales_price)", "sum ( [store_sales::ss_ext_sales_price] )", "SUM('store_sales'[ss_ext_sales_price])", "SUM([ss_ext_sales_price])"],
        ["SUM(a) / COUNT(DISTINCT c_customer_sk)", "(sum ( a )) / (unique count ( c ))", "DIVIDE(SUM(a), DISTINCTCOUNTNOBLANK(c))", "SUM(a) / COUNTD(c)"],
        ["SUM(a) / NULLIF(SUM(e), 0)", "… / (if ( sum(e) = 0 ) then null else sum(e))", "DIVIDE(SUM(a), SUM(e))", "… / IF SUM(e) = 0 THEN NULL ELSE SUM(e) END"],
        ["c_first_name || ' ' || c_last_name", "concat ( concat ( f , ' ' ) , l )", "f & \" \" & l（计算列）", "[c_first_name] + ' ' + [c_last_name]"],
        ["SUM(SUM(x)) OVER (ORDER BY d)", "不写入（ERROR）", "BLANK() + annotations", "不写入（error 级损失）"],
        ["RANK() OVER (PARTITION BY …)", "不写入（ERROR）", "BLANK() + annotations", "不写入（error 级损失）"],
        ["数据集级 total_quantity", "写入（metric:store_sales.total_quantity）", "写入（store_sales 表上）", "不写入（dataset_metric）"],
    ]
    d.table(20, 84, [300, 320, 300, 300], [head] + rows, "dark", 11, row_h=44, highlight={5: "red", 6: "red", 7: "yellow"})
    d.note(20, 450, 1220, 170, ["观察：", "① 简单聚合与比值，四种语言都能“精确”表达——分歧只在语法（unique count / DISTINCTCOUNTNOBLANK / COUNTD）。",
                                "② 除零保护：TML 与 Tableau 逐字保留 NULLIF 的语义，DAX 用 DIVIDE（分母为 0 时返回 BLANK）——三者结果相同，写法不同。",
                                "③ 窗口指标是共同的“断层”：没有一个目标能在 measure 层精确表达，于是两个选择“不写”、一个选择“写占位符并保留原文”。",
                                "④ Tableau 不把计算限定在逻辑表上，所以数据集级指标只有第一个 COUNT(*) 能成为表的计数列，其余都要求挪到模型级。",
                                "→ 这正是第 11 篇 interop 框架用 LOSSY / FAIL 等级量化的东西：差别不在“谁更好”，而在“谁诚实地告诉你丢了什么”。"], 12)
    d.save("13-compare.svg")


ALL = [overview, ts_docs, ts_expr, ts_issues, ms_arch, ms_never_rewrite, tableau_loss, tableau_flow, sf_pipeline, compare]
