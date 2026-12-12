# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, "core")
import dna, engine

print("基因维度", len(dna.GENE_SPECS), "| 插入方式", len(dna.INSERT_MODES),
      "| 转场枚举", len(engine.TRANSITIONS))
demo = {"title": "民航数字化转型", "audience": "运行控制团队", "purpose": "内部培训", "slides": [
    {"type": "cover", "title": "数字化转型"},
    {"type": "content", "title": "背景", "bullets": ["现状", "目标"]},
    {"type": "stats", "title": "关键指标", "stats": [{"value": "99%", "label": "准点率"}]},
    {"type": "closing", "title": "谢谢"}]}
briefs = [
    "要有科技感的AI产品发布，炫酷动效",
    "传统人文书卷风的读书分享",
    "互动教学课件，能点能算",
    "简洁的商务汇报",
]
for brief in briefs:
    g = dna.build_genome(brief, demo)
    c = dna.compose(g)
    tr, ins = c["transition"], c["insertion"]
    d = dna.apply_genome(demo, c)
    h = engine.build_html(d)
    body_ok = ("t-" + tr + " i-" + ins) in h
    kf = ("@keyframes techScan" in h or "@keyframes insRise" in h or
          "@keyframes insHolo" in h or "@keyframes insGlitch" in h or
          "@keyframes typeIn" in h or "@keyframes dataIn" in h)
    print("%-18s 科技感=%.2f 转场=%-10s 插入=%-10s body注入=%s 关键帧=%s" %
          (brief[:12], g["values"]["techfeel"], tr, ins, body_ok, kf))
