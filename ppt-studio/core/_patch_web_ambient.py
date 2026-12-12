# -*- coding: utf-8 -*-
"""给网页便携版补上「动态氛围背景 + 时间轴自动播放」，与 EXE 引擎能力对齐。

与 engine.py 的实现同源（同一套 CSS/JS 语义），只是写成 JS 字符串注入。
铁律不变：氛围层永远在内容之下、整体限幅、中心文字区压暗 —— 动效不压文字。
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(os.path.dirname(HERE), "dist", "PPT工坊_网页便携版.html")

# ---------- 1) 氛围层 CSS / HTML / JS（与 engine.AMBIENT_CSS / AMBIENT_JS 同源） ----------
AMBIENT_JS_FN = r"""
/* ===== 动态氛围背景 + 时间轴（与 EXE 引擎同源） ===== */
const AMBIENTS={none:{name:'无氛围'},nebula:{name:'银河光带'},aurora:{name:'极光流动'},
  grid:{name:'科技网格'},particles:{name:'粒子聚散'},starfield:{name:'深空星野'}};
function ambCSS(t,amb){
  if(!amb||amb==='none')return '';
  let c=`.amb{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden}.amb>*{position:absolute;inset:0}.amb canvas{width:100%;height:100%;display:block}`;
  c+=`.slide{z-index:1}.nav,.pnum{z-index:5}`;
  /* 氛围开启时幻灯片自身背景必须透明，否则氛围层被盖住 */
  c+=`.slide{background:transparent!important}`;
  if(amb==='nebula'){
    c+=`.amb i:nth-child(1){left:-30%;right:-30%;top:-12vh;height:62vh;border-radius:50%;background:linear-gradient(100deg,transparent 0,${t.acc} 32%,transparent 72%);filter:blur(70px);opacity:.26;animation:ambD1 26s ease-in-out infinite alternate}`;
    c+=`.amb i:nth-child(2){left:-35%;right:-25%;bottom:-18vh;height:58vh;border-radius:50%;background:linear-gradient(80deg,transparent 0,${t.mut} 42%,transparent 78%);filter:blur(80px);opacity:.2;animation:ambD2 34s ease-in-out infinite alternate}`;
    c+=`@keyframes ambD1{0%{transform:translate3d(-4%,0,0) rotate(-6deg)}100%{transform:translate3d(6%,5vh,0) rotate(4deg)}}@keyframes ambD2{0%{transform:translate3d(5%,0,0) rotate(5deg)}100%{transform:translate3d(-6%,-4vh,0) rotate(-5deg)}}`;
  }else if(amb==='aurora'){
    c+=`.amb i:nth-child(1){top:-25vh;left:-10%;width:70%;height:90vh;border-radius:50%;background:${t.acc};filter:blur(110px);opacity:.16;animation:ambA1 22s ease-in-out infinite alternate}`;
    c+=`.amb i:nth-child(2){bottom:-30vh;right:-12%;width:75%;height:95vh;border-radius:50%;background:${t.mut};filter:blur(120px);opacity:.14;animation:ambA2 28s ease-in-out infinite alternate}`;
    c+=`.amb i:nth-child(3){top:20vh;left:30%;width:45%;height:60vh;border-radius:50%;background:${t.acc};filter:blur(130px);opacity:.09;animation:ambA1 31s ease-in-out infinite alternate-reverse}`;
    c+=`@keyframes ambA1{0%{transform:translate3d(-8%,-4%,0) scale(.9)}100%{transform:translate3d(10%,6%,0) scale(1.15)}}@keyframes ambA2{0%{transform:translate3d(8%,4%,0) scale(1.1)}100%{transform:translate3d(-10%,-6%,0) scale(.88)}}`;
  }else if(amb==='grid'){
    c+=`.amb i:nth-child(1){inset:-60px;background-image:linear-gradient(${t.bd||t.acc} 1px,transparent 1px),linear-gradient(90deg,${t.bd||t.acc} 1px,transparent 1px);background-size:56px 56px;opacity:.42;animation:ambG 24s linear infinite}`;
    c+=`.amb i:nth-child(2){left:0;right:0;top:0;height:22vh;background:linear-gradient(180deg,transparent,${t.acc} 55%,transparent);opacity:.1;animation:ambS 9s cubic-bezier(.4,0,.6,1) infinite}`;
    c+=`@keyframes ambG{to{transform:translate3d(56px,56px,0)}}@keyframes ambS{0%{transform:translateY(-24vh)}100%{transform:translateY(108vh)}}`;
  }
  /* 可读性保护：动效不压文字 */
  c+=`.amb:after{content:'';position:absolute;inset:0;background:radial-gradient(ellipse 70% 62% at 50% 50%,${t.bg} 0,transparent 78%);opacity:.62}`;
  c+=`.slide h1,.slide h2,.slide li,.slide .meta,.slide .imgcap{text-shadow:0 2px 16px ${t.bg},0 0 3px ${t.bg}}`;
  return c;
}
function ambHTML(amb){
  if(!amb||amb==='none')return '';
  if(amb==='particles'||amb==='starfield')return '<div class="amb"><canvas id="ambCv"></canvas></div>';
  return '<div class="amb"><i></i><i></i><i></i></div>';
}
const AMB_JS=`
(function(){var cv=document.getElementById('ambCv');if(!cv)return;
var mode=document.body.getAttribute('data-amb');if(mode!=='particles'&&mode!=='starfield')return;
var g=cv.getContext('2d'),W=0,H=0,P=[],N=0;
var cs=getComputedStyle(document.documentElement);
var acc=(cs.getPropertyValue('--acc')||'#00d4ff').trim(),mut=(cs.getPropertyValue('--mut')||'#8fa8c8').trim();
function rs(){W=cv.width=innerWidth;H=cv.height=innerHeight;
N=Math.max(24,Math.min(mode==='starfield'?150:90,Math.round(W*H/16000)));P=[];
for(var i=0;i<N;i++)P.push({x:Math.random()*W,y:Math.random()*H,
vx:(Math.random()-.5)*(mode==='starfield'?.16:.4),vy:(Math.random()-.5)*(mode==='starfield'?.16:.4),
r:Math.random()*1.7+.5,a:Math.random()*.55+.2,ph:Math.random()*6.283});}
rs();addEventListener('resize',rs);var t=0;
function draw(){t+=.016;g.clearRect(0,0,W,H);
for(var i=0;i<P.length;i++){var p=P[i];p.x+=p.vx;p.y+=p.vy;
if(p.x<-10)p.x=W+10;if(p.x>W+10)p.x=-10;if(p.y<-10)p.y=H+10;if(p.y>H+10)p.y=-10;
var tw=mode==='starfield'?(0.55+0.45*Math.sin(t*1.6+p.ph)):1;
g.globalAlpha=p.a*tw;g.fillStyle=(i%5===0)?mut:acc;g.beginPath();g.arc(p.x,p.y,p.r,0,6.2832);g.fill();
if(mode==='particles'){for(var j=i+1;j<P.length;j++){var q=P[j],dx=p.x-q.x,dy=p.y-q.y,d=dx*dx+dy*dy;
if(d<16900){g.globalAlpha=(1-d/16900)*.17;g.strokeStyle=acc;g.lineWidth=1;
g.beginPath();g.moveTo(p.x,p.y);g.lineTo(q.x,q.y);g.stroke();}}}}
requestAnimationFrame(draw);}
draw();})();
/* 时间轴自动播放 */
(function(){var AUTO=parseFloat(document.body.getAttribute('data-autoplay')||'0');
var bar=document.querySelector('.tlbar b');if(!bar)return;
var S=[...document.querySelectorAll('.slide')];if(!S.length)return;
var on=false,t0=0,raf=0,hold=6000;
function curHold(){return parseFloat(S[n].getAttribute('data-hold')||'6')*1000;}
function frame(now){if(!on)return;var p=Math.min(1,(now-t0)/hold);
bar.style.width=(p*100).toFixed(2)+'%';
if(p>=1){go(n+1);if(n===0){stop();return;}t0=now;hold=curHold();}
raf=requestAnimationFrame(frame);}
function start(){on=true;t0=performance.now();hold=curHold();raf=requestAnimationFrame(frame);}
function stop(){on=false;cancelAnimationFrame(raf);bar.style.width='0%';}
addEventListener('keydown',function(e){if(e.key==='p'||e.key==='P'){on?stop():start();}
else if(on&&(e.key.indexOf('Arrow')===0||e.key===' '))stop();});
addEventListener('wheel',function(){if(on)stop();},{passive:true});
if(AUTO>0)setTimeout(start,AUTO*1000);})();
`;
function holdOf(s){const t=[s.title,s.subtitle,s.caption].filter(Boolean).join('')
 +(s.bullets||[]).join('')+(s.cards||[]).map(c=>(c.title||'')+(c.desc||'')).join('')
 +(s.items||[]).map(x=>(x.time||'')+(x.text||'')).join('');
 return s.hold?Math.max(2,+s.hold):Math.max(4,Math.min(20,Math.round(t.length/12+3)));}
"""


def patch():
    s = io.open(TARGET, encoding="utf-8").read()
    orig = s

    # ---- 2) 注入氛围 JS 函数（放在 deckCSS 之前） ----
    anchor = "function deckCSS("
    if anchor not in s:
        raise SystemExit("找不到 deckCSS，网页版结构已变")
    s = s.replace(anchor, AMBIENT_JS_FN.strip() + "\n" + anchor, 1)

    # ---- 3) deckCSS 增加氛围参数 ----
    s = s.replace(
        "function deckCSS(t,trans,keynote,insertion){",
        "function deckCSS(t,trans,keynote,insertion,amb){", 1)
    # 在函数末尾（最后一个 insertion 分支之后）追加氛围 CSS
    tail = ("if(insertion==='typewriter')css+=`"
            "`.slide h1{overflow:hidden;white-space:nowrap;width:0;"
            "border-right:3px solid ${t.acc};animation:tw 1s steps(36,end) forwards}`;")
    # 用更稳的方式：在 deckCSS 的 return 之前插入
    m = re.search(r"(function deckCSS\(t,trans,keynote,insertion,amb\)\{.*?)(return css;)", s, re.S)
    if not m:
        # 兼容没有显式 return css 的写法：找函数体结尾
        raise SystemExit("找不到 deckCSS 的 return css")
    s = s[:m.start(2)] + "css+=ambCSS(t,amb);\n  " + s[m.start(2):]

    # ---- 4) deckHTML：传入氛围、注入氛围层与时间轴 ----
    s = s.replace(
        "const css=deckCSS(t,trans,keynote,outline.insertion||\"\");",
        "const amb=outline.ambient||'none';const auto=+outline.autoplay||0;\n"
        "  const css=deckCSS(t,trans,keynote,outline.insertion||\"\",amb);", 1)

    # section 加 data-hold
    s = s.replace(
        '<section class="slide${i===0?\' active\':\'\'}" id="s${i}">',
        '<section class="slide${i===0?\' active\':\'\'}" id="s${i}" data-hold="${holdOf(s)}">')

    # body 组装：加 data-amb / data-autoplay、氛围层、时间轴、氛围 JS
    s = s.replace(
        '<body>${secs}<script>',
        '<body data-amb="${amb}" data-autoplay="${auto}" '
        'style="background:${t.bg}">${ambHTML(amb)}${secs}'
        '<div class="tlbar" style="position:fixed;left:0;right:0;bottom:0;height:3px;z-index:6;pointer-events:none">'
        '<b style="display:block;height:100%;width:0;background:${t.acc};box-shadow:0 0 12px ${t.acc}"></b></div>'
        '<script>${AMB_JS}', 1)

    # ---- 5) 界面：新增「动态氛围背景」「时间轴」两个下拉 ----
    old_row = ('<div style="flex:1"><h3>模板（84 套 · 可智能匹配）</h3>'
               '<select id="style"><option>自动识别 / 智能匹配</option></select></div>')
    new_row = (old_row +
               '<div><h3>动态氛围背景</h3><select id="ambient">'
               '<option value="none">无氛围</option>'
               '<option value="nebula">银河光带</option>'
               '<option value="aurora">极光流动</option>'
               '<option value="grid">科技网格</option>'
               '<option value="particles">粒子聚散</option>'
               '<option value="starfield">深空星野</option></select></div>'
               '<div><h3>时间轴</h3><select id="timeline">'
               '<option value="0">手动翻页</option>'
               '<option value="2">自动播放</option></select></div>')
    if old_row not in s:
        raise SystemExit("找不到参数行，网页版结构已变")
    s = s.replace(old_row, new_row, 1)

    # ---- 6) create()：把下拉值写进 outline ----
    old = ("if(DNA&&DNA._c){const c=DNA._c;outline.style=c.t.id;outline.transition=c.trans;"
           "outline.insertion=c.insert;outline.keynote=c.t.id.startsWith('keynote');")
    new = ("const _amb=document.getElementById('ambient'),_tl=document.getElementById('timeline');"
           "if(_amb)outline.ambient=_amb.value;if(_tl)outline.autoplay=+_tl.value;outline.timeline=true;\n  " + old)
    if old not in s:
        raise SystemExit("找不到 create() 的基因段")
    s = s.replace(old, new, 1)

    # 基因算出的氛围回填下拉
    s = s.replace(
        "log('③-b 设计基因：转场 '+c.trans+' / 插入 '+c.insert)",
        "if(c.amb){outline.ambient=c.amb;const ab=document.getElementById('ambient');if(ab)ab.value=c.amb;}\n"
        "   if(c.auto!==undefined){outline.autoplay=c.auto;const tb=document.getElementById('timeline');"
        "if(tb)tb.value=String(c.auto);}\n"
        "   log('③-b 设计基因：转场 '+c.trans+' / 插入 '+c.insert+' / 氛围 '+(c.amb||'none'))", 1)

    if s == orig:
        raise SystemExit("补丁未生效")
    io.open(TARGET, "w", encoding="utf-8").write(s)
    print("网页便携版已更新:", TARGET, len(s), "bytes")


if __name__ == "__main__":
    patch()
