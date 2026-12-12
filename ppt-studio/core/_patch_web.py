# -*- coding: utf-8 -*-
"""把模板库 + 要素匹配 + 转场注入网页便携版（幂等，可重复执行）。"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "..", "dist", "PPT工坊_网页便携版.html")
TPL_JSON = os.path.join(HERE, "_templates_web.json")

s = open(WEB, encoding="utf-8").read()
tpl_json = open(TPL_JSON, encoding="utf-8").read().strip()

if "/* === 模板库 + 要素匹配" in s:
    print("已注入，跳过")
else:
    # 1) 需求页：风格下拉后加模板选择 + 智能匹配按钮 + 报告区
    s = s.replace(
        '<div style="flex:1"><h3>风格 / 路线</h3><select id="style"><option>自动识别</option><option>黑客终端感</option><option>科技深蓝</option><option>咨询科技</option><option>瑞士国际主义</option><option>电子杂志风</option><option>商务深蓝</option><option>科幻霓虹</option></select></div>',
        '<div style="flex:1"><h3>模板（84 套 · 可智能匹配）</h3><select id="style"><option>自动识别 / 智能匹配</option></select></div>')

    s = s.replace(
        '<button class="btn ghost" onclick="analyze()">① 解析需求</button>',
        '<button class="btn ghost" onclick="analyze()">① 解析需求</button>\n'
        '      <button class="btn ghost" onclick="matchRecipe()">智能匹配要素</button>\n'
        '      <button class="btn plain" onclick="document.getElementById(\'imp\').click()">导入大纲 JSON/MD</button>\n'
        '      <input type="file" id="imp" accept=".json,.md,.txt" style="display:none" onchange="importDeck(event)">')

    s = s.replace(
        '<h3>路由与解析</h3><div class="brief" id="brief">点击「解析需求」查看结构化 brief 与命中的 Skill 能力。</div>',
        '<h3>要素匹配报告</h3><div class="brief" id="recipe" style="min-height:80px">点「智能匹配要素」：按需求与内容自动匹配模板 / 版式配比 / 图表 / 装饰密度 / 字体 / 转场 / 素材策略，并给出依据。</div>\n'
        '      <h3>路由与解析</h3><div class="brief" id="brief">点击「解析需求」查看结构化 brief 与命中的 Skill 能力。</div>')

    # 2) 交付页加模板库说明
    s = s.replace(
        '· 宝玉 / PPT 大师 / Open Design 在 EXE 版生成任务包，需按说明在对应工具完成。</div>',
        '· 宝玉 / PPT 大师 / Open Design 在 EXE 版生成任务包，需按说明在对应工具完成。\n'
        '· 模板库 84 套：67 套离线可用（含苹果发布会神奇移动转场），17 套 AI 生图样式需 EXE 版 + 联网 Key。\n'
        '· 浏览器无法解析 .pptx；请用 EXE 版「导入 PPT / 大纲（换模板）」。</div>')

    # 3) 注入 JS：模板数据 + 匹配 + 转场渲染
    js = "/* === 模板库 + 要素匹配（与 EXE 同源） === */\n"
    js += f"const TPL={tpl_json};\n"
    js += "const TPL_BY={};TPL.templates.forEach(t=>TPL_BY[t.id]=t);\n"
    js += """
function fillStyles(){
  const sel=$('style');sel.innerHTML='<option>自动识别 / 智能匹配</option>';
  TPL.templates.forEach(t=>{const o=document.createElement('option');o.value=t.id;o.textContent=t.name+(t.capability==='baoyu'?' ·需AI生图':'');sel.appendChild(o)});
}
function sceneOf(text){
  if(/发布会|新品|路演|演讲/.test(text))return 'launch';
  if(/客户|甲方|提案|评审/.test(text))return 'client';
  if(/培训|教学|课件|规章/.test(text))return 'training';
  return 'internal';
}
function matchRecipe(){
  const b=parseBrief();const text=(b.topic+' '+b.aud+' '+b.pur+' '+$('req').value).trim();
  const scene=sceneOf(text);
  let t=null;const want=$('style').value;
  if(want&&TPL_BY[want])t=TPL_BY[want];
  if(!t){
    const pool={launch:['keynote_apple','keynote_light','keynote_gold'],
      client:['customer_briefing','navy_corporate','business_planning_blue'],
      training:['training_manual','aviation_blue','consulting'],
      internal:['tech_deepblue','swiss','magazine']}[scene];
    t=TPL_BY[/民航|飞行|运行控制|签派/.test(text)?'aviation_blue':pool[0]];
  }
  const charts=[];
  if(/趋势|增长|变化|同比|环比/.test(text))charts.push('趋势→line');
  if(/占比|构成|比例|结构|分布/.test(text))charts.push('占比→doughnut');
  if(/排名|对比|比较|TOP/.test(text))charts.push('对比→bar');
  const density=(scene==='launch'||scene==='client'||b.pages>20)?'克制':'适中';
  const mix=scene==='launch'?'封面 1 / 大字观点 2-3 / 数据大字报 1-2 / 结尾 1':
    (/阶段|时间线|历程/.test(text)?'封面 1 / 背景 1 / 时间线 2-3 / 卡片 2-3 / 结尾 1':
    '封面 1 / 背景 1 / 要点卡片交替 4-6 / 结尾 1');
  const fontTone=/monospace|consolas/i.test(t.font)?'等宽/科技感':
    ((/serif/i.test(t.font)&&!/sans-serif/i.test(t.font))?'衬线/人文':'无衬线/现代');
  const trans=TPL.transitions[t.transition]||t.transition;
  const lines=[
    `需求画像：${({launch:'发布会',client:'客户',training:'培训',internal:'内部'})[scene]} · ${b.pages} 页`,
    `  视觉基调：${t.name}`,
    `  版式配比：${mix}`,
    `  图表形态：${charts.join('、')||'不强制加图表'}`,
    `  装饰密度：${density}`,
    `  字体调性：${fontTone}`,
    `  转场：${trans}`,
    `  素材策略：${/\\d+%|\\d+亿|\\d+万/.test(text)?'所见即所得：数据可视化代替文字罗列':'以文字与几何图示为主，保持克制'}`,
    '', '匹配依据：',
    `  · 视觉基调 → ${t.name}：${t.scene}`,
    `  · 场景 ${scene} / ${b.pages} 页 → 装饰密度 ${density}`,
    `  · 转场 → ${trans}：${scene==='launch'?'发布会强调焦点转移':'克制转场避免抢内容'}`,
  ];
  $('recipe').textContent=lines.join('\\n');
  $('style').value=t.id;
  if(outline){outline.style=t.id;outline.transition=t.transition;outline.keynote=t.id.startsWith('keynote');renderStage();renderFiles()}
  log('要素匹配：'+t.name+' / '+trans);
}
function importDeck(ev){
  const f=ev.target.files[0];if(!f)return;const rd=new FileReader();
  rd.onload=()=>{
    try{
      let o;
      if(/\\.json$/i.test(f.name)){o=JSON.parse(rd.result)}
      else{
        const lines=rd.result.split(/\\n/);const S=[];let title='导入的大纲';
        lines.forEach(L=>{if(/^#\\s/.test(L)){title=L.replace(/^#\\s*/,'');S.push({type:'cover',title})}
          else if(/^##\\s/.test(L))S.push({type:'content',title:L.replace(/^##\\s*/,''),bullets:[]})
          else if(/^[-*]\\s/.test(L)&&S.length)S[S.length-1].bullets.push(L.replace(/^[-*]\\s*/,''))});
        o={title,style:'tech_deepblue',slides:S};
      }
      if(!o||!o.slides||!o.slides.length)throw new Error('未识别到内容');
      outline=o;cur=0;renderOutline();renderStage();go(1);
      log('已导入：'+f.name+' · '+o.slides.length+' 页（可点智能匹配要素换模板）');
    }catch(e){log('导入失败：'+e.message);alert('导入失败：'+e.message+'\\n浏览器不支持解析 .pptx，请用 EXE 版导入。')}
  };
  rd.readAsText(f,'utf-8');ev.target.value='';
}
function deckCSS(t,trans,keynote){
  const dark=(t.bg.replace('#','')|0)<0x777777;
  let css=`.slide{width:100vw;height:100vh;position:absolute;inset:0;background:${t.bg};color:${t.fg};font-family:${t.font};padding:${keynote?'10vh 16vw':'8vh 9vw'};box-sizing:border-box;visibility:hidden;opacity:0;transition:opacity .5s}.slide.active{visibility:visible;opacity:1}`;
  css+=`.kicker{color:${t.acc};letter-spacing:.22em;font-size:18px}h1{font-size:${keynote?'clamp(48px,7vw,120px)':'clamp(36px,5vw,84px)'};line-height:1.1;font-weight:${keynote?300:700};margin:4vh 0}`;
  css+=`li{font-size:clamp(18px,2vw,32px);line-height:1.6;margin:1.6vh 0;color:${t.mut}}.line{width:8vw;height:5px;background:${t.acc};margin:3vh 0}.meta{color:${t.mut};font-size:1.6vw}`;
  if(keynote)css+=`.slide{display:flex;flex-direction:column;justify-content:center}.bigword{font-size:13vw;font-weight:600;color:${t.acc};line-height:1}`;
  if(trans==='magic')css+=`.slide .kicker,.slide h1,.slide .bigword{transform:translateY(34px) scale(.96);opacity:0;transition:transform .7s cubic-bezier(.2,.8,.2,1),opacity .7s}.slide.active .kicker,.slide.active h1,.slide.active .bigword{transform:none;opacity:1}`;
  if(trans==='build')css+=`.slide.active li{opacity:0;transform:translateY(18px);animation:kb .5s ease forwards}.slide.active li:nth-child(1){animation-delay:.12s}.slide.active li:nth-child(2){animation-delay:.26s}.slide.active li:nth-child(3){animation-delay:.4s}@keyframes kb{to{opacity:1;transform:none}}`;
  css+='body{margin:0;overflow:hidden}html{scroll-behavior:smooth}';
  return css;
}
"""
    s = s.replace("/* === 启动 === */", js + "\n/* === 启动 === */")

    # 4) deckHTML：替换配色与转场来源
    s = s.replace(
        "const style=outline.style||'tech_deepblue';const dark=/scifi|neon|deep|navy|consulting/.test(style);\n  const bg=dark?'#070f24':'#f7f8fa',fg=dark?'#e8f4ff':'#16202e',acc=dark?'#22d3ee':'#1a56db';\n  const css=`.slide{width:100vw;height:100vh;position:absolute;top:0;left:0;background:${bg};color:${fg};font-family:'Microsoft YaHei',sans-serif;padding:8vh 9vw;box-sizing:border-box;scroll-snap-align:start;visibility:hidden;opacity:0;transition:.5s}.slide.active{visibility:visible;opacity:1}.kicker{color:${acc};letter-spacing:.22em;font-size:18px}h1{font-size:clamp(36px,5vw,84px);line-height:1.1;margin:4vh 0}li{font-size:clamp(18px,2vw,32px);line-height:1.6;margin:1.6vh 0;color:${dark?'#a9bcd4':'#3d4b60'}}body{margin:0;overflow:hidden;scroll-snap-type:y mandatory}html{scroll-behavior:smooth}`;",
        "const style=outline.style||'tech_deepblue';const t=TPL_BY[style]||TPL_BY['tech_deepblue'];\n  const trans=outline.transition||t.transition||'fade';\n  const keynote=!!outline.keynote||style.startsWith('keynote');\n  const css=deckCSS(t,trans,keynote);")

    # 5) 启动时填充模板下拉
    s = s.replace("renderCaps();renderOutline();log('网页创作工作台就绪",
                  "fillStyles();renderCaps();renderOutline();log('网页创作工作台就绪 · 84 套模板已加载");

    open(WEB, "w", encoding="utf-8").write(s)
    print("patched", WEB, len(s), "chars")
