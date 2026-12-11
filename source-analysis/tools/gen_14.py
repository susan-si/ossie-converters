"""Diagrams for 14-converters-本体族与目录类转换器.md."""

from svgkit import Diagram


def family():
    d = Diagram(1260, 660, "本体族转换器的依赖结构", "一个共享的运行时包 ontology/，加上围绕它的辐条；另有两个“自己生成本体”的转换器与三个目录类转换器")
    d.box(470, 250, 320, 150, ["ontology/（apache-ossie-ontology）", "约 6.1 千行", "运行时本体模型 OssieOntology", "公式解析器（ply）· 推理器", "SQL 标量子集解析"], "purple", 13)
    d.box(470, 90, 320, 90, ["ossie/python（apache-ossie SDK）", "OssieOntologyModel 等 Pydantic DTO"], "blue", 12)
    d.arrow(630, 180, 630, 250, "依赖")
    spokes = [
        (40, 120, "palantir（2.6 千行）", "Palantir 本体导出 → Ossie", "orange", (470, 280)),
        (40, 280, "relationalai（2.1 千行）", "Ossie → PyRel 代码（专有 SDK，需显式 extra）", "orange", (470, 325)),
        (40, 440, "linkml（248 行）", "LinkML ⇄ Ossie", "teal", (470, 370)),
        (920, 120, "owl（307 行）", "OWL 2 ⇄ Ossie（经 LinkML）", "teal", (790, 280)),
        (920, 280, "rdfs（297 行）", "RDFS ⇄ Ossie（经 LinkML）", "teal", (790, 325)),
        (920, 440, "shacl（139 行）", "Ossie → SHACL（经 LinkML）", "teal", (790, 370)),
    ]
    for x, y, a, b, c, (tx, ty) in spokes:
        d.box(x, y, 300, 80, [a, b], c, 12)
        sx = x + 300 if x < 470 else x
        d.arrow(sx, y + 40, tx, ty)
    d.box(390, 470, 480, 66, ["owl / rdfs / shacl / linkml 都只是薄包装：", "真正的映射在 ohi LinkML（neverblink-linkml，原生编译）"], "white", 12, first_bold=False)
    d.group(20, 560, 600, 84, "自己生成 ontology + mapping 文档（不依赖 ontology/ 包）", "gray")
    d.pill(40, 600, "nvidia：PyYAML + sqlglot，4 千行", "green")
    d.pill(330, 600, "celonis：SDK + jsonschema，1.7 千行", "green")
    d.group(640, 560, 600, 84, "目录 / 治理类（只到 L1 数据集层）", "gray")
    d.pill(660, 600, "atlan：指标注册表 ⇄", "yellow")
    d.pill(860, 600, "ataccama：只导入", "yellow")
    d.pill(1040, 600, "polaris（Java）：Iceberg ⇄", "yellow")
    d.save("14-family.svg")


def ontology_pkg():
    d = Diagram(1260, 640, "ontology/ 包内部：DTO ⇄ 运行时模型 ⇄ 公式 AST", "DTO 是“文件里长什么样”，运行时模型是“概念之间怎么连”；转换器只和运行时模型打交道")
    d.box(20, 90, 300, 150, ["ossie.models（SDK）", "OssieOntologyModel", "OssieConceptComponent", "OssieOntologyMapping …", "冻结的 Pydantic DTO"], "blue", 12)
    d.box(480, 90, 300, 150, ["运行时模型 model.py（1383 行）", "OssieOntology / OntologyComponent", "Concept · Relationship · Role", "SemanticModel · Dataset · Metric", "OntologyMapping（Concept/Object/Referent/Link）"], "purple", 12)
    d.arrow(320, 140, 480, 140, "spec_to_ossie（626 行）")
    d.arrow(480, 200, 320, 200, "ossie_to_spec（312 行）")
    d.box(940, 90, 300, 150, ["OntologyReasoner（160 行）", "以观察者身份挂在组件上", "哪些关系“构造”实体（identify_by）", "概念在类型层级中的位置", "extends 环：spec_to_ossie 拒绝", "palantir 打断（topological_sort_break_cycles）"], "green", 11)
    d.arrow(780, 165, 940, 165, "register()")
    d.box(20, 300, 560, 200, ["公式层 expr/formula（ply 词法 + 语法）", "derived_by / requires 的语言：", "Atom：ConceptRef · RelationshipRef · DatasetRef · DatasetField · Var · Literal", "逻辑：Negation · Conjunction · Disjunction · Exists", "聚合：AggExpr  AVG[Amount WHERE … GROUP BY Item, Store]", "点连接：DotJoinHandle  Transaction.registeredBy(Terminal).deployedTo.nr", "validator.py（399 行）：变量绑定、未绑定引用（UnboundRefFinder）"], "orange", 12)
    d.box(640, 300, 600, 200, ["SQL 标量子集 expr/sql", "“字段的名字是映射叫它的，表达式才是它读的”", "line_status 读 L_LINESTATUS；missing_line_status 是 \"L_LINESTATUS\" IS NULL", "支持：列（引号/不引号）、字面量、NULL、算术、||、比较、IS [NOT] NULL、AND/OR/NOT", "不支持：CASE、CAST、函数、表限定的列 → 转换失败并点名字段", "方言优先：SNOWFLAKE，然后 ANSI_SQL"], "teal", 12)
    d.arrow(630, 240, 300, 300, "Formula", dashed=True)
    d.arrow(630, 240, 940, 300, "DatasetField.expression", dashed=True)
    d.note(20, 530, 1220, 90, ["工厂注入：OssieParser / SpecToOssieConverter / PalantirToOssieConverter 都接受 formula_factory。",
                                "默认解析并校验为 AST（RelationalAI 需要 AST：未解析的公式会被跳过，永远到不了 PyRel）；传入朴素的 FormulaFactory 则保留原文。",
                                "ossie_ontology.spec（转换器自己的旧 DTO 副本）已弃用：名字仍可用，但每次导入都发 DeprecationWarning 指向 ossie.models 的替代者。"], 12)
    d.save("14-ontology-pkg.svg")


def palantir():
    d = Diagram(1260, 640, "Palantir → Ossie：从“对象类型 + 关系”推出概念、继承与映射", "输入：一个 .zip 或已解压目录（ontology.json + data_sets/*.json）；输出：ontology + ontology_mappings（内嵌语义模型）")
    d.box(20, 90, 360, 200, ["ontology.json", "objectTypes[]：id · displayName", "  properties[]：id · baseType", "  primaryKeys[]", "relations[]：oneToMany / manyToMany", "  / intermediary", "data_sets/*.json：表名 + 列"], "orange", 12)
    d.box(450, 90, 360, 200, ["PalantirToOssieConverter", "① 状态过滤（ACTIVE / ENDORSED / …）", "② 识别继承：M:1 且 主键↔主键 → extends", "③ 对象类型 → EntityType 概念", "④ 属性 → 概念关系（值类型角色）", "⑤ 关系 → 关系（M:1 / M:N / 中间对象）", "⑥ 数据集 + 映射（object / link mappings）"], "purple", 12)
    d.box(880, 90, 360, 200, ["Ossie（实测 retail_mini → 133 行）", "concept: Sale  identify_by [sale_id]", "  sale_id OneToOne · amount ManyToOne", "  sale_store → Store（ManyToOne）", "concept: Store identify_by [store_id]", "ontology_mappings: palantir_map", "  datasets Sale_sale_table / Store_store_table"], "blue", 12)
    d.arrow(380, 190, 450, 190)
    d.arrow(810, 190, 880, 190)
    d.table(20, 320, [250, 450, 520], [
        ["状态策略（可被子类覆盖的钩子）", "默认允许", "为什么"],
        ["对象类型 → 概念", "ACTIVE · ENDORSED · INTERMEDIARY", "实验性对象类型默认不进入本体"],
        ["属性 → 关系", "ACTIVE · EXPERIMENTAL · INTERMEDIARY", "属性错了只损失一条关系"],
        ["关系", "ACTIVE · INTERMEDIARY（+ 端点都 ACTIVE 的 EXPERIMENTAL）", "实验关系只在两端都稳定时才收"],
        ["子类型关系（继承）", "仅 ACTIVE", "继承会“重塑概念图”：子类型失去自己的标识，继承父类型的"],
    ], "dark", 12, row_h=34)
    d.note(20, 506, 1220, 116, ["继承的识别规则（_subtype_relations）：Palantir 没有子类型构造。若一条 M:1 关系的属性映射是“主键对主键”，",
                                "且“多”侧的每一个主键都被映射——那么“一”侧的每个实例也是“多”侧的实例、以相同方式标识——这正是 Ossie 的 extends。",
                                "只映射了部分复合键的，按普通外键处理（否则下游按 property_map 解析每个父主键时会抛出 KeyError）。",
                                "环：palantir 用 topological_sort_break_cycles 打断 extends 环并报告被移除的边；角色名按深度取 fst / snd / thd / frt。"], 12)
    d.save("14-palantir.svg")


def rai():
    d = Diagram(1260, 640, "Ossie 本体 → RelationalAI PyRel：把派生规则编译成逻辑程序", "左：retail.yaml 中的定义；右：测试快照里生成的 PyRel 源码（tests/snapshots/…/retail.py）")
    rows = [
        ("值类型 + 实体", "EmployeeNr: ValueType extends [Integer]\nEmployee: EntityType identify_by [nr]", "EmployeeNr = m.Concept(\"EmployeeNr\", extends=[Integer])\nEmployee.identify_by(Employee.nr)"),
        ("子类型", "Contractor extends [Employee]", "Contractor = m.Concept(\"Contractor\", extends=[Employee])"),
        ("关系 + 读法", "reportsTo  verbalizes '{Employee} reports to {Employee:mgr}'", "Employee.reportsTo = m.Property(f\"{Employee} reports to {Employee:mgr}\")"),
        ("映射 → 构造", "concept_mappings：Employee ← EMPLOYEES.EMPNR", "m.define(Employee.new(nr=db_schema_employees.EMPNR))"),
        ("派生（连接）", "transactionRegion derived_by\nregisteredBy(Terminal) AND deployedTo(Store) AND storeToRegion(Region)", "m.where(Transaction, Terminal, Transaction.registeredBy(Terminal), …,\n  Store.storeToRegion(Region)).define(Transaction.transactionRegion(Region))"),
        ("派生（聚合）", "amt == AVG[Amount WHERE … GROUP BY Item, Store]", "amt == avg(Amount).per(Item, Store).where(…)"),
        ("派生（子类型条件）", "CashPayment derived_by Payment.type == 'cash'", "m.where(Payment, Payment.type == \"cash\").define(CashPayment(Payment))"),
    ]
    y = 84
    d.text(140, y + 14, "构造", 13, weight="700")
    d.text(470, y + 14, "Ossie 本体（YAML）", 13, weight="700")
    d.text(950, y + 14, "PyRel（生成）", 13, weight="700")
    y += 28
    for name, a, b in rows:
        h = 58
        d.box(20, y, 200, h, [name], "gray", 12)
        d.box(230, y, 480, h, a.split("\n"), "blue", 11, mono=True, first_bold=False)
        d.box(720, y, 520, h, b.split("\n"), "purple", 11, mono=True, first_bold=False)
        y += h + 8
    d.note(20, y + 4, 1220, 640 - y - 16, ["table_provider：默认 warehouse_table 连到仓库读列类型（Snowflake 把不加引号的名字折成大写，只有读真表才能对）；",
                                           "declared_table 只按 Ossie 表达式声明列、离线运行——测试就这样跑（conftest 安装了网络守卫）。relationalai SDK 无许可证声明，只能通过 [relationalai] extra 显式选装。"], 12)
    d.save("14-rai.svg")


def linkml_hub():
    d = Diagram(1260, 640, "语义网四件套：都经过 LinkML 这座“中转站”", "Ossie ⇄ LinkML ⇄ OWL / RDFS / SHACL；每一跳都会丢东西，所以表达力越低的目标丢得越多")
    d.box(20, 240, 220, 120, ["Ossie 本体", "概念 · n 元关系 · 角色", "多重性 · identify_by", "requires · derived_by", "ontology_mappings"], "blue", 12)
    d.box(330, 240, 220, 120, ["LinkML schema", "class · slot", "cardinality · identifier", "（只支持部分约束表达式；", "derived_by 尚不支持）"], "teal", 12)
    d.arrow(240, 285, 330, 285, "linkml")
    d.arrow(330, 320, 240, 320)
    tg = [
        (650, 80, "OWL 2（⇄）", ["实体 → owl:Class + subClassOf", "关系 → Object/DatatypeProperty + 基数限制", "identify_by → owl:hasKey（单个 OneToOne → 必填）", "枚举值类型 → owl:oneOf；其余 → XSD + 范围"], "purple"),
        (650, 250, "RDFS（⇄）", ["实体 → rdfs:Class；关系 → rdf:Property", "多重性、requires、derived_by 全部丢失", "range 为空 / rdfs:Literal → Any"], "orange"),
        (650, 400, "SHACL（→）", ["实体 → sh:NodeShape；关系 → property shape", "子类型不连 subClassOf，而是重复父类的形状", "默认开放；closed=True 拒绝未声明属性"], "green"),
    ]
    for x, y, t, r, c in tg:
        d.box(x, y, 590, 130 if y != 400 else 110, [t] + r, c, 12)
        d.arrow(550, 300, x, y + 60)
    d.note(20, 530, 1220, 92, ["实测（retail.yaml → OWL → Ossie）：146 行 concept 声明回来只剩 69 行；EmployeeNr 等值类型被替换为 Integer；",
                                "identify_by [nr] 变成 requires [Employee.employee_nr]；reportsTo 变成 reports_to / employee_nr（LinkML 的命名规范化）；",
                                "警告：mapping 未读（1）、derived_by 未读（11）、“第一个之后的角色”不支持（14）、无法读取的约束表达式（4）。"], 12)
    d.save("14-linkml-hub.svg")


def three_docs():
    d = Diagram(1260, 620, "一个厂商模型 → 三份 Ossie 文档：core + ontology + mapping", "NVIDIA Auto Ontology 与 Celonis 都把“物理模型”和“业务概念”同时带进 Ossie，用独立的 mapping 文档连接两者")
    d.box(20, 200, 260, 170, ["厂商模型", "NVIDIA：data_layer（库/模式/表/列）", "        + semantic_layer（术语、分析）", "Celonis：objects · eventSources", "        · 关系 · SQL 绑定"], "orange", 12)
    d.box(380, 80, 400, 130, ["model.yaml（L1 core）", "datasets · fields · relationships · metrics", "NVIDIA：metric ⇄ custom analysis", "  SELECT SUM(…) AS \"total_sales\" FROM \"tpcds\".\"public\"…"], "blue", 12)
    d.box(380, 240, 400, 130, ["model.ontology.yaml（L4）", "concept: StoreSales  EntityType", "identify_by: [item, ss_ticket_number]", "← 复合主键里的外键被提升为实体引用"], "purple", 12)
    d.box(380, 400, 400, 130, ["model.mapping.yaml", "ontology_ref: ./nv.ontology.yaml", "semantic_model_ref: ./nv_back.yaml", "referent_mappings：item.i_item_sk ← store_sales.ss_item_sk"], "teal", 12)
    d.arrow(280, 260, 380, 145)
    d.arrow(280, 285, 380, 305)
    d.arrow(280, 310, 380, 465)
    d.arrow(580, 400, 580, 370, dashed=True)
    d.box(860, 80, 380, 200, ["NVIDIA 的往返保证", "Auto Ontology 自身就用这个转换器做 Ossie 导入导出", "ID：uuid5(固定命名空间, kind/…/name)", "→ 同一个对象每次得到同一个 ID", "SQL 与原生元数据经往返保留", "--embedded-ontology-output：", "把 mapping 内嵌进 ontology（给还不读 mapping 的工具）"], "green", 11)
    d.box(860, 300, 380, 230, ["Celonis 的约定", "celonis-to-ossie 一次写 3 个文件", "ossie-to-celonis 自动读取两个伴随文件", "只有一个伴随文件 → 报错；--core-only 跳过", "数据集名 = namespace/name（各段 URL 转义）", "同名 object 与 event source → 拒绝（会冲突）", "未知原生类型 → Opaque + 原类型进扩展"], "yellow", 11)
    d.note(20, 550, 1220, 52, ["实测：ossie-nvidia-auto-ontology export TPC-DS → 546 行 Auto Ontology（data_layer / semantic_layer / zones）；",
                                "再 import 回来：core 1005 行 + ontology 234 行 + mapping 149 行"], 12)
    d.save("14-three-docs.svg")


def catalogs():
    d = Diagram(1260, 660, "目录与治理类转换器：它们只碰 L1 的“形状”，并清楚写出碰不到什么", "Atlan（指标注册表）· Ataccama ONE（数据目录 / 数据质量）· Apache Polaris（Iceberg REST 目录）")
    d.box(20, 84, 400, 300, ["Atlan（⇄ + write-back，1.8 千行）", "输入：注册表 API 返回的 JSON（离线）", "import：", "· 过滤条件移进每个聚合：COUNT(CASE WHEN … THEN 1 END)", "· 参数绑定到默认值；列改写为 dataset.field", "· 整条查询 → 每个聚合输出一个指标", "· 代理需要的散文 → ATLAN.agent_context", "export：来自注册表的指标保留 id", "write-back：编辑 → 版本化的注册表补丁"], "orange", 11)
    d.box(440, 84, 380, 300, ["Ataccama ONE（只导入，1.8 千行）", "实时 REST：OAuth2 客户端凭据 + 游标分页", "范围：URN / 连接 / 源 / 位置过滤（并集）", "catalog item → dataset；attribute → field", "业务术语 → ai_context", "数据质量分数 + 治理元数据 → ATACCAMA 扩展", "为什么不导出？", "公开 Catalog API 只能 PATCH 描述 / 托管 /", "别名，不能创建条目、属性或关系"], "teal", 11)
    d.box(840, 84, 400, 300, ["Apache Polaris（Java，⇄，1.9 千行）", "Iceberg REST：数据集 ⇄ Iceberg 表", "import：每个非空 namespace → 一份 Ossie 文件", "  0001-sales.yaml …（从不覆盖已有文件）", "export：创建 namespace + 空表", "警告：N 个指标 / 关系未写入；ai_context 丢弃", "类型：Integer→long · Decimal→decimal(18, 2)", "  DateTimeTz→timestamptz · Float→double", "精确类型：POLARIS.iceberg_type 优先（含嵌套）"], "purple", 11)
    d.table(20, 410, [360, 860], [
        ["Atlan 拒绝转换的形状（METRIC_NOT_CONVERTIBLE）", "原因（测试夹具 expected.refusal.json 原文）"],
        ["refused_list_aggregate", "aggregate returns a list, not a number (ARRAY_AGG, LISTAGG, OBJECT_AGG)"],
        ["refused_row_listing", "no aggregate output (a row listing, not a measure)"],
        ["refused_window_cte", "formula uses CTEs"],
        ["refused_non_sql_dialect", "dialect 'promql' is not SQL, so the formula has no Ossie expression"],
        ["refused_join_from_sql_sum", "join read from SQL with no declared cardinality; only declared many_to_one joins are written"],
    ], "dark", 12, row_h=32)
    d.note(20, 616, 1220, 30, ["共同点：一条拒绝不会拖垮整份文件——其余部分照常转换，被拒的对象带着精确原因出现在 issue / 警告里。"], 12)
    d.save("14-catalogs.svg")


def layers():
    d = Diagram(1260, 540, "谁触达了哪一层：本体族与目录类转换器的“层覆盖”", "L1 语义模型 · L4 本体 · 映射文档；✓ 读写，→ 只写，← 只读，— 不涉及")
    head = ["转换器", "L1 数据集/字段", "L1 关系", "L1 指标", "L4 概念/关系", "derived_by / requires", "映射文档"]
    rows = [
        ["palantir", "←（内嵌）", "—", "—", "←", "—", "←（内嵌）"],
        ["relationalai", "→（Table）", "—", "—", "→", "→（编译为规则）", "→（define）"],
        ["owl / rdfs / linkml", "—", "—", "—", "✓", "丢弃", "丢弃"],
        ["shacl", "—", "—", "—", "→", "丢弃（requires 部分进基数）", "丢弃"],
        ["nvidia", "✓", "✓", "✓（custom analysis）", "←（生成）", "—", "←（生成）"],
        ["celonis", "✓", "✓", "—", "✓", "—", "✓"],
        ["atlan", "✓", "✓（仅声明的 M:1）", "✓", "—", "—", "—"],
        ["ataccama", "←", "←（外键）", "—", "—", "—", "—"],
        ["polaris", "✓（表/列）", "警告丢弃", "警告丢弃", "—", "—", "—"],
    ]
    d.table(20, 84, [180, 170, 170, 190, 160, 200, 150], [head] + rows, "dark", 12, row_h=38)
    d.note(20, 476, 1220, 46, ["读法：本体族的价值在 L4 与映射（把“表”翻译成“业务事实”）；目录类的价值在 L1 的物理形状与治理元数据（质量分、术语、注册表 id）。"], 12)
    d.save("14-layers.svg")
