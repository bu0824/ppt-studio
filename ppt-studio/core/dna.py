# -*- coding: utf-8 -*-
"""PPT 工坊 · 设计基因引擎（Pinterest 式个性化匹配）

思路来自两条线索：
  1) Pinterest：不从"选模板"开始，而从"品味画像"开始。把需求/素材/大纲
     提炼成一组可比较的基因值，再在全库模板里按基因相似度检索，给出
     "最像的"而不是"关键词命中的"。
  2) 互动网页（材料往里一扔生成能点能算的单文件 HTML）：交付形态也由基因
     决定 —— 教学/数据场景自动提升交互强度，汇报场景保持克制翻页。

基因是 9 维连续值（0.0~1.0），每维都有中文名、三档锚点、权重与投票依据：
  tone         色调明度   深 / 中 / 浅
  chroma       彩度       灰调 / 平衡 / 鲜艳
  formality    正式度     轻松 / 商务 / 庄重
  density      信息密度   疏朗 / 适中 / 密集
  motion       动效强度   静止 / 克制 / 活跃
  geometry     几何感     硬朗直角 / 混搭 / 柔和圆角
  typography   字体调性   衬线 / 无衬线 / 等宽
  narrative    叙事结构   线性递进 / 模块并列 / 数据驱动
  interaction  交互强度   静态 / 揭示 / 可计算
  techfeel     科技感强度  传统 / 现代 / 硬核科技

科技感不只靠配色，必须落到「动画方式 + 元素插入方式」：
  低 → 无动画 / 渐隐渐显 / 整块淡入
  中 → 神奇移动 / 构件逐条上浮 / 扫描线揭示
  高 → 故障闪现 / 打字机 / 全息浮现 / 数据流入场（可按需求选插入方式）

纯标准库、离线可用；EXE 与网页便携版共用同一份基因定义与规则。
所有结论带中文依据，可逐条追溯 —— 不做无依据的脑补。
"""
from __future__ import annotations

import json
import math
import re

import templates as tpl

# ---------- 基因定义 ----------
# weight 越大，匹配时该维度的差异影响越大
GENE_SPECS = [
    dict(key="tone",        name="色调明度", lo="深色", mid="中性", hi="浅色",   weight=1.0),
    dict(key="chroma",      name="彩度",     lo="灰调", mid="平衡", hi="鲜艳",   weight=0.8),
    dict(key="formality",   name="正式度",   lo="轻松", mid="商务", hi="庄重",   weight=1.3),
    dict(key="density",     name="信息密度", lo="疏朗", mid="适中", hi="密集",   weight=1.0),
    dict(key="motion",      name="动效强度", lo="静止", mid="克制", hi="活跃",   weight=0.9),
    dict(key="geometry",    name="几何感",   lo="硬朗直角", mid="混搭", hi="柔和圆角", weight=0.6),
    dict(key="typography",  name="字体调性", lo="衬线", mid="无衬线", hi="等宽", weight=0.7),
    dict(key="narrative",   name="叙事结构", lo="线性递进", mid="模块并列", hi="数据驱动", weight=1.2),
    dict(key="interaction", name="交互强度", lo="静态", mid="揭示", hi="可计算", weight=1.1),
    dict(key="techfeel",    name="科技感",   lo="传统", mid="现代", hi="硬核科技", weight=1.0),
]

GENE_KEYS = [g["key"] for g in GENE_SPECS]
GENE_BY_KEY = {g["key"]: g for g in GENE_SPECS}

# ---------- 需求关键词 → 基因投票 ----------
# 每命中一个词，给对应维度投一票（lo=0.0 / mid=0.5 / hi=1.0）
GENE_HINTS = {
    "tone": {
        0.0: ["深色", "暗色", "科技感", "赛博", "黑客", "夜间", "沉浸", "酷", "黑金", "高级感"],
        1.0: ["浅色", "白底", "明亮", "清新", "干净", "通透", "阳光", "明亮会场"],
    },
    "chroma": {
        0.0: ["克制", "极简", "素雅", "灰调", "黑白", "低饱和", "莫兰迪", "性冷淡"],
        1.0: ["鲜艳", "活力", "撞色", "多彩", "明亮色", "霓虹", "高饱和", "缤纷", "活泼"],
    },
    "formality": {
        0.0: ["轻松", "活泼", "年轻", "有趣", "创意", "分享", "沙龙", "内部", "团队"],
        1.0: ["正式", "庄重", "严肃", "对外", "客户", "提案", "评审", "验收", "董事会", "政府", "汇报"],
    },
    "density": {
        0.0: ["少而精", "留白", "大字", "一页一观点", "演讲", "路演", "极简"],
        1.0: ["详尽", "信息量大", "数据多", "密集", "全面", "手册", "讲义", "清单", "台账"],
    },
    "motion": {
        0.0: ["静止", "不要动画", "无转场", "克制", "稳定"],
        1.0: ["炫酷", "动感", "动画", "转场", "流畅", "神奇移动", "演示感",
              "纪录片", "动态", "自动播放", "时间轴", "沉浸", "氛围"],
    },
    "geometry": {
        0.0: ["直角", "硬朗", "几何", " Swiss", "瑞士", "棱角", "严谨"],
        1.0: ["圆角", "柔和", "亲和", "圆润", "卡片", "现代", "友好"],
    },
    "typography": {
        0.0: ["衬线", "人文", "传统", "书卷", "典雅", "编辑感", "杂志"],
        1.0: ["等宽", "代码", "终端", "极客", "技术", "monospace"],
    },
    "narrative": {
        0.0: ["递进", "故事", "时间线", "历程", "阶段", "里程碑", "叙事"],
        1.0: ["数据", "图表", "趋势", "占比", "排名", "对比", "分析", "指标", "Dashboard"],
    },
    "interaction": {
        0.0: ["静态", "放映", "演示", "演讲", "看"],
        1.0: ["互动", "交互", "能点", "点击", "能算", "滑块", "答题", "课件", "教学", "测试", "练习"],
    },
    "techfeel": {
        0.0: ["传统", "古典", "人文", "复古", "纸质", "书卷", "典雅"],
        1.0: ["科技感", "科技", "未来", "赛博", "AI", "人工智能", "数字", "硬核", "极客",
              "炫酷", "故障", "代码", "数据流", "全息", "发光", "霓虹", "动画", "动效",
              "纪录片", "深空", "星空", "宇宙", "粒子", "引力波", "航天"],
    },
}

# 元素插入方式（由科技感 + 动效共同决定）
INSERT_MODES = {
    "fade":      dict(name="整体淡入",       desc="整页渐显，无额外元素动画"),
    "rise":      dict(name="逐条上浮",       desc="要点按顺序从下方上浮显现"),
    "scan":      dict(name="扫描线揭示",     desc="一道扫描线自上而下揭示内容，科技感"),
    "glitch":    dict(name="故障闪现",       desc="元素以信号故障方式闪入，硬核科技"),
    "typewriter":dict(name="打字机逐字",     desc="标题逐字打出，配合终端/代码感"),
    "hologram":  dict(name="全息浮现",       desc="元素带发光缩放浮现，轻盈 futuristic"),
    "dataflow":  dict(name="数据流入场",     desc="要点从右侧依次滑入，像数据流"),
}

# 动态氛围背景（动态 PPT 的核心；与 engine.AMBIENTS 同源，此处独立一份避免循环导入）
AMBIENT_MODES = {
    "none":      dict(name="无氛围",   desc="纯色背景，最克制，适合正式汇报与打印"),
    "nebula":    dict(name="银河光带", desc="两道光带缓慢飘移，深空质感，适合发布会/科普"),
    "aurora":    dict(name="极光流动", desc="柔和色块缓慢呼吸流动，轻盈不抢戏"),
    "grid":      dict(name="科技网格", desc="网格缓慢平移 + 周期扫描线，硬核工程感"),
    "particles": dict(name="粒子聚散", desc="粒子漂移并自动连线，像数据在汇聚"),
    "starfield": dict(name="深空星野", desc="星点闪烁 + 缓慢视差，纪录片质感"),
}

# 需求里直接点名氛围时，优先于基因推导 —— 用户说"纪录片"就该是银河光带，不该猜。
# 顺序即优先级：越靠前越具体。
AMBIENT_HINTS = [
    ("particles", ["粒子", "连线", "数据汇聚", "神经网络", "分子"]),
    ("nebula",    ["纪录片", "银河", "光带", "引力波", "深空", "宇宙", "星空", "天文", "航天"]),
    ("grid",      ["网格", "工程", "架构", "蓝图", "代码", "极客", "硬核"]),
    ("starfield", ["星野", "星点", "夜晚", "静谧", "星空感"]),
    ("aurora",    ["极光", "柔和", "轻盈", "温暖", "亲和"]),
    ("none",      ["不要背景", "纯色", "干净", "打印", "黑白"]),
]


def _ambient_hint(text: str):
    """需求直接点名氛围 → 返回 (key, 命中词)；没点名返回 None。"""
    low = (text or "").lower()
    for key, words in AMBIENT_HINTS:
        hit = [w for w in words if w.lower() in low]
        if hit:
            return key, hit[0]
    return None


# 场景 → 基因先验（当需求没有明确表达时用场景默认值补全）
SCENE_PRIOR = {
    "launch":    dict(formality=0.35, density=0.15, motion=0.85, narrative=0.2, interaction=0.2, techfeel=0.55),
    "client":    dict(formality=0.95, density=0.5,  motion=0.25, narrative=0.7, interaction=0.3, techfeel=0.35),
    "training":  dict(formality=0.3,  density=0.65, motion=0.45, narrative=0.4, interaction=0.9, techfeel=0.4),
    "internal":  dict(formality=0.25, density=0.55, motion=0.35, narrative=0.5, interaction=0.35, techfeel=0.4),
    "general":   dict(formality=0.5,  density=0.5,  motion=0.5,  narrative=0.5, interaction=0.4, techfeel=0.45),
}

SCENE_KEYWORDS = [
    ("launch",   ["发布会", "发布", "新品", "keynote", "路演", "演讲", "布道"]),
    ("client",   ["客户", "甲方", "提案", "汇报", "评审", "验收", "对外"]),
    ("training", ["培训", "教学", "课件", "教程", "学习", "规章", "宣贯", "答题", "练习"]),
    ("internal", ["内部", "团队", "例会", "周报", "总结", "分享"]),
]

# ---------- 工具 ----------
def _clamp(x, a=0.0, b=1.0):
    return max(a, min(b, float(x)))


def _lum(hex_color: str) -> float:
    h = (hex_color or "").lstrip("#")
    if len(h) < 6:
        return 0.5
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return 0.5
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def _sat(hex_color: str) -> float:
    h = (hex_color or "").lstrip("#")
    if len(h) < 6:
        return 0.0
    try:
        r, g, b = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    except ValueError:
        return 0.0
    mx, mn = max(r, g, b), min(r, g, b)
    if mx <= 0:
        return 0.0
    return (mx - mn) / mx


def _level(v: float, spec: dict) -> str:
    """把连续值映射到中文锚点。"""
    return spec["lo"] if v < 0.34 else (spec["hi"] if v > 0.66 else spec["mid"])


# ---------- 从模板反推基因 ----------
def template_gene(t: dict) -> dict:
    """把一份模板的元数据翻译成基因向量（用于相似度检索）。"""
    bg, acc, card = t.get("bg", ""), t.get("acc", ""), t.get("card", "")
    bg_lum = _lum(bg)
    # 明度：背景亮→浅色基因高；暗→低
    tone = _clamp(bg_lum)
    # 彩度：强调色饱和度为主，背景饱和度辅助
    chroma = _clamp(_sat(acc) * 0.75 + _sat(bg) * 0.25)
    # 正式度：按分类与场景文字
    cat = t.get("category", "")
    scene = t.get("scene", "")
    if cat == "商务专业" or any(k in scene for k in ("客户", "正式", "提案", "评审")):
        formality = 0.92
    elif cat == "发布会":
        formality = 0.32
    elif cat == "创意活力":
        formality = 0.18
    elif cat == "科技未来":
        formality = 0.45
    elif cat == "极简设计":
        formality = 0.55
    elif cat == "行业专用":
        formality = 0.78
    else:
        formality = 0.5
    # 信息密度
    density = {"low": 0.12, "medium": 0.5, "high": 0.88}.get(t.get("density", "medium"), 0.5)
    # 动效：由转场决定
    motion = {"none": 0.0, "fade": 0.3, "magic": 0.7, "build": 0.85}.get(t.get("transition", "fade"), 0.3)
    # 几何感：圆角越大越柔和
    r = re.search(r"(\d+)", t.get("radius", "") or "")
    rv = int(r.group(1)) if r else 0
    geometry = _clamp(rv / 24.0)
    # 字体调性
    font = (t.get("font") or "").lower()
    if "monospace" in font or "consolas" in font or "courier" in font:
        typography = 1.0
    elif ("serif" in font and "sans-serif" not in font) or "georgia" in font or "songti" in font:
        typography = 0.0
    else:
        typography = 0.5
    # 叙事：标签里有"数据/图表/仪表盘"的偏数据驱动
    tags = " ".join(t.get("tags", []))
    narrative = 0.85 if any(k in tags for k in ("数据", "图表", "仪表", "dashboard")) else 0.4
    # 交互：模板本身不携带交互，按动效轻度映射
    interaction = _clamp(motion * 0.25)
    # 科技感：分类 + 标签 + 字体 + 动效综合
    if cat == "科技未来" or any(k in tags for k in ("科技", "霓虹", "赛博", "数据", "AI", "发光", "代码")):
        techfeel = 0.9
    elif typography == 1.0 or motion >= 0.7:
        techfeel = 0.75
    elif cat in ("极简设计", "发布会"):
        techfeel = 0.5
    elif cat in ("商务专业", "行业专用"):
        techfeel = 0.35
    else:
        techfeel = 0.4
    return dict(tone=tone, chroma=chroma, formality=formality, density=density,
                motion=motion, geometry=geometry, typography=typography,
                narrative=narrative, interaction=interaction, techfeel=techfeel)


# ---------- 从需求文字取基因投票 ----------
def _hint_votes(text: str) -> dict:
    votes = {k: [] for k in GENE_KEYS}
    low = text.lower()
    for key, bands in GENE_HINTS.items():
        for target, words in bands.items():
            for w in words:
                if w.lower() in low:
                    votes[key].append(target)
    return votes


def _scene_of(text: str) -> str:
    for scene, kws in SCENE_KEYWORDS:
        if any(k in text for k in kws):
            return scene
    return "general"


def _outline_signals(outline: dict | None) -> dict:
    """从大纲结构补基因信号（页数/页型/数据）。"""
    if not outline:
        return {}
    slides = outline.get("slides", []) or []
    n = len(slides)
    kinds = {}
    for s in slides:
        k = s.get("type", "content")
        kinds[k] = kinds.get(k, 0) + 1
    text = " ".join(str(s.get("title", "")) for s in slides)
    sig = {}
    # 页数→密度
    if n >= 16:
        sig["density"] = 0.88
    elif n <= 8:
        sig["density"] = 0.18
    else:
        sig["density"] = 0.45
    # 数据页/对比页→叙事
    if kinds.get("stats", 0) >= 2 or re.search(r"\d+%|\d+亿|\d+万|\d+元", text):
        sig["narrative"] = 0.9
    if kinds.get("timeline", 0) >= 2:
        sig["narrative"] = 0.15
    return sig


# ---------- 生成基因 ----------
def build_genome(brief_text: str = "", outline: dict | None = None,
                 overrides: dict | None = None, prefer_style: str = "") -> dict:
    """从需求 + 大纲生成 9 维设计基因。

    返回：
      values   每维 0~1 连续值
      levels   每维中文档位（如 深色 / 克制 / 数据驱动）
      weights  每维匹配权重
      reasons  每维中文依据（逐条可追溯）
      scene    识别到的场景
      source   每维来源标记：hint（需求词）/ prior（场景先验）/ outline / user / template
    """
    text = " ".join(str(x) for x in [
        brief_text or "",
        (outline or {}).get("title", ""),
        (outline or {}).get("subtitle", ""),
        (outline or {}).get("audience", ""),
        (outline or {}).get("purpose", ""),
    ])
    scene = _scene_of(text)
    prior = SCENE_PRIOR.get(scene, SCENE_PRIOR["general"])
    votes = _hint_votes(text)
    o_sig = _outline_signals(outline)

    values, reasons, source = {}, {}, {}
    for spec in GENE_SPECS:
        k = spec["key"]
        # 用户手动覆盖优先
        if overrides and k in overrides:
            values[k] = _clamp(overrides[k])
            reasons[k] = f"手动设定为 {_level(values[k], spec)}（用户覆盖）"
            source[k] = "user"
            continue
        # 需求关键词投票：命中多个取均值；票权重 3，高于场景先验
        vv = votes.get(k, [])
        if vv:
            v = sum(vv) / len(vv)
            hit = [w for w in sum(GENE_HINTS[k].values(), []) if w.lower() in text.lower()]
            reasons[k] = f"需求含「{'、'.join(hit[:4])}」→ {_level(v, spec)}"
            source[k] = "hint"
        elif k in o_sig:
            v = o_sig[k]
            reasons[k] = f"大纲结构特征（页数/页型）→ {_level(v, spec)}"
            source[k] = "outline"
        elif k in prior:
            v = prior[k]
            reasons[k] = f"{scene} 场景默认 → {_level(v, spec)}（需求未明确表达）"
            source[k] = "prior"
        else:
            v = 0.5
            reasons[k] = f"无明确信号，取中性 {spec['mid']}"
            source[k] = "default"
        values[k] = _clamp(v)

    # 已指定模板时，把模板基因作为强先验融入（而非完全覆盖）
    if prefer_style:
        t = tpl.BY_ID.get(prefer_style) or tpl.match(prefer_style)
        if t:
            tg = template_gene(t)
            for k in GENE_KEYS:
                if source[k] in ("default", "prior"):
                    values[k] = _clamp(values[k] * 0.35 + tg[k] * 0.65)
                    reasons[k] += f"；融合指定模板「{t['name']}」基因"
                    source[k] = "template"

    levels = {k: _level(values[k], GENE_BY_KEY[k]) for k in GENE_KEYS}
    weights = {g["key"]: g["weight"] for g in GENE_SPECS}
    return dict(values=values, levels=levels, weights=weights, reasons=reasons,
                source=source, scene=scene, brief=brief_text or "")


# ---------- 基因匹配 ----------
def distance(g1: dict, g2: dict, weights: dict | None = None) -> float:
    """加权欧氏距离（0~1，越小越像）。"""
    w = weights or {k: 1.0 for k in GENE_KEYS}
    num = den = 0.0
    for k in GENE_KEYS:
        wi = float(w.get(k, 1.0))
        d = float(g1.get(k, 0.5)) - float(g2.get(k, 0.5))
        num += wi * d * d
        den += wi
    if den <= 0:
        return 1.0
    return math.sqrt(num / den)


def match_templates(genome: dict, top: int = 8, pool: list | None = None) -> list:
    """Pinterest 式检索：按基因相似度返回全库最接近的模板。

    每项：{template, score(0~100), distance, diff[差异维度], why}
    score 用距离换算，并做非线性拉伸让 Top 之间区分更明显。
    """
    items = pool if pool is not None else tpl.TEMPLATES
    g = genome["values"]
    w = genome.get("weights", {})
    out = []
    for t in items:
        tg = template_gene(t)
        dist = distance(g, tg, w)
        score = max(0.0, min(100.0, 100.0 * (1.0 - dist ** 0.78)))
        # 差异最大的 3 个维度，用于解释"为什么不像"
        diffs = sorted(
            [(GENE_BY_KEY[k]["name"], abs(g[k] - tg[k])) for k in GENE_KEYS],
            key=lambda x: -x[1])[:3]
        near = sorted(
            [(GENE_BY_KEY[k]["name"], abs(g[k] - tg[k])) for k in GENE_KEYS],
            key=lambda x: x[1])[:3]
        out.append(dict(template=t, score=round(score, 1), distance=round(dist, 3),
                        gene=tg,
                        why=f"在「{'、'.join(x[0] for x in near)}」上与你需求相近",
                        gap=f"与「{'、'.join(x[0] for x in diffs if x[1] > 0.15)}」有差异" if any(x[1] > 0.15 for x in diffs) else "各维度高度吻合"))
    out.sort(key=lambda x: -x["score"])
    return out[:top]


# ---------- 基因 → PPT 要素 ----------
def compose(genome: dict, template: dict | None = None) -> dict:
    """把基因翻译成一整套 PPT 要素：模板 / 框架 / 动效 / 结构 / 交互。

    这是"基因驱动"的核心 —— 不是选一张模板套到底，而是基因同时决定
    配色、版式框架、转场、叙事结构与交互强度，且每项带依据。
    """
    g = genome["values"]
    lv = genome["levels"]
    why = genome["reasons"]
    t = template or (match_templates(genome, top=1)[0]["template"] if tpl.TEMPLATES else None)

    # ① 框架：由正式度 + 叙事结构共同决定
    if g["narrative"] > 0.65:
        framework = "数据论证框架：结论先行 → 指标拆解 → 图表证据 → 行动建议"
        fw_why = "叙事基因偏数据驱动，采用结论先行的论证框架"
    elif g["narrative"] < 0.3:
        framework = "故事线框架：背景 → 冲突 → 转折 → 结果 → 启示"
        fw_why = "叙事基因偏线性递进，采用故事线框架"
    elif g["formality"] > 0.7:
        framework = "提案框架：现状 → 问题 → 方案 → 收益 → 风险 → 下一步"
        fw_why = "正式度高，采用对外提案的经典六段框架"
    else:
        framework = "模块框架：概览 → 并列要点 → 案例 → 小结"
        fw_why = "模块化叙事 + 商务正式度，采用并列模块框架"

    # ② 动效：由动效基因 + 科技感共同决定（科技感高时启用科技转场族）
    motion_v = g["motion"]
    tech_v = g.get("techfeel", 0.45)
    if tech_v > 0.68 and motion_v > 0.45:
        # 硬核科技 + 有动效 → 扫描/故障/全息族
        if motion_v > 0.75:
            transition = "glitch"
            trans_why = "科技感强且动效活跃 → 故障闪现转场，硬核科技气质"
        else:
            transition = "scan"
            trans_why = "科技感强 → 扫描线揭示转场，科技仪式感但不喧宾夺主"
    elif motion_v > 0.7:
        transition, trans_why = "magic", "动效基因偏活跃 → 神奇移动，焦点平滑转移"
    elif motion_v > 0.4:
        transition, trans_why = "build", "中等动效 → 构件逐条出现，配合讲解节奏"
    else:
        transition, trans_why = "fade", "动效基因偏克制 → 渐隐渐显，不抢内容"

    # ②-b 元素插入方式：科技感 + 动效 + 字体调性共同决定
    if tech_v > 0.72:
        if g["typography"] > 0.7:
            insert = "typewriter"
            insert_why = "科技感强且字体偏等宽 → 打字机逐字入场，代码/终端气质"
        elif g["narrative"] > 0.65:
            insert = "dataflow"
            insert_why = "科技感强且数据驱动 → 要点如数据流入场"
        elif motion_v > 0.75:
            insert = "glitch"
            insert_why = "科技感强且动效活跃 → 故障闪现入场"
        else:
            insert = "hologram"
            insert_why = "科技感强 → 全息浮现入场，轻盈未来感"
    elif tech_v > 0.55 and motion_v > 0.4:
        insert = "scan"
        insert_why = "中等科技感 → 扫描线揭示，克制但有科技味"
    elif motion_v > 0.4:
        insert = "rise"
        insert_why = "动效适中 → 要点逐条上浮，配合讲解节奏"
    else:
        insert = "fade"
        insert_why = "动效克制 → 整体淡入，不抢内容"
    insert_desc = INSERT_MODES[insert]["desc"]

    # ②-c 动态氛围背景：动态 PPT 的核心。由科技感 + 动效 + 正式度共同决定。
    #    铁律：正式度高的场合绝不上氛围层 —— 汇报要的是稳，不是炫。
    hint = _ambient_hint(genome.get("brief", ""))
    if hint:
        ambient, amb_why = hint[0], f"需求点名「{hint[1]}」→ 直接采用{AMBIENT_MODES[hint[0]]['name']}"
    elif g["formality"] > 0.78 and tech_v < 0.6:
        ambient, amb_why = "none", "正式度高 → 不加动态氛围，保持稳重与可打印性"
    elif tech_v > 0.72 and motion_v > 0.6:
        ambient, amb_why = "particles", "科技感与动效双高 → 粒子聚散并自动连线，像数据在汇聚"
    elif tech_v > 0.68:
        ambient, amb_why = "grid", "科技感强 → 科技网格缓慢平移 + 周期扫描线，硬核工程感"
    elif motion_v > 0.7 and g["narrative"] < 0.45:
        ambient, amb_why = "nebula", "动效活跃且偏故事线 → 银河光带缓慢飘移，纪录片质感"
    elif motion_v > 0.45:
        ambient, amb_why = "starfield", "中等动效 → 深空星野闪烁 + 缓慢视差，安静不抢戏"
    elif g["formality"] < 0.35:
        ambient, amb_why = "aurora", "正式度低 → 极光柔和流动，轻盈有温度"
    else:
        ambient, amb_why = "none", "动效克制 → 纯色背景，让内容自己说话"
    ambient_desc = AMBIENT_MODES[ambient]["desc"]

    # ②-d 时间轴自动播放：动效强 + 交互低的"放映型"演示才自动播放，
    #    交互高的演示要留给观众自己点，不能替观众翻页。
    autoplay = 0.0 if g["interaction"] > 0.55 else (2.0 if motion_v > 0.6 else 0.0)

    # ③ 结构：版式配比由密度 + 叙事决定
    if g["density"] < 0.3:
        structure = ["封面 1 页", "大字观点页 2–3 页", "KPI 大字报 1 页", "结尾 1 页"]
    elif g["density"] > 0.7:
        structure = ["封面 1 页", "要点卡片 4–6 页", "数据页 2–3 页", "对比页 1–2 页", "结尾 1 页"]
    else:
        structure = ["封面 1 页", "背景 1 页", "要点/卡片交替 3–4 页", "小结 1 页", "结尾 1 页"]

    # ④ 交互：由交互基因决定，落到具体形态（对应"互动网页"思路）
    inter = g["interaction"]
    if inter > 0.7:
        interaction_mode = "可计算：滑块改参数实时重算 + 点击展开讲解"
        interaction_html = True
    elif inter > 0.4:
        interaction_mode = "揭示式：点击显现答案/注释，逐条推进"
        interaction_html = True
    else:
        interaction_mode = "静态翻页：无点击交互，保持放映节奏"
        interaction_html = False

    # ⑤ 配色/字体落到模板
    if t:
        palette = f"{t['name']}：{t['bg']} / {t['fg']} / 强调 {t['acc']}"
        font_tone = lv["typography"]
    else:
        palette, font_tone = "未匹配到模板", lv["typography"]

    return dict(
        template=t,
        template_name=t["name"] if t else "",
        elements=[
            ("设计基因", " · ".join(f"{GENE_BY_KEY[k]['name']}{lv[k]}" for k in GENE_KEYS)),
            ("匹配模板", t["name"] if t else "无"),
            ("框架", framework),
            ("动效", tpl.TRANSITION_NAMES.get(transition, transition)),
            ("元素插入方式", f"{INSERT_MODES[insert]['name']}（{insert_desc}）"),
            ("动态氛围", f"{AMBIENT_MODES[ambient]['name']}（{ambient_desc}）"),
            ("时间轴", "自动播放（每页按字数自动定时）" if autoplay else "手动翻页（按 P 可随时自动播放）"),
            ("结构", " / ".join(structure)),
            ("交互", interaction_mode),
            ("配色", palette),
            ("字体调性", font_tone),
        ],
        reasons=[
            f"匹配模板 → {t['name'] if t else '无'}：基因相似度最高",
            f"框架 → {fw_why}",
            f"动效 → {trans_why}",
            f"元素插入 → {insert_why}（科技感{lv['techfeel']}、动效{lv['motion']}）",
            f"动态氛围 → {amb_why}（动效不压文字：氛围层始终在内容之下并限幅）",
            f"时间轴 → {'放映型演示，打开后自动播放' if autoplay else '留给观众自己控制节奏'}",
            f"结构 → 信息密度{lv['density']}、叙事{lv['narrative']}共同决定版式配比",
            f"交互 → 交互基因{lv['interaction']}（依据：{why['interaction']}）",
            f"配色/字体 → 沿用模板配色；字体调性{font_tone}（依据：{why['typography']}）",
        ],
        transition=transition,
        insertion=insert,
        ambient=ambient,
        autoplay=autoplay,
        structure=structure,
        interaction_html=interaction_html,
        interaction_mode=interaction_mode,
    )


def apply_genome(outline: dict, composed: dict) -> dict:
    """把基因要素写回大纲：只改视觉与结构参数，不动正文文字。"""
    d = dict(outline)
    t = composed.get("template")
    if t:
        d["style"] = t["id"]
    d["transition"] = composed.get("transition", "fade")
    d["insertion"] = composed.get("insertion", "fade")
    d["ambient"] = composed.get("ambient", "none")
    d["autoplay"] = composed.get("autoplay", 0)
    d["timeline"] = True
    d["keynote"] = bool(t and t["id"].startswith("keynote"))
    d.setdefault("_meta", {})["genome"] = {
        "template": composed.get("template_name", ""),
        "framework": composed["elements"][2][1],
        "transition": composed.get("transition"),
        "insertion": composed.get("insertion"),
        "ambient": composed.get("ambient"),
        "autoplay": composed.get("autoplay"),
        "structure": composed.get("structure"),
        "interaction": composed.get("interaction_mode"),
    }
    return d


# ---------- 序列化与报告 ----------
def to_json(genome: dict) -> str:
    return json.dumps(genome, ensure_ascii=False)


def from_json(s: str) -> dict:
    return json.loads(s)


def format_report(genome: dict, composed: dict | None = None, matches: list | None = None) -> str:
    lines = [f"设计基因 · 场景：{genome['scene']}", ""]
    for spec in GENE_SPECS:
        k = spec["key"]
        lines.append(f"  {spec['name']}：{genome['levels'][k]}  ({genome['values'][k]:.2f})")
        lines.append(f"      依据：{genome['reasons'][k]}")
    if composed:
        lines += ["", "匹配出的整套要素："]
        lines += [f"  {k}：{v}" for k, v in composed["elements"]]
        lines += ["", "生成依据："]
        lines += [f"  · {r}" for r in composed["reasons"]]
    if matches:
        lines += ["", "相似模板 Top 5："]
        for m in matches[:5]:
            lines.append(f"  {m['score']:>5.1f}%  {m['template']['name']}  {m['why']}")
    return "\n".join(lines)


if __name__ == "__main__":
    demo = {"title": "民航运行控制数字化转型分享", "audience": "运行控制团队",
            "purpose": "内部培训", "slides": [
                {"type": "cover", "title": "数字化转型"},
                {"type": "content", "title": "背景", "bullets": ["现状", "目标"]},
                {"type": "stats", "title": "关键指标", "stats": [{"value": "99%", "label": "准点率"}]},
                {"type": "timeline", "title": "三阶段", "items": []},
                {"type": "closing", "title": "谢谢"},
            ]}
    g = build_genome("面向运行控制团队做一份互动教学课件，内容要详尽，包含趋势与占比数据", demo)
    c = compose(g)
    m = match_templates(g, top=5)
    print(format_report(g, c, m))
