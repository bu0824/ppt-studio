# -*- coding: utf-8 -*-
"""PPT 工坊 · Skill 适配器

每条适配器都对应一个真实 Skill 的真实调用路径：
- 能本机出成品 → 直接调渲染器
- 需要外部服务/人工确认 → 生成完整可执行的任务包，并写清限制
绝不伪造产物、不把任务包说成成品。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILLS_ROOT = os.path.normpath(os.path.join(os.path.expanduser("~"), ".workbuddy", "skills"))
OPEN_DESIGN = os.path.normpath(os.path.join(os.path.expanduser("~"), ".workbuddy", "binaries", "open-design", "portable"))
PROMPT_OPT = "I:/PromptOptimizer"


def _skill(name: str) -> str:
    return os.path.join(SKILLS_ROOT, name)


def _node_cmd() -> str:
    """解析 node 可执行文件：优先 PATH，其次 WorkBuddy 内置 Node 版本目录。
    EXE 双击运行时不继承 WorkBuddy 的 PATH，必须显式兜底，否则渲染静默失败。"""
    found = shutil.which("node")
    if found:
        return found
    base = os.path.normpath(os.path.join(os.path.expanduser("~"), ".workbuddy", "binaries", "node", "versions"))
    if os.path.isdir(base):
        for d in sorted(os.listdir(base), reverse=True):
            exe = os.path.join(base, d, "node.exe")
            if os.path.exists(exe):
                return exe
    return "node"


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", (name or "演示").strip())[:60]


def _read_rules(preset: str) -> tuple[dict, dict]:
    path = os.path.join(_skill("html-ppt-skill"), "references", "template_rules.json")
    try:
        with open(path, encoding="utf-8") as f:
            rules = json.load(f)
    except Exception:
        return {}, {}
    return rules.get("templates", {}).get(preset, {}), rules.get("dimensions", {})


def _decisions(preset: str, has_data: bool, formality: str = "internal") -> dict:
    tpl, dims = _read_rules(preset)
    default = tpl.get("default", {})
    out = {}
    for i in range(1, 10):
        key = f"D{i}"
        if i <= 5:
            rng = tpl.get(key) or []
            val = rng[0] if rng else (list(dims.get(key, {}).get("values", [])) or [""])[0]
            reason = "模版锁定"
        elif i == 6:
            val = default.get("D6", ["bar", "line"])[:2]
            reason = "内容画像：含数据页，保留模版默认图种" if has_data else "无独立图表页，保留模版默认"
        elif i == 7:
            val = default.get("D7", "restrained")
            if formality == "client" and val in ("moderate", "rich"):
                val = "restrained"
                reason = "客户汇报场景，按条件 C1 上限收敛装饰密度"
            else:
                reason = "按模版默认装饰密度"
        elif i == 8:
            val = default.get("D8", ["geometric"])
            reason = "未提供位图素材，用几何装饰"
        else:
            val = default.get("D9", "preset_only")
            reason = "默认不加翻页动效层"
        out[key] = {"value": val, "reason": reason}
    return out


def _to_htmlppt_outline(outline: dict) -> dict:
    """统一大纲 → html-ppt-skill outline.json（符合其 schema）。"""
    preset = outline.get("style") or "tech_deepblue"
    if not _read_rules(preset)[0]:
        preset = "tech_deepblue"
    slides = []
    for i, s in enumerate(outline.get("slides", []), 1):
        t = s.get("type", "content")
        base = {"id": f"slide-{i}", "title": s.get("title", f"第 {i} 页")}
        if t == "cover":
            base.update(layout="cover", tag=outline.get("audience", "") or "演示",
                        subtitle=s.get("subtitle", outline.get("subtitle", "")))
        elif t == "closing":
            base.update(layout="closing", subtitle=s.get("subtitle", "谢谢"),
                        contact="")
        elif t == "compare":
            base.update(layout="comparison",
                        left={"title": s.get("leftTitle", "方案 A"), "items": s.get("left", [])[:5]},
                        right={"title": s.get("rightTitle", "方案 B"), "items": s.get("right", [])[:5]})
        elif t in ("cards", "stats"):
            arr = s.get("cards") or [{"title": x.get("label", ""), "desc": x.get("value", "")}
                                     for x in s.get("stats", [])]
            base.update(layout="content", cards=[
                {"label": c.get("title", "") or f"要点 {j + 1}",
                 "value": str(c.get("value") or f"{j + 1:02d}"),
                 "desc": c.get("desc", "")}
                for j, c in enumerate(arr[:6])
            ])
        elif t == "timeline":
            # 用 diagram/phase 表达阶段，避免退化成纯文字
            items = s.get("items", [])[:6]
            base.update(layout="diagram", diagram={
                "kind": "phase",
                "title": s.get("title", ""),
                "nodes": [{"title": x.get("time", ""), "desc": x.get("text", "")} for x in items],
            })
        else:
            bullets = s.get("bullets", [])[:6]
            cards = [{"label": f"要点 {j + 1}", "value": f"{j + 1:02d}", "desc": b} for j, b in enumerate(bullets)]
            base.update(layout="content", cards=cards or [
                {"label": "待补充", "value": "01", "desc": "请替换为实际内容"}
            ])
        slides.append(base)

    n = len(slides)
    data_pages = sum(1 for s in slides if s.get("layout") in ("chart", "diagram"))
    return {
        "project": _safe(outline.get("title", "演示文稿")),
        "preset": preset,
        "style": {
            "profile": {
                "pages": n,
                "data_pages": data_pages,
                "structure_pages": sum(1 for s in slides if s.get("layout") == "diagram"),
                "has_media": False,
                "formality": "client" if outline.get("audience") else "internal",
            },
            "decisions": _decisions(preset, data_pages > 0,
                                    "client" if outline.get("audience") else "internal"),
        },
        "deck_title": outline.get("title", "演示文稿"),
        "slides": slides,
    }


# ---------- 1. Lewis 可编辑演示：真实渲染 ----------

def render_html_ppt(outline: dict, out_dir: str) -> dict:
    skill = _skill("html-ppt-skill")
    script = os.path.join(skill, "scripts", "build_deck.js")
    if not os.path.exists(script):
        return {"ok": False, "logs": ["未找到 html-ppt-skill 渲染器"], "files": []}
    work = os.path.join(out_dir, "_work")
    os.makedirs(work, exist_ok=True)
    spec = _to_htmlppt_outline(outline)
    spec_path = os.path.abspath(os.path.join(work, "outline.json"))
    with open(spec_path, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=2)

    env = os.environ.copy()
    env["PPT_SKILL_OUTPUT_DIR"] = os.path.abspath(out_dir)
    env["NODE_PATH"] = os.path.join(skill, "node_modules")
    try:
        p = subprocess.run([ _node_cmd(), script, "--outline", spec_path, "--skip-final" ],
                           cwd=skill, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=240)
        logs = (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return {"ok": False, "logs": [f"渲染器调用失败：{e}"], "files": []}

    files = []
    for root, _, names in os.walk(out_dir):
        if os.path.basename(root) == "_work":
            continue
        for nm in names:
            if nm.endswith(".html"):
                files.append(os.path.join(root, nm))

    # 出只读成品（去掉编辑器内核）
    clean = os.path.join(skill, "scripts", "export_clean.js")
    if files and os.path.exists(clean):
        work_html = os.path.abspath(files[0])
        final = os.path.splitext(work_html)[0] + "_final.html"
        try:
            pc = subprocess.run([_node_cmd(), clean, work_html, "--out", os.path.abspath(final)], cwd=skill, env=env,
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            logs = (logs or "") + "\nCLEAN[" + str(pc.returncode) + "]: " + (pc.stdout or "") + (pc.stderr or "")
            if os.path.exists(final):
                files.append(final)
        except Exception as ex:
            logs = (logs or "") + "\nCLEAN-ERR: " + str(ex)
    return {"ok": p.returncode == 0 and bool(files), "logs": logs.strip().splitlines()[-12:], "files": files}


# ---------- 2. 归藏：真实模板 + 页块 ----------

def _esc(s: str) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def render_guizang(outline: dict, out_dir: str) -> dict:
    skill = _skill("guizang-ppt-skill")
    preset = outline.get("style", "")
    swiss = "瑞士" in preset
    tpl_path = os.path.join(skill, "assets", "template-swiss.html" if swiss else "template.html")
    if not os.path.exists(tpl_path):
        return {"ok": False, "logs": ["未找到归藏模板"], "files": []}
    with open(tpl_path, encoding="utf-8") as f:
        html = f.read()

    sections = []
    for i, s in enumerate(outline.get("slides", []), 1):
        title = _esc(s.get("title", ""))
        if s.get("type") == "cover":
            body = (f'<div class="canvas-card"><div class="chrome-min"><div class="l">{_esc(outline.get("title",""))}</div>'
                    f'<div class="r">{i:02d}</div></div>'
                    f'<div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:3vh">'
                    f'<div class="t-meta">{_esc(s.get("subtitle", ""))}</div>'
                    f'<h1 style="font-size:min(9vw,15vh);line-height:1;letter-spacing:-.02em">{title}</h1></div></div>')
            cls, anim = "slide accent", "hero"
        elif s.get("type") == "closing":
            body = (f'<div class="canvas-card"><div class="chrome-min"><div class="l">{title}</div>'
                    f'<div class="r">{i:02d}</div></div>'
                    f'<div style="flex:1;display:flex;align-items:center"><h2 style="font-size:min(7vw,12vh)">{title}</h2></div></div>')
            cls, anim = "slide", "split-statement"
        else:
            pts = s.get("bullets") or [f"{c.get('title','')}：{c.get('desc','')}" for c in s.get("cards", [])] \
                  or [x.get("text", "") for x in s.get("items", [])] \
                  or (s.get("left", []) + s.get("right", []))
            listed = "".join(f'<li style="margin:.9vh 0;font-size:min(2vw,3.4vh)">{_esc(x)}</li>' for x in pts[:7])
            body = (f'<div class="canvas-card"><div class="chrome-min"><div class="l">{_esc(outline.get("title",""))}</div>'
                    f'<div class="r">{i:02d}</div></div>'
                    f'<div style="flex:1;display:flex;flex-direction:column;justify-content:center">'
                    f'<h2 style="font-size:min(5vw,8vh);margin-bottom:2vh">{title}</h2>'
                    f'<ul style="max-width:70ch">{listed}</ul></div></div>')
            cls, anim = "slide", "fade-up"
        sections.append(f'<section class="{cls}" data-animate="{anim}">{body}</section>')

    block = "\n".join(sections)
    # 用真实模板的样式与脚本，替换 slides 区（含模板自带示例页）
    m = re.search(r"(<!--\s*SLIDES_HERE[\s\S]*?-->)", html)
    if m:
        html = html[: m.end()] + "\n" + block + "\n" + _strip_example_sections(html[m.end():])
    else:
        html = html.replace("</body>", block + "\n</body>")

    out = os.path.join(out_dir, _safe(outline.get("title", "演示")) + "_归藏.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    return {"ok": True, "files": [out],
            "logs": [f"归藏模板：{'瑞士国际主义' if swiss else '电子杂志风'}，{len(sections)} 页"]}


def _strip_example_sections(tail: str) -> str:
    """移除模板自带的示例 section，保留其后的脚本。"""
    parts = re.split(r"(<section\b[\s\S]*?</section>)", tail)
    if len(parts) > 1:
        # 只保留非 section 片段（脚本/闭合标签）
        return "".join(p for idx, p in enumerate(parts) if idx % 2 == 0)
    return tail


# ---------- 3. Frontend Slides：固定舞台 HTML ----------

def render_frontend(outline: dict, out_dir: str) -> dict:
    skill = _skill("frontend-slides")
    css_path = os.path.join(skill, "viewport-base.css")
    css = ""
    if os.path.exists(css_path):
        with open(css_path, encoding="utf-8") as f:
            css = f.read()
    pages = []
    for i, s in enumerate(outline.get("slides", []), 1):
        title = _esc(s.get("title", ""))
        pts = s.get("bullets") or [c.get("title", "") for c in s.get("cards", [])] \
              or [x.get("text", "") for x in s.get("items", [])]
        li = "".join(f"<li>{_esc(x)}</li>" for x in pts[:7])
        pages.append(f'<section class="slide stage" id="s{i}"><div class="slide-content">'
                     f'<p class="kicker">{i:02d} / {len(outline.get("slides",[])):02d}</p>'
                     f'<h1>{title}</h1><ul>{li}</ul></div></section>')
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{_esc(outline.get('title','演示'))}</title>
<style>
/* === 固定舞台基础（frontend-slides/viewport-base.css） === */
{css}
/* === 本演示的视觉系统 === */
:root{{--ink:#F5F3FF;--dim:#A5B4FC;--bg:#0B1020;--acc:#A78BFA}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:"Space Grotesk","Noto Sans SC",sans-serif}}
.slide-content{{padding:8% 9%;width:100%;height:100%;box-sizing:border-box}}
.kicker{{color:var(--acc);letter-spacing:.24em;font-size:22px;margin:0 0 5vh}}
h1{{font-size:78px;line-height:1.05;margin:0 0 6vh;max-width:20ch}}
li{{font-size:34px;line-height:1.5;margin:1.6vh 0;color:var(--dim)}}
ul{{max-width:24ch;padding-left:1.2em}}
</style></head><body><div class="viewport">{''.join(pages)}</div>
<script>
/* === 翻页：← → / 滚轮 / 空格 === */
const slides=[...document.querySelectorAll('.slide')];let cur=0;
function show(n){{cur=Math.max(0,Math.min(slides.length-1,n));slides.forEach((s,i)=>{{
  s.classList.toggle('active',i===cur);s.style.visibility=i===cur?'visible':'hidden';
  s.style.opacity=i===cur?'1':'0';s.style.pointerEvents=i===cur?'auto':'none';}});}}
addEventListener('keydown',e=>{{if(['ArrowRight',' ','PageDown'].includes(e.key))show(cur+1);
  if(['ArrowLeft','PageUp'].includes(e.key))show(cur-1);}});
addEventListener('wheel',e=>{{if(Math.abs(e.deltaY)>20)show(cur+(e.deltaY>0?1:-1));}},{{passive:true}});
show(0);
</script></body></html>"""
    out = os.path.join(out_dir, _safe(outline.get("title", "演示")) + "_Frontend.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    return {"ok": True, "files": [out], "logs": ["固定 1920×1080 舞台，单文件零依赖"]}


# ---------- 4. 宝玉：生图 prompt 包（离线可执行部分） ----------

def task_bundle_baoyu(outline: dict, out_dir: str) -> dict:
    skill = _skill("baoyu-slide-deck")
    deck = os.path.join(out_dir, _safe(outline.get("title", "演示")) + "_宝玉任务包")
    prompts = os.path.join(deck, "prompts")
    os.makedirs(prompts, exist_ok=True)
    preset = outline.get("style") or "blueprint"
    files = []
    for i, s in enumerate(outline.get("slides", []), 1):
        pts = s.get("bullets") or [c.get("desc", "") for c in s.get("cards", [])]
        content = "；".join(pts[:6]) or s.get("title", "")
        txt = (f"# Slide {i}: {s.get('title','')}\n\n"
               f"Style preset: {preset}\nLayout: {s.get('type','content')}\n\n"
               f"Content: {content}\n\n"
               "Visual: professional editorial slide, 16:9, coherent palette, generous negative space.\n"
               "Do not render any color codes, font names, or style notes as visible text in the image.\n")
        p = os.path.join(prompts, f"{i:02d}-slide-{_safe(s.get('title','slide')).replace(' ','-')}.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write(txt)
        files.append(p)
    for nm in ("gen_slides.py", "make_pptx.py"):
        src = os.path.join(skill, "scripts", nm)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(deck, nm))
    md = os.path.join(deck, "outline.md")
    md_text = "# " + outline.get("title", "") + "\n\n"
    for i, s in enumerate(outline.get("slides", []), 1):
        md_text += f"## 第 {i} 页 · {s.get('title','')}\n\n" + \
                   "\n".join(f"- {x}" for x in (s.get("bullets") or [])) + "\n\n"
    with open(md, "w", encoding="utf-8") as f:
        f.write(md_text)
    readme = os.path.join(deck, "执行说明.md")
    with open(readme, "w", encoding="utf-8") as f:
        f.write("# 宝玉整图幻灯片 · 执行说明\n\n"
                "本目录是**任务包**，不是成品。离线部分（大纲 / 逐页 prompt / 合并脚本）已生成完毕；\n"
                "生图需联网与火山方舟 `ARK_API_KEY`，由 WorkBuddy 的 baoyu-slide-deck 技能执行。\n\n"
                "1. 在 WorkBuddy 中说「用 baoyu-slide-deck 执行这个任务包」，附上本目录。\n"
                "2. 生图后运行 `python make_pptx.py <deck目录>` 合并为整图 PPTX。\n"
                "3. 注意：整图 PPTX 的文字不可在 PowerPoint 里编辑。\n")
    return {"ok": True, "files": [readme, md] + files,
            "logs": [f"生成 {len(files)} 条逐页生图 prompt；生图需联网 + ARK_API_KEY"]}


# ---------- 5. PPT 大师：工作单 ----------

def task_bundle_ppt_master(outline: dict, out_dir: str) -> dict:
    deck = os.path.join(out_dir, _safe(outline.get("title", "演示")) + "_PPT大师工作单")
    os.makedirs(deck, exist_ok=True)
    brief = f"""# {outline.get('title', '演示文稿')}

## 需求摘要
- 受众：{outline.get('audience') or '未指定'}
- 用途：{outline.get('purpose') or '未指定'}
- 页数：{len(outline.get('slides', []))}
- 硬性约束：{outline.get('constraints') or '无'}

## 逐页内容
"""
    for i, s in enumerate(outline.get("slides", []), 1):
        brief += f"\n### 第 {i} 页 · {s.get('title','')}\n"
        for b in (s.get("bullets") or []):
            brief += f"- {b}\n"
    bp = os.path.join(deck, "brief.md")
    with open(bp, "w", encoding="utf-8") as f:
        f.write(brief)
    op = os.path.join(deck, "执行说明.md")
    with open(op, "w", encoding="utf-8") as f:
        f.write("# PPT 创作大师 · 执行说明\n\n"
                "本目录是**工作单**，不是成品。PPT Master 的完整引擎需首次联网下载约 23MB。\n\n"
                "在 WorkBuddy 中说「用 ppt-master-studio 按这份 brief 生成可编辑 PPTX」，附上 `brief.md`。\n"
                "可附上 Word/PDF/参考图/旧 PPTX 作为素材；明确说明是否要演讲备注与模板填充。\n")
    return {"ok": True, "files": [bp, op], "logs": ["生成 brief.md 工作单；PPTX 由 PPT Master 引擎产出"]}


# ---------- 6. 花叔：三方向门任务卡 ----------

def task_bundle_huashu(outline: dict, out_dir: str) -> dict:
    deck = os.path.join(out_dir, _safe(outline.get("title", "演示")) + "_花叔三方向")
    os.makedirs(deck, exist_ok=True)
    p = os.path.join(deck, "三方向任务卡.md")
    topics = [s.get("title", "") for s in outline.get("slides", [])[:2]]
    with open(p, "w", encoding="utf-8") as f:
        f.write(f"# {outline.get('title','演示')} · 三方向门\n\n"
                "花叔 Design 规定：任何新视觉设计必须先出三个方向的真实初稿，用户选定后才执行。\n"
                "本卡片是给 WorkBuddy 的执行输入，不是成品。\n\n"
                f"代表页：{'、'.join(topics) or '封面 + 一张内容页'}\n\n"
                "## 方向 A · 最佳设计师\n从题材出发，假设预算无上限时最合适的设计师会怎么做。\n\n"
                "## 方向 B · 现实参照\n找同媒介中核实过的出色作品，只借机制（结构/信息顺序），不借配色字体。\n\n"
                "## 方向 C · 风格库随机\n从 huashu-design 风格库抽一套，先看样张图再定。\n\n"
                "产出后写入 `direction-approved.md`（含用户选择原话）才能进入正式版。\n")
    return {"ok": True, "files": [p], "logs": ["三方向门任务卡已生成；方向必须人工确认"]}


# ---------- 7. Open Design：交接内容 ----------

def task_bundle_open_design(outline: dict, out_dir: str) -> dict:
    deck = os.path.join(out_dir, _safe(outline.get("title", "演示")) + "_OpenDesign交接")
    os.makedirs(deck, exist_ok=True)
    p = os.path.join(deck, "MagazineDecks_输入.txt")
    lines = [f"# {outline.get('title','演示')}", f"受众：{outline.get('audience') or '未指定'}", ""]
    for i, s in enumerate(outline.get("slides", []), 1):
        lines.append(f"{i:02d}. {s.get('title','')}")
        lines += ["   - " + x for x in (s.get("bullets") or [])[:5]]
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    ready = os.path.isdir(OPEN_DESIGN)
    bat = os.path.join(OPEN_DESIGN, "start-workbench.bat") if ready else ""
    if ready and os.path.exists(bat):
        try:
            subprocess.Popen(["cmd", "/c", bat], cwd=OPEN_DESIGN, shell=False)
            started = "已尝试启动 Open Design 工作台（动态端口，请用 detect-address.ps1 查看）"
        except Exception as e:
            started = f"启动失败：{e}"
    else:
        started = "未找到 Open Design 便携版，请检查安装目录"
    readme = os.path.join(deck, "执行说明.md")
    with open(readme, "w", encoding="utf-8") as f:
        f.write("# Open Design 交接\n\n" + started + "\n\n"
                "在 Web UI 里选 Magazine Decks 技能，粘贴 `MagazineDecks_输入.txt` 的内容。\n"
                "产出 PPTX/PDF 后放回本目录。软件不代替人在设计工作台里拖拽精修。\n")
    return {"ok": ready, "files": [p, readme], "logs": [started]}


# ---------- 8. PromptOptimizer：MCP 可用性探测 ----------

def probe_prompt_optimizer() -> dict:
    """探测 MCP stdio 入口是否可用。不暴露 HTTP，实际优化由 WorkBuddy 侧 MCP 完成。"""
    entry = os.path.join(PROMPT_OPT, "app", "packages", "mcp-server", "bin", "prompt-optimizer-product-mcp.cjs")
    ok = os.path.exists(entry)
    return {
        "ok": ok,
        "entry": entry if ok else "",
        "logs": ["PromptOptimizer MCP 入口可用（stdio，由 WorkBuddy 侧调用）" if ok
                 else "未找到 PromptOptimizer MCP 入口，使用内置规则化需求解析"],
    }


# ---------- 模板引擎：26 套模板 + 转场，全量生效 ----------

def render_workbench(outline: dict, out_dir: str) -> dict:
    """内置引擎出 HTML + PPTX。模板库的 26 套与三种转场只有走这里才全量生效。

    产物命名带模板 id，方便同一大纲对比多套模板（换模板不改内容）。
    """
    import engine
    import templates as tpl
    style = outline.get("style", "tech_deepblue")
    meta = tpl.BY_ID.get(style)
    name = meta["name"] if meta else style
    base = _safe(outline.get("title", "演示"))
    sub = os.path.join(out_dir, f"{base}_{style}")
    os.makedirs(sub, exist_ok=True)
    html_path = os.path.join(sub, f"{base}_{style}.html")
    final_path = os.path.join(sub, f"{base}_{style}_final.html")
    pptx_path = os.path.join(sub, f"{base}_{style}.pptx")
    try:
        d = dict(outline)
        d["style"] = style
        html = engine.build_html(d)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        # 只读成品：去掉编辑器导航条，正文与转场保留
        final_html = html.replace(
            '<div class="nav"><button onclick="go(-1)">← 上一页</button>'
            '<button onclick="go(1)">下一页 →</button></div>', "")
        with open(final_path, "w", encoding="utf-8") as f:
            f.write(final_html)
        engine.build_pptx(d, pptx_path)
    except Exception as e:
        return {"ok": False, "files": [], "logs": [f"模板引擎失败：{e}"]}
    trans = meta.get("transition", "fade") if meta else "fade"
    return {
        "ok": True,
        "files": [html_path, final_path, pptx_path],
        "logs": [f"模板：{name}（{style}），{len(outline.get('slides', []))} 页",
                 f"转场：{tpl.TRANSITION_NAMES.get(trans, trans)}",
                 "产物：HTML 工作版 + 只读成品 + 可编辑 PPTX"],
    }


# ---------- 调度入口 ----------

RENDERERS = {
    "html_ppt": render_html_ppt,
    "workbench": render_workbench,
    "guizang": render_guizang,
    "frontend": render_frontend,
    "baoyu": task_bundle_baoyu,
    "ppt_master": task_bundle_ppt_master,
    "huashu": task_bundle_huashu,
    "open_design": task_bundle_open_design,
}


def render(outline: dict, cap_id: str, out_dir: str = "", **kwargs) -> dict:
    os.makedirs(out_dir or ROOT, exist_ok=True)
    fn = RENDERERS.get(cap_id)
    if not fn:
        # 兜底：模板引擎出 HTML + PPTX
        return render_workbench(outline, out_dir)
    try:
        return fn(outline, out_dir)
    except Exception as e:
        import traceback
        return {"ok": False, "files": [], "logs": [traceback.format_exc()[-600:]]}
