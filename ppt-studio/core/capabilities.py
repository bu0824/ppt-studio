# -*- coding: utf-8 -*-
"""PPT 工坊 · 能力注册表

把六个 PPT Skill、Open Design、PromptOptimizer 登记为可插拔能力。
每条能力写清：真实输入、真实产出、调用方式、依赖、不能做什么。
路由与 UI 都只认这张表，避免"集成"停留在文案层面。
"""
from __future__ import annotations

# mode 语义：
#   local_render  — 本机可直接调用渲染器出成品
#   assisted      — 本机做校验/预览，最终产出需人在外部工作台确认
#   task_bundle   — 本机生成完整任务包，交给 WorkBuddy / 外部引擎执行
#   external_tool — 本机准备内容并拉起外部桌面应用

CAPABILITIES = [
    {
        "id": "workbench",
        "name": "模板引擎 · 26 套",
        "vendor": "PPT 工坊内置引擎（离线）",
        "mode": "local_render",
        "color": "#34D399",
        "tag": "模板库/转场",
        "inputs": ["统一大纲", "旧 PPT / 大纲导入"],
        "outputs": ["HTML 演示（含转场）", "可编辑 PPTX"],
        "strengths": ["26 套模板", "苹果发布会转场", "神奇移动/构件出现", "换模板不改内容"],
        "keywords": ["模板", "模版", "换模板", "套用", "发布会", "苹果", "转场", "神奇移动", "民航", "行业", "默认"],
        "best_for": ["已有 PPT 换模板", "发布会风格", "内部培训", "通用汇报"],
        "requires": ["python-pptx（随 EXE 内置）"],
        "skill_dir": "",
        "entry": "engine.build_html + engine.build_pptx",
        "presets": [],
        "default_preset": "tech_deepblue",
        "note": "唯一能让 26 套模板与三种转场全量生效的路线；不选能力时默认走它。",
    },
    {
        "id": "html_ppt",
        "name": "Lewis 可编辑演示",
        "vendor": "FDE云龙 · html-ppt-skill v1.16",
        "mode": "local_render",
        "color": "#22D3EE",
        "tag": "全功能引擎",
        "inputs": ["统一大纲", "旧 PPTX（提文本）"],
        "outputs": ["工作版 HTML（可改字换色/拖拽/画笔）", "只读成品 HTML", "讲稿骨架"],
        "strengths": ["10 种版式", "8 套预设", "SVG 图表 + BI 仪表盘", "单页增量修订", "三道质量 Gate"],
        "keywords": ["可编辑", "黑客终端", "终端", "科技", "霓虹", "赛博", "图表", "仪表盘", "讲稿"],
        "best_for": ["产品路演", "技术分享", "数据分析", "通用汇报"],
        "requires": ["Node.js", "html-ppt-skill/node_modules"],
        "skill_dir": "html-ppt-skill",
        "entry": "scripts/build_deck.js",
        "presets": ["tech_deepblue", "scifi_neon", "consulting_tech_dark", "navy_corporate",
                    "internet_tech_blue", "business_planning_blue", "green_professional", "customer_briefing"],
        "default_preset": "tech_deepblue",
        "note": "唯一能在 EXE 内端到端出可编辑 HTML 的路线；改内容必须先改大纲再重跑，禁手改 HTML。",
    },
    {
        "id": "guizang",
        "name": "归藏 · 杂志 / 瑞士风",
        "vendor": "op7418 · guizang-ppt-skill",
        "mode": "local_render",
        "color": "#F59E0B",
        "tag": "视觉风格",
        "inputs": ["统一大纲 + 图片（可选）"],
        "outputs": ["单文件横向翻页 HTML"],
        "strengths": ["WebGL 流体背景", "电子杂志 / 瑞士国际主义两套系统", "章节幕封", "数据大字报"],
        "keywords": ["杂志", "Monocle", "人文", "瑞士", "Swiss", "Helvetica", "网格", "极简", "克莱因蓝", "发布会"],
        "best_for": ["行业分享", "demo day", "设计/工程分享", "年度总结"],
        "requires": ["模板 HTML（随软件离线内置）"],
        "skill_dir": "guizang-ppt-skill",
        "entry": "assets/template.html | assets/template-swiss.html",
        "presets": ["杂志·墨水经典", "杂志·靛蓝瓷", "杂志·森林墨", "杂志·牛皮纸", "杂志·沙丘",
                    "瑞士·IKB", "瑞士·柠檬黄", "瑞士·柠檬绿", "瑞士·安全橙"],
        "default_preset": "瑞士·IKB",
        "note": "风格 A/B 不可混用；主题色只能从预设挑，不接受自定义 hex。",
    },
    {
        "id": "frontend",
        "name": "Frontend Slides",
        "vendor": "frontend-slides",
        "mode": "local_render",
        "color": "#A78BFA",
        "tag": "动效网页",
        "inputs": ["统一大纲", "旧 PPTX（提文本与图片）"],
        "outputs": ["零依赖单文件 HTML"],
        "strengths": ["1920×1080 固定舞台", "三风格预览对比", "CSS 动效", "PPT 转网页"],
        "keywords": ["动效", "演示感", "先看预览", "反 AI 味", "几何拼贴", "大胆配色", "PPT转网页"],
        "best_for": ["公开演讲", "路演", "教学"],
        "requires": ["viewport-base.css（随软件离线内置）"],
        "skill_dir": "frontend-slides",
        "entry": "viewport-base.css + STYLE_PRESETS.md",
        "presets": ["Bold Signal", "Creative Voltage", "Neon Cyber", "Notebook Tabs", "Paper & Ink", "Swiss Modern"],
        "default_preset": "Neon Cyber",
        "note": "固定 16:9 舞台，不因手机改版；禁 display:none 切页。",
    },
    {
        "id": "baoyu",
        "name": "宝玉 · 整图幻灯片",
        "vendor": "超星szs · baoyu-slide-deck",
        "mode": "task_bundle",
        "color": "#F472B6",
        "tag": "AI 生图",
        "inputs": ["统一大纲", "ARK_API_KEY"],
        "outputs": ["逐页生图 prompt", "图片组", "整图 PPTX"],
        "strengths": ["17 套视觉样式", "内容信号自动选样式", "适合社媒阅读分享"],
        "keywords": ["手绘", "插画", "知识笔记", "科普", "图解", "整图", "社媒", "阅读型"],
        "best_for": ["科普", "教学图解", "小红书图文", "阅读分享"],
        "requires": ["ARK_API_KEY（火山方舟）", "gen_slides.py / make_pptx.py"],
        "skill_dir": "baoyu-slide-deck",
        "entry": "scripts/gen_slides.py + scripts/make_pptx.py",
        "presets": ["blueprint", "chalkboard", "corporate", "minimal", "sketch-notes", "hand-drawn-edu",
                    "watercolor", "dark-atmospheric", "notion", "bold-editorial", "editorial-infographic",
                    "fantasy-animation", "intuition-machine", "pixel-art", "scientific", "vector-illustration", "vintage"],
        "default_preset": "blueprint",
        "note": "离线时软件可生成完整 prompt 包与合并脚本；实际生图需联网 + Key，且 PPTX 文字不可改。",
    },
    {
        "id": "huashu",
        "name": "花叔 Design",
        "vendor": "花叔 · huashu-design v3.5",
        "mode": "assisted",
        "color": "#34D399",
        "tag": "设计评审",
        "inputs": ["统一大纲", "品牌资产 / 参考图"],
        "outputs": ["三方向初稿", "设计体检报告", "打磨记录"],
        "strengths": ["三方向门", "设计体检脚本", "外观账本", "品牌资产协议"],
        "keywords": ["品牌", "高保真", "设计方向", "甲方模板", "评审", "好不好看", "三方向"],
        "best_for": ["品牌物料", "甲方汇报", "设计评审"],
        "requires": ["design_lint.py / learn.py（随技能）"],
        "skill_dir": "huashu-design",
        "entry": "scripts/design_lint.py",
        "presets": ["由三方向门现场生成"],
        "default_preset": "三方向门",
        "note": "三方向门 100% 不豁免：软件只能准备素材与跑体检，最终方向必须人确认。",
    },
    {
        "id": "ppt_master",
        "name": "PPT 创作大师",
        "vendor": "Hugo He / PPT Master (MIT)",
        "mode": "task_bundle",
        "color": "#60A5FA",
        "tag": "原生 PPTX",
        "inputs": ["主题 / Word / PDF / 参考图 / 旧 PPTX"],
        "outputs": ["可编辑 PPTX + 演讲备注"],
        "strengths": ["以 PPTX 为第一产物", "模板填充", "从文档直接生成"],
        "keywords": ["PPTX", "可编辑PPT", "Word", "PDF", "模板填充", "演讲备注", "工作汇报"],
        "best_for": ["工作汇报", "客户提案", "教学课件"],
        "requires": ["首次联网下载约 23MB 引擎"],
        "skill_dir": "ppt-master-studio",
        "entry": "scripts/setup_engine.py → 上游引擎",
        "presets": ["服从上游路由"],
        "default_preset": "自动",
        "note": "引擎为外部发布版，软件负责整理 brief 与材料、生成可直接执行的工作单。",
    },
    {
        "id": "open_design",
        "name": "Open Design 精修",
        "vendor": "Open Design v0.27.3",
        "mode": "external_tool",
        "color": "#FB923C",
        "tag": "桌面工作台",
        "inputs": ["brief + 大纲文本"],
        "outputs": ["杂志级设计稿", "PPTX / PDF"],
        "strengths": ["142+ 设计系统", "259+ 技能", "Magazine Decks", "拖拽精修"],
        "keywords": ["杂志级", "编辑级", "设计系统", "拖拽", "精修", "工作台"],
        "best_for": ["高设计感交付", "交互式精修"],
        "requires": ["portable/ 绿色版", "用户双击启动脚本"],
        "skill_dir": "",
        "entry": "start-workbench.bat | start-portable.bat",
        "presets": ["Magazine Decks"],
        "default_preset": "Magazine Decks",
        "note": "外部桌面应用，端口动态；软件只负责内容交接，不代替人在 UI 里操作。",
    },
    {
        "id": "prompt_optimizer",
        "name": "PromptOptimizer",
        "vendor": "prompt-optimizer MCP v0.2.0-beta.5",
        "mode": "service",
        "color": "#818CF8",
        "tag": "需求优化",
        "inputs": ["自然语言需求"],
        "outputs": ["结构化 brief", "优化后提示词"],
        "strengths": ["按用户已配置模型优化", "对照测试", "收藏/历史复用"],
        "keywords": ["优化提示词", "优化需求", "prompt"],
        "best_for": ["需求模糊时先厘清"],
        "requires": ["I:/PromptOptimizer", "Node.js MCP stdio"],
        "skill_dir": "",
        "entry": "packages/mcp-server/bin/prompt-optimizer-product-mcp.cjs",
        "presets": [],
        "default_preset": "",
        "note": "stdio MCP 服务，不暴露 HTTP；软件内置规则化需求解析作为离线兜底。",
    },
]

BY_ID = {c["id"]: c for c in CAPABILITIES}

# 辅助能力：不与主渲染能力互斥，可叠加
AUXILIARY = {"prompt_optimizer", "huashu", "open_design"}

# 能在本机端到端出成品的能力
RENDERERS = [c["id"] for c in CAPABILITIES if c["mode"] == "local_render"]

STYLE_ALIASES = {
    "苹果发布会": ("workbench", "keynote_apple"),
    "发布会": ("workbench", "keynote_apple"),
    "keynote": ("workbench", "keynote_light"),
    "民航蓝": ("workbench", "aviation_blue"),
    "中国红": ("workbench", "china_red"),
    "极简": ("workbench", "swiss"),
    "培训手册": ("workbench", "training_manual"),
    "黑客终端": ("html_ppt", "scifi_neon"),
    "终端绿": ("html_ppt", "scifi_neon"),
    "赛博": ("html_ppt", "scifi_neon"),
    "霓虹": ("html_ppt", "scifi_neon"),
    "科技深蓝": ("html_ppt", "tech_deepblue"),
    "咨询": ("html_ppt", "consulting_tech_dark"),
    "商务": ("html_ppt", "navy_corporate"),
    "清新": ("html_ppt", "green_professional"),
    "瑞士": ("guizang", "瑞士·IKB"),
    "杂志": ("guizang", "杂志·墨水经典"),
    "人文": ("guizang", "杂志·墨水经典"),
}


def route(brief: dict, selected: list[str] | None = None) -> dict:
    """按需求反查能力。返回 primary / aux / reason。

    selected 非空时以用户勾选为准（仍会补必要的辅助能力）。
    """
    text = " ".join(str(brief.get(k, "")) for k in ("topic", "purpose", "audience", "style_hint", "notes")).lower()
    if selected:
        primary = [s for s in selected if s in BY_ID and s not in AUXILIARY]
        aux = [s for s in selected if s in AUXILIARY]
        if not primary:
            primary = ["html_ppt"]
    else:
        scores = {}
        for cap in CAPABILITIES:
            if cap["id"] in AUXILIARY:
                continue
            score = sum(2 for kw in cap["keywords"] if kw.lower() in text)
            score += sum(1 for kw in cap["best_for"] if kw.lower() in text)
            scores[cap["id"]] = score
        best = max(scores.values()) if scores else 0
        # 无关键词命中时走通用默认
        primary = [k for k, v in scores.items() if v == best and v > 0] or ["html_ppt"]
        primary = primary[:2]
        aux = []
        if brief.get("optimize_brief"):
            aux.append("prompt_optimizer")
        if "品牌" in text or "评审" in text:
            aux.append("huashu")
    return {
        "primary": primary,
        "aux": aux,
        "reason": "关键词命中" if not selected else "用户指定",
        "scores": scores if not selected else {},
    }


def resolve_style(style_hint: str) -> tuple[str, str]:
    """把用户风格词解析为 (能力 id, 预设名)。"""
    hint = (style_hint or "").strip()
    for alias, pair in STYLE_ALIASES.items():
        if alias in hint:
            return pair
    for cap in CAPABILITIES:
        for p in cap["presets"]:
            if p and p.lower() in hint.lower():
                return cap["id"], p
    return "html_ppt", "tech_deepblue"


def describe(cap_id: str) -> str:
    c = BY_ID.get(cap_id)
    if not c:
        return ""
    return f"{c['name']}（{c['tag']}）：{c['outputs'][0]}｜依赖：{'、'.join(c['requires'])}"
