# -*- coding: utf-8 -*-
"""工作台主题系统：每套主题是一组设计令牌 + 一组质感参数。

设计原则（借鉴 finesse-skill 的「物理层」与 impeccable 的「反 AI 味」）：
  1. 令牌全语义化 —— BG/PANEL/PANEL2/PANEL3 分层，ACC 单强调色，绝不按颜色命名。
  2. 主题之间差异必须是「性格差异」，不只是色相换了 —— 所以每套除色板外还带
     质感参数：RAD 圆角基准、EDGE 描边强度、TOPLINE 顶栏线风格、GLOW 发光强度。
  3. 强调色只有一个（ACC），第二色 ACC2 只用于极少量点缀。60-30-10 配色铁律。
  4. 对比度：正文 FG 对 BG 至少 4.5:1，MUTED 对 PANEL 至少 3:1（theme 自检）。

热切换：令牌以「令牌名」登记在控件上，切换时重放，无需重启进程。
"""

import os

# 颜色令牌（全部语义化）
TOKENS = ["BG", "PANEL", "PANEL2", "PANEL3", "INPUT", "LINE", "FG", "MUTED", "DIM",
          "ACC", "ACC2", "OK", "WARN", "BRAND1", "BRAND2",
          "CANVAS", "TAB_SEL", "ACC_FG", "GRIDL1", "GRIDL2"]

# 质感参数：决定「手感」，让主题之间不只是换色
TEXTURE = ["RAD", "EDGE", "TOPLINE", "GLOW"]

# 顶栏线风格：line 细线 / glow 渐变发光 / none 无线
# RAD 圆角基准（px）；EDGE 描边不透明度 0~1；GLOW 强调色发光强度 0~1

THEMES = {
    # ───────────── 暗色系 ─────────────
    "深夜蓝": dict(  # 默认 · 深蓝黑 + 天青，冷静的工程感
        BG="0E1420", PANEL="151D2C", PANEL2="1C2637", PANEL3="232F43", INPUT="111A29",
        LINE="2A3850", FG="EDF2FA", MUTED="94A5BF", DIM="5F718F",
        ACC="38BDF8", ACC2="818CF8", OK="34D399", WARN="FBBF24",
        BRAND1="22D3EE", BRAND2="6366F1",
        CANVAS="080D18", TAB_SEL="12283A", ACC_FG="0A1420",
        GRIDL1="1E3050", GRIDL2="243A5E",
        RAD=10, EDGE=1.0, TOPLINE="glow", GLOW=0.6),

    "墨绿夜": dict(  # 暗色 · 墨绿 + 翠绿，沉稳的自然感
        BG="0B120E", PANEL="111A14", PANEL2="16221A", PANEL3="1D2C21", INPUT="0D140F",
        LINE="24382B", FG="E8F2EA", MUTED="93A89A", DIM="5F7566",
        ACC="22C55E", ACC2="84CC16", OK="34D399", WARN="FBBF24",
        BRAND1="22C55E", BRAND2="15803D",
        CANVAS="070B08", TAB_SEL="10281A", ACC_FG="05130A",
        GRIDL1="1A2C20", GRIDL2="223A2A",
        RAD=10, EDGE=1.0, TOPLINE="line", GLOW=0.35),

    "紫夜": dict(  # 暗色 · 深紫 + 香芋紫，创意感
        BG="100E1C", PANEL="171426", PANEL2="1E1930", PANEL3="27203E", INPUT="120F20",
        LINE="302852", FG="F0EDFA", MUTED="9E97BF", DIM="6B64A0",
        ACC="A78BFA", ACC2="22D3EE", OK="34D399", WARN="FBBF24",
        BRAND1="A78BFA", BRAND2="7C3AED",
        CANVAS="0B0916", TAB_SEL="201A38", ACC_FG="0F0A20",
        GRIDL1="272045", GRIDL2="312955",
        RAD=12, EDGE=1.0, TOPLINE="glow", GLOW=0.7),

    "熔岩": dict(  # 暗色 · 炭黑 + 熔岩橙，强烈有攻击性
        BG="140F0D", PANEL="1C1512", PANEL2="251B17", PANEL3="2F221D", INPUT="17110E",
        LINE="3A2A23", FG="FAF0EB", MUTED="B8A093", DIM="7A6659",
        ACC="F97316", ACC2="EF4444", OK="34D399", WARN="FBBF24",
        BRAND1="FB923C", BRAND2="DC2626",
        CANVAS="0D0A09", TAB_SEL="2B1A12", ACC_FG="1A0E06",
        GRIDL1="2A1E19", GRIDL2="37271F",
        RAD=6, EDGE=1.0, TOPLINE="glow", GLOW=0.8),

    "深海青": dict(  # 暗色 · 深青 + 青柠，海洋感
        BG="081417", PANEL="0E1F23", PANEL2="142A2F", PANEL3="1B363C", INPUT="0A181B",
        LINE="21444B", FG="E8F6F8", MUTED="8FB0B6", DIM="5B7C83",
        ACC="2DD4BF", ACC2="A3E635", OK="34D399", WARN="FBBF24",
        BRAND1="2DD4BF", BRAND2="0D9488",
        CANVAS="050E10", TAB_SEL="0F2A2E", ACC_FG="04211E",
        GRIDL1="173439", GRIDL2="1E4248",
        RAD=10, EDGE=1.0, TOPLINE="line", GLOW=0.45),

    "午夜金": dict(  # 暗色 · 纯黑 + 鎏金，奢华克制
        BG="0C0B0A", PANEL="141210", PANEL2="1C1916", PANEL3="26221D", INPUT="100E0C",
        LINE="332C24", FG="F5F0E8", MUTED="A89C8B", DIM="6E6558",
        ACC="EAB308", ACC2="F59E0B", OK="34D399", WARN="FBBF24",
        BRAND1="FACC15", BRAND2="B45309",
        CANVAS="070605", TAB_SEL="231D14", ACC_FG="1A1404",
        GRIDL1="241F1A", GRIDL2="2F2820",
        RAD=4, EDGE=0.8, TOPLINE="line", GLOW=0.3),

    "石墨": dict(  # 暗色 · 零彩度纯灰，极致中性
        BG="111113", PANEL="18181B", PANEL2="1F1F23", PANEL3="27272B", INPUT="141416",
        LINE="2E2E33", FG="F4F4F5", MUTED="A1A1AA", DIM="6B6B76",
        ACC="E4E4E7", ACC2="A1A1AA", OK="34D399", WARN="FBBF24",
        BRAND1="D4D4D8", BRAND2="52525B",
        CANVAS="0B0B0D", TAB_SEL="26262B", ACC_FG="111113",
        GRIDL1="222227", GRIDL2="2C2C32",
        RAD=8, EDGE=1.0, TOPLINE="none", GLOW=0.0),

    # ───────────── 亮色系 ─────────────
    "晨光白": dict(  # 白天 · 明亮清爽 + 湖蓝
        BG="F4F6FA", PANEL="FFFFFF", PANEL2="FFFFFF", PANEL3="E8EEF7", INPUT="FFFFFF",
        LINE="D5DEEA", FG="1B2433", MUTED="5B6B82", DIM="8B98AC",
        ACC="0369A1", ACC2="6366F1", OK="059669", WARN="D97706",
        BRAND1="0EA5E9", BRAND2="6366F1",
        CANVAS="FFFFFF", TAB_SEL="DBEEFB", ACC_FG="FFFFFF",
        GRIDL1="E4EAF2", GRIDL2="C9D6E6",
        RAD=10, EDGE=1.0, TOPLINE="glow", GLOW=0.25),

    "极简灰": dict(  # 亮色 · 纯灰白 + 宝蓝，瑞士国际主义
        BG="F7F7F8", PANEL="FFFFFF", PANEL2="FFFFFF", PANEL3="ECECEE", INPUT="FFFFFF",
        LINE="E0E0E4", FG="18181B", MUTED="71717A", DIM="A1A1AA",
        ACC="2563EB", ACC2="0891B2", OK="16A34A", WARN="CA8A04",
        BRAND1="2563EB", BRAND2="3B82F6",
        CANVAS="FFFFFF", TAB_SEL="DBEAFE", ACC_FG="FFFFFF",
        GRIDL1="ECECEF", GRIDL2="D8D8DE",
        RAD=6, EDGE=1.0, TOPLINE="none", GLOW=0.0),

    "暖沙": dict(  # 亮色 · 米色暖调 + 陶土橙
        BG="F7F1E8", PANEL="FFFCF8", PANEL2="FFFCF8", PANEL3="F3EADA", INPUT="FFFDF9",
        LINE="E4D5C0", FG="3D342A", MUTED="8A7A66", DIM="B3A48E",
        ACC="A85A2B", ACC2="8C4A20", OK="3E8E5A", WARN="B7791F",
        BRAND1="C2703D", BRAND2="8C5427",
        CANVAS="FFFDF9", TAB_SEL="F3E4D3", ACC_FG="FFFCF8",
        GRIDL1="EFE4D3", GRIDL2="E0CFB6",
        RAD=14, EDGE=1.0, TOPLINE="line", GLOW=0.2),

    "樱花": dict(  # 亮色 · 浅粉 + 玫红，柔和亲和
        BG="FDF4F6", PANEL="FFFFFF", PANEL2="FFFFFF", PANEL3="FBE7EC", INPUT="FFFFFF",
        LINE="F0D3DB", FG="3A242B", MUTED="8A6670", DIM="B89AA3",
        ACC="DB2777", ACC2="E11D48", OK="059669", WARN="D97706",
        BRAND1="F472B6", BRAND2="BE185D",
        CANVAS="FFFFFF", TAB_SEL="FCE3EC", ACC_FG="FFFFFF",
        GRIDL1="F9E4EA", GRIDL2="F1CFD9",
        RAD=16, EDGE=1.0, TOPLINE="glow", GLOW=0.3),

    "奶油杏": dict(  # 亮色 · 奶油底 + 琥珀，温暖治愈
        BG="FBF7F0", PANEL="FFFEFB", PANEL2="FFFEFB", PANEL3="F6EEE0", INPUT="FFFEFB",
        LINE="E9DCC6", FG="3A3024", MUTED="8B7B64", DIM="B8A88F",
        ACC="B45309", ACC2="C2410C", OK="059669", WARN="B45309",
        BRAND1="F59E0B", BRAND2="B45309",
        CANVAS="FFFEFB", TAB_SEL="FAEBD3", ACC_FG="FFFFFF",
        GRIDL1="F3E9D8", GRIDL2="E7D8BD",
        RAD=14, EDGE=1.0, TOPLINE="line", GLOW=0.2),
}

DEFAULT = "深夜蓝"


def config_path(root):
    return os.path.join(root, "工作台主题.txt")


def active_name(root="."):
    try:
        with open(config_path(root), encoding="utf-8") as f:
            name = f.read().strip()
        if name in THEMES:
            return name
    except Exception:
        pass
    return DEFAULT


def save_name(name, root="."):
    if name in THEMES:
        with open(config_path(root), "w", encoding="utf-8") as f:
            f.write(name)


def is_dark(name):
    """判断主题是否为暗色系 —— 供动效/阴影/发光按明暗取值。"""
    t = THEMES.get(name) or THEMES[DEFAULT]
    r, g, b = (int(t["BG"][i:i + 2], 16) for i in (0, 2, 4))
    return (r * 299 + g * 587 + b * 114) / 1000 < 128


def texture(name, key, default=0):
    """取质感参数（RAD/EDGE/TOPLINE/GLOW）。"""
    t = THEMES.get(name) or THEMES[DEFAULT]
    return t.get(key, default)


def apply(target_globals, name, root="."):
    """把主题令牌写入调用方模块的 globals()（native_app 里直接以常量名引用）。"""
    t = THEMES.get(name) or THEMES[DEFAULT]
    for k in TOKENS:
        target_globals[k] = target_globals["C"](t[k])
    for k in TEXTURE:
        target_globals[k] = t.get(k)
    return name


# ---------- 自检：对比度是否达标（4.5:1 正文 / 3:1 辅助） ----------
def _lum(hex6):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex6[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    """两个 hex 颜色的对比度（WCAG）。"""
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def audit():
    """审计所有主题的对比度，返回不达标清单。空列表 = 全部合格。"""
    bad = []
    for name, t in THEMES.items():
        pairs = [("FG", "BG", 4.5), ("FG", "PANEL", 4.5), ("FG", "PANEL2", 4.5),
                 ("MUTED", "PANEL", 3.0), ("MUTED", "PANEL2", 3.0),
                 ("ACC", "BG", 3.0), ("ACC", "PANEL2", 3.0),
                 ("ACC_FG", "ACC", 4.5)]
        for fg, bg, need in pairs:
            got = contrast(t[fg], t[bg])
            if got < need:
                bad.append(f"{name}: {fg} on {bg} = {got:.2f}:1 < {need}:1")
    return bad
