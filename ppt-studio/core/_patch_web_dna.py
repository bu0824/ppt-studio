# -*- coding: utf-8 -*-
"""幂等注入：给网页便携版加设计基因面板（10 维雷达 + 匹配 + 科技转场）。"""
import io
import os

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "dist", "PPT工坊_网页便携版.html")
s = io.open(P, encoding="utf-8").read()

# 幂等：已有基因面板则跳过
if "id=\"geneCanvas\"" in s:
    print("已注入，跳过")
    raise SystemExit(0)

# ---------- 1. 需求页：在智能匹配按钮后插入基因区 ----------
anchor = '<button class="btn ghost" onclick="matchRecipe()">智能匹配要素</button>'
assert anchor in s, "未找到智能匹配按钮"
gene_ui = anchor + '''
      <button class="btn ghost" onclick="genDNA()">生成设计基因</button>'''
s = s.replace(anchor, gene_ui, 1)

# 在要素匹配报告后插入基因报告区（含雷达）
anchor2 = '<h3>要素匹配报告</h3>'
idx = s.find(anchor2)
assert idx >= 0, "未找到要素匹配报告"
# 找到该报告 div 结束（在 </div> 后插入）
end = s.find('</div>', idx) + len('</div>')
gene_block = '''
      <div class="card" style="margin-top:10px">
        <h3>设计基因 · 10 维（Pinterest 式匹配）</h3>
        <div style="display:flex;gap:12px;align-items:flex-start">
          <canvas id="geneCanvas" width="220" height="220" style="background:#080d18;border-radius:8px;flex:none"></canvas>
          <div class="brief" id="geneReport" style="flex:1;min-height:180px">点「生成设计基因」：从需求提炼 10 维基因（含科技感），再匹配模板 / 框架 / 动效 / 元素插入方式 / 结构 / 交互。科技感会落到动画与插入方式：低→渐隐渐显，中→扫描线揭示，高→故障闪现/打字机/全息浮现/数据流入场。</div>
        </div>
      </div>'''
s = s[:end] + gene_block + s[end:]

# ---------- 2. JS：注入基因引擎 ----------
js = r"""
/* === 设计基因引擎（10 维 · Pinterest 式匹配） === */
const DNA_SPECS=[
 {k:'tone',n:'色调明度',lo:'深色',mid:'中性',hi:'浅色',w:1.0},
 {k:'chroma',n:'彩度',lo:'灰调',mid:'平衡',hi:'鲜艳',w:0.8},
 {k:'formality',n:'正式度',lo:'轻松',mid:'商务',hi:'庄重',w:1.3},
 {k:'density',n:'信息密度',lo:'疏朗',mid:'适中',hi:'密集',w:1.0},
 {k:'motion',n:'动效强度',lo:'静止',mid:'克制',hi:'活跃',w:0.9},
 {k:'geometry',n:'几何感',lo:'硬朗',mid:'混搭',hi:'圆角',w:0.6},
 {k:'typography',n:'字体调性',lo:'衬线',mid:'无衬线',hi:'等宽',w:0.7},
 {k:'narrative',n:'叙事结构',lo:'线性',mid:'模块',hi:'数据',w:1.2},
 {k:'interaction',n:'交互强度',lo:'静态',mid:'揭示',hi:'可计算',w:1.1},
 {k:'techfeel',n:'科技感',lo:'传统',mid:'现代',hi:'硬核科技',w:1.0}];
const DNA_HINTS={
 tone:{0:['深色','暗色','科技感','赛博','黑客','黑金'],1:['浅色','白底','明亮','清新','干净']},
 chroma:{0:['克制','极简','素雅','灰调','低饱和'],1:['鲜艳','活力','撞色','霓虹','缤纷']},
 formality:{0:['轻松','活泼','年轻','创意','分享','团队'],1:['正式','庄重','对外','客户','评审','汇报']},
 density:{0:['少而精','留白','大字','一页一观点','演讲'],1:['详尽','信息量大','数据多','手册','讲义']},
 motion:{0:['静止','不要动画','克制'],1:['炫酷','动感','动画','转场','流畅','神奇移动']},
 geometry:{0:['直角','硬朗','瑞士','严谨'],1:['圆角','柔和','亲和','卡片']},
 typography:{0:['衬线','人文','书卷','杂志'],1:['等宽','代码','终端','极客']},
 narrative:{0:['递进','故事','时间线','阶段'],1:['数据','图表','趋势','占比','排名','对比']},
 interaction:{0:['静态','放映','演示'],1:['互动','交互','能点','能算','课件','教学','答题']},
 techfeel:{0:['传统','古典','人文','复古','书卷'],1:['科技感','科技','未来','赛博','AI','数字','硬核','炫酷','故障','代码','数据流','全息','发光','霓虹','动画']}};
const INSERT_NAMES={fade:'整体淡入',rise:'逐条上浮',scan:'扫描线揭示',glitch:'故障闪现',typewriter:'打字机逐字',hologram:'全息浮现',dataflow:'数据流入场'};
const INSERT_DESC={fade:'整页渐显',rise:'要点依次上浮',scan:'扫描线自上而下揭示',glitch:'信号故障闪入',typewriter:'标题逐字打出',hologram:'发光缩放浮现',dataflow:'要点如数据流滑入'};
let DNA=null;
function dnaLevel(v){return v<0.34?0:(v>0.66?2:1)}
function dnaLabel(spec,v){return v<0.34?spec.lo:(v>0.66?spec.hi:spec.mid)}
function buildDNA(text){
  const low=text.toLowerCase();const vals={};const reasons={};
  DNA_SPECS.forEach(sp=>{
    let hit=[];
    Object.keys(DNA_HINTS[sp.k]||{}).forEach(band=>{(DNA_HINTS[sp.k][band]||[]).forEach(w=>{if(low.indexOf(w.toLowerCase())>=0)hit.push(Number(band))})});
    let v;
    if(hit.length){v=hit.reduce((a,b)=>a+b,0)/hit.length;reasons[sp.k]='需求含「'+hit.length+'」个关键词 → '+dnaLabel(sp,v)}
    else{v=0.45;reasons[sp.k]='需求未明确，取默认 '+dnaLabel(sp,v)}
    vals[sp.k]=v;
  });
  return {vals:vals,reasons:reasons,scene:sceneOf(text),text:text};
}
function dnaDist(g,t){let num=0,den=0;DNA_SPECS.forEach(sp=>{const w=sp.w;const d=(g.vals[sp.k]||0.5)-(t[sp.k]||0.5);num+=w*d*d;den+=w});return Math.sqrt(num/den)}
function templateDNA(t){
  const lum=h=>{const x=(h||'').replace('#','');if(x.length<6)return .5;const r=parseInt(x.slice(0,2),16),g=parseInt(x.slice(2,4),16),b=parseInt(x.slice(4,6),16);return (.299*r+.587*g+.114*b)/255};
  const sat=h=>{const x=(h||'').replace('#','');if(x.length<6)return 0;const r=parseInt(x.slice(0,2),16)/255,g=parseInt(x.slice(2,4),16)/255,b=parseInt(x.slice(4,6),16)/255;const mx=Math.max(r,g,b),mn=Math.min(r,g,b);return mx? (mx-mn)/mx:0};
  const f=(t.font||'').toLowerCase();const cat=t.category||'';
  const trans={none:0,fade:.3,magic:.7,build:.85}[t.transition||'fade'];
  return {tone:lum(t.bg),chroma:sat(t.acc)*.75+sat(t.bg)*.25,
    formality:cat==='商务专业'?.92:cat==='发布会'?.32:cat==='创意活力'?.18:cat==='科技未来'?.45:.5,
    density:{low:.12,medium:.5,high:.88}[t.density||'medium'],motion:trans,
    geometry:parseInt(t.radius||'0')/24,typography:(f.indexOf('monospace')>=0||f.indexOf('consolas')>=0)?1:((f.indexOf('serif')>=0&&f.indexOf('sans-serif')<0)?0:.5),
    narrative:/数据|图表|仪表/.test((t.tags||[]).join(''))?.85:.4,interaction:trans*.25,
    techfeel:cat==='科技未来'?.9:((f.indexOf('monospace')>=0||trans>=.7)?.75:.4)};
}
function composeDNA(g){
  const v=g.vals;
  const pool=TPL.templates.map(t=>({t:t,s:100*Math.pow(1-dnaDist(g,templateDNA(t)),.78)})).sort((a,b)=>b.s-a.s);
  const t=pool[0].t;
  let trans,insert;
  if(v.techfeel>.68&&v.motion>.45){trans=v.motion>.75?'glitch':'scan'}
  else if(v.motion>.7)trans='magic';else if(v.motion>.4)trans='build';else trans='fade';
  if(v.techfeel>.72){insert=v.typography>.7?'typewriter':(v.narrative>.65?'dataflow':(v.motion>.75?'glitch':'hologram'))}
  else if(v.techfeel>.55&&v.motion>.4)insert='scan';
  else if(v.motion>.4)insert='rise';else insert='fade';
  const framework=v.narrative>.65?'数据论证框架：结论先行→指标拆解→图表证据→行动建议':
    (v.narrative<.3?'故事线框架：背景→冲突→转折→结果→启示':'模块框架：概览→并列要点→案例→小结');
  const structure=v.density<.3?'封面 1 / 大字观点 2-3 / KPI 1 / 结尾 1':
    (v.density>.7?'封面 1 / 要点卡片 4-6 / 数据 2-3 / 对比 1-2 / 结尾 1':'封面 1 / 背景 1 / 要点交替 3-4 / 小结 1 / 结尾 1');
  const inter=v.interaction>.7?'可计算：滑块改参数实时重算':(v.interaction>.4?'揭示式：点击显现答案/注释':'静态翻页');
  return {t,trans,insert,framework,structure,inter,pool:pool.slice(0,5)};
}
function genDNA(){
  const b=parseBrief();
  const text=(b.topic+' '+b.aud+' '+b.pur+' '+$('req').value).trim();
  DNA=buildDNA(text);const c=composeDNA(DNA);DNA._c=c;
  const lines=['设计基因 · 场景：'+DNA.scene,''];
  DNA_SPECS.forEach(sp=>{const v=DNA.vals[sp.k];lines.push('  '+sp.n+'：'+dnaLabel(sp,v)+' ('+v.toFixed(2)+')');lines.push('      依据：'+DNA.reasons[sp.k])});
  lines.push('','匹配出的整套要素：');
  lines.push('  匹配模板：'+c.t.name);lines.push('  框架：'+c.framework);
  lines.push('  转场：'+(TPL.transitions[c.trans]||c.trans));
  lines.push('  元素插入方式：'+INSERT_NAMES[c.insert]+'（'+INSERT_DESC[c.insert]+'）');
  lines.push('  结构：'+c.structure);lines.push('  交互：'+c.inter);
  lines.push('','相似模板 Top 5：');
  c.pool.forEach(m=>lines.push('  '+m.s.toFixed(1)+'%  '+m.t.name));
  $('geneReport').textContent=lines.join('\n');
  drawRadar();
  $('style').value=c.t.id;
  if(outline){outline.style=c.t.id;outline.transition=c.trans;outline.insertion=c.insert;outline.keynote=c.t.id.startsWith('keynote');renderStage();renderFiles()}
  log('设计基因已生成 · 10 维 / 科技感 '+dnaLabel(DNA_SPECS[9],DNA.vals.techfeel)+' → 转场 '+c.trans+' / 插入 '+c.insert);
}
function drawRadar(){
  const cv=$('geneCanvas');if(!cv||!DNA)return;const g=cv.getContext('2d');const W=cv.width,H=cv.height;
  g.clearRect(0,0,W,H);g.fillStyle='#080d18';g.fillRect(0,0,W,H);
  const cx=W/2,cy=H/2+4,R=Math.min(W,H)/2-32,n=DNA_SPECS.length;
  for(const ring of [.25,.5,.75,1]){g.beginPath();for(let i=0;i<n;i++){const a=-Math.PI/2+2*Math.PI*i/n;const x=cx+Math.cos(a)*R*ring,y=cy+Math.sin(a)*R*ring;i?g.lineTo(x,y):g.moveTo(x,y)}g.closePath();g.strokeStyle='#1e3050';g.lineWidth=1;g.stroke()}
  g.beginPath();for(let i=0;i<n;i++){const a=-Math.PI/2+2*Math.PI*i/n;const v=DNA.vals[DNA_SPECS[i].k];const x=cx+Math.cos(a)*R*v,y=cy+Math.sin(a)*R*v;i?g.lineTo(x,y):g.moveTo(x,y)}g.closePath();
  g.fillStyle='rgba(34,211,238,.28)';g.fill();g.strokeStyle='#22d3ee';g.lineWidth=2;g.stroke();
  g.font='9px Microsoft YaHei';g.fillStyle='#8fa8c8';g.textAlign='center';g.textBaseline='middle';
  DNA_SPECS.forEach((sp,i)=>{const a=-Math.PI/2+2*Math.PI*i/n;const x=cx+Math.cos(a)*(R+14),y=cy+Math.sin(a)*(R+12);g.fillText(sp.n,x,y)});
}
"""
# 插到 </script> 前
marker = '</script>\n</body>'
assert marker in s, "未找到 script 结束"
s = s.replace(marker, js + '\n' + marker, 1)

# ---------- 3. 扩展 deckCSS 支持科技转场 + 插入方式 ----------
s = s.replace('function deckCSS(t,trans,keynote){',
              'function deckCSS(t,trans,keynote,insertion){\n  insertion=insertion||"";', 1)
anchor3 = "  css+='body{margin:0;overflow:hidden}html{scroll-behavior:smooth}';"
assert anchor3 in s
tech_css = r"""
  if(trans==='scan')css+=`.slide{clip-path:inset(0 0 100% 0);transition:clip-path .8s cubic-bezier(.3,.7,.2,1),opacity .3s}.slide.active{clip-path:inset(0 0 0 0)}`;
  if(trans==='glitch')css+=`.slide.active{animation:tg .5s steps(2,end) 1}@keyframes tg{0%{opacity:0}20%{opacity:1;transform:translateX(-6px);filter:drop-shadow(4px 0 ${t.acc})}40%{transform:translateX(5px)}100%{opacity:1;transform:none;filter:none}}`;
  if(trans==='hologram')css+=`.slide{transform:scale(.94);filter:brightness(1.6);transition:transform .6s,filter .6s,opacity .6s}.slide.active{transform:scale(1);filter:brightness(1)}`;
  if(trans==='typewriter')css+=`.slide h1{overflow:hidden;white-space:nowrap;width:0;border-right:3px solid ${t.acc};animation:tw 1s steps(36,end) forwards}@keyframes tw{to{width:100%}}`;
  if(trans==='dataflow')css+=`.slide.active li{opacity:0;transform:translateX(36px);animation:df .55s cubic-bezier(.2,.8,.2,1) forwards}.slide.active li:nth-child(2){animation-delay:.16s}.slide.active li:nth-child(3){animation-delay:.32s}@keyframes df{to{opacity:1;transform:none}}`;
  if(insertion==='rise')css+=`.slide.active li,.slide.active .card{opacity:0;transform:translateY(20px);animation:ir .5s ease forwards}.slide.active li:nth-child(2){animation-delay:.14s}.slide.active li:nth-child(3){animation-delay:.28s}@keyframes ir{to{opacity:1;transform:none}}`;
  if(insertion==='scan')css+=`.slide.active .head,.slide.active ul{opacity:0;clip-path:inset(0 100% 0 0);animation:is .7s cubic-bezier(.3,.7,.2,1) forwards}@keyframes is{to{opacity:1;clip-path:inset(0 0 0 0)}}`;
  if(insertion==='glitch')css+=`.slide.active li{animation:ig .45s steps(2,end) both}@keyframes ig{0%{opacity:0;transform:translateX(-8px)}50%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}`;
  if(insertion==='hologram')css+=`.slide.active li,.slide.active .bigword{animation:ih .7s cubic-bezier(.2,.8,.2,1) both}@keyframes ih{0%{opacity:0;transform:scale(.86) translateY(14px);filter:brightness(2)}100%{opacity:1;transform:none;filter:brightness(1)}}`;
  if(insertion==='dataflow')css+=`.slide.active li{opacity:0;transform:translateX(32px);animation:df .55s forwards}.slide.active li:nth-child(2){animation-delay:.16s}.slide.active li:nth-child(3){animation-delay:.32s}`;
  if(insertion==='typewriter')css+=`.slide.active h1{overflow:hidden;white-space:nowrap;width:0;border-right:3px solid ${t.acc};animation:tw 1s steps(36,end) forwards}`;
"""
s = s.replace(anchor3, tech_css + anchor3, 1)

# ---------- 4. deckCSS 调用传 insertion ----------
s = s.replace('const css=deckCSS(t,trans,keynote);',
              'const css=deckCSS(t,trans,keynote,outline.insertion||"");', 1)

io.open(P, "w", encoding="utf-8").write(s)
print("注入完成：基因面板 + 10 维雷达 + 科技转场族")
