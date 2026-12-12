# -*- coding: utf-8 -*-
"""一次性生成器：把各 skill 的模板资产登记进 templates.py（生成后本文件可留作再生成）。"""
import json
import os
import re

SK = os.path.normpath(os.path.join(os.path.expanduser("~"), ".workbuddy", "skills"))
FP = os.path.join(SK, "frontend-slides")
BP = os.path.join(FP, "bold-template-pack", "selection-index.json")
TPL_DIR = os.path.join(FP, "bold-template-pack", "templates")
BAOYU = os.path.join(SK, "baoyu-slide-deck", "references")

# 中文场景名：按 slug 给一套可读标签；未列到的用 mood 直译兜底
CN = {
    "8-bit-orbit": "8位像素街机", "biennale-yellow": "双年展黄", "block-frame": "色块粗框",
    "blue-professional": "专业钴蓝", "bold-poster": "大字海报", "broadside": "燃橙评论",
    "capsule": "胶囊卡片", "cartesian": "古典印刷", "cobalt-grid": "钴蓝网格",
    "coral": "珊瑚撞色", "creative-mode": "创意多彩", "daisy-days": "雏菊愉悦",
    "editorial-forest": "森林编辑", "editorial-tri-tone": "三色编辑", "emerald-editorial": "祖母绿杂志",
    "grove": "绿荫有机", "long-table": "长桌暖调", "mat": "鼠尾草垫",
    "monochrome": "单色账本", "neo-grid-bold": "霓虹黄新网格", "peoples-platform": "人民阵营",
    "pin-and-paper": "别针与纸", "pink-script": "夜色粉", "playful": "暖桃亲和",
    "raw-grid": "原始网格", "retro-windows": "复古视窗", "retro-zine": "复古小报",
    "sakura-chroma": "樱花卡带", "scatterbrain": "便利贴", "signal": "信号深蓝",
    "soft-editorial": "柔雅编辑", "stencil-tablet": "模板石板", "studio": "电能黄",
    "vellum": "羊皮学术",
}


def _rgb(h):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _lum(h):
    r, g, b = _rgb(h)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _sat(h):
    r, g, b = _rgb(h)
    mx, mn = max(r, g, b), min(r, g, b)
    return 0 if mx == 0 else (mx - mn) / mx


def pick_colors(design_md):
    """从 design.md 抽代表色。强调色必须高饱和，避免抽到灰/近白。"""
    if not os.path.exists(design_md):
        return None
    s = open(design_md, encoding="utf-8", errors="ignore").read()
    hexes = re.findall(r"#[0-9A-Fa-f]{6}\b", s)
    uniq = []
    for h in hexes:
        if h not in uniq:
            uniq.append(h)
    if len(uniq) < 4:
        return None
    ranked = sorted(uniq, key=_lum)
    dark, light = ranked[0], ranked[-1]
    mid = ranked[len(ranked) // 2]
    # 强调色：饱和度高 + 亮度适中（排除纯黑纯白与灰）
    colorful = [h for h in uniq if _sat(h) >= 0.35 and 55 < _lum(h) < 225]
    acc = max(colorful, key=lambda h: _sat(h) * (1 - abs(_lum(h) - 150) / 150)) if colorful else mid
    return dict(bg=dark, fg=light, mut=mid, acc=acc, card=dark, bd=mid)


def gen_bold():
    idx = json.load(open(BP, encoding="utf-8"))
    out = []
    for t in idx["templates"]:
        slug = t["slug"]
        colors = pick_colors(os.path.join(TPL_DIR, slug, "design.md")) or {}
        scheme = t.get("scheme", "light")
        if scheme == "dark":
            bg, fg = colors.get("bg", "#12161F"), colors.get("fg", "#F0F0E6")
        elif scheme == "mixed":
            bg, fg = colors.get("bg", "#1B2030"), colors.get("fg", "#F2EDE0")
        else:
            bg, fg = colors.get("fg", "#FCFAF4"), colors.get("bg", "#1A1A1A")
        acc = colors.get("acc", "#2E5BD8")
        card = colors.get("card", "#F4F1E8" if scheme == "light" else "#232A3A")
        mut = colors.get("mut", "#7A8496")
        bd = colors.get("bd", "#D8D4C8" if scheme == "light" else "#3A4256")
        out.append(dict(
            id=f"bold_{slug}", name=CN.get(slug, t["name"]),
            category="创意活力",
            scene=f"{t['name']} · {t['tagline'][:48]}",
            tags=t.get("mood", [])[:3] + [scheme],
            bg=bg, fg=fg, mut=mut, acc=acc, card=card, bd=bd,
            font="Segoe UI, Microsoft YaHei, sans-serif", radius="6px",
            transition="build" if t.get("density", "medium") != "high" else "fade",
            density="high" if "high" in t.get("density", "") else "low",
            source=f"frontend-slides/bold-template-pack/{slug}（design.md 配色）",
            _capability="workbench",
        ))
    return out


# 12 套frontend 风格预设（STYLE_PRESETS.md 里的命名）
FP_STYLES = [
    ("bold_signal", " Bold Signal", "高对比黑黄", "bold", "#0C0C0C", "#FFFFFF", "#F5D000"),
    ("electric_studio", "Electric Studio", "电光工作室", "bold", "#101018", "#F4F4F8", "#7C5CFF"),
    ("creative_voltage", "Creative Voltage", "创意电压", "creative", "#120E1F", "#FFFFFF", "#FF2E88"),
    ("dark_botanical", "Dark Botanical", "暗黑植物", "creative", "#0E1A14", "#EAF2E8", "#7DB98F"),
    ("notebook_tabs", "Notebook Tabs", "笔记标签", "creative", "#FAF7F0", "#2B2B2B", "#E07A5F"),
    ("pastel_geometry", "Pastel Geometry", "粉彩几何", "creative", "#FDF8F3", "#2B2B2B", "#F4A6B8"),
    ("split_pastel", "Split Pastel", "分屏粉彩", "creative", "#F7F5FA", "#1E1B2E", "#8B7CF6"),
    ("vintage_editorial", "Vintage Editorial", "复古编辑", "creative", "#F3EDE0", "#2E2A24", "#A23E2E"),
    ("neon_cyber", "Neon Cyber", "霓虹赛博", "bold", "#0B0B18", "#EDE9FF", "#00E5FF"),
    ("terminal_green", "Terminal Green", "终端绿", "bold", "#0D0D0D", "#00FF41", "#7DFF9B"),
    ("swiss_modern", "Swiss Modern", "瑞士现代", "creative", "#FFFFFF", "#111111", "#002FA7"),
    ("paper_ink", "Paper & Ink", "纸墨", "creative", "#FCFCFA", "#222222", "#8C2F2F"),
]


def gen_fp_styles():
    out = []
    for sid, name, cn, cat, bg, fg, acc in FP_STYLES:
        if sid in ("terminal_green", "swiss_modern", "paper_ink", "creative_voltage", "notebook_tabs"):
            continue  # 已有同款
        out.append(dict(
            id=f"fp_{sid}", name=cn,
            category="创意活力" if cat == "creative" else "科技未来",
            scene=f"frontend-slides · {name.strip()}", tags=[name.strip(), "网页动效"],
            bg=bg, fg=fg, mut="#888888", acc=acc, card=bg, bd="#333333",
            font="Segoe UI, Microsoft YaHei, sans-serif", radius="8px",
            transition="build", density="low",
            source=f"frontend-slides/STYLE_PRESETS.md#{name.strip()}",
            _capability="workbench",
        ))
    return out


# 17 套宝玉整图样式：需要 ARK_API_KEY 联网生图，明确标注为任务包
BAOYU_STYLES = [
    ("blueprint", "工程蓝图", "科技/架构"), ("chalkboard", "黑板手绘", "教学/科普"),
    ("corporate", "企业课件", "商务"), ("minimal", "极简", "通用"),
    ("sketch-notes", "速写笔记", "知识笔记"), ("hand-drawn-edu", "手绘教学", "教育"),
    ("watercolor", "水彩", "人文/艺术"), ("dark-atmospheric", "暗黑氛围", "科技发布"),
    ("notion", "Notion 风", "笔记/知识"), ("bold-editorial", "大胆编辑", "杂志"),
    ("editorial-infographic", "编辑信息图", "数据/图解"), ("fantasy-animation", "奇幻动画", "创意"),
    ("intuition-machine", "直觉机器", "概念/抽象"), ("pixel-art", "像素艺术", "游戏/复古"),
    ("scientific", "科学图解", "科研/学术"), ("vector-illustration", "矢量插画", "商业插画"),
    ("vintage", "复古怀旧", "品牌/故事"),
]


def gen_baoyu():
    out = []
    for sid, cn, scene in BAOYU_STYLES:
        out.append(dict(
            id=f"baoyu_{sid}", name=cn, category="创意活力",
            scene=f"{scene} · 整图幻灯片（AI 生图）", tags=[sid, "整图", "AI生图"],
            bg="#12213A", fg="#F0F4FA", mut="#8FA3BE", acc="#4EA8DE", card="#1B2E4D", bd="#2E4463",
            font="Segoe UI, Microsoft YaHei, sans-serif", radius="6px",
            transition="fade", density="low",
            source=f"baoyu-slide-deck/references/styles-{sid}.md",
            _capability="baoyu",  # 需 ARK_API_KEY + 联网生图，软件只出任务包
        ))
    return out


if __name__ == "__main__":
    all_new = gen_bold() + gen_fp_styles() + gen_baoyu()
    print("generated", len(all_new))
    for t in all_new[:5] + all_new[-3:]:
        print(t["id"], t["name"], t["bg"], t["fg"], t["acc"], t["_capability"])
    with open(os.path.join(os.path.dirname(__file__), "_extra_templates.json"), "w", encoding="utf-8") as f:
        json.dump(all_new, f, ensure_ascii=False, indent=1)
