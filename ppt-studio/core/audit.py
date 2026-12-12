# -*- coding: utf-8 -*-
"""版面体检器：确定性检测，不依赖 LLM。

借鉴 pbakaus/impeccable 的 `detect` 思想 —— AI 写出来的东西之所以「有 AI 味」，
不是因为模型不够强，而是因为没人机械地检查它。所以这里做的是**规则化体检**：
每条规则都能被机器判定，给出「哪一页、什么问题、怎么改」。

规则来源：
  · finesse-skill 的「反廉价黑名单」与「起飞前自检」
  · impeccable 的反 AI 味清单（紫蓝渐变、emoji 凑数、无信息标题）
  · 演示设计常识：一屏一个焦点、全页只有一个持续动画、动效不压文字

分级：block 必须改 / warn 建议改 / tip 可选优化
"""

import re

# 严重级别
BLOCK, WARN, TIP = "block", "warn", "tip"
LEVEL_NAME = {BLOCK: "必改", WARN: "建议", TIP: "可选"}

# 反廉价黑名单：这些 emoji 当图标用是典型的 AI 味
_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF"
    "\U00002190-\U000021FF\U00002B00-\U00002BFF]")

# 无信息标题：只有结构没有内容
_VAGUE = re.compile(
    r"^(第[一二三四五六七八九十\d]+[部章节部分页]|概述|简介|引言|前言|总结|小结|"
    r"背景|内容|正文|附录|结束|谢谢|thank\s*you|overview|introduction|summary|"
    r"part\s*\d+|section\s*\d+|agenda|contents)$",
    re.I)

# 页面类型的中文名（报告里用）
TYPE_NAME = {
    "cover": "封面", "content": "要点", "stats": "数字", "compare": "对比",
    "quote": "金句", "timeline": "时间轴", "image": "图片", "closing": "结尾",
    "section": "章节页", "table": "表格",
}

# 单页容量上限（演示不是文档：观众扫一眼就该抓住重点）
MAX_BULLETS = 6          # 要点条数
MAX_BULLET_LEN = 40      # 单条字数
MAX_TITLE_LEN = 22       # 标题字数
MAX_STATS = 4            # 数字页指标数
MAX_SLIDES = 40
MIN_SLIDES = 4


class Finding:
    """一条体检结论。"""

    def __init__(self, level, rule, page, msg, fix=""):
        self.level = level
        self.rule = rule
        self.page = page      # 页码（1 起）；0 表示全篇
        self.msg = msg
        self.fix = fix

    def __repr__(self):
        return f"<{self.level} {self.rule} p{self.page}>"

    def line(self):
        where = f"第 {self.page} 页" if self.page else "全篇"
        s = f"[{LEVEL_NAME[self.level]}] {where} · {self.msg}"
        if self.fix:
            s += f"\n        → {self.fix}"
        return s


def _texts(slide):
    """取出一页里所有会被读到的文字。"""
    out = []
    for k in ("title", "subtitle", "leftTitle", "rightTitle", "caption"):
        v = slide.get(k)
        if isinstance(v, str) and v.strip():
            out.append(v.strip())
    for k in ("bullets", "left", "right"):
        v = slide.get(k)
        if isinstance(v, list):
            out.extend(str(x).strip() for x in v if str(x).strip())
    for st in slide.get("stats") or []:
        if isinstance(st, dict):
            for k in ("value", "label"):
                if st.get(k):
                    out.append(str(st[k]).strip())
    for it in slide.get("items") or []:
        if isinstance(it, dict):
            for k in ("title", "desc", "text"):
                if it.get(k):
                    out.append(str(it[k]).strip())
    return out


def audit_deck(deck):
    """对一份大纲做机械体检，返回 Finding 列表。空列表 = 全部合格。"""
    if isinstance(deck, str):
        import json
        try:
            deck = json.loads(deck)
        except Exception:
            return [Finding(BLOCK, "parse", 0, "大纲不是合法的 JSON", "检查生成环节")]
    if not isinstance(deck, dict):
        return [Finding(BLOCK, "parse", 0, "大纲结构错误", "需要 dict")]

    slides = deck.get("slides") or []
    out = []
    n = len(slides)

    # ───── 全篇结构 ─────
    if n < MIN_SLIDES:
        out.append(Finding(WARN, "too-short", 0,
                           f"只有 {n} 页，内容偏薄",
                           f"建议至少 {MIN_SLIDES} 页：封面 + 2~3 页正文 + 结尾"))
    if n > MAX_SLIDES:
        out.append(Finding(WARN, "too-long", 0,
                           f"共 {n} 页，容易讲不完",
                           "合并同类项，或拆成多份演示"))
    types = [s.get("type", "content") for s in slides]
    if "cover" not in types:
        out.append(Finding(WARN, "no-cover", 0, "缺封面页", "第一页用 cover 页型"))
    if "closing" not in types:
        out.append(Finding(TIP, "no-closing", 0, "缺结尾页",
                           "加一页 closing 收束全篇"))

    # ───── 逐页检查 ─────
    for i, s in enumerate(slides, 1):
        t = s.get("type", "content")
        tn = TYPE_NAME.get(t, t)
        texts = _texts(s)

        # 文字溢出风险
        bullets = [str(b).strip() for b in (s.get("bullets") or []) if str(b).strip()]
        stats = s.get("stats") or []
        if len(bullets) > MAX_BULLETS:
            out.append(Finding(BLOCK, "overflow-bullets", i,
                               f"{tn}页有 {len(bullets)} 条要点，超过 {MAX_BULLETS} 条会溢出",
                               "拆成两页，或把次要要点并进备注"))
        for b in bullets:
            if len(b) > MAX_BULLET_LEN:
                out.append(Finding(WARN, "long-bullet", i,
                                   f"要点长达 {len(b)} 字：{b[:18]}…",
                                   f"压到 {MAX_BULLET_LEN} 字内，或改成对比/数字页"))

        title = (s.get("title") or "").strip()
        if len(title) > MAX_TITLE_LEN:
            out.append(Finding(WARN, "long-title", i,
                               f"标题 {len(title)} 字，过长会折行",
                               f"压到 {MAX_TITLE_LEN} 字内"))
        if title and _VAGUE.match(title):
            out.append(Finding(WARN, "vague-title", i,
                               f"标题「{title}」没有信息量",
                               "换成结论式标题，如「三步把交付周期压到 3 天」"))
        if t not in ("cover", "closing", "section", "image") and not texts:
            out.append(Finding(BLOCK, "empty-slide", i, f"{tn}页没有任何内容", "补内容或删掉"))

        # 只有标题没有正文：观众看到的是一屏大字 + 空白，像没做完
        body = (bullets or s.get("left") or s.get("right") or stats
                or s.get("quote") or s.get("text") or s.get("items")
                or s.get("rows") or s.get("image"))
        if t in ("content", "compare", "stats") and title and not body:
            out.append(Finding(WARN, "title-only", i,
                               f"{tn}页只有标题「{title[:14]}」，正文是空的",
                               "补正文，或改用金句页/章节页"))

        # emoji 凑数
        for tx in texts:
            if _EMOJI.search(tx):
                out.append(Finding(WARN, "emoji-slop", i,
                                   f"用 emoji 当图标：{tx[:16]}",
                                   "换成统一的线性图标或直接删掉"))
                break

        # 数字页
        if t == "stats":
            if len(stats) > MAX_STATS:
                out.append(Finding(WARN, "too-many-stats", i,
                                   f"数字页有 {len(stats)} 个指标，一屏记不住",
                                   f"留最关键的 {MAX_STATS} 个，其余放进备注"))
            for st in stats:
                if not isinstance(st, dict):
                    continue
                if not str(st.get("label") or "").strip():
                    out.append(Finding(BLOCK, "stat-no-label", i,
                                       f"数字「{st.get('value')}」缺标签",
                                       "补上这个数字在说什么"))
                    break

        # 一屏一个焦点
        focus = sum([
            bool(stats),
            bool(s.get("left") or s.get("right")),
            bool(s.get("quote") or s.get("text")),
        ])
        if focus > 1:
            out.append(Finding(WARN, "multi-focus", i,
                               "同页出现多组强调元素，注意力会被分散",
                               "只留一组主视觉，其余降级为普通要点"))

    # ───── 节奏：连续同版式 ─────
    run, prev = 1, None
    for i, t in enumerate(types, 1):
        if t == prev:
            run += 1
            if run == 3:
                out.append(Finding(WARN, "rhythm-monotone", i,
                                   f"连续 {run} 页都是{TYPE_NAME.get(t, t)}页，节奏单调",
                                   "插入数字页、对比页或金句页调剂"))
        else:
            run, prev = 1, t

    # ───── 动效节制 ─────
    amb = deck.get("ambient") or "none"
    trans = deck.get("transition") or "fade"
    ins = deck.get("insertion") or "fade"
    tech_motion = {"scan", "glitch", "hologram", "typewriter", "dataflow"}
    layers = sum([amb != "none", trans in tech_motion, ins in tech_motion])
    if layers >= 3:
        out.append(Finding(WARN, "motion-overload", 0,
                           f"氛围 + 转场 + 插入动画三层同时上（{amb}/{trans}/{ins}）",
                           "全页只留一个持续动画，其余降级为淡入淡出"))
    if amb != "none" and deck.get("autoplay"):
        try:
            if float(deck.get("autoplay")) > 0 and deck.get("interaction_mode") == "high":
                out.append(Finding(WARN, "autoplay-vs-interaction", 0,
                                   "交互型演示却自动播放，会替观众翻页",
                                   "关掉自动播放，把控制权留给观众"))
        except Exception:
            pass

    # ───── 配色反 AI 味 ─────
    style = deck.get("style") or ""
    if style in ("tech_deepblue", "tech"):
        out.append(Finding(TIP, "ai-slop-palette", 0,
                           "默认科技深蓝是最常见的 AI 配色，容易撞脸",
                           "换一个更贴合主题气质的模板"))

    return out


def format_report(findings, deck_title=""):
    """把体检结果排成人能读的报告。"""
    if not findings:
        head = f"版面体检通过 · 「{deck_title}」未发现问题" if deck_title else "版面体检通过 · 未发现问题"
        return head + "\n\n全部规则均已达标，可以直接导出。"

    order = {BLOCK: 0, WARN: 1, TIP: 2}
    findings = sorted(findings, key=lambda f: (order[f.level], f.page))
    nb = sum(1 for f in findings if f.level == BLOCK)
    nw = sum(1 for f in findings if f.level == WARN)
    nt = sum(1 for f in findings if f.level == TIP)

    head = f"版面体检 · 「{deck_title}」" if deck_title else "版面体检"
    lines = [head, f"必改 {nb} · 建议 {nw} · 可选 {nt}", "─" * 46]
    for f in findings:
        lines.append(f.line())
    return "\n".join(lines)


def score(findings):
    """0~100 的健康分：必改扣 12，建议扣 5，可选扣 2。"""
    s = 100
    for f in findings:
        s -= {BLOCK: 12, WARN: 5, TIP: 2}[f.level]
    return max(0, s)
