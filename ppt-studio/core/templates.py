# -*- coding: utf-8 -*-
"""PPT 工坊 · 离线模板库（唯一数据源）

把 html-ppt-skill 的 8 份 CSS 预设、guizang 的两套模板、frontend-slides 的
六种风格，以及苹果发布会 / 行业专用主题，统一登记为带元数据的模板。

设计原则（来自《解析 Apple 的简报制作技巧》《站酷：发布会级 Keynote》
《爱范儿：苹果风 PPT》三篇资料的共识）：
  1. 一页一观点，大面积留白；
  2. 背景、字体、配色严格统一；
  3. 转场克制 —— 淡入淡出 / 神奇移动 / 构件逐条出现，禁止花哨翻页；
  4. 数据可视化、所见即所得，而不是罗列文字。

每条模板字段：
  id, name, category, scene, tags, bg, fg, mut, acc, card, bd,
  font, radius, transition, density, source
其中 transition ∈ {none, fade, magic, build}，供转场引擎读取。
纯标准库，EXE 与网页便携版共用同一份数据（to_json 导出）。
"""
from __future__ import annotations

import json
import os
import sys

# 分类顺序即 UI 分组顺序
CATEGORIES = ["发布会", "科技未来", "商务专业", "极简设计", "创意活力", "行业专用"]

TEMPLATES = [
    # ---------- 发布会 ----------
    dict(id="keynote_apple", name="苹果发布会·黑", category="发布会",
         scene="产品发布 / 主题演讲 / 一页一观点", tags=["留白", "居中", "薄字", "克制"],
         bg="#000000", fg="#FFFFFF", mut="#86868B", acc="#FFFFFF", card="#1D1D1F", bd="#424245",
         font="-apple-system, 'SF Pro Display', 'PingFang SC', 'Microsoft YaHei', sans-serif",
         radius="0px", transition="magic", density="low", source="Apple Keynote 设计原则"),
    dict(id="keynote_light", name="苹果发布会·白", category="发布会",
         scene="布道 / 教学 / 明亮会场", tags=["大留白", "克制", "蓝强调"],
         bg="#FAFAFA", fg="#1D1D1F", mut="#6E6E73", acc="#0071E3", card="#FFFFFF", bd="#D2D2D7",
         font="-apple-system, 'SF Pro Display', 'PingFang SC', 'Microsoft YaHei', sans-serif",
         radius="0px", transition="magic", density="low", source="Apple Keynote 设计原则"),
    dict(id="keynote_gold", name="发布会·黑金", category="发布会",
         scene="高端发布 / 年度盛典", tags=["黑金", "大留白", "金色强调"],
         bg="#0A0A0A", fg="#F5F1E8", mut="#9A8C6E", acc="#D4AF37", card="#1A1814", bd="#4A4132",
         font="'PingFang SC', 'Microsoft YaHei', sans-serif",
         radius="0px", transition="fade", density="low", source="发布会主题"),

    # ---------- 科技未来 ----------
    dict(id="tech_deepblue", name="科技深蓝", category="科技未来",
         scene="科技/产品/通用汇报（默认）", tags=["深蓝", "发光", "数据"],
         bg="#070F24", fg="#E8F1FF", mut="#8FA8C8", acc="#22D3EE", card="#0D2150", bd="#1D3966",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="14px",
         transition="fade", density="low", source="html-ppt-skill/tech_deepblue.css"),
    dict(id="scifi_neon", name="黑客终端/科幻霓虹", category="科技未来",
         scene="赛博 / 前沿科技 / AI", tags=["霓虹青", "霓虹紫", "发光"],
         bg="#08001A", fg="#EDE9FF", mut="#9D8FD0", acc="#00E5FF", card="#1A0B36", bd="#3B1F6E",
         font="Consolas, 'Courier New', monospace", radius="8px",
         transition="fade", density="low", source="html-ppt-skill/scifi_neon.css"),
    dict(id="consulting_tech_dark", name="咨询科技·暗", category="科技未来",
         scene="咨询 / 技术评审", tags=["深蓝", "青绿", "克制"],
         bg="#0F172A", fg="#F1F5F9", mut="#94A3B8", acc="#0D9488", card="#1E293B", bd="#335070",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="10px",
         transition="fade", density="low", source="html-ppt-skill/consulting_tech_dark.css"),
    dict(id="internet_tech_blue", name="互联网科技·亮蓝", category="科技未来",
         scene="互联网 / 产品发布", tags=["亮蓝", "橙色点缀"],
         bg="#FFFFFF", fg="#1F2937", mut="#64748B", acc="#2E6FB7", card="#EFF4FA", bd="#D5E2F0",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="10px",
         transition="fade", density="high", source="html-ppt-skill/internet_tech_blue.css"),
    dict(id="terminal", name="黑客终端·绿", category="科技未来",
         scene="技术 demo / 极客分享", tags=["终端绿", "等宽字体"],
         bg="#0D0D0D", fg="#00FF41", mut="#00A02A", acc="#7DFF9B", card="#0A1A0A", bd="#1D4D1D",
         font="Consolas, 'Courier New', monospace", radius="2px",
         transition="fade", density="low", source="PPT 工坊内置主题"),

    # ---------- 商务专业 ----------
    dict(id="navy_corporate", name="商务深蓝", category="商务专业",
         scene="企业汇报 / 正式提案", tags=["深蓝", "金色", "稳重"],
         bg="#0A1A2F", fg="#FFFFFF", mut="#A8BBD0", acc="#F39C12", card="#142B45", bd="#21456B",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="6px",
         transition="fade", density="low", source="html-ppt-skill/navy_corporate.css"),
    dict(id="business_planning_blue", name="蓝色商业策划", category="商务专业",
         scene="商业 / 策划 / 商务", tags=["亮蓝", "橙色", "网格"],
         bg="#FFFFFF", fg="#334155", mut="#64748B", acc="#4472C4", card="#E7E6E6", bd="#C9D3E0",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="0px",
         transition="fade", density="high", source="html-ppt-skill/business_planning_blue.css"),
    dict(id="customer_briefing", name="客户简报", category="商务专业",
         scene="客户汇报 / 对外提案", tags=["深蓝", "蓝色强调", "克制"],
         bg="#0F172A", fg="#F8FAFC", mut="#94A3B8", acc="#497BE9", card="#1E293B", bd="#2D4470",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="8px",
         transition="fade", density="low", source="html-ppt-skill/customer_briefing.css"),
    dict(id="consulting", name="白底咨询", category="商务专业",
         scene="管理咨询 / 数据报告", tags=["白底", "橙色", "衬线标题"],
         bg="#FFFFFF", fg="#14181F", mut="#6B7280", acc="#E8590C", card="#F7F7F5", bd="#E5E7EB",
         font="Georgia, Microsoft YaHei, serif", radius="0px",
         transition="fade", density="high", source="PPT 工坊内置主题"),
    dict(id="green_professional", name="清新绿", category="商务专业",
         scene="环保 / 健康 / 可持续", tags=["翠绿", "橙色点缀", "清爽"],
         bg="#FFFFFF", fg="#334155", mut="#64748B", acc="#047857", card="#F0FDF4", bd="#C6E6D5",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="8px",
         transition="fade", density="high", source="html-ppt-skill/green_professional.css"),

    # ---------- 极简设计 ----------
    dict(id="swiss", name="瑞士极简·IKB", category="极简设计",
         scene="设计 / 工程 / 网格排版", tags=["克莱因蓝", "Helvetica", "网格"],
         bg="#FFFFFF", fg="#111111", mut="#666666", acc="#002FA7", card="#F4F4F4", bd="#DDDDDD",
         font="'Helvetica Neue', Arial, 'Microsoft YaHei', sans-serif", radius="0px",
         transition="fade", density="low", source="guizang-ppt-skill/template-swiss.html"),
    dict(id="swiss_lemon", name="瑞士·柠檬黄", category="极简设计",
         scene="设计分享 / demo day", tags=["柠檬黄", "网格", "高对比"],
         bg="#FFFFFF", fg="#111111", mut="#666666", acc="#E8FF00", card="#F5F5F5", bd="#111111",
         font="'Helvetica Neue', Arial, 'Microsoft YaHei', sans-serif", radius="0px",
         transition="fade", density="low", source="guizang-ppt-skill 瑞士主题"),
    dict(id="swiss_safe_orange", name="瑞士·安全橙", category="极简设计",
         scene="工业 / 安全 / 工程", tags=["安全橙", "网格"],
         bg="#FFFFFF", fg="#141414", mut="#666666", acc="#FF5A00", card="#F4F4F4", bd="#222222",
         font="'Helvetica Neue', Arial, 'Microsoft YaHei', sans-serif", radius="0px",
         transition="fade", density="low", source="guizang-ppt-skill 瑞士主题"),
    dict(id="magazine", name="电子杂志·墨水", category="极简设计",
         scene="行业分享 / 年度总结", tags=["米白", "砖红", "衬线"],
         bg="#F5F2EA", fg="#1A1A1A", mut="#6B665E", acc="#B0413E", card="#FFFDF8", bd="#DDD6C8",
         font="Georgia, 'Songti SC', serif", radius="0px",
         transition="fade", density="high", source="guizang-ppt-skill/template.html"),
    dict(id="paper_ink", name="纸墨", category="极简设计",
         scene="读书 / 人文 / 教学", tags=["纸白", "墨黑", "安静"],
         bg="#FCFCFA", fg="#222222", mut="#777777", acc="#8C2F2F", card="#F4F2ED", bd="#DDD9D0",
         font="'Songti SC', Georgia, serif", radius="0px",
         transition="fade", density="high", source="frontend-slides Paper & Ink"),

    # ---------- 创意活力 ----------
    dict(id="bold", name="几何拼贴", category="创意活力",
         scene="创意 / 年轻化 / 品牌", tags=["正红", "明黄", "粗黑体"],
         bg="#FFFFFF", fg="#1A1A1A", mut="#666666", acc="#FF5E5B", card="#F4D35E", bd="#111111",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="0px",
         transition="build", density="low", source="frontend-slides Bold Signal"),
    dict(id="creative_voltage", name="创意电压", category="创意活力",
         scene="路演 / 公开演讲", tags=["高饱和", "大胆配色", "动感"],
         bg="#120E1F", fg="#FFFFFF", mut="#B8AEC9", acc="#FF2E88", card="#221A38", bd="#4B3A6B",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="12px",
         transition="build", density="low", source="frontend-slides Creative Voltage"),
    dict(id="notebook_tabs", name="笔记标签", category="创意活力",
         scene="教学 / 知识分享", tags=["便签", "手账", "亲和"],
         bg="#FAF7F0", fg="#2B2B2B", mut="#7A7568", acc="#E07A5F", card="#FFFDF5", bd="#D9CBB0",
         font="'Comic Sans MS', 'Microsoft YaHei', cursive", radius="12px",
         transition="build", density="high", source="frontend-slides Notebook Tabs"),
    dict(id="sketch", name="手绘笔记", category="创意活力",
         scene="教学图解 / 轻松分享", tags=["手绘", "米黄", "亲和"],
         bg="#FAF6E9", fg="#2E2E2E", mut="#7A7568", acc="#E07A5F", card="#FFFDF5", bd="#D9CBB0",
         font="Comic Sans MS, Microsoft YaHei, cursive", radius="12px",
         transition="build", density="high", source="PPT 工坊内置主题"),

    # ---------- 行业专用 ----------
    dict(id="aviation_blue", name="民航蓝", category="行业专用",
         scene="民航 / 运行控制 / 培训", tags=["航司蓝", "专业", "克制"],
         bg="#0B1B33", fg="#EAF2FF", mut="#93A9C6", acc="#2E9BFF", card="#12294A", bd="#24436B",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="8px",
         transition="fade", density="low", source="PPT 工坊行业主题"),
    dict(id="china_red", name="中国红", category="行业专用",
         scene="党建 / 政务 / 国企汇报", tags=["正红", "金色", "庄重"],
         bg="#FFFFFF", fg="#1A1A1A", mut="#666666", acc="#C8102E", card="#FDF4F4", bd="#E8C9C9",
         font="'Microsoft YaHei', sans-serif", radius="0px",
         transition="fade", density="high", source="PPT 工坊行业主题"),
    dict(id="midnight_gold", name="午夜金", category="行业专用",
         scene="高端汇报 / 金融", tags=["午夜蓝", "香槟金", "稳重"],
         bg="#0C1220", fg="#F2EAD8", mut="#A99C82", acc="#D4AF37", card="#18203A", bd="#3A4060",
         font="Georgia, 'Microsoft YaHei', serif", radius="4px",
         transition="fade", density="low", source="PPT 工坊行业主题"),
    dict(id="training_manual", name="培训手册", category="行业专用",
         scene="内部培训 / 规章学习", tags=["浅底", "深蓝", "详实"],
         bg="#F7F9FC", fg="#1F2937", mut="#5B6B80", acc="#1D4ED8", card="#FFFFFF", bd="#D8E0EC",
         font="Segoe UI, Microsoft YaHei, sans-serif", radius="6px",
         transition="fade", density="high", source="PPT 工坊行业主题"),
]

# ---------- 从各 Skill 资产自动登记的扩展模板 ----------
# 由 _gen_templates.py 从 frontend-slides/bold-template-pack（34 套 design.md 真实配色）、
# STYLE_PRESETS.md（12 套）、baoyu-slide-deck（17 套样式文档）抽取生成。
# capability=workbench 可离线出 HTML+PPTX；capability=baoyu 需 ARK_API_KEY 联网生图，软件只出任务包。
def _find_extras():
    """定位 _extra_templates.json。

    源码运行时它与本文件同目录；PyInstaller 打包后本模块被放到 _MEIPASS 根目录，
    而 spec 把数据打进了 _MEIPASS/core/，所以两处都要找。
    早期只查同目录，导致 EXE 里只剩 26 套内置模板（应为 84 套）。
    """
    here = os.path.dirname(os.path.abspath(__file__))
    mei = getattr(sys, "_MEIPASS", here)
    for d in (here, os.path.join(here, "core"),
              os.path.join(mei, "core"), mei):
        p = os.path.join(d, "_extra_templates.json")
        if os.path.exists(p):
            return p
    return None


_extras_path = _find_extras()
if _extras_path:
    with open(_extras_path, encoding="utf-8") as _f:
        for _t in json.load(_f):
            t = dict(_t)
            t["capability"] = t.pop("_capability", "workbench")
            TEMPLATES.append(t)

BY_ID = {t["id"]: t for t in TEMPLATES}

TRANSITION_NAMES = {
    "none": "无转场",
    "fade": "渐隐渐显",
    "magic": "神奇移动（Magic Move）",
    "build": "构件逐条出现",
}

# 与 engine.THEMES 兼容：抽取渲染引擎需要的键
_THEME_KEYS = ("bg", "fg", "mut", "acc", "card", "bd", "font", "radius")


def engine_themes() -> dict:
    """生成 engine.THEMES 兼容字典。"""
    return {t["id"]: {k: t[k] for k in _THEME_KEYS} for t in TEMPLATES}


def engine_names() -> dict:
    """生成 engine.THEME_NAMES 兼容字典。"""
    return {t["id"]: t["name"] for t in TEMPLATES}


def get(template_id: str) -> dict:
    """按 id 取模板，找不到回退到科技深蓝。"""
    return BY_ID.get(template_id, BY_ID["tech_deepblue"])


def by_category(capability: str | None = None) -> dict:
    out = {c: [] for c in CATEGORIES}
    for t in TEMPLATES:
        if capability and t.get("capability", "workbench") != capability:
            continue
        out.setdefault(t["category"], []).append(t)
    return out


def offline() -> list[dict]:
    """可离线出 HTML+PPTX 的模板（EXE 模板库默认只展示这些）。"""
    return [t for t in TEMPLATES if t.get("capability", "workbench") == "workbench"]


def match(text: str) -> dict | None:
    """按中文/英文风格词在模板库里模糊匹配，返回最合适的模板。"""
    s = (text or "").lower()
    if not s:
        return None
    best, score = None, 0
    for t in TEMPLATES:
        n = 0
        for kw in [t["name"], t["category"], t["scene"]] + t["tags"]:
            kw = kw.lower()
            if kw and kw in s:
                n += 3 if kw == t["name"] else 1
        if n > score:
            best, score = t, n
    return best


def to_json() -> str:
    """导出给网页便携版使用的 JSON。"""
    return json.dumps({"categories": CATEGORIES, "templates": TEMPLATES,
                       "transitions": TRANSITION_NAMES}, ensure_ascii=False)


if __name__ == "__main__":
    print(f"模板库：{len(TEMPLATES)} 套，分类：{' / '.join(CATEGORIES)}")
    for t in TEMPLATES:
        print(f"  {t['id']:24s} {t['name']:16s} {t['transition']:6s} {t['source']}")
