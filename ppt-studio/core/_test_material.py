# -*- coding: utf-8 -*-
"""素材文件/图片支持 —— 无 UI 端到端验证"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

import native_app as na
from System.Windows.Forms import Application

Application.EnableVisualStyles()
f = na.WorkbenchForm()
f._log = lambda s: print('[log]', s)

# ① 图片注入（结尾页之前）
f.materials = [{"path": os.path.abspath("../output/_test_material.png"), "name": "_test_material.png"}]
o = {"slides": [
    {"type": "cover", "title": "封面"},
    {"type": "content", "title": "要点", "bullets": ["甲"]},
    {"type": "closing", "title": "谢谢"}]}
o2 = f._inject_material_slides(o)
print("① 注入位置:", [s.get("type") for s in o2["slides"]])
print("   幂等:", len(f._inject_material_slides(o2)["slides"]) == len(o2["slides"]))

# ② 文本提取
open("../output/_t.md", "w", encoding="utf-8").write("# 标题\n正文素材")
print("② md 提取:", f._extract_text(os.path.abspath("../output/_t.md"))[:6])

# ③ 大纲列表显示图标
f.outline = o2
f._fill_outline()
print("③ 大纲行:", str(f.page_list.Items[2]) if f.page_list.Items.Count > 2 else "?")

# ④ GDI 图片加载与绘制
img = f._load_image(os.path.abspath("../output/_test_material.png"))
print("④ GDI 图片:", "OK" if img is not None else "FAIL", img.Width if img else "")

# ⑤ HTML 产物含素材页
import engine
h = engine.build_html(o2)
print("⑤ 产物含图片页:", "imgwrap" in h and "data:image/png;base64" in h)
f.Close()
