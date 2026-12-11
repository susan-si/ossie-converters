"""Diagrams for 03-ossie-Python-SDK源码分析.md."""

from svgkit import Diagram


def sdk_architecture():
    d = Diagram(1260, 640, "apache-ossie SDK 分层结构", "python/src/ossie：只依赖 pydantic v2 与 PyYAML，供 OST 与 40+ 转换器共用")
    d.group(20, 80, 250, 540, "下游使用者", "gray")
    for i, (a, b) in enumerate([("ost/ossie_ost", "Catalog · lowering"), ("validation/", "validate.py 部分逻辑"), ("ossie-converters", "cube · dbt · snowflake …"), ("python/tests", "7 个文件 3138 行")]):
        d.box(40, 120 + i * 120, 210, 90, [a, b], "white", 13)
    d.box(310, 80, 300, 80, ["__init__.py", "__all__：33 个公开名字 · __version__"], "dark", 13)
    d.group(310, 180, 620, 440, "models.py（843 行）", "blue")
    d.box(330, 220, 280, 110, ["文档读写 OssieDocument", "version 字面量 · to/from_ossie_yaml/json", "_from_document · _embedded_documents"], "red", 12)
    d.box(630, 220, 280, 110, ["严格性检查", "_invalid_below（递归）", "null · NaN · 非 JSON · 循环别名", "最多报告 20 条路径"], "orange", 12)
    d.box(330, 345, 280, 120, ["核心模型", "OssieSemanticModel · Dataset", "Field · Metric · Relationship", "Expression · DialectExpression", "Dimension · ExtendedMetadata"], "blue", 12)
    d.box(630, 345, 280, 120, ["本体模型", "OntologyModel · ConceptComponent", "OntologyRelationship · Role", "Concept/Object/Referent/Link Mapping", "OntologyMapping（弃用）"], "purple", 12)
    d.box(330, 480, 580, 120, ["枚举（7 个）", "开放：OssieDialect（19 个知名方言）· OssieVendor（20 个知名厂商）", "封闭：DataType · Cardinality · DesiredDirection · DefaultAggregation · TimeGranularity", "约定：frozen=True · extra='forbid' · None=省略 · _distinct 镜像 uniqueItems"], "green", 12)
    d.box(970, 220, 270, 110, ["_loading.py", "UniqueKeyLoader（YAML）", "unique_json_object（JSON）", "修复 PyYAML 6.0.4 合并回归"], "teal", 12)
    d.box(970, 400, 270, 70, ["pydantic ≥ 2.0", "BaseModel · validators · serializers"], "gray", 12)
    d.box(970, 500, 270, 70, ["PyYAML ≥ 6.0", "SafeLoader"], "gray", 12)
    d.arrow(250, 165, 310, 125)
    d.arrow(250, 285, 310, 140)
    d.arrow(250, 405, 310, 150)
    d.arrow(460, 160, 460, 180)
    d.arrow(910, 275, 970, 275)
    d.arrow(930, 420, 970, 432)
    d.arrow(1105, 330, 1105, 400, color="#8a94a6")
    d.arrow(1105, 470, 1105, 500, color="#8a94a6")
    d.save("03-sdk-architecture.svg")


def load_pipeline():
    d = Diagram(1260, 560, "严格入口 vs 宽松入口：文档与 Python 构造的不同规则", None)
    d.group(20, 70, 820, 470, "严格入口：OssieSemanticModel.from_ossie_yaml(text) / from_ossie_json(text)", "red")
    steps = [("① 解析", "UniqueKeyLoader / unique_json_object：重复键立即报错", "teal"),
             ("② _invalid_properties", "递归找出 null · 非有限数 · 非 JSON 值 · 非字符串键 · 循环别名", "orange"),
             ("③ 分组报错", "按原因分组，每组最多列 20 条路径（and N more）", "orange"),
             ("④ version 必填", "根文档 + 嵌入文档（本体映射里的 semantic_model）", "purple"),
             ("⑤ model_validate(data, context=_DOCUMENT_INPUT)", "字段类型/枚举/必填；关系中禁止 from_dataset", "blue")]
    y = 110
    for i, (a, b, c) in enumerate(steps):
        d.box(40, y, 780, 64, [a, b], c, 13)
        if i < 4:
            d.arrow(430, y + 64, 430, y + 80)
        y += 80
    d.group(870, 70, 370, 300, "宽松入口：构造函数 / model_validate", "green")
    d.box(890, 110, 330, 110, ["OssieField(label=dim.label, …)", "None = “省略”", "version 有默认值", "允许 from_dataset="], "green", 13, mono=False)
    d.box(890, 240, 330, 110, ["为什么要宽松？", "转换器从厂商对象逐个取值，", "值可能是 None —— 意思是", "“没有这个属性”"], "white", 13)
    d.box(870, 400, 370, 140, ["输出：to_ossie_yaml / to_ossie_json", "by_alias=True（输出 from）", "exclude_none=True（不凭空加键）", "version 排第一 · data/ai_context 中的 null 保留"], "dark", 13)
    d.arrow(1055, 370, 1055, 400)
    d.save("03-load-pipeline.svg")


def invalid_below():
    d = Diagram(1260, 520, "_invalid_below：一次读取就找出所有“文档无法承载的值”", None)
    d.box(20, 80, 470, 420, ["输入 YAML", "version: 0.3.0.dev0", "name: demo", "datasets:", "  - name: orders", "    source: s.orders", "    description:            # ①  null", "    fields:", "      - name: amt", "        expression: {sql: amt}", "        label: .nan             # ②  非有限数", "    nonportable_extensions:", "      - vendor_name: X", "        data:", "          since: 2024-01-01   # ③  YAML 日期", "          note: null          # ✓  data 中 null 合法", "          1: one              # ④  非字符串键", "    ai_context:", "      custom: null            # ✓  额外键 null 合法"], "white", 12, align="start", mono=True)
    d.arrow(490, 190, 540, 190, "读取")
    d.box(540, 80, 700, 230, ["ValueError（按原因分组）", "property set to null …: datasets[0].description", "property holds a number JSON cannot represent …: datasets[0].fields[0].label", "property holds a value JSON cannot represent …: …data.since", "mapping key is not a string …: …data[1]", "（每组最多列 20 条，其余 “and N more”）"], "red", 12, align="start")
    d.table(540, 330, [210, 490], [["状态位", "含义"],
                                   ["free_form", "ai_context 额外键 / data / annotations 下 null 合法"],
                                   ["ai_context", "推荐键（instructions/synonyms/examples）不可为 null"],
                                   ["extension_data", "data / annotations 下必须是严格 JSON 值与字符串键"],
                                   ["active / walked", "检测循环别名；同一锚点只检查一次，防 2^n 膨胀"]], "orange", 12, row_h=30)
    d.save("03-invalid-below.svg")


def unique_loader():
    d = Diagram(1260, 430, "UniqueKeyLoader：重复键检查与 YAML 合并优先级修复", None)
    d.box(20, 80, 380, 170, ["重复键（PyYAML 默认：后者覆盖）", "fields:", "  - name: amount", "    expression: {sql: amount}", "    expression: {sql: amount - tax}", "→ ConstructorError: found duplicate key"], "red", 12, align="start", mono=True)
    d.box(440, 80, 380, 170, ["合并覆盖（允许）", "base: &b {datatype: Decimal, label: x}", "field:", "  <<: *b", "  label: y        # 显式覆盖合并值", "→ {datatype: Decimal, label: y}"], "green", 12, align="start", mono=True)
    d.box(860, 80, 380, 170, ["序列合并优先级（修复回归）", "<<: [*first, *second]", "YAML 1.1：first 优先", "PyYAML 6.0.4 去掉了 reverse()", "→ SDK 覆写 flatten_mapping 反转来源", "并从右去重相同 key 节点"], "orange", 12, align="start")
    d.box(20, 290, 1220, 110, ["实现顺序：construct_document() 先调用 _check_unique_keys(node) —— 在 SafeLoader 展开合并（会就地修改共享别名节点）之前检查原始映射；", "合并键 << 只递归检查其来源；'=' 值键按字符串读取但不改共享节点的 tag；集合型键直接报 unhashable；", "JSON 侧 unique_json_object 作为 object_pairs_hook，同样拒绝重复键（标准库 json 默认后者覆盖）。"], "white", 13, first_bold=False)
    d.save("03-unique-loader.svg")


if __name__ == "__main__":
    sdk_architecture()
    load_pipeline()
    invalid_below()
    unique_loader()
