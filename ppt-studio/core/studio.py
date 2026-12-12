# -*- coding: utf-8 -*-
"""PPT 工坊 · 创作内核

需求 → 结构化 brief → 能力路由 → 叙事大纲 → 渲染 → 改写。
离线时全部走本机规则与内置模板； PromptOptimizer 可用时可通过 MCP 增强 brief。
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capabilities as caps

PAGE_TYPES = ("cover", "content", "cards", "stats", "compare", "timeline", "chart", "closing")


@dataclass
class Brief:
    topic: str = ""
    subtitle: str = ""
    audience: str = ""
    purpose: str = ""
    pages: int = 8
    density: str = "low"          # low=演讲型 / high=阅读型
    style_hint: str = ""
    source_text: str = ""
    constraints: str = ""
    optimize_brief: bool = False
    extra: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


# ---------- 需求解析 ----------

def analyze_brief(text: str, source_text: str = "", hints: dict | None = None) -> Brief:
    """把自然语言需求解析成结构化 brief。纯规则，离线可用。"""
    t = (text or "").strip()
    hints = hints or {}
    b = Brief()

    # 页数
    m = re.search(r"(\d{1,2})\s*(?:页|张|slides?|pages?)", t, re.I)
    if m:
        b.pages = max(3, min(30, int(m.group(1))))

    # 受众 / 用途
    m = re.search(r"(?:面向|受众(?:是)?|给|听众(?:是)?)\s*([^，。；,\.;\n]{2,20})", t)
    if m:
        b.audience = m.group(1).strip()
    m = re.search(r"(?:用于|用途(?:是)?|场景(?:是)?)\s*([^，。；,\.;\n]{2,20})", t)
    if m:
        b.purpose = m.group(1).strip()

    # 密度
    if re.search(r"阅读|详细|自解释|手册|报告|异步", t):
        b.density = "high"
    if re.search(r"演讲|口播|大字|轻量|keynote", t, re.I):
        b.density = "low"

    # 风格
    m = re.search(r"(?:风格|样式|视觉|调性)\s*(?:是|用|要|为)?\s*([^，。；,\.;\n]{2,24})", t)
    if m:
        b.style_hint = m.group(1).strip()
    else:
        # 直接在需求里找已知风格词
        for alias in caps.STYLE_ALIASES:
            if alias in t:
                b.style_hint = alias
                break

    # 副标题
    m = re.search(r"副标题\s*(?:是|为|：|:)\s*([^，。；\n]{2,30})", t)
    if m:
        b.subtitle = m.group(1).strip()

    # 硬约束
    m = re.search(r"(?:必须|不要|禁止|不能|需要包含)\s*([^。；\n]{2,60})", t)
    if m:
        b.constraints = m.group(0).strip()

    # 主题：去掉指令性前缀，取第一句或冒号后内容
    subject = re.sub(r"^(?:帮我|请|麻烦)?(?:做|生成|制作|写|改|创建)\s*(?:一份|一个|一份关于|一份)?", "", t)
    subject = re.sub(r"\d{1,2}\s*(?:页|张|slides?|pages?)", "", subject, flags=re.I)
    subject = re.split(r"[，。；\n,\.;]", subject)[0]
    subject = re.sub(r"(?:风格|受众|面向|用于).*$", "", subject).strip(" ：:、,，。")
    b.topic = (hints.get("topic") or subject or t[:40] or "未命名演示").strip()
    b.source_text = (hints.get("source_text") or source_text or "").strip()
    b.optimize_brief = bool(hints.get("optimize_brief") or "优化" in t and "提示词" in t)
    b.extra = {k: v for k, v in hints.items() if k not in ("topic", "source_text", "optimize_brief")}
    return b


# ---------- 内容切分 ----------

def _split_source(text: str, max_blocks: int) -> list[str]:
    if not text:
        return []
    # 优先按空行 / 标题行切块
    chunks = [c.strip() for c in re.split(r"\n\s*\n|^#{1,3}\s+", text, flags=re.M) if c.strip()]
    if len(chunks) < 2:
        chunks = [s.strip() for s in re.split(r"[。！？!?；;]", text) if s.strip()]
    return chunks[:max_blocks]


def _short(s: str, n: int = 46) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _bullets(chunk: str, limit: int) -> list[str]:
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.、])\s*", "", ln).strip()
             for ln in chunk.splitlines() if ln.strip()]
    if not lines:
        lines = [s.strip() for s in re.split(r"[。！？!?；;]", chunk) if s.strip()]
    out = [_short(x, 52) for x in lines if x]
    return out[:limit] or ["（此处待补充实际内容）"]


# ---------- 大纲生成 ----------

def build_outline(brief: Brief, cap_id: str = "html_ppt", preset: str = "") -> dict:
    """按叙事弧生成统一大纲。无素材时用结构性占位，不虚构事实数据。"""
    cap = caps.BY_ID.get(cap_id, caps.BY_ID["html_ppt"])
    if not preset and brief.style_hint:
        style_cap, style_preset = caps.resolve_style(brief.style_hint)
        if style_cap == cap_id and style_preset:
            preset = style_preset
    preset = preset or cap["default_preset"]
    total = max(4, min(30, brief.pages))
    blocks = _split_source(brief.source_text, total + 4)
    dense = brief.density == "high"
    per_page = 6 if dense else 3

    slides: list[dict] = [
        {"type": "cover", "title": brief.topic, "subtitle": brief.subtitle or brief.audience or "演示文稿"}
    ]

    # 定调
    if total > 4:
        slides.append({
            "type": "content",
            "title": "背景与目标",
            "bullets": _bullets(blocks[0], per_page) if blocks else [
                "说明本次演示要解决的问题",
                "明确受众与期望达成的结论",
                "给出后续内容的结构地图",
            ],
        })

    # 主体
    body_n = total - len(slides) - 1
    for i in range(body_n):
        chunk = blocks[min(i + 1, len(blocks) - 1)] if blocks else ""
        kind = (i + len(slides)) % 4
        if kind == 1 and dense:
            slides.append({
                "type": "cards",
                "title": f"要点 {i + 1}",
                "cards": [{"title": f"维度 {j + 1}", "desc": _short(x, 38)}
                          for j, x in enumerate(_bullets(chunk, 3))],
            })
        elif kind == 2:
            items = _bullets(chunk, 4)
            slides.append({
                "type": "compare",
                "title": f"对比 {i + 1}",
                "leftTitle": "现状 / 方案 A",
                "rightTitle": "改进 / 方案 B",
                "left": items[:2] or ["待补充"],
                "right": items[2:] or ["待补充"],
            })
        elif kind == 3 and dense:
            slides.append({
                "type": "timeline",
                "title": f"进程 {i + 1}",
                "items": [{"time": f"阶段 {j + 1}", "text": _short(x, 40)}
                          for j, x in enumerate(_bullets(chunk, 4))],
            })
        else:
            slides.append({
                "type": "content",
                "title": f"核心内容 {i + 1}",
                "bullets": _bullets(chunk, per_page),
            })

    slides.append({
        "type": "closing",
        "title": "小结与行动建议",
        "bullets": [
            brief.topic,
            brief.constraints or "结论待确认后填入",
            "下一步：明确责任人与时间节点",
        ],
    })

    return {
        "title": brief.topic,
        "subtitle": brief.subtitle,
        "audience": brief.audience,
        "purpose": brief.purpose,
        "style": preset,
        "capability": cap_id,
        "density": brief.density,
        "constraints": brief.constraints,
        "slides": slides[:total],
        "_meta": {
            "generated_by": "PPT工坊创作内核",
            "has_source": bool(brief.source_text),
            "note": "无原始素材的页面为结构性占位，请替换为实际内容/数据。" if not brief.source_text else "",
        },
    }


def rewrite(outline: dict, instruction: str) -> tuple[dict, str]:
    """按自然语言指令改写大纲。返回 (新大纲, 变更说明)。"""
    d = json.loads(json.dumps(outline, ensure_ascii=False))
    changes = []
    ins = instruction or ""

    # 风格 / 能力变更
    cap_id, preset = caps.resolve_style(ins)
    if preset and preset != d.get("style"):
        old = d.get("style")
        d["style"] = preset
        d["capability"] = cap_id
        changes.append(f"风格：{old} → {preset}（能力切换至 {caps.BY_ID[cap_id]['name']}）")

    # 页数压缩 / 扩展
    m = re.search(r"(?:压缩|精简|缩减|控制在|改成|改为|缩到)\s*(\d{1,2})\s*页", ins)
    if m:
        target = max(4, int(m.group(1)))
        keep = [d["slides"][0]] + d["slides"][1:-1][: target - 2] + [d["slides"][-1]]
        d["slides"] = keep
        changes.append(f"页数：{len(outline['slides'])} → {len(keep)}")

    # 密度切换
    if re.search(r"阅读型|详细|自解释|加内容", ins):
        d["density"] = "high"
        changes.append("密度：改为阅读型（每页信息量上调）")
    if re.search(r"演讲型|简洁|大字|口播", ins):
        d["density"] = "low"
        changes.append("密度：改为演讲型（每页信息量下调）")

    # 强调某主题 → 新增一页
    m = re.search(r"(?:强调|突出|重点讲|补充)\s*([^，。；,\.;\n]{2,24})", ins)
    if m and len(d["slides"]) < 30:
        topic = m.group(1).strip()
        d["slides"].insert(-1, {"type": "content", "title": topic,
                                "bullets": [f"关于{topic}的关键事实（待补充）", "与主题的关系", "结论与建议"]})
        changes.append(f"新增页：{topic}")

    # 受众替换
    m = re.search(r"(?:受众|面向)\s*(?:改为|换成|改成)\s*([^，。；,\.;\n]{2,20})", ins)
    if m:
        d["audience"] = m.group(1).strip()
        changes.append(f"受众：改为 {d['audience']}")

    if not changes:
        changes.append("未识别到明确改写指令，原大纲保持不变")
    d.setdefault("_meta", {})["rewrite"] = changes
    return d, "；".join(changes)


# ---------- 渲染调度 ----------

def render(outline: dict, cap_id: str | None = None, out_dir: str = "", **kwargs) -> dict:
    """按能力调度渲染。返回 {ok, files, logs, capability}。"""
    cap_id = cap_id or outline.get("capability") or "html_ppt"
    import adapters
    return adapters.render(outline, cap_id, out_dir, **kwargs)


def outline_to_markdown(outline: dict) -> str:
    lines = [f"# {outline.get('title', '演示文稿')}", ""]
    if outline.get("subtitle"):
        lines += [f"> {outline['subtitle']}", ""]
    for i, s in enumerate(outline.get("slides", []), 1):
        lines.append(f"## 第 {i} 页 · {s.get('title', '')}")
        if s.get("bullets"):
            lines += [f"- {b}" for b in s["bullets"]]
        if s.get("cards"):
            lines += [f"- {c.get('title','')}：{c.get('desc','')}" for c in s["cards"]]
        if s.get("stats"):
            lines += [f"- {x.get('value','')} {x.get('label','')}" for x in s["stats"]]
        lines.append("")
    return "\n".join(lines)


def outline_from_markdown(md: str) -> dict:
    """兼容旧版：Markdown → 统一大纲。"""
    import engine
    d = engine.parse_outline(md)
    d.setdefault("slides", [])
    return d


def save_outline(outline: dict, path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(outline, f, ensure_ascii=False, indent=2)
    return path


# ---------- 参考资料自动起草 ----------
# 纯规则、离线可用：从「创作需求」里抽主题 / 受众 / 用途 / 观点句 / 数字指标 / 术语，
# 拼成一份结构化草稿写进参考资料框。用户可以直接改，改完再生成大纲，
# 大纲质量会明显好于「空参考资料」。
_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(%|％|个百分点|倍|万|亿|元|人|天|小时|分钟|秒|次|个|项|套|页|吨|公里|kg|km|h)?")
_TERM_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-\.]{2,}|[\u4e00-\u9fa5]{2,4}(?:率|度|量|比|值|体系|模型|机制|平台|系统|流程|标准|规范)")
_STOP = ("做一份", "帮我", "请", "麻烦", "生成", "制作", "关于", "用于", "面向",
         "的分享", "分享", "演示", "报告", "一个", "一份", "我们", "以及", "并且")
# 术语里出现这些虚词/动词，说明切错了边界，直接丢弃
_TERM_BAD = "要把的和与及或在对于将已是被让给从向"
# 含这些趋势/时间词的候选是「短语」不是「术语」，丢掉
_TERM_BAD_WORDS = ("同比", "环比", "下降", "上升", "增长", "提升", "降低",
                   "完成", "达到", "实现", "目前", "今年", "去年")


def _sentences(text: str) -> list[str]:
    parts = re.split(r"[。；;！!？?\n]+", text or "")
    return [p.strip(" ，,、：:") for p in parts if len(p.strip()) >= 6]


def _claims(text: str, limit: int = 5) -> list[str]:
    """挑出像「观点/事实」的句子：够长、含动词或数字、不是纯指令。"""
    out = []
    for s in _sentences(text):
        if any(k in s for k in _STOP) and not _NUM_RE.search(s):
            continue
        if len(s) < 8:
            continue
        out.append(_short(s, 60))
        if len(out) >= limit:
            break
    return out


def _metrics(text: str, limit: int = 5) -> list[str]:
    seen, out = set(), []
    for m in _NUM_RE.finditer(text or ""):
        val, unit = m.group(1), (m.group(2) or "")
        key = val + unit
        if key in seen:
            continue
        seen.add(key)
        out.append(f"{val}{unit}")
        if len(out) >= limit:
            break
    return out


def _terms(text: str, limit: int = 8) -> list[str]:
    seen, out = set(), []
    for m in _TERM_RE.finditer(text or ""):
        t = m.group(0)
        if t in seen or any(k in t for k in _STOP):
            continue
        if any(ch in t for ch in _TERM_BAD):
            continue
        if any(w in t for w in _TERM_BAD_WORDS):
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= limit:
            break
    return out


def draft_reference(brief_text: str, existing: str = "") -> str:
    """按需求起草一份可编辑的参考资料。已有内容保留在末尾，不覆盖用户成果。"""
    b = analyze_brief(brief_text)
    lines = ["# 参考资料（自动生成 · 可直接修改）", ""]
    lines.append(f"【主题】{b.topic or '待补充'}")
    lines.append(f"【受众】{b.audience or '待补充'}")
    lines.append(f"【用途】{b.purpose or '待补充'}")
    if b.constraints:
        lines.append(f"【硬约束】{b.constraints}")
    lines.append("")

    claims = _claims(brief_text)
    lines.append("## 核心观点")
    lines += [f"{i}. {c}" for i, c in enumerate(claims, 1)] or ["1. 待补充：本次要解决的核心问题"]
    lines.append("")

    ms = _metrics(brief_text)
    lines.append("## 关键数据（请核对为真实数字）")
    lines += [f"- {m}：口径 / 来源待补" for m in ms] or ["- 指标 A：数值待补", "- 指标 B：数值待补"]
    lines.append("")

    ts = _terms(brief_text)
    if ts:
        lines.append("## 术语与口径")
        lines += [f"- {t}" for t in ts]
        lines.append("")

    lines.append("## 建议章节")
    lines += ["- 背景与目标", "- 现状与问题", "- 方案与路径", "- 成效与数据", "- 下一步计划"]
    lines.append("")

    lines.append("## 待补充素材")
    lines += ["- 现场照片 / 截图", "- 数据表或图表", "- 引用出处"]
    lines.append("")

    if (existing or "").strip():
        lines.append("---")
        lines.append("## 我补充的内容")
        lines.append(existing.strip())
    return "\n".join(lines).strip() + "\n"


# =====================================================================
# Word (.docx) → 大纲
# =====================================================================
# 为什么不用 python-docx：它是第三方依赖，打包体积与隐藏导入成本都不划算；
# docx 本质是 zip + OOXML，直接读 XML 更可控，也能拿到 python-docx 拿不到的东西
# （样式继承来的大纲级别、列表编号、表格结构）。

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# 标题样式名 → 级别。中英文 Word 都要认，样式名可能是 "Heading 1" / "标题 1" / "标题1"
_HEAD_RE = re.compile(r"(?:heading|标题)\s*([1-9])", re.I)
_TITLE_NAMES = ("title", "标题", "文档标题", "封面")
_CLOSING_HINT = ("总结", "结语", "结束", "致谢", "谢谢", "问答", "qa", "q&a")


def _docx_style_maps(z):
    """styles.xml → {styleId: (名称, 大纲级别)}。大纲级别来自样式自身的 outlineLvl。"""
    from xml.etree import ElementTree as ET
    names, levels = {}, {}
    if "word/styles.xml" not in z.namelist():
        return names, levels
    root = ET.fromstring(z.read("word/styles.xml"))
    for st in root.iter(_W + "style"):
        sid = st.get(_W + "styleId") or ""
        nm = st.find(_W + "name")
        names[sid] = (nm.get(_W + "val") if nm is not None else "") or ""
        lvl = st.find(_W + "pPr/" + _W + "outlineLvl")
        if lvl is not None and lvl.get(_W + "val") is not None:
            try:
                levels[sid] = int(lvl.get(_W + "val")) + 1
            except ValueError:
                pass
    return names, levels


def _docx_para_level(p, names, levels):
    """判定段落层级：0=正文，1..9=标题级别，-1=文档标题（封面）。"""
    pPr = p.find(_W + "pPr")
    sid = ""
    if pPr is not None:
        ps = pPr.find(_W + "pStyle")
        if ps is not None:
            sid = ps.get(_W + "val") or ""
    nm = names.get(sid, "")
    if nm and nm.strip().lower() in _TITLE_NAMES:
        return -1
    m = _HEAD_RE.search(nm)
    if m:
        return int(m.group(1))
    if sid in levels:
        return levels[sid]
    if pPr is not None:
        ol = pPr.find(_W + "outlineLvl")
        if ol is not None and ol.get(_W + "val") is not None:
            try:
                v = int(ol.get(_W + "val"))
                if v < 9:  # 9 在 OOXML 里表示"正文文本"
                    return v + 1
            except ValueError:
                pass
    return 0


def _docx_para_text(p):
    """段落纯文本。w:tab → 空格，w:br → 换行；跳过删除线/隐藏文字之外的一切噪音。"""
    out = []
    for node in p.iter():
        tag = node.tag
        if tag == _W + "t":
            out.append(node.text or "")
        elif tag == _W + "tab":
            out.append(" ")
        elif tag in (_W + "br", _W + "cr"):
            out.append("\n")
    return "".join(out).strip()


def _docx_is_list(p):
    pPr = p.find(_W + "pPr")
    return pPr is not None and pPr.find(_W + "numPr") is not None


def _docx_is_bold(p):
    """整段加粗且很短 —— 中文文档里常见的"伪标题"（没用标题样式，只加粗放大）。"""
    runs = [r for r in p.findall(_W + "r") if (r.find(_W + "t") is not None)]
    if not runs:
        return False
    for r in runs:
        rPr = r.find(_W + "rPr")
        if rPr is None or rPr.find(_W + "b") is None:
            return False
        b = rPr.find(_W + "b")
        if (b.get(_W + "val") or "true").lower() in ("0", "false"):
            return False
    return True


def docx_blocks(path: str) -> list[dict]:
    """按文档顺序返回结构化块：{kind, level, text}。

    kind ∈ title / heading / para / list / table
    """
    import zipfile
    from xml.etree import ElementTree as ET

    try:
        z = zipfile.ZipFile(path)
    except Exception:
        raise ValueError("无法打开该文件，若为旧版 .doc 请先在 Word 里另存为 .docx")
    with z:
        if "word/document.xml" not in z.namelist():
            raise ValueError("不是有效的 Word 文档（缺少 word/document.xml）")
        names, levels = _docx_style_maps(z)
        root = ET.fromstring(z.read("word/document.xml"))
        body = root.find(_W + "body")
        if body is None:
            raise ValueError("Word 文档为空")

        blocks = []
        for child in body:
            if child.tag == _W + "p":
                text = _docx_para_text(child)
                if not text:
                    continue
                lvl = _docx_para_level(child, names, levels)
                if lvl == -1:
                    kind = "title"
                elif lvl >= 1:
                    kind = "heading"
                elif _docx_is_list(child):
                    kind = "list"
                else:
                    kind = "para"
                blocks.append({"kind": kind, "level": max(lvl, 0), "text": text,
                               "bold": _docx_is_bold(child)})
            elif child.tag == _W + "tbl":
                for tr in child.findall(_W + "tr"):
                    cells = []
                    for tc in tr.findall(_W + "tc"):
                        cells.append(" ".join(
                            t for t in (_docx_para_text(p) for p in tc.findall(_W + "p")) if t))
                    cells = [c for c in cells if c]
                    if cells:
                        blocks.append({"kind": "table", "level": 0,
                                       "text": " | ".join(cells), "bold": False})
        return blocks


def _split_long(text: str, limit: int = 90) -> list[str]:
    """过长的正文拆成多条要点，避免一页塞一段话。"""
    if len(text) <= limit:
        return [text]
    parts = [s.strip() for s in re.split(r"(?<=[。；;！？!?])\s*", text) if s.strip()]
    out, cur = [], ""
    for p in parts:
        if cur and len(cur) + len(p) > limit:
            out.append(cur)
            cur = p
        else:
            cur += p
    if cur:
        out.append(cur)
    return out or [text]


def docx_to_markdown(path: str) -> str:
    """Word → 简化 Markdown，交给已有的 Markdown 大纲解析器。

    有标题样式时结构直接成立；没有标题样式时把"加粗短句"和
    「一、/1./（一）/第X部分」这类中文序号提升为标题。
    """
    blocks = docx_blocks(path)
    if not blocks:
        raise ValueError("Word 文档里没有可提取的文字")

    has_heading = any(b["kind"] == "title" or (b["kind"] == "heading" and b["level"] <= 2)
                      for b in blocks)
    cn_num = re.compile(r"^(?:[一二三四五六七八九十]+、|（[一二三四五六七八九十]+）"
                        r"|第[一二三四五六七八九十\d]+[部分章节篇]"
                        r"|\d+[.、]\s*\D)")

    lines, seen_title = [], False
    for b in blocks:
        t, kind, lvl = b["text"], b["kind"], b["level"]
        if kind == "title" and not seen_title:
            lines += ["# " + t, ""]
            seen_title = True
        elif kind == "heading" and lvl >= 3:
            # 三级及以下标题不单独成页（否则父标题页会空着），降级成一条要点
            lines.append("- " + t)
        elif kind == "heading":
            if not seen_title and not lines:
                lines += ["# " + t, ""]   # 首个一级标题当封面
                seen_title = True
            else:
                lines += ["## " + t, ""]
        elif kind in ("list", "table"):
            lines.append("- " + t)
        else:  # para
            promote = (not has_heading and len(t) <= 32
                       and (b["bold"] or cn_num.match(t))
                       and not t.endswith(("。", "；", "，", ".", ";", ",")))
            if promote:
                if not seen_title and not lines:
                    lines += ["# " + t, ""]
                    seen_title = True
                else:
                    lines += ["## " + t, ""]
            else:
                for piece in _split_long(t):
                    lines.append("- " + piece)

    # 全文既没有标题样式、也没有可识别的序号/加粗短句：首段当封面，其余每 4 条切一页，
    # 否则 parse_outline 会因为一个标题都没有而直接抛错。
    if not any(l.startswith(("# ", "## ")) for l in lines):
        paras = [l[2:] for l in lines if l.startswith("- ")]
        if not paras:
            raise ValueError("Word 文档里没有可提取的文字")
        head = re.split(r"[。；;，,]", paras[0])[0][:40] or "导入的演示"
        lines = ["# " + head, ""]
        rest = paras[1:]
        for i in range(0, len(rest), 4):
            lines += ["## 要点 %d" % (i // 4 + 1), ""]
            lines += ["- " + p for p in rest[i:i + 4]]
    return "\n".join(lines).strip()


def outline_from_docx(path: str) -> dict:
    """Word → 统一大纲。优先按标题样式取结构，失败则回落到 Markdown 规则。"""
    import engine
    md = docx_to_markdown(path)
    deck = engine.parse_outline(md)
    slides = deck.get("slides") or []

    # 封面后面紧跟的那段文字是副标题，不是要点
    if slides and slides[0].get("type") == "cover" and slides[0].get("bullets"):
        bl = slides[0].pop("bullets")
        if not deck.get("subtitle"):
            deck["subtitle"] = bl[0]
        if len(bl) > 1:
            slides[0]["bullets"] = bl[1:]

    # 收尾页识别：最后一页标题命中总结/致谢类关键词
    if len(slides) > 2:
        last = slides[-1]
        if last.get("type") == "content" and any(
                k in (last.get("title") or "").lower() for k in _CLOSING_HINT):
            last["type"] = "closing"

    # 要点过多时拆页：单页超过 6 条就均分成两页，避免渲染时挤爆
    out = []
    for s in slides:
        bl = s.get("bullets") or []
        if s.get("type") == "content" and len(bl) > 6:
            mid = (len(bl) + 1) // 2
            out.append({**s, "bullets": bl[:mid]})
            out.append({"type": "content", "title": (s.get("title") or "") + "（续）",
                        "bullets": bl[mid:]})
        else:
            out.append(s)
    deck["slides"] = out
    deck.setdefault("title", out[0].get("title") if out else "导入的演示")
    deck["_meta"] = {"imported_from": path, "source": "docx"}
    return engine.normalize(deck)
