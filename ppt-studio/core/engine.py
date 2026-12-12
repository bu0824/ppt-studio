# -*- coding: utf-8 -*-
"""PPT 工坊渲染引擎（Python 版）
与网页便携版同源：统一大纲 → 独立 HTML 演示 / 可编辑 PPTX。
纯标准库 + python-pptx，无网络依赖。
"""
import html
import json
import os
import re
import tempfile

# 主题统一来自离线模板库（唯一数据源）；保留旧 id 别名以兼容既有大纲 JSON。
try:
    import templates as _tpl
    THEMES = _tpl.engine_themes()
    THEME_NAMES = _tpl.engine_names()
    TRANSITIONS = _tpl.TRANSITION_NAMES
except Exception:  # 模板库缺失时的最小兜底，保证引擎仍可渲染
    _tpl = None
    THEMES = {
        "tech": dict(bg="#0a1128", fg="#e8f1ff", mut="#8fa8c8", acc="#00d4ff", card="#122043", bd="#1d3966", font="Segoe UI, Microsoft YaHei, sans-serif", radius="14px"),
    }
    THEME_NAMES = {"tech": "科技深蓝"}
    TRANSITIONS = {"none": "无转场", "fade": "渐隐渐显", "magic": "神奇移动", "build": "构件逐条出现"}

# 科技转场族（基因驱动：科技感强时启用）
TRANSITIONS.update({
    "scan": "扫描线揭示", "glitch": "故障闪现",
    "hologram": "全息浮现", "typewriter": "打字机逐字", "dataflow": "数据流入场",
})

# 3D 转场族：借鉴 finesse 的「3D 效果谱系」——伪 3D 也能建立空间感，
# 且不需要 WebGL，单文件离线照样跑。
TRANSITIONS.update({
    "flip3d": "3D 翻页", "coverflow": "唱片封面流", "depth": "景深推近",
})

# 旧主题 id → 模板库 id
_ALIAS = {"tech": "tech_deepblue"}

# ============ 动态氛围背景层（动态 PPT 的核心）============
# 铁律：动效永远不压文字 —— 氛围层 z-index 低于内容、整体限幅、
# 中心文字区额外压暗，保证任何背景下正文对比度都够。
AMBIENTS = {
    "none":      dict(name="无氛围",   desc="纯色背景，最克制，适合正式汇报与打印"),
    "nebula":    dict(name="银河光带", desc="两道光带缓慢飘移，深空质感，适合发布会/科普"),
    "aurora":    dict(name="极光流动", desc="柔和色块缓慢呼吸流动，轻盈不抢戏"),
    "grid":      dict(name="科技网格", desc="网格缓慢平移 + 周期扫描线，硬核工程感"),
    "particles": dict(name="粒子聚散", desc="粒子漂移并自动连线，像数据在汇聚"),
    "starfield": dict(name="深空星野", desc="星点闪烁 + 缓慢视差，纪录片质感"),
}
AMBIENT_KEYS = tuple(AMBIENTS.keys())


def _hold_seconds(slide, default=6.0):
    """单页停留时长：优先显式 hold；否则按字数估算（约 12 字/秒，最少 4 秒）。"""
    try:
        if slide.get("hold"):
            return max(2.0, float(slide["hold"]))
    except Exception:
        pass
    txt = []
    for k in ("title", "subtitle", "caption"):
        if slide.get(k):
            txt.append(str(slide[k]))
    for k in ("bullets", "left", "right"):
        txt.extend(str(x) for x in (slide.get(k) or []))
    for c in (slide.get("cards") or []):
        txt.append(str(c.get("title", "")) + str(c.get("desc", "")))
    for c in (slide.get("stats") or []):
        txt.append(str(c.get("value", "")) + str(c.get("label", "")))
    for it in (slide.get("items") or []):
        txt.append(str(it.get("time", "")) + str(it.get("text", "")))
    n = len("".join(txt))
    return max(4.0, min(20.0, round(n / 12.0 + 3.0, 1))) if n else default

for _old, _new in _ALIAS.items():
    if _new in THEMES and _new not in THEMES:
        THEMES[_new] = THEMES[_new]
    if _new in THEMES:
        THEMES[_old] = THEMES[_new]
        THEME_NAMES[_old] = THEME_NAMES.get(_new, _old)


def theme_meta(style):
    """取模板元数据（含 transition / scene / density）。"""
    if _tpl is None:
        return None
    sid = _ALIAS.get(style, style)
    return _tpl.BY_ID.get(sid)

CSS = r"""
*{box-sizing:border-box}html,body{margin:0;height:100%;overflow:hidden;background:var(--bg);color:var(--fg);font-family:var(--font)}
.slide{position:absolute;inset:0;padding:8vh 9vw;display:none;flex-direction:column;justify-content:center}
.slide.active{display:flex}
.kicker{font-size:1.3vw;letter-spacing:.22em;color:var(--acc);text-transform:uppercase;margin-bottom:2vh}
h1{font-size:5.4vw;margin:0;line-height:1.15;font-weight:700}
.cover .line,.closing .line{width:8vw;height:5px;background:var(--acc);margin:3vh 0}
.cover .meta{font-size:1.6vw;color:var(--mut)}
.closing{text-align:center;align-items:center}.closing h1{font-size:6vw}.closing p{font-size:1.6vw;color:var(--mut)}
.head{display:flex;align-items:center;gap:2vw;margin-bottom:5vh;border-bottom:2px solid var(--bd);padding-bottom:2vh}
.head .idx{font-size:1.4vw;color:var(--acc);font-weight:700}
.head h2{font-size:3vw;margin:0;line-height:1.2}
.bl{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:2vh}
.bl li{font-size:1.9vw;line-height:1.5;display:flex;align-items:flex-start;gap:1.5vw}
.bl .dot{flex:none;width:2.4vw;height:2.4vw;border-radius:50%;background:var(--acc);color:var(--bg);display:grid;place-items:center;font-size:1vw;font-weight:700}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(18vw,1fr));gap:2vw}
.card{background:var(--card);border:2px solid var(--bd);border-radius:var(--radius);padding:2.4vw}
.card .ct{font-size:1.8vw;font-weight:700;margin-bottom:1vh;color:var(--acc)}
.card .cd{font-size:1.3vw;line-height:1.6;color:var(--mut)}
.stats{display:flex;gap:3vw;flex-wrap:wrap}
.stat{flex:1;min-width:14vw;text-align:center;border-right:2px solid var(--bd);padding:2vh 1vw}
.stat:last-child{border:none}
.stat .sv{font-size:5vw;font-weight:700;color:var(--acc);line-height:1}
.stat .sl{font-size:1.4vw;color:var(--mut);margin-top:1.5vh}
.cmp{display:grid;grid-template-columns:1fr 1fr;gap:3vw}
.cmp .col{border:2px solid var(--bd);border-radius:var(--radius);padding:2.4vw;background:var(--card)}
.cmp h3{font-size:2vw;color:var(--acc);margin:0 0 2vh}
.cmp ul{margin:0;padding-left:1.5vw}.cmp li{font-size:1.5vw;line-height:1.8}
.tl{display:flex;flex-direction:column;gap:2.4vh;border-left:3px solid var(--acc);padding-left:3vw}
.ti{display:flex;gap:2vw;align-items:baseline;position:relative}
.ti:before{content:'';position:absolute;left:-3.5vw;top:.6vw;width:1vw;height:1vw;border-radius:50%;background:var(--acc)}
.ti .tt{font-size:1.6vw;font-weight:700;color:var(--acc);min-width:8vw}
.ti .tx{font-size:1.7vw}
.pnum{position:absolute;bottom:3vh;right:4vw;font-size:1vw;color:var(--mut)}
.nav{position:fixed;bottom:2vh;left:50%;transform:translateX(-50%);display:flex;gap:12px;z-index:9;opacity:.35;transition:.2s}
.nav:hover{opacity:1}.nav button{background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:6px;padding:6px 14px;font-size:13px;cursor:pointer}
.imgwrap{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2vh;min-height:0}
.imgwrap img{max-width:100%;max-height:62vh;object-fit:contain;border-radius:var(--radius);border:2px solid var(--bd);box-shadow:0 12px 48px rgba(0,0,0,.35)}
.imgwrap .imgcap{font-size:1.4vw;color:var(--mut)}
.imgwrap .imgmiss{font-size:1.6vw;color:var(--mut);border:2px dashed var(--bd);border-radius:var(--radius);padding:6vh 8vw}
@media(max-width:800px){h1{font-size:8vw}.bl li{font-size:3.5vw}.head h2{font-size:5vw}}
"""

# 苹果发布会风格：一页一观点、大留白、居中构图、统一字体。
KEYNOTE_CSS = r"""
.slide.keynote{justify-content:center;align-items:flex-start;text-align:left;padding:10vh 16vw}
.slide.keynote .kicker{font-size:1.1vw;letter-spacing:.32em;margin-bottom:4vh}
.slide.keynote h1{font-size:6.2vw;font-weight:300;line-height:1.08;letter-spacing:-.02em;max-width:70vw}
.slide.keynote .line{width:5vw;height:4px;margin:5vh 0}
.slide.keynote .meta{font-size:1.5vw;color:var(--mut);font-weight:300}
.slide.keynote .head{border:none;margin-bottom:6vh}
.slide.keynote .head h2{font-size:4.2vw;font-weight:300}
.slide.keynote .bl{gap:3vh}
.slide.keynote .bl li{font-size:2.6vw;font-weight:300;line-height:1.35}
.slide.keynote .bl .dot{display:none}
.slide.keynote.kn-center{align-items:center;text-align:center}
.slide.keynote.kn-center h1{max-width:82vw}
.slide.keynote .bigword{font-size:13vw;font-weight:600;letter-spacing:-.04em;line-height:1;color:var(--acc)}
.slide.keynote .bigword-sub{font-size:1.8vw;color:var(--mut);margin-top:3vh;font-weight:300}
.slide.keynote .kpi{font-size:9vw;font-weight:300;color:var(--acc);line-height:1;letter-spacing:-.03em}
.slide.keynote .kpi-label{font-size:1.8vw;color:var(--mut);margin-top:2vh}
"""

# 转场 CSS：fade 渐隐渐显 / magic 神奇移动 / build 构件逐条出现。
TRANSITION_CSS = r"""
/* 渐隐渐显：松柔过渡，苹果发布会基础转场 */
.slide{opacity:0;transform:translateZ(0);transition:opacity .55s ease}
.slide.active{opacity:1}
/* 神奇移动：核心元素（标题/KPI）从下方平滑上移并淡入，近似 Magic Move */
body.t-magic .slide .kicker,body.t-magic .slide h1,body.t-magic .slide .head h2,
body.t-magic .slide .bigword,body.t-magic .slide .kpi{
  transform:translateY(34px) scale(.96);opacity:0;
  transition:transform .7s cubic-bezier(.2,.8,.2,1),opacity .7s ease;
}
body.t-magic .slide.active .kicker,body.t-magic .slide.active h1,
body.t-magic .slide.active .head h2,body.t-magic .slide.active .bigword,
body.t-magic .slide.active .kpi{transform:translateY(0) scale(1);opacity:1}
/* 构件逐条出现：bullets / cards 依序显现 */
body.t-build .slide.active .bl li,body.t-build .slide.active .card,
body.t-build .slide.active .ti,body.t-build .slide.active .stat{
  opacity:0;transform:translateY(18px);
  animation:knBuild .5s ease forwards;
}
body.t-build .slide.active .bl li:nth-child(1),body.t-build .slide.active .card:nth-child(1),
body.t-build .slide.active .ti:nth-child(1),body.t-build .slide.active .stat:nth-child(1){animation-delay:.12s}
body.t-build .slide.active .bl li:nth-child(2),body.t-build .slide.active .card:nth-child(2),
body.t-build .slide.active .ti:nth-child(2),body.t-build .slide.active .stat:nth-child(2){animation-delay:.26s}
body.t-build .slide.active .bl li:nth-child(3),body.t-build .slide.active .card:nth-child(3),
body.t-build .slide.active .ti:nth-child(3),body.t-build .slide.active .stat:nth-child(3){animation-delay:.40s}
body.t-build .slide.active .bl li:nth-child(4),body.t-build .slide.active .card:nth-child(4),
body.t-build .slide.active .ti:nth-child(4),body.t-build .slide.active .stat:nth-child(4){animation-delay:.54s}
body.t-build .slide.active .bl li:nth-child(5),body.t-build .slide.active .card:nth-child(5),
body.t-build .slide.active .ti:nth-child(5),body.t-build .slide.active .stat:nth-child(5){animation-delay:.68s}
@keyframes knBuild{to{opacity:1;transform:translateY(0)}}

/* ============ 3D 转场族：伪 3D 建立空间感，零依赖 ============ */
/* 3D 翻页：整页绕 Y 轴翻转，像翻一本实体册子 */
body.t-flip3d{perspective:1800px}
body.t-flip3d .slide{opacity:0;transform-origin:50% 50%;transform:rotateY(-78deg) scale(.92);
  transition:transform .75s cubic-bezier(.22,.8,.24,1),opacity .45s ease;backface-visibility:hidden}
body.t-flip3d .slide.active{opacity:1;transform:rotateY(0) scale(1)}
/* 唱片封面流：当前页正对，两侧页面斜着退到远处 */
body.t-coverflow{perspective:1600px}
body.t-coverflow .slide{opacity:0;transform:rotateY(42deg) translateZ(-340px) translateX(18%);
  transition:transform .8s cubic-bezier(.2,.8,.2,1),opacity .5s ease}
body.t-coverflow .slide.active{opacity:1;transform:rotateY(0) translateZ(0) translateX(0)}
/* 景深推近：从远处推近并虚焦转清晰，适合「揭示」类内容 */
body.t-depth .slide{opacity:0;transform:translateZ(-420px) scale(.86);filter:blur(10px);
  transition:transform .8s cubic-bezier(.2,.8,.2,1),opacity .5s ease,filter .6s ease}
body.t-depth .slide.active{opacity:1;transform:translateZ(0) scale(1);filter:blur(0)}

/* ============ 科技转场族（基因驱动） ============ */
/* 扫描线揭示：一道亮线自上而下扫过，内容随之显现 */
body.t-scan .slide{opacity:0;clip-path:inset(0 0 100% 0);transition:clip-path .8s cubic-bezier(.3,.7,.2,1),opacity .3s}
body.t-scan .slide.active{opacity:1;clip-path:inset(0 0 0 0)}
body.t-scan .slide.active:after{content:'';position:absolute;left:0;right:0;top:0;height:3px;
  background:linear-gradient(90deg,transparent,var(--acc),transparent);box-shadow:0 0 24px var(--acc);
  animation:techScan .8s cubic-bezier(.3,.7,.2,1) forwards;pointer-events:none}
@keyframes techScan{0%{top:0;opacity:1}90%{opacity:1}100%{top:100%;opacity:0}}
/* 故障闪现：RGB 错位 + 抖动，硬核科技 */
body.t-glitch .slide{opacity:0;transition:opacity .12s}
body.t-glitch .slide.active{opacity:1;animation:techGlitch .5s steps(2,end) 1}
@keyframes techGlitch{
  0%{opacity:0;transform:translate(0,0);filter:none}
  20%{opacity:1;transform:translate(-6px,2px);filter:drop-shadow(4px 0 var(--acc)) drop-shadow(-4px 0 #ff2e88)}
  40%{transform:translate(5px,-2px)}
  60%{transform:translate(-3px,1px);filter:drop-shadow(-3px 0 var(--acc))}
  80%{transform:translate(2px,0)}
  100%{opacity:1;transform:translate(0,0);filter:none}}
/* 全息浮现：缩放 + 发光，轻盈未来感 */
body.t-hologram .slide{opacity:0;transform:scale(.94);filter:brightness(1.6);
  transition:opacity .6s ease,transform .6s cubic-bezier(.2,.8,.2,1),filter .6s}
body.t-hologram .slide.active{opacity:1;transform:scale(1);filter:brightness(1)}
body.t-hologram .slide.active .head h2,body.t-hologram .slide.active h1{
  text-shadow:0 0 18px var(--acc),0 0 42px var(--acc)}
/* 打字机：标题逐字打出（配合 cursor） */
body.t-typewriter .slide .head h2,body.t-typewriter .slide h1{
  overflow:hidden;white-space:nowrap;width:0;
  animation:typeIn 1.1s steps(40,end) forwards}
body.t-typewriter .slide.active .head h2,body.t-typewriter .slide.active h1{
  border-right:3px solid var(--acc)}
@keyframes typeIn{to{width:100%}}
/* 数据流入场：要点从右侧依次滑入 */
body.t-dataflow .slide.active .bl li,body.t-dataflow .slide.active .card,
body.t-dataflow .slide.active .ti,body.t-dataflow .slide.active .stat{
  opacity:0;transform:translateX(36px);animation:dataIn .55s cubic-bezier(.2,.8,.2,1) forwards}
body.t-dataflow .slide.active .bl li:nth-child(1),body.t-dataflow .slide.active .card:nth-child(1),
body.t-dataflow .slide.active .ti:nth-child(1),body.t-dataflow .slide.active .stat:nth-child(1){animation-delay:.1s}
body.t-dataflow .slide.active .bl li:nth-child(2),body.t-dataflow .slide.active .card:nth-child(2),
body.t-dataflow .slide.active .ti:nth-child(2),body.t-dataflow .slide.active .stat:nth-child(2){animation-delay:.24s}
body.t-dataflow .slide.active .bl li:nth-child(3),body.t-dataflow .slide.active .card:nth-child(3),
body.t-dataflow .slide.active .ti:nth-child(3),body.t-dataflow .slide.active .stat:nth-child(3){animation-delay:.38s}
body.t-dataflow .slide.active .bl li:nth-child(4),body.t-dataflow .slide.active .card:nth-child(4),
body.t-dataflow .slide.active .ti:nth-child(4),body.t-dataflow .slide.active .stat:nth-child(4){animation-delay:.52s}
body.t-dataflow .slide.active .bl li:nth-child(5),body.t-dataflow .slide.active .card:nth-child(5),
body.t-dataflow .slide.active .ti:nth-child(5),body.t-dataflow .slide.active .stat:nth-child(5){animation-delay:.66s}
@keyframes dataIn{to{opacity:1;transform:translateX(0)}}

/* ============ 元素插入方式（由基因 insertion 参数注入 body class i-*） ============ */
body.i-rise .slide.active .bl li,body.i-rise .slide.active .card,
body.i-rise .slide.active .ti,body.i-rise .slide.active .stat{
  opacity:0;transform:translateY(20px);animation:insRise .5s ease forwards}
body.i-rise .slide.active .bl li:nth-child(2),body.i-rise .slide.active .card:nth-child(2){animation-delay:.14s}
body.i-rise .slide.active .bl li:nth-child(3),body.i-rise .slide.active .card:nth-child(3){animation-delay:.28s}
body.i-rise .slide.active .bl li:nth-child(4),body.i-rise .slide.active .card:nth-child(4){animation-delay:.42s}
@keyframes insRise{to{opacity:1;transform:translateY(0)}}
body.i-scan .slide.active .head,body.i-scan .slide.active .bl,body.i-scan .slide.active .cards{
  opacity:0;clip-path:inset(0 100% 0 0);animation:insScan .7s cubic-bezier(.3,.7,.2,1) forwards}
@keyframes insScan{to{opacity:1;clip-path:inset(0 0 0 0)}}
body.i-glitch .slide.active .head h2,body.i-glitch .slide.active .bl li,body.i-glitch .slide.active .card{
  animation:insGlitch .45s steps(2,end) both}
@keyframes insGlitch{0%{opacity:0;transform:translateX(-8px)}50%{opacity:1;transform:translateX(6px);filter:drop-shadow(3px 0 var(--acc))}100%{opacity:1;transform:none;filter:none}}
body.i-hologram .slide.active .card,body.i-hologram .slide.active .stat,body.i-hologram .slide.active .bigword{
  animation:insHolo .7s cubic-bezier(.2,.8,.2,1) both}
@keyframes insHolo{0%{opacity:0;transform:scale(.86) translateY(14px);filter:brightness(2)}100%{opacity:1;transform:none;filter:brightness(1)}}
body.i-dataflow .slide.active .bl li,body.i-dataflow .slide.active .card{
  opacity:0;transform:translateX(32px);animation:dataIn .55s cubic-bezier(.2,.8,.2,1) forwards}
body.i-dataflow .slide.active .bl li:nth-child(2),body.i-dataflow .slide.active .card:nth-child(2){animation-delay:.16s}
body.i-dataflow .slide.active .bl li:nth-child(3),body.i-dataflow .slide.active .card:nth-child(3){animation-delay:.32s}
body.i-typewriter .slide.active .head h2,body.i-typewriter .slide.active h1{
  overflow:hidden;white-space:nowrap;width:0;border-right:3px solid var(--acc);
  animation:typeIn 1s steps(36,end) forwards}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;clip-path:none!important;opacity:1!important}}
"""

VIEWER_JS = r"""
let cur=0;const ss=document.querySelectorAll('.slide');ss[0]&&ss[0].classList.add('active');
function go(d){if(!ss.length)return;ss[cur].classList.remove('active');cur=(cur+d+ss.length)%ss.length;ss[cur].classList.add('active')}
document.addEventListener('keydown',e=>{if(e.key==='ArrowRight'||e.key==='PageDown'||e.key===' ')go(1);if(e.key==='ArrowLeft'||e.key==='PageUp')go(-1);if(e.key==='Home'){ss[cur].classList.remove('active');cur=0;ss[0].classList.add('active')}if(e.key==='End'){ss[cur].classList.remove('active');cur=ss.length-1;ss[cur].classList.add('active')}});
let tx=0;document.addEventListener('touchstart',e=>tx=e.touches[0].clientX);document.addEventListener('touchend',e=>{const dx=e.changedTouches[0].clientX-tx;if(Math.abs(dx)>60)go(dx<0?1:-1)});
"""

# ============ 氛围层样式：全部零依赖、纯 CSS 动画 + 内联 canvas ============
AMBIENT_CSS = r"""
/* 氛围层永远在内容之下，且不拦截任何点击 */
.amb{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;contain:strict}
.amb>*{position:absolute;inset:0}
.amb canvas{width:100%;height:100%;display:block}
.slide{z-index:1}
.pnum,.nav{z-index:5}
/* —— 银河光带 —— */
body.a-nebula .amb i:nth-child(1){left:-30%;right:-30%;top:-12vh;height:62vh;border-radius:50%;
  background:linear-gradient(100deg,transparent 0,var(--acc) 32%,transparent 72%);
  filter:blur(70px);opacity:.26;animation:ambDrift1 26s ease-in-out infinite alternate}
body.a-nebula .amb i:nth-child(2){left:-35%;right:-25%;bottom:-18vh;height:58vh;border-radius:50%;
  background:linear-gradient(80deg,transparent 0,var(--mut) 42%,transparent 78%);
  filter:blur(80px);opacity:.2;animation:ambDrift2 34s ease-in-out infinite alternate}
@keyframes ambDrift1{0%{transform:translate3d(-4%,0,0) rotate(-6deg)}100%{transform:translate3d(6%,5vh,0) rotate(4deg)}}
@keyframes ambDrift2{0%{transform:translate3d(5%,0,0) rotate(5deg)}100%{transform:translate3d(-6%,-4vh,0) rotate(-5deg)}}
/* —— 极光流动 —— */
body.a-aurora .amb i:nth-child(1){top:-25vh;left:-10%;width:70%;height:90vh;border-radius:50%;
  background:var(--acc);filter:blur(110px);opacity:.16;animation:ambAur1 22s ease-in-out infinite alternate}
body.a-aurora .amb i:nth-child(2){bottom:-30vh;right:-12%;width:75%;height:95vh;border-radius:50%;
  background:var(--mut);filter:blur(120px);opacity:.14;animation:ambAur2 28s ease-in-out infinite alternate}
body.a-aurora .amb i:nth-child(3){top:20vh;left:30%;width:45%;height:60vh;border-radius:50%;
  background:var(--acc);filter:blur(130px);opacity:.09;animation:ambAur1 31s ease-in-out infinite alternate-reverse}
@keyframes ambAur1{0%{transform:translate3d(-8%,-4%,0) scale(.9)}100%{transform:translate3d(10%,6%,0) scale(1.15)}}
@keyframes ambAur2{0%{transform:translate3d(8%,4%,0) scale(1.1)}100%{transform:translate3d(-10%,-6%,0) scale(.88)}}
/* —— 科技网格 —— */
body.a-grid .amb i:nth-child(1){inset:-60px;
  background-image:linear-gradient(var(--bd) 1px,transparent 1px),linear-gradient(90deg,var(--bd) 1px,transparent 1px);
  background-size:56px 56px;opacity:.42;animation:ambGrid 24s linear infinite}
body.a-grid .amb i:nth-child(2){left:0;right:0;top:0;height:22vh;
  background:linear-gradient(180deg,transparent,var(--acc) 55%,transparent);opacity:.1;
  animation:ambSweep 9s cubic-bezier(.4,0,.6,1) infinite}
@keyframes ambGrid{to{transform:translate3d(56px,56px,0)}}
@keyframes ambSweep{0%{transform:translateY(-24vh)}100%{transform:translateY(108vh)}}
/* —— 粒子 / 星野：canvas 绘制 —— */
body.a-particles .amb canvas,body.a-starfield .amb canvas{opacity:.85}

/* ============ 可读性保护：动效不压文字 ============ */
body.has-amb .amb:after{content:'';position:absolute;inset:0;
  background:radial-gradient(ellipse 70% 62% at 50% 50%,var(--bg) 0,transparent 78%);opacity:.62}
body.has-amb .slide h1,body.has-amb .slide h2,body.has-amb .slide .bigword,
body.has-amb .slide .kpi,body.has-amb .slide .sv,body.has-amb .slide .bl li,
body.has-amb .slide .meta,body.has-amb .slide .cd,body.has-amb .slide .tx,
body.has-amb .slide .kpi-label,body.has-amb .slide .sl{
  text-shadow:0 2px 16px var(--bg),0 0 3px var(--bg)}
body.has-amb .slide .card,body.has-amb .slide .col,body.has-amb .slide .stat{
  background:color-mix(in srgb,var(--card) 84%,transparent);backdrop-filter:blur(8px)}
body.has-amb .slide .head{border-bottom-color:color-mix(in srgb,var(--bd) 60%,transparent)}

/* ============ 时间轴自动播放 ============ */
.tlbar{position:fixed;left:0;right:0;bottom:0;height:3px;z-index:6;background:transparent;pointer-events:none}
.tlbar b{display:block;height:100%;width:0;background:var(--acc);box-shadow:0 0 12px var(--acc)}
.tltip{position:fixed;left:50%;bottom:7.5vh;transform:translateX(-50%);z-index:6;
  font-size:12px;letter-spacing:.08em;color:var(--mut);background:color-mix(in srgb,var(--card) 88%,transparent);
  border:1px solid var(--bd);border-radius:999px;padding:5px 14px;opacity:0;transition:opacity .35s;pointer-events:none}
.tltip.on{opacity:.9}
"""

AMBIENT_JS = r"""
/* —— 氛围层 canvas：粒子聚散 / 深空星野 —— */
(function(){
  var cv=document.getElementById('ambCv');if(!cv)return;
  var mode=document.body.getAttribute('data-amb');if(mode!=='particles'&&mode!=='starfield')return;
  var g=cv.getContext('2d'),W=0,H=0,P=[],N=0;
  var acc=(getComputedStyle(document.documentElement).getPropertyValue('--acc')||'#00d4ff').trim();
  var mut=(getComputedStyle(document.documentElement).getPropertyValue('--mut')||'#8fa8c8').trim();
  function rs(){W=cv.width=window.innerWidth;H=cv.height=window.innerHeight;
    N=Math.max(24,Math.min(mode==='starfield'?150:90,Math.round(W*H/16000)));
    P=[];for(var i=0;i<N;i++)P.push({
      x:Math.random()*W,y:Math.random()*H,
      vx:(Math.random()-.5)*(mode==='starfield'?.16:.4),
      vy:(Math.random()-.5)*(mode==='starfield'?.16:.4),
      r:Math.random()*1.7+.5,a:Math.random()*.55+.2,ph:Math.random()*6.283});
  }
  rs();window.addEventListener('resize',rs);
  var t=0;
  function draw(){
    t+=.016;g.clearRect(0,0,W,H);
    for(var i=0;i<P.length;i++){
      var p=P[i];p.x+=p.vx;p.y+=p.vy;
      if(p.x<-10)p.x=W+10;if(p.x>W+10)p.x=-10;if(p.y<-10)p.y=H+10;if(p.y>H+10)p.y=-10;
      var tw=mode==='starfield'?(0.55+0.45*Math.sin(t*1.6+p.ph)):1;
      g.globalAlpha=p.a*tw;g.fillStyle=(i%5===0)?mut:acc;
      g.beginPath();g.arc(p.x,p.y,p.r,0,6.2832);g.fill();
      if(mode==='particles'){
        for(var j=i+1;j<P.length;j++){
          var q=P[j],dx=p.x-q.x,dy=p.y-q.y,d=dx*dx+dy*dy;
          if(d<16900){g.globalAlpha=(1-d/16900)*.17;g.strokeStyle=acc;g.lineWidth=1;
            g.beginPath();g.moveTo(p.x,p.y);g.lineTo(q.x,q.y);g.stroke();}
        }
      }
    }
    requestAnimationFrame(draw);
  }
  draw();
})();
/* —— 时间轴自动播放 —— */
(function(){
  var AUTO=parseFloat(document.body.getAttribute('data-autoplay')||'0');
  var bar=document.querySelector('.tlbar b'),tip=document.querySelector('.tltip');
  var sl=document.querySelectorAll('.slide');if(!sl.length)return;
  var on=false,t0=0,raf=0,hold=6000;
  function curHold(){var h=parseFloat(sl[cur].getAttribute('data-hold')||'6');return h*1000;}
  function tipMsg(m){if(!tip)return;tip.textContent=m;tip.classList.add('on');
    clearTimeout(tip._t);tip._t=setTimeout(function(){tip.classList.remove('on')},1600);}
  function frame(now){
    if(!on)return;
    var p=Math.min(1,(now-t0)/hold);
    if(bar)bar.style.width=(p*100).toFixed(2)+'%';
    if(p>=1){go(1);if(cur===0){stop();tipMsg('已播完 · 按 P 重新播放');return;}t0=now;hold=curHold();}
    raf=requestAnimationFrame(frame);
  }
  function start(){on=true;t0=performance.now();hold=curHold();tipMsg('自动播放中 · 方向键接管');raf=requestAnimationFrame(frame);}
  function stop(){on=false;cancelAnimationFrame(raf);if(bar)bar.style.width='0%';}
  window.__tl={start:start,stop:stop,isOn:function(){return on}};
  document.addEventListener('keydown',function(e){
    if(e.key==='p'||e.key==='P'){on?stop():start();}
    else if(on&&(e.key.indexOf('Arrow')===0||e.key===' '||e.key==='PageDown'||e.key==='PageUp')){stop();}
  });
  document.addEventListener('click',function(e){if(on&&!e.target.closest('.nav'))stop();});
  if(AUTO>0){setTimeout(start,AUTO*1000);}
})();
"""



def _e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def _img_uri(path):
    """把图片文件转为 data URI（离线单文件导出需要内嵌）。失败返回空串。"""
    import base64
    try:
        ext = os.path.splitext(path)[1].lower().lstrip(".") or "png"
        if ext == "jpg":
            ext = "jpeg"
        with open(path, "rb") as f:
            return f"data:image/{ext};base64,{base64.b64encode(f.read()).decode('ascii')}"
    except Exception:
        return ""


def normalize(deck):
    """规范化大纲，容错处理"""
    if isinstance(deck, str):
        deck = json.loads(deck)
    deck = dict(deck) if isinstance(deck, dict) else {}
    style = deck.get("style", "tech_deepblue")
    if style not in THEMES:
        # 允许直接写中文模板名
        if _tpl is not None:
            hit = _tpl.match(style)
            if hit:
                style = hit["id"]
        if style not in THEMES:
            style = "tech_deepblue"
    deck["style"] = style
    slides = deck.get("slides") or []
    if not slides:
        slides = [
            {"type": "cover", "title": deck.get("title") or "演示标题"},
            {"type": "content", "title": "内容", "bullets": ["要点一", "要点二"]},
        ]
    deck["slides"] = slides
    deck["title"] = deck.get("title") or "演示文稿"
    # 动态氛围背景：非法值回落为无氛围，绝不因参数错误影响渲染
    amb = deck.get("ambient") or "none"
    if amb not in AMBIENTS:
        amb = "none"
    deck["ambient"] = amb
    # 自动播放：>0 表示打开后延迟多少秒自动开始；0 表示只留 P 键手动触发
    try:
        deck["autoplay"] = max(0.0, float(deck.get("autoplay") or 0))
    except Exception:
        deck["autoplay"] = 0.0
    return deck


def render_slide(s, i, total, deck_title="", deck_sub="", keynote=False):
    num = str(i + 1).zfill(2)
    t = s.get("type", "content")
    hold = f' data-hold="{_hold_seconds(s)}"'

    # 素材图片页：文件/图片素材自动插入，keynote 与普通版式共用
    if t == "image":
        uri = _img_uri(s.get("image", ""))
        cap = s.get("caption") or ""
        head = (f'<div class="head"><span class="idx">{num}</span>'
                f'<h2>{_e(s.get("title") or "素材")}</h2></div>')
        pic = (f'<img src="{uri}" alt="">' if uri
               else f'<div class="imgmiss">图片缺失：{_e(os.path.basename(str(s.get("image", ""))))}</div>')
        caphtml = f'<div class="imgcap">{_e(cap)}</div>' if cap else ""
        cls = "slide" + (" keynote" if keynote else "")
        return f'<section class="{cls}" data-idx="{i}"{hold}>{head}<div class="imgwrap">{pic}{caphtml}</div>' \
               f'<div class="pnum">{num} / {str(total).zfill(2)}</div></section>'

    # 苹果发布会：一页一观点 + 大留白。内容为 keynote 排版变体。
    if keynote:
        kn_center = bool(s.get("kn_center") or t in ("closing", "stats"))
        cls = "slide keynote" + (" kn-center" if kn_center else "")
        if t == "cover":
            body = (f'<div class="kicker">{_e(deck_sub)}</div>'
                    f'<h1>{_e(s.get("title") or deck_title)}</h1><div class="line"></div>'
                    f'<div class="meta">{_e(s.get("subtitle") or deck_sub)}</div>')
        elif t == "closing":
            body = (f'<h1>{_e(s.get("title") or "谢谢")}</h1><div class="line"></div>'
                    + "".join(f'<div class="meta">{_e(b)}</div>' for b in s.get("bullets", [])[:3]))
        elif t == "stats":
            st = s.get("stats", [])[:3]
            body = (f'<div class="kicker">{_e(s.get("title"))}</div>'
                    + "".join(f'<div class="kpi">{_e(c.get("value"))}</div>'
                              f'<div class="kpi-label">{_e(c.get("label"))}</div>' for c in st))
        elif t == "content" and len(s.get("bullets", [])) == 1:
            # 单一观点 → 用巨幅关键词呈现，这是发布会最常见的形态
            body = (f'<div class="kicker">{_e(s.get("title"))}</div>'
                    f'<div class="bigword">{_e(s["bullets"][0])}</div>')
        else:
            # 多要点：标题作观点，其余弱化到 3 条，保持一屏不过载
            pts = s.get("bullets") or [f"{c.get('title','')}：{c.get('desc','')}" for c in s.get("cards", [])] \
                  or [x.get("text", "") for x in s.get("items", [])]
            body = (f'<div class="kicker">{_e(deck_title)}</div><h2>{_e(s.get("title"))}</h2>'
                    f'<ul class="bl">{"".join(f"<li>{_e(x)}</li>" for x in pts[:3])}</ul>')
        return f'<section class="{cls}" data-idx="{i}"{hold}>{body}<div class="pnum">{num} / {str(total).zfill(2)}</div></section>'

    if t == "cover":
        body = (f'<div class="cover"><div class="kicker">{_e(deck_sub)}</div>'
                f'<h1>{_e(s.get("title") or deck_title)}</h1><div class="line"></div>'
                f'<div class="meta">{_e(deck_sub)}</div></div>')
    elif t == "closing":
        ps = "".join(f"<p>{_e(b)}</p>" for b in s.get("bullets", []))
        body = f'<div class="closing"><h1>{_e(s.get("title") or "谢谢")}</h1><div class="line"></div>{ps}</div>'
    elif t == "content":
        li = "".join(f'<li><span class="dot">{k+1}</span>{_e(b)}</li>'
                     for k, b in enumerate(s.get("bullets", [])))
        body = (f'<div class="head"><span class="idx">{num}</span><h2>{_e(s.get("title"))}</h2></div>'
                f'<ul class="bl">{li}</ul>')
    elif t == "cards":
        cs = "".join(f'<div class="card"><div class="ct">{_e(c.get("title"))}</div>'
                     f'<div class="cd">{_e(c.get("desc"))}</div></div>' for c in s.get("cards", []))
        body = (f'<div class="head"><span class="idx">{num}</span><h2>{_e(s.get("title"))}</h2></div>'
                f'<div class="cards">{cs}</div>')
    elif t == "stats":
        ss = "".join(f'<div class="stat"><div class="sv">{_e(c.get("value"))}</div>'
                     f'<div class="sl">{_e(c.get("label"))}</div></div>' for c in s.get("stats", []))
        body = (f'<div class="head"><span class="idx">{num}</span><h2>{_e(s.get("title"))}</h2></div>'
                f'<div class="stats">{ss}</div>')
    elif t == "compare":
        l = "".join(f"<li>{_e(x)}</li>" for x in s.get("left", []))
        r = "".join(f"<li>{_e(x)}</li>" for x in s.get("right", []))
        body = (f'<div class="head"><span class="idx">{num}</span><h2>{_e(s.get("title"))}</h2></div>'
                f'<div class="cmp"><div class="col"><h3>{_e(s.get("leftTitle") or "方案 A")}</h3><ul>{l}</ul></div>'
                f'<div class="col"><h3>{_e(s.get("rightTitle") or "方案 B")}</h3><ul>{r}</ul></div></div>')
    elif t == "timeline":
        its = "".join(f'<div class="ti"><div class="tt">{_e(x.get("time"))}</div>'
                      f'<div class="tx">{_e(x.get("text"))}</div></div>' for x in s.get("items", []))
        body = (f'<div class="head"><span class="idx">{num}</span><h2>{_e(s.get("title"))}</h2></div>'
                f'<div class="tl">{its}</div>')
    else:
        body = (f'<div class="head"><span class="idx">{num}</span><h2>{_e(s.get("title"))}</h2></div>'
                f'<ul class="bl">{"".join("<li>"+_e(x)+"</li>" for x in s.get("bullets", []))}</ul>')
    return f'<section class="slide" data-idx="{i}"{hold}>{body}<div class="pnum">{num} / {str(total).zfill(2)}</div></section>'


deck_title = ""
deck_sub = ""


def build_html(deck):
    d = normalize(deck)
    d_title = d["title"]
    d_sub = d.get("subtitle", "")
    style = d["style"]
    meta = theme_meta(style) or {}
    transition = d.get("transition") or meta.get("transition") or "fade"
    if transition not in TRANSITIONS:
        transition = "fade"
    keynote = style.startswith("keynote") or bool(d.get("keynote"))
    # 元素插入方式（基因驱动）：与页面转场独立，可叠加
    insertion = d.get("insertion") or "fade"
    if insertion not in ("fade", "rise", "scan", "glitch", "typewriter", "hologram", "dataflow"):
        insertion = "fade"
    # 动态氛围背景（动态 PPT 的核心）：非法值已在 normalize 兜底
    ambient = d.get("ambient") or "none"
    autoplay = d.get("autoplay") or 0

    # ── 动效节制（借鉴 finesse 的「全页只有一个持续动画」）──
    # 氛围层是持续运动的背景，它已经在抢注意力了。如果再叠科技转场 + 科技插入，
    # 观众的眼睛无处安放 —— 这是动态 PPT 最常见的翻车方式。
    # 规则：氛围层开启时，转场与插入方式一律降级为最克制的形态。
    TECH_MOTION = {"scan", "glitch", "hologram", "typewriter", "dataflow"}
    if ambient != "none":
        if transition in TECH_MOTION:
            transition = "fade"
        if insertion in TECH_MOTION:
            insertion = "rise" if insertion != "rise" else "fade"

    vars_css = ";".join(f"--{k}:{v}" for k, v in THEMES[style].items())
    slides = d["slides"]
    body = "".join(render_slide(s, i, len(slides), d_title, d_sub, keynote)
                   for i, s in enumerate(slides))
    extra_css = (KEYNOTE_CSS if keynote else "") + (TRANSITION_CSS if transition != "none" else "")
    if ambient != "none":
        extra_css += AMBIENT_CSS
    body_class = f"t-{transition} i-{insertion}" + (" kn-deck" if keynote else "")
    if ambient != "none":
        body_class += f" a-{ambient} has-amb"
    # 氛围层：CSS 型放两个 <i> 载体，canvas 型放一张画布（由 AMBIENT_JS 激活）
    if ambient in ("particles", "starfield"):
        amb_html = '<div class="amb"><canvas id="ambCv"></canvas></div>'
    elif ambient == "none":
        amb_html = ""
    else:
        amb_html = '<div class="amb"><i></i><i></i><i></i></div>'
    tl_html = ('<div class="tlbar"><b></b></div><div class="tltip"></div>'
               if autoplay or d.get("timeline") else "")
    js = VIEWER_JS + (AMBIENT_JS if (ambient != "none" or autoplay or d.get("timeline")) else "")
    return (f'<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{_e(d["title"])}</title><style>:root{{{vars_css}}}{CSS}{extra_css}</style></head>'
            f'<body class="{body_class}" data-amb="{ambient}" data-autoplay="{autoplay}">'
            f'{amb_html}{body}<div class="nav"><button onclick="go(-1)">← 上一页</button>'
            f'<button onclick="go(1)">下一页 →</button></div>{tl_html}'
            f'<script>{js}</script></body></html>')


def build_pptx(deck, out_path):
    """用 python-pptx 生成可编辑 PPTX（原生形状与文本）"""
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

    d = normalize(deck)
    th = THEMES[d["style"]]
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    def rgb(h):
        h = h.lstrip("#")
        return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    BG, FG, MUT, ACC, CARD, BD = [rgb(th[k]) for k in ("bg", "fg", "mut", "acc", "card", "bd")]

    def add_slide():
        s = prs.slides.add_slide(blank)
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = BG
        return s

    def textbox(slide, x, y, w, h, text, size=24, color=FG, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = str(text)
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
        return tb

    for s in d["slides"]:
        sl = add_slide()
        t = s.get("type", "content")
        if t == "cover":
            textbox(sl, 1.0, 2.2, 11.3, 1.6, s.get("title") or d["title"], 46, FG, True)
            textbox(sl, 1.0, 4.1, 11.3, 0.8, d.get("subtitle", ""), 20, ACC)
        elif t == "closing":
            textbox(sl, 1.0, 2.6, 11.3, 1.4, s.get("title") or "谢谢", 48, FG, True, PP_ALIGN.CENTER)
            for k, b in enumerate(s.get("bullets", [])):
                textbox(sl, 1.0, 4.2 + k * 0.5, 11.3, 0.5, b, 18, MUT, align=PP_ALIGN.CENTER)
        elif t == "content":
            textbox(sl, 0.9, 0.6, 11.5, 0.9, s.get("title", ""), 30, FG, True)
            for k, b in enumerate(s.get("bullets", [])):
                y = 1.8 + k * 0.95
                if y > 6.8:
                    break
                textbox(sl, 1.1, y, 0.6, 0.6, str(k + 1), 22, ACC, True)
                textbox(sl, 1.8, y, 10.5, 0.8, b, 20, FG)
        elif t == "cards":
            textbox(sl, 0.9, 0.6, 11.5, 0.9, s.get("title", ""), 30, FG, True)
            cards = s.get("cards", [])[:6]
            n = max(len(cards), 1)
            cw = 11.5 / n
            for k, c in enumerate(cards):
                x = 0.9 + k * cw
                shp = sl.shapes.add_shape(1, Inches(x), Inches(2.0), Inches(cw - 0.2), Inches(4.2))
                shp.fill.solid(); shp.fill.fore_color.rgb = CARD
                shp.line.color.rgb = BD
                textbox(sl, x + 0.2, 2.3, cw - 0.6, 1.0, c.get("title", ""), 20, ACC, True)
                textbox(sl, x + 0.2, 3.4, cw - 0.6, 2.4, c.get("desc", ""), 16, FG)
        elif t == "stats":
            textbox(sl, 0.9, 0.6, 11.5, 0.9, s.get("title", ""), 30, FG, True)
            stats = s.get("stats", [])[:6]
            n = max(len(stats), 1)
            cw = 11.5 / n
            for k, c in enumerate(stats):
                x = 0.9 + k * cw
                textbox(sl, x, 2.4, cw - 0.2, 1.6, c.get("value", ""), 44, ACC, True, PP_ALIGN.CENTER)
                textbox(sl, x, 4.1, cw - 0.2, 1.0, c.get("label", ""), 17, MUT, align=PP_ALIGN.CENTER)
        elif t == "compare":
            textbox(sl, 0.9, 0.6, 11.5, 0.9, s.get("title", ""), 30, FG, True)
            for k, (ttl, key) in enumerate([(s.get("leftTitle") or "方案 A", "left"), (s.get("rightTitle") or "方案 B", "right")]):
                x = 0.9 + k * 5.9
                shp = sl.shapes.add_shape(1, Inches(x), Inches(1.8), Inches(5.5), Inches(5.0))
                shp.fill.solid(); shp.fill.fore_color.rgb = CARD; shp.line.color.rgb = BD
                textbox(sl, x + 0.3, 2.0, 4.9, 0.7, ttl, 22, ACC, True)
                for j, b in enumerate(s.get(key, [])):
                    textbox(sl, x + 0.4, 2.9 + j * 0.7, 4.8, 0.6, "• " + str(b), 17, FG)
        elif t == "timeline":
            textbox(sl, 0.9, 0.6, 11.5, 0.9, s.get("title", ""), 30, FG, True)
            for k, it in enumerate(s.get("items", [])):
                y = 1.8 + k * 1.1
                if y > 6.8:
                    break
                textbox(sl, 1.1, y, 2.2, 0.7, it.get("time", ""), 20, ACC, True)
                textbox(sl, 3.4, y, 8.8, 0.7, it.get("text", ""), 19, FG)

    prs.save(out_path)
    return out_path


def parse_outline(text):
    """支持 JSON 与简化 Markdown，返回规范化大纲"""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    try:
        d = json.loads(text)
    except Exception:
        d = {"title": "", "subtitle": "", "style": "tech", "slides": []}
        for line in text.splitlines():
            if line.startswith("# "):
                d["title"] = line[2:].strip()
                d["slides"].append({"type": "cover", "title": d["title"]})
            elif line.startswith("## "):
                d["slides"].append({"type": "content", "title": line[3:].strip(), "bullets": []})
            elif line.startswith("- ") and d["slides"]:
                d["slides"][-1].setdefault("bullets", []).append(line[2:].strip())
        if not d["slides"]:
            raise ValueError("无法解析大纲")
    return normalize(d)
