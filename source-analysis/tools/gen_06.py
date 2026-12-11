"""Diagrams for 06-ossie-本体层Ontology.md."""

from svgkit import Diagram


def position():
    d = Diagram(1260, 640, "本体层在 Ossie 中的位置：三份文档、两次引用", "语义模型描述“数据长什么样”，本体描述“业务世界是什么”，映射文档把两者连起来")
    d.group(20, 80, 380, 420, "Layer 1 · 语义模型（逻辑层）", "blue")
    d.box(40, 120, 340, 60, ["flights.semantic_model.yaml", "name: Flights semantic model"], "blue", 13)
    d.box(40, 195, 340, 150, ["datasets", "RUNWAY(airport_code, length, shape, designator)", "AIRCRAFT(tail_nr, model, manufacturer, …)", "AIRPORT(code, city_nm, state_code, …)", "FLIGHT(id, diverted, cancelled, …)"], "white", 12)
    d.box(40, 360, 340, 120, ["校验：core-spec/ossie-schema.json", "+ 12 项语义检查", "回答：表、列、键、指标", "（物理 → 逻辑）"], "white", 12)

    d.group(860, 80, 380, 420, "Layer 4 · 本体（概念层）", "purple")
    d.box(880, 120, 340, 60, ["flights.ontology.yaml", "name: Flights"], "purple", 13)
    d.box(880, 195, 340, 150, ["concepts", "ValueType：NrMiles, TailNr, Delay…", "EntityType：Airport, City, State,", "Runway, Aircraft, Model, Flight…", "relationships：Airport.city, Flight.route…"], "white", 12)
    d.box(880, 360, 340, 120, ["校验：ontology/ontology.json", "+ validate_ontology", "回答：概念、关系、标识、规则", "（逻辑 → 业务语义）"], "white", 12)

    d.group(440, 160, 380, 340, "映射文档（独立文档）", "orange")
    d.box(460, 200, 340, 60, ["flights.mapping.yaml", "name: flights_mapping"], "orange", 13)
    d.box(460, 275, 340, 90, ["ontology_ref: {name: Flights,", "  iri: ./flights.ontology.yaml}", "semantic_model_ref: {name: …,", "  iri: ./flights.semantic_model.yaml}"], "white", 12, mono=False)
    d.box(460, 380, 340, 100, ["concept_mappings", "object_mappings：字段 → 对象", "link_mappings：字段 → 链接", "校验：ontology/mapping.json + validate_mapping"], "white", 12)
    d.arrow(460, 300, 380, 300, "引用", dashed=True, label_dy=-10)
    d.arrow(800, 300, 880, 300, "引用", dashed=True, label_dy=-10)

    d.box(20, 530, 600, 90, ["外部世界（IRI）", "iri: foaf:Agent / http://www.w3.org/ns/org#Organization", "prefixes 声明 QName 前缀；annotations 保存 OWL/RDF 中无处安放的数据"], "teal", 12)
    d.box(640, 530, 600, 90, ["ossie-converters 本体族", "owl · rdfs · shacl · linkml · palantir · relationalai · celonis …", "共享 ontology/ 包中的 OntologyReasoner"], "green", 12)
    d.arrow(1050, 500, 1050, 530, both=True)
    d.save("06-ontology-position.svg")


def metamodel():
    d = Diagram(1260, 700, "本体元模型：Ontology → Concept → Relationship → Role", "ontology/ontology.json 的 $defs 与 Python SDK 中的同名 pydantic 模型")
    d.box(20, 90, 330, 230, ["Ontology（OssieOntologyModel）", "version · name（必填）", "description · ai_context", "requires：全局约束", "prefixes：{前缀: IRI}", "ontology：[Concept] ≥1", "annotations", "ontology_mappings（已弃用）"], "dark", 13)
    d.box(430, 90, 380, 260, ["Concept（OntologyComponent）", "concept：名字（必填）", "type：EntityType | ValueType（必填）", "extends：[超类型]（去重）", "identify_by：[关系名]（首选标识）", "derived_by：[表达式]（派生总体）", "requires：[表达式]（约束总体）", "relationships：[Relationship]", "iri · annotations · description"], "purple", 13)
    d.box(890, 90, 350, 260, ["Relationship", "name（必填）→ 全名 Concept.name", "verbalizes：[模式]（必填）", "roles：[Role]（第 1 个角色隐式", "  = 所在概念）", "multiplicity：ManyToOne | OneToOne", "derived_by / requires", "iri · annotations · description"], "blue", 13)
    d.box(890, 400, 350, 130, ["Role", "concept：扮演者（必填）", "name：角色名（同一概念多次", "  扮演时用于区分）", "annotations"], "teal", 13)
    d.arrow(350, 200, 430, 200, "1 → n")
    d.arrow(810, 200, 890, 200, "1 → n")
    d.arrow(1065, 350, 1065, 400, "0 → n")
    d.path([(600, 350), (600, 378), (700, 378), (700, 352)], color="#8e44ad")
    d.label(650, 393, "extends（概念之间，不得成环）", 12)
    d.table(20, 400, [170, 640], [
        ["内置概念", "说明"],
        ["Any", "最一般的实体类型；每个 EntityType 隐式 extends Any"],
        ["Boolean / Date / DateTime", "内置值类型"],
        ["Decimal / Float", "内置值类型"],
        ["Integer / String", "内置值类型；ValueType 必须直接或间接 extends 某个内置值类型"],
    ], "purple", 12, row_h=30)
    d.note(20, 570, 810, 110, ["“非空 + 只列一次”两条横切规则（0.3 新增，Breaking）：", "· 名字、引用、IRI、前缀 IRI、表达式都不能是空字符串（SDK：NonEmptyStr）", "· extends / identify_by / verbalizes / requires / derived_by 不得重复（SDK：DistinctNames）", "· description 是自由文本，可以为空"], 13)
    d.box(890, 570, 350, 110, ["关系的语义", "集合（set）语义，不是包（bag）", "链接中不含 NULL", "可看作一张“窄表”：角色 = 列，链接 = 行"], "yellow", 12)
    d.save("06-ontology-metamodel.svg")


def arity():
    d = Diagram(1260, 600, "关系 = 窄表：元数、角色名与多重性", "第一个角色总是声明它的概念；ManyToOne 约束的是“最后一个角色由前面的角色函数决定”")
    examples = [
        (20, "一元 · Person.files_married_joint", ["Person"], [["p1"], ["p7"]], "无 roles；只能不写 multiplicity", "gray"),
        (330, "二元 · Person.earns  ManyToOne", ["Person", "Salary"], [["p1", "52000"], ["p2", "61000"]], "每人至多一个 Salary", "blue"),
        (640, "三元 · Person.purchased_on  ManyToOne", ["Person", "Vehicle", "Date"], [["p1", "v9", "2024-01-03"], ["p1", "v3", "2025-06-30"]], "(Person, Vehicle) → 至多一个 Date", "orange"),
    ]
    for x, title, cols, rows, note, color in examples:
        d.box(x, 85, 290, 40, [title], color, 13)
        w = 270 // len(cols)
        d.table(x + 10, 140, [w] * len(cols), [cols] + rows, color, 12, row_h=28)
        d.text(x + 145, 245, note, 12, "#3d4556")
    d.box(950, 85, 290, 40, ["环形 · Store.ships_to_in_days"], "purple", 13)
    d.table(960, 140, [90, 100, 80], [["Store", "destination", "NrDays"], ["s1", "s2", "3"], ["s1", "s5", "1"]], "purple", 12, row_h=28)
    d.text(1095, 245, "第二个 Store 必须起角色名", 12, "#3d4556")
    d.table(20, 290, [220, 300, 700], [
        ["规则", "validate.py 诊断", "说明"],
        ["ManyToOne 需元数 ≥ 2", "[Arity] … needs at least one entry in roles", "一元关系没有“最后一个角色”，函数依赖无从谈起"],
        ["OneToOne 只用于二元", "[Arity] … only valid for binary relationships", "双向 ManyToOne；如 Person.nr（社保号 ↔ 人）"],
        ["角色扮演者必须已声明", "[Reference] … role played by unknown concept", "或是内置概念"],
        ["关系名在概念内唯一", "[Unique] Duplicate relationship …", "全名为 Concept.name，可用“点连接”导航"],
        ["verbalizes 必填", "[Schema]", "{Person} earns {Salary}；{Store:destination} 引用角色名"],
    ], "dark", 12, row_h=32)
    d.note(20, 500, 1220, 70, ["表达式中引用角色：默认用扮演概念的名字（Person、Salary），有角色名时用角色名（destination）。", "派生表达式若“求值为某个对象”，该对象隐式扮演最后一个角色，其余角色必须显式引用；否则所有角色都要显式引用。"], 13)
    d.save("06-relationship-arity.svg")


def identity():
    d = Diagram(1260, 640, "实体的标识：简单标识 vs 复合标识 → 决定映射写法", "validate.py · OntologyRelationships.allows_expression_only")
    d.box(20, 90, 380, 130, ["简单标识", "Person identify_by [nr]", "Person.nr → SocialSecurityNr（值类型）", "OneToOne，二元"], "green", 13)
    d.box(20, 240, 380, 110, ["映射：一个表达式即可", "- concept: Person", "  object_mappings:", "    - expression: PERSONS.SSN"], "white", 12, align="start", mono=True)
    d.arrow(210, 220, 210, 240)
    d.box(440, 90, 380, 130, ["复合标识", "OrderLineItem identify_by [nr, order]", "nr → LineNr（值类型）", "order → CustOrder（实体，需再标识）"], "orange", 13)
    d.box(440, 240, 380, 170, ["映射：referent_mappings 嵌套", "- referent_mappings:", "  - relationship: nr", "    expression: LINEITEMS.L_LINENUMBER", "  - relationship: order", "    referent_mappings:", "    - relationship: CustOrder.nr", "      expression: LINEITEMS.L_ORDERKEY"], "white", 12, align="start", mono=True)
    d.arrow(630, 220, 630, 240)
    d.box(860, 90, 380, 320, ["allows_expression_only(concept)", "① 值类型 → 允许", "② 沿 extends 链（深度优先，按", "   extends 列表顺序）找第一个", "   有 identify_by 的概念", "③ 它的 identify_by 恰好 1 个关系", "④ 该关系恰好 1 个显式角色", "   且扮演者是值类型", "→ 允许只写 expression", "否则：[Reference] entity 'X' has no", "simple identifier and requires", "referent_mappings"], "purple", 12)
    d.box(20, 440, 1220, 70, ["子类型没有自己的 identify_by 时，沿用超类型的标识方式；关系名在“声明它的概念”上解析，", "因此别处同名关系不会顶替它。这与 converters 仓库中 OntologyReasoner.ref_scheme 的解析顺序一致。"], "white", 13, first_bold=False)
    d.table(20, 530, [300, 920], [
        ["flights 示例", "标识"],
        ["Runway", "identify_by [designator, airport]：airport 是实体 → 嵌套 referent_mappings（Airport.code）"],
        ["Model", "identify_by [name, manufacturer]：manufacturer 再用 Manufacturer.name 标识"],
    ], "dark", 12, row_h=30)
    d.save("06-identity.svg")


def link_tree():
    d = Diagram(1260, 620, "link_mappings：用树来复用对象映射，层级 = 关系元数", "ontology.md 示例：Item 与 METRICS 数据集（SKU, STORE, SALES, RETURNS）")
    d.box(40, 120, 320, 110, ["第 1 层（元数 1）", "object_mapping: Item ← METRICS.SKU", "（经 Item.nr 标识）", "relationship: active"], "blue", 12)
    d.box(470, 120, 320, 110, ["第 2 层（元数 2）", "object_mapping: Store ← METRICS.STORE", "relationship: active_in", "→ 链接 (Item, Store)"], "teal", 12)
    d.box(900, 70, 320, 110, ["第 3 层（元数 3）", "Amount ← METRICS.SALES", "relationship: sold_in_for", "→ (Item, Store, Amount)"], "orange", 12)
    d.box(900, 200, 320, 110, ["第 3 层（元数 3）", "Amount ← METRICS.RETURNS", "relationship: returned_in_for", "→ (Item, Store, Amount)"], "orange", 12)
    d.arrow(360, 175, 470, 175, "children")
    d.arrow(790, 160, 900, 125, "children")
    d.arrow(790, 190, 900, 255)
    d.table(40, 350, [200, 200, 230, 250, 320], [
        ["METRICS 行", "→ active", "→ active_in", "→ sold_in_for", "→ returned_in_for"],
        ["SKU=A, STORE=s1", "(A)", "(A, s1)", "(A, s1, SALES)", "(A, s1, RETURNS)"],
        ["SKU=A, STORE=s2", "(A)", "(A, s2)", "(A, s2, SALES)", "(A, s2, RETURNS)"],
        ["SKU=B, STORE=s1", "(B)", "(B, s1)", "(B, s1, SALES)", "(B, s1, RETURNS)"],
    ], "dark", 12, row_h=30)
    d.note(40, 490, 1200, 100, ["要点：", "· Item 的映射只写一次，却参与 4 个关系；Store 的映射只写一次，参与 3 个关系。", "· 每个节点把“父节点元组 + 自己映射出的对象”作为新元组；节点 relationship 的元数（roles 数 + 1）必须等于它所在的层级。", "· 关系是集合语义：(A) 在 active 中只出现一次。validate.py 用 mapping_relationship_errors 检查层级与元数一致。"], 13)
    d.save("06-link-tree.svg")


def flights_graph():
    d = Diagram(1260, 700, "flights 本体（实体类型子图）", "examples/flights.ontology.yaml · 箭头 = ManyToOne 关系；★ = 派生关系（derived_by）")
    nodes = {
        "Flight": (520, 300, "red"),
        "Route": (520, 120, "orange"),
        "Airport": (900, 120, "blue"),
        "City": (1075, 260, "teal"),
        "State": (1075, 420, "teal"),
        "Market": (720, 200, "gray"),
        "Aircraft": (180, 300, "purple"),
        "Model": (180, 470, "purple"),
        "Manufacturer": (180, 610, "purple"),
        "Carrier": (380, 470, "green"),
        "CancelationReason": (600, 470, "yellow"),
        "Runway": (900, 470, "blue"),
    }
    W, H = 170, 50
    for name, (x, y, c) in nodes.items():
        d.box(x, y, W, H, [name], c, 14)

    def edge(a, b, label, ax=0.5, ay=1.0, bx=0.5, by=0.0, dy=-6, dashed=False):
        x1, y1, _ = nodes[a]
        x2, y2, _ = nodes[b]
        d.arrow(x1 + W * ax, y1 + H * ay, x2 + W * bx, y2 + H * by, label, dashed=dashed, label_dy=dy)

    edge("Flight", "Route", "route", 0.5, 0, 0.5, 1)
    edge("Route", "Airport", "departure / destination", 1, 0.5, 0, 0.5)
    edge("Airport", "City", "city", 1, 1, 0.3, 0)
    edge("City", "State", "state", 0.5, 1, 0.5, 0)
    edge("Airport", "Market", "serves", 0.2, 1, 0.8, 0)
    edge("Flight", "Aircraft", "aircraft", 0, 0.5, 1, 0.5)
    edge("Aircraft", "Model", "model", 0.5, 1, 0.5, 0)
    edge("Model", "Manufacturer", "manufacturer", 0.5, 1, 0.5, 0)
    edge("Aircraft", "Carrier", "carrier", 1, 1, 0.3, 0)
    edge("Flight", "Carrier", "operated_by", 0.3, 1, 0.7, 0)
    edge("Flight", "CancelationReason", "canceled_due_to", 0.7, 1, 0.4, 0)
    edge("Runway", "Airport", "airport", 0.5, 0, 0.5, 1)
    d.box(20, 80, 420, 150, ["Flight 的其他关系", "一元：canceled、diverted（由过滤表达式映射）", "二元：departure_delay、distance、date…", "三元：registers_latitude_series", "  (Flight, DateTime, DegreesLatitude)", "标识：Flight.id（FlightId，OneToOne）"], "white", 12)
    d.box(760, 560, 480, 120, ["★ 派生关系", "Airport.average_departure_delay：", "Delay == AVG[Flight.departure_delay", "  WHERE Airport == Flight.route.departure GROUP BY Airport]", "全局 requires：COUNT[Airport] > 0、COUNT[Carrier] > 0"], "yellow", 12)
    d.save("06-flights-graph.svg")


def checks():
    d = Diagram(1260, 720, "validate_ontology 与 validate_mapping 的检查清单", "用 --schema ontology/ontology.json 或 --schema ontology/mapping.json 调用")
    d.table(20, 80, [420, 800], [
        ["validate_ontology 诊断", "触发条件"],
        ["[Reference] Prefix 'p' has an invalid IRI value", "prefixes 的值不是“scheme: 开头且无空白”的绝对 IRI"],
        ["[Unique] Duplicate concept / relationship", "概念名重复；同一概念下关系名重复"],
        ["[Reference] Built-in concept 'X' is A, not B", "重新声明内置概念却改了类型"],
        ["[Reference] … extends unknown concept", "超类型未声明且非内置"],
        ["[Reference] Entity type … cannot extend value type", "实体只能扩展实体；值类型只能扩展值类型"],
        ["[Reference] Value type … does not extend a built-in", "值类型层级的顶端不是内置值类型（只在顶端报一次）"],
        ["[Reference] … identify_by references unknown relationship", "含沿 extends 继承来的关系"],
        ["[Reference] … iri uses undeclared prefix", "QName 前缀未声明（http://、urn:x:y、已知 scheme 视为完整 IRI）"],
        ["[Arity] … ManyToOne / OneToOne", "多重性与元数不符"],
        ["[Reference] Concept 'X' extends itself: X -> Y -> X", "find_extends_cycles：迭代 DFS，每个环报一次"],
        ["（嵌入模型）ontology_mappings -> i -> semantic_model: …", "已弃用的嵌入模型也跑 12 项核心检查，诊断加路径前缀"],
    ], "purple", 12, row_h=30)
    d.table(20, 470, [420, 800], [
        ["validate_mapping 诊断", "触发条件"],
        ["[Reference] Warning: … has no iri / not a path", "引用无法跟随（交给 catalog）：跳过该半边检查"],
        ["schema_checked_document", "被引用文档本身 schema 不通过 → 该半边检查关闭"],
        ["concept 'X' is not declared in the ontology", "映射中任何 concept 字段"],
        ["expression names 'D.f' but … declares no …", "sqlglot 提取 dataset.field，按表达式语言的标识符规则比较"],
        ["relationship … is not declared on concept …", "含 Concept.name 形式与沿 extends 查找"],
        ["entity 'X' has no simple identifier …", "只写 expression 但该实体需要 referent_mappings"],
        ["link 层级 ≠ 关系元数", "节点在 link_mappings 树中的层级必须等于其关系的元数"],
    ], "orange", 12, row_h=30)
    d.save("06-checks.svg")
