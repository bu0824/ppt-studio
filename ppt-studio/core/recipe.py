# -*- coding: utf-8 -*-
"""PPT 工坊 · 要素级智能匹配引擎

不是"选一张模板套到底"，而是先读需求与大，再按内容特征匹配一整套要素：
  ① 视觉基调（模板）  ② 版式配比（cover/content/cards/stats/compare/timeline）
  ③ 图表形态  ④ 装饰密度  ⑤ 字体调性  ⑥ 转场  ⑦  illustrative 素材策略

匹配依据全部可追溯：每条结论都带中文理由，可在 UI 中逐条查看。
纯规则，离线可用；与 html-ppt-skill/template_rules.json 的 D1–D9 维度思路一致。
"""
from __future__ import annotations

import re

import templates as tpl

# 场景画像关键词（用于推断 formality / 场合）
SCENE_RULES = [
    ("发布会", ["发布会", "发布", "新品", "keynote", "路演", "演讲"], "launch"),
    ("客户", ["客户", "甲方", "提案", "汇报", "评审", "验收"], "client"),
    ("培训", ["培训", "教学", "课件", "教程", "学习", "规章", "宣贯"], "training"),
    ("内部", ["内部", "团队", "例会", "周报", "总结"], "internal"),
]

# 数据关键词 → 图表形态
CHART_RULES = [
    ("趋势/时间序列", ["趋势", "增长", "变化", "历年", "月度", "同比", "环比"], "line"),
    ("占比/结构", ["占比", "构成", "比例", "结构", "分布", "份额"], "doughnut"),
    ("排名/对比", ["排名", "对比", "比较", "TOP", "阵营", "A/B"], "bar"),
    ("雷达/多维", ["能力", "多维", "评估", "画像", "成熟度"], "radar"),
]


def analyze(outline: dict, brief_text: str = "") -> dict:
    """读大纲与需求，生成内容画像。"""
    slides = outline.get("slides", []) if outline else []
    text = " ".join(
        [str(outline.get("title", "")), str(outline.get("subtitle", "")),
         str(outline.get("audience", "")), str(outline.get("purpose", "")), brief_text]
        + [str(s.get("title", "")) + " " + " ".join(str(x) for x in
           (s.get("bullets", []) or [c.get("title", "") for c in s.get("cards", [])]))
           for s in slides]
    )
    n = len(slides)
    kinds = {}
    for s in slides:
        k = s.get("type", "content")
        kinds[k] = kinds.get(k, 0) + 1

    # 场合
    scene, scene_key = "通用", "internal"
    for label, kws, key in SCENE_RULES:
        if any(k in text for k in kws):
            scene, scene_key = label, key
            break

    # 数据页 / 时间线 / 对比
    has_stats = kinds.get("stats", 0) > 0 or bool(re.search(r"\d+%|\d+亿|\d+万|\d+元", text))
    has_timeline = kinds.get("timeline", 0) > 0 or any(k in text for k in ["阶段", "时间线", "历程", "里程碑"])
    has_compare = kinds.get("compare", 0) > 0 or any(k in text for k in ["对比", "比较", "VS", "优势"])

    # 装饰密度：发布会/客户/长 deck 收敛；教学/创意可略高
    if scene_key in ("launch", "client") or n > 20:
        density = "克制"
        density_reason = f"{scene}场景 / {n} 页，装饰收敛，避免喧宾夺主"
    elif scene_key == "training" or n <= 8:
        density = "适中"
        density_reason = f"{scene}场景 / {n} 页，可保留少量图示辅助理解"
    else:
        density = "适中"
        density_reason = "通用场景，保持中等装饰密度"

    # 图表形态
    charts, chart_reason = [], "未识别到数据型表述，不强行加图表"
    for label, kws, ch in CHART_RULES:
        if any(k in text for k in kws):
            charts.append((label, ch))
    if charts:
        chart_reason = "内容含" + "、".join(x[0] for x in charts) + "，按语义选对应图表"

    return dict(
        scene=scene, scene_key=scene_key, pages=n, kinds=kinds,
        has_stats=has_stats, has_timeline=has_timeline, has_compare=has_compare,
        density=density, density_reason=density_reason,
        charts=charts, chart_reason=chart_reason,
        text=text,
    )


def recommend(outline: dict, brief_text: str = "", prefer_style: str = "") -> dict:
    """按画像推荐整套要素，返回 {template, elements, reasons, profile}。"""
    p = analyze(outline, brief_text)
    elements, reasons = [], []

    # ① 视觉基调：优先用用户指定，否则按场景匹配
    t = None
    if prefer_style:
        t = tpl.BY_ID.get(prefer_style) or tpl.match(prefer_style)
    if not t and outline:
        t = tpl.BY_ID.get(outline.get("style", "")) or tpl.match(outline.get("style", ""))
    if not t:
        pool = {
            "launch": ["keynote_apple", "keynote_light", "keynote_gold"],
            "client": ["customer_briefing", "navy_corporate", "business_planning_blue"],
            "training": ["training_manual", "aviation_blue", "consulting"],
            "internal": ["tech_deepblue", "swiss", "magazine"],
        }[p["scene_key"]]
        # 民航/运行控制关键词命中行业模板
        if any(k in p["text"] for k in ["民航", "飞行", "运行控制", "签派", "航司"]):
            pool = ["aviation_blue"] + pool
        t = tpl.BY_ID[pool[0]]
    elements.append(("视觉基调", t["name"]))
    reasons.append(f"视觉基调 → {t['name']}：{t['scene']}")

    # ② 版式配比：根据内容特征推荐，而不是全篇一种版式
    mix = []
    if p["scene_key"] == "launch":
        mix = ["封面 1 页", "大字观点页 2–3 页", "数据大字报 1–2 页", "结尾 1 页"]
    elif p["has_timeline"]:
        mix = ["封面 1 页", "背景 1 页", "时间线 2–3 页", "要点卡片 2–3 页", "结尾 1 页"]
    elif p["has_compare"]:
        mix = ["封面 1 页", "背景 1 页", "对比页 2–3 页", "要点页 2–3 页", "结尾 1 页"]
    else:
        mix = ["封面 1 页", "背景 1 页", "要点/卡片交替 4–6 页", "结尾 1 页"]
    elements.append(("版式配比", " / ".join(mix)))
    reasons.append("版式配比 → " + "；".join(mix) + f"（依据 {p['pages']} 页与内容特征）")

    # ③ 图表形态
    if p["charts"]:
        desc = "、".join(f"{label}→{ch}" for label, ch in p["charts"])
        elements.append(("图表形态", desc))
    else:
        elements.append(("图表形态", "不强制加图表"))
    reasons.append("图表形态 → " + p["chart_reason"])

    # ④ 装饰密度
    elements.append(("装饰密度", p["density"]))
    reasons.append("装饰密度 → " + p["density_reason"])

    # ⑤ 字体调性
    fl = t["font"].lower()
    is_serif = ("serif" in fl and "sans-serif" not in fl) or "georgia" in fl or "songti" in fl
    font_tone = ("等宽/科技感" if ("monospace" in fl or "consolas" in fl)
                 else ("衬线/人文" if is_serif else "无衬线/现代"))
    elements.append(("字体调性", font_tone))
    reasons.append(f"字体调性 → {font_tone}：沿用 {t['name']} 的字体系统，全篇统一")

    # ⑥ 转场：发布会用神奇移动，创意用构件出现，其余渐隐渐显
    trans = t.get("transition", "fade")
    tname = tpl.TRANSITION_NAMES.get(trans, trans)
    elements.append(("转场", tname))
    reasons.append(f"转场 → {tname}：{scene_desc(p['scene_key'], trans)}")

    # ⑦ 素材策略
    asset = "所见即所得：用实景图/数据可视化代替文字罗列" if p["has_stats"] else "以文字与几何图示为主，保持克制"
    elements.append(("素材策略", asset))
    reasons.append("素材策略 → " + asset)

    return dict(template=t, elements=elements, reasons=reasons, profile=p)


def scene_desc(scene_key, trans):
    if scene_key == "launch":
        return "发布会强调流畅叙事与焦点转移，优先神奇移动/渐隐渐显"
    if trans == "build":
        return "创意/教学场景用构件逐条出现，配合讲解节奏"
    return "正式场景用克制的渐隐渐显，避免转场抢内容"


def apply(outline: dict, recipe: dict) -> dict:
    """把推荐要素写回大纲：只改视觉与版式参数，不动正文文字。"""
    d = dict(outline)
    t = recipe["template"]
    d["style"] = t["id"]
    d["transition"] = t.get("transition", "fade")
    d["keynote"] = t["id"].startswith("keynote")
    d["density"] = "high" if recipe["profile"]["density"] == "适中" and recipe["profile"]["pages"] > 12 else d.get("density", "low")
    d.setdefault("_meta", {})["recipe"] = {
        "scene": recipe["profile"]["scene"],
        "elements": {k: v for k, v in recipe["elements"]},
        "reasons": recipe["reasons"],
    }
    return d


def format_report(recipe: dict) -> str:
    """给 UI 展示的完整匹配报告。"""
    lines = [f"需求画像：{recipe['profile']['scene']} · {recipe['profile']['pages']} 页", ""]
    lines += [f"  {k}：{v}" for k, v in recipe["elements"]]
    lines += ["", "匹配依据："]
    lines += [f"  · {r}" for r in recipe["reasons"]]
    return "\n".join(lines)


if __name__ == "__main__":
    demo = {"title": "民航运行控制数字化转型分享", "audience": "运行控制团队", "style": "",
            "slides": [
                {"type": "cover", "title": "数字化转型"},
                {"type": "content", "title": "背景", "bullets": ["现状", "目标"]},
                {"type": "stats", "title": "关键指标", "stats": [{"value": "99%", "label": "准点率"}]},
                {"type": "timeline", "title": "三阶段", "items": []},
                {"type": "closing", "title": "谢谢"},
            ]}
    r = recommend(demo, "面向运行控制团队，用于内部培训，强调趋势与占比")
    print(format_report(r))
