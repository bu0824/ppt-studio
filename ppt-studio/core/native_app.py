# -*- coding: utf-8 -*-
"""PPT 工坊 · 原生幻灯片创作工作台

参照千问办公「幻灯片工作台」的信息架构：
  左侧会话区（需求 / 参数 / 能力 / 生成） + 中央三标签画布（幻灯片 / 大纲 / 文件）
  + 底部追加指令框 + 顶栏放映 / 导出 / 保存为模版。

WinForms 原生控件 + GDI+ 画布 + 后台线程渲染，无浏览器、无本地服务。
"""
import json
import math
import os
import queue
import subprocess
import sys
import threading
import traceback

import ctypes

# 必须在 CLR/WinForms 初始化之前声明 DPI 感知，否则窗口坐标会被系统虚拟化。
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import clr

clr.AddReference("System.Windows.Forms")
clr.AddReference("System.Drawing")

from System.Windows.Forms import (
    Application, Form, Panel, Label, TextBox, ComboBox, Button, CheckBox,
    ListBox, MessageBox, MessageBoxButtons, SaveFileDialog, DialogResult, DockStyle, FlatStyle,
    ComboBoxStyle, DrawMode, DrawItemState, TextRenderer, TextFormatFlags,
    FormStartPosition, Timer, ScrollBars, Cursors, Padding, AutoScaleMode, OpenFileDialog, Screen,
    BorderStyle, FormBorderStyle, Keys,
)
from System.Drawing import (
    Color, Font, Point, PointF, Size, SizeF, SolidBrush, Pen, Rectangle, RectangleF, FontStyle,
    ContentAlignment, StringFormat, StringAlignment, StringTrimming, StringFormatFlags,
)
from System.Drawing import Region
from System.Windows.Forms import ControlPaint

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
if getattr(sys, "frozen", False):
    OUT_DIR = os.path.join(os.path.dirname(sys.executable), "导出文件")
else:
    OUT_DIR = os.path.join(ROOT, "导出文件")
os.makedirs(OUT_DIR, exist_ok=True)
import engine
import studio
import templates as tpl
import capabilities as caps
import adapters

# ---------- 字体刻度（语义层级：标题 > 分区 > 正文 > 辅助 > 弱化） ----------
FONT = Font("Microsoft YaHei", 10)
FONT_XS = Font("Microsoft YaHei", 7.5)
FONT_SM = Font("Microsoft YaHei", 9)
FONT_B = Font("Microsoft YaHei", 11, FontStyle.Bold)
FONT_H = Font("Microsoft YaHei", 12.5, FontStyle.Bold)
FONT_L = Font("Microsoft YaHei", 16, FontStyle.Bold)
FONT_XL = Font("Microsoft YaHei", 22, FontStyle.Bold)
FONT_T = Font("Microsoft YaHei", 26, FontStyle.Bold)


def C(h):
    h = h.lstrip("#")
    return Color.FromArgb(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---------- 设计令牌（多主题）----------
# 全部令牌由 core/theme.py 注入：深夜蓝 / 晨光白 / 极简灰 / 暖沙 / 墨绿夜 / 紫夜。
# 语义：BG/PANEL/PANEL2/PANEL3 分层底色，ACC 单强调色，CANVAS 画布深底，
#       TAB_SEL 标签胶囊选中底，ACC_FG 强调色上的文字，GRIDL1/2 网格弱线。
import theme as _theme

# 主题配置必须落在「用户看得见、进程退出后还在」的位置。
# frozen 模式下 ROOT 指向 _MEIPASS 临时目录，写进去会在 EXE 退出时被清掉，
# 所以单独算一个 THEME_ROOT：打包后用 EXE 同级目录。
THEME_ROOT = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else ROOT

THEME_NAME = _theme.active_name(THEME_ROOT)
_theme.apply(globals(), THEME_NAME, THEME_ROOT)
DEFAULT_THEME = {"bg": "#0B1220", "fg": "#F3F6FB", "acc": "#22D3EE", "mut": "#9BAAC2"}


def s_color(h, fallback):
    try:
        return C(h)
    except Exception:
        return fallback


# ---------- 主题化下拉框 ----------
# 为什么不用 ComboBox：WinForms 的 ComboBox 即使 FlatStyle=Flat + OwnerDrawFixed，
# 右侧那块下拉按钮仍是系统窗口（浅灰白），深色主题下非常出戏；而且在 Paint 里
# 覆盖不住它（它是子窗口，父控件 Paint 之后才画）。实测三种方案都盖不掉。
# 所以自己用 Panel 自绘底/边/字/箭头，弹出列表用无边框 Form + 自绘 ListBox。
class _Evt:
    """极简事件对象，支持 `ctrl.SelectedIndexChanged += handler`。"""

    def __init__(self):
        self._hs = []

    def __iadd__(self, h):
        self._hs.append(h)
        return self

    def fire(self, sender, e=None):
        for h in list(self._hs):
            try:
                h(sender, e)
            except Exception:
                pass


class _Items:
    """兼容 ComboBox.Items 的最小集合接口（Add / Count / 下标 / 迭代）。"""

    def __init__(self):
        self._l = []

    def Add(self, x):
        self._l.append(str(x))
        return len(self._l) - 1

    def Clear(self):
        self._l = []

    @property
    def Count(self):
        return len(self._l)

    def __getitem__(self, i):
        return self._l[i]

    def __len__(self):
        return len(self._l)

    def __iter__(self):
        return iter(self._l)


def _center_format(align=StringAlignment.Near):
    """单行 + 垂直居中 + 超长省略号，杜绝文字被硬切。"""
    sf = StringFormat()
    sf.LineAlignment = StringAlignment.Center
    sf.Alignment = align
    sf.Trimming = StringTrimming.EllipsisCharacter
    sf.FormatFlags = StringFormatFlags.NoWrap
    return sf


class DropDown(Panel):
    """自绘下拉框：底色 / 描边 / 文字 / 箭头全部走当前主题令牌。"""

    ARROW_W = 26
    ROW_H = 28

    def __init__(self):
        Panel.__init__(self)
        self.Items = _Items()
        self.SelectedIndexChanged = _Evt()
        self._idx = -1
        self._hover = False
        self._open = None
        self.Cursor = Cursors.Hand
        self.Paint += self._paint
        self.MouseEnter += self._on_enter
        self.MouseLeave += self._on_leave
        self.Click += self._on_click

    # —— 与 ComboBox 对齐的取值接口 ——
    @property
    def SelectedIndex(self):
        return self._idx

    @SelectedIndex.setter
    def SelectedIndex(self, v):
        try:
            v = int(v)
        except Exception:
            v = -1
        if v < -1 or v >= self.Items.Count:
            v = -1
        if v == self._idx:
            return
        self._idx = v
        try:
            self.Invalidate()
        except Exception:
            pass
        self.SelectedIndexChanged.fire(self, None)

    @property
    def SelectedItem(self):
        return self.Items[self._idx] if 0 <= self._idx < self.Items.Count else None

    # —— 绘制 ——
    def _paint(self, sender, e):
        try:
            import System.Drawing.Drawing2D as d2d
            g = e.Graphics
            g.SmoothingMode = d2d.SmoothingMode.AntiAlias
            w, h = self.ClientSize.Width, self.ClientSize.Height
            if w <= 2 or h <= 2:
                return
            back = PANEL3 if self._hover else PANEL2
            g.FillRectangle(SolidBrush(back), Rectangle(0, 0, w, h))
            g.DrawRectangle(Pen(LINE, 1), 0, 0, w - 1, h - 1)
            # 文字：垂直居中 + 超长省略号
            txt = self.SelectedItem or ""
            tw = max(8, w - self.ARROW_W - 6)
            g.DrawString(txt, self.Font, SolidBrush(FG),
                         RectangleF(9, 0, tw, h), _center_format())
            # 箭头：细线 chevron，跟随主题
            cx = w - self.ARROW_W / 2.0
            cy = h / 2.0
            p = Pen(ACC if self._hover else MUTED, 1.6)
            g.DrawLine(p, cx - 4, cy - 2, cx, cy + 2)
            g.DrawLine(p, cx, cy + 2, cx + 4, cy - 2)
        except Exception:
            pass

    def _on_enter(self, sender, e):
        self._hover = True
        try:
            self.Invalidate()
        except Exception:
            pass

    def _on_leave(self, sender, e):
        self._hover = False
        try:
            self.Invalidate()
        except Exception:
            pass

    def _on_click(self, sender, e):
        try:
            self._open_list()
        except Exception:
            pass

    def _open_list(self):
        if self._open is not None or self.Items.Count == 0:
            return
        f = _DropList(self)
        self._open = f
        f.Show()

    def _close_list(self):
        self._open = None


class _DropList(Form):
    """无边框弹出列表：自绘行 + 主题色高亮条，点击即选中。"""

    def __init__(self, owner):
        Form.__init__(self)
        self._o = owner
        self.FormBorderStyle = getattr(FormBorderStyle, "None")
        self.ShowInTaskbar = False
        self.StartPosition = FormStartPosition.Manual
        self.TopMost = True
        self.BackColor = LINE
        self.Deactivate += lambda s, e: self._close()
        self.KeyPreview = True
        self.KeyDown += self._on_key

        lb = ListBox()
        lb.BorderStyle = getattr(BorderStyle, "None")
        lb.DrawMode = DrawMode.OwnerDrawFixed
        lb.ItemHeight = DropDown.ROW_H
        lb.Font = owner.Font
        lb.BackColor = PANEL2
        lb.ForeColor = FG
        lb.IntegralHeight = False
        for i in range(owner.Items.Count):
            lb.Items.Add(owner.Items[i])
        lb.SelectedIndex = owner.SelectedIndex
        lb.DrawItem += self._draw_item
        lb.Click += self._on_pick
        lb.KeyDown += self._on_key
        self._lb = lb
        self.Controls.Add(lb)

        n = owner.Items.Count
        vis = min(n, 8)
        h = vis * DropDown.ROW_H + 2
        w = max(int(owner.Width), self._measure_w())
        try:
            scr = Screen.FromControl(owner).WorkingArea
            p = owner.PointToScreen(Point(0, int(owner.Height)))
            x = min(max(p.X, scr.X), scr.X + scr.Width - w)
            y = p.Y
            if y + h > scr.Y + scr.Height:      # 下方放不下就翻到上方
                y = max(scr.Y, p.Y - int(owner.Height) - h)
        except Exception:
            p = owner.PointToScreen(Point(0, int(owner.Height)))
            x, y = p.X, p.Y
        self.Location = Point(int(x), int(y))
        self.Size = Size(int(w), int(h))
        lb.Location = Point(1, 1)
        lb.Size = Size(int(w) - 2, int(h) - 2)

    def _measure_w(self):
        try:
            g = self.CreateGraphics()
            m = 0.0
            for i in range(self._o.Items.Count):
                sz = g.MeasureString(self._o.Items[i], self._o.Font)
                m = max(m, float(sz.Width))
            g.Dispose()
            return int(m) + DropDown.ARROW_W + 24
        except Exception:
            return int(self._o.Width)

    def _draw_item(self, sender, e):
        try:
            if e.Index < 0:
                return
            st = int(e.State)
            sel = (st & int(DrawItemState.Selected)) != 0
            g = e.Graphics
            g.FillRectangle(SolidBrush(PANEL3 if sel else PANEL2), e.Bounds)
            if sel:
                g.FillRectangle(SolidBrush(ACC),
                                Rectangle(e.Bounds.X, e.Bounds.Y, 3, e.Bounds.Height))
            txt = str(sender.Items[e.Index])
            g.DrawString(txt, sender.Font, SolidBrush(FG),
                         RectangleF(e.Bounds.X + 11, e.Bounds.Y,
                                    e.Bounds.Width - 16, e.Bounds.Height),
                         _center_format())
        except Exception:
            pass

    def _on_pick(self, sender, e):
        i = sender.SelectedIndex
        self._close()
        if i >= 0:
            self._o.SelectedIndex = i

    def _on_key(self, sender, e):
        try:
            if e.KeyCode == Keys.Escape:
                self._close()
            elif e.KeyCode in (Keys.Enter, Keys.Space):
                self._on_pick(self._lb, None)
        except Exception:
            pass

    def _close(self):
        try:
            self._o._close_list()
        except Exception:
            pass
        try:
            self.Close()
        except Exception:
            pass


class WorkbenchForm(Form):
    """自适应工作流体：以屏幕工作区为准布局，各分区按比例伸缩。"""

    # 逻辑设计尺寸：所有控件按此坐标构建，最后整体等比缩放到实际屏幕
    DW, DH = 1600, 900
    TOP, BOT, LEFT = 70, 66, 400

    def __init__(self):
        Form.__init__(self)
        self.Text = "PPT 工坊 · 幻灯片工作台"
        self.StartPosition = FormStartPosition.CenterScreen
        self.AutoScaleMode = getattr(AutoScaleMode, "None")
        self.WindowState = getattr(
            __import__("System.Windows.Forms", fromlist=["FormWindowState"]).FormWindowState, "Maximized")
        self.MinimumSize = Size(1100, 680)
        self.Font = FONT

        self.outline = None
        self.last_result = None
        self.files = []
        self.tab = 0
        self.checks = {}
        self.materials = []      # 图片素材 [{"path": str, "name": str}]
        self._img_cache = {}     # path -> System.Drawing.Image
        self.log_q = queue.Queue()
        self.q = queue.Queue()
        self._applied_sx = 1.0
        self._applied_sy = 1.0
        self._scaling = False

        # 主题热切换：登记「控件属性 ← 令牌名」，切换时重放，无需重启进程。
        self._binds = []      # [(ctrl, prop, token_name)]
        self._buttons = []    # 需要重算悬停色的按钮
        self._build_rev()
        self._bind(self, "BackColor", BG)
        self._bind(self, "ForeColor", FG)

        self._build()
        self._snapshot_fonts()
        self._apply_scale()
        self.Resize += self._on_form_resize
        # 窗口真正显示并完成最大化后，按最终客户区强制对齐一次。
        # 打包运行时 WindowState=Maximized 的首次 Resize 早于布局稳定，
        # 仅靠 Resize 事件会停在中间缩放比（表现为右侧/下方大片留白）。
        self.Shown += self._on_shown

        self.timer = Timer()
        self.timer.Interval = 140
        self.timer.Tick += self._poll
        self.timer.Start()
        self._log("工作台就绪 · 左侧填写需求，确认大纲后生成幻灯片")

    # ---------- 自适应布局 ----------
    def _dims(self):
        """返回逻辑设计尺寸（缩放前）。"""
        return self.DW, self.DH, self.TOP, self.BOT, self.LEFT

    def _build(self):
        w, h, top, bot, left = self._dims()
        self.top_bar = self._mk_panel(self, 0, 0, w, top, PANEL)
        self._build_top(self.top_bar)

        self.bottom_bar = self._mk_panel(self, 0, h - bot, w, bot, PANEL)
        self._build_bottom(self.bottom_bar)

        self.left_bar = self._mk_panel(self, 0, top, left, h - top - bot, PANEL)
        self.left_bar.Paint += self._paint_left_bar
        self._build_left(self.left_bar)

        self.center_area = self._mk_panel(self, left, top, w - left, h - top - bot, BG)
        self._build_center(self.center_area)

        # 关键：顶栏/底栏的右侧按钮用 (-1,-1) 占位，必须按设计宽度重排到右侧。
        # 若漏掉，按钮 Location 停在 (-1,-1)，整体 Scale 后会跑到屏幕外（负坐标）。
        self._relayout_top(w)
        self._relayout_bottom(w)

    def _target_scale(self):
        """按实际客户区 / 逻辑设计尺寸，计算目标缩放比。"""
        try:
            cw = self.ClientSize.Width
            ch = self.ClientSize.Height
        except Exception:
            return 1.0, 1.0
        if cw < 400 or ch < 300:
            return self._applied_sx, self._applied_sy
        sx = cw / float(self.DW)
        sy = ch / float(self.DH)
        return sx, sy

    def _apply_scale(self):
        if self._scaling:
            return
        sx, sy = self._target_scale()
        dx = sx / self._applied_sx
        dy = sy / self._applied_sy
        if abs(dx - 1.0) > 0.001 or abs(dy - 1.0) > 0.001:
            self._scaling = True
            try:
                self.SuspendLayout()
                self.Scale(SizeF(float(dx), float(dy)))
                self._scale_fonts(sx, sy)
                self._scale_row_heights(sx, sy)
                self._applied_sx, self._applied_sy = sx, sy
            finally:
                self.ResumeLayout(True)
                self._scaling = False

    def _scale_row_heights(self, sx, sy):
        """自绘列表的行高跟着缩放比走（Scale 不管 ItemHeight）。"""
        k = max(0.55, min(1.85, min(sx, sy)))
        for lb, base in getattr(self, "_row_lists", []):
            try:
                lb.ItemHeight = max(24, int(round(base * k)))
                lb.Invalidate()
            except Exception:
                pass

    def _snapshot_fonts(self):
        """记录每个控件的原始字号，供缩放时同步放大（Scale 本身不改字体）。"""
        self._font_base = {}
        stack = list(self.Controls)
        while stack:
            c = stack.pop()
            try:
                f = c.Font
                if f is not None:
                    self._font_base[id(c)] = (c, f.Name, float(f.SizeInPoints), f.Style)
            except Exception:
                pass
            try:
                stack.extend(list(c.Controls))
            except Exception:
                pass

    def _scale_fonts(self, sx, sy):
        """按当前缩放比同步设置字号；取 sx/sy 较小者，避免字体溢出控件框。"""
        if not getattr(self, "_font_base", None):
            return
        k = max(0.55, min(1.85, min(sx, sy)))
        for c, name, size, style in self._font_base.values():
            try:
                c.Font = Font(name, max(7.0, round(size * k, 1)), style)
            except Exception:
                pass

    def _on_form_resize(self, sender, e):
        """窗口尺寸变化时，整体等比缩放所有控件。"""
        if not hasattr(self, "top_bar") or self._scaling:
            return
        try:
            self._apply_scale()
        except Exception:
            pass

    def _on_shown(self, sender, e):
        """首次显示后强制对齐到最终客户区，修复 exe 下首次缩放未到位。"""
        try:
            self._apply_scale()
        except Exception:
            pass
        try:
            self._relayout_center()
            self.preview.Refresh()
        except Exception:
            pass

    # ---------- 主题热切换：令牌绑定注册表 ----------
    def _build_rev(self):
        """建立「当前颜色 → 令牌名」反查表。

        控件工厂收到的都是 Color 对象，靠反查还原出令牌名，这样所有调用点
        一行都不用改就能自动登记。查不到 = 固定色（不随主题变），不登记。
        """
        t = _theme.THEMES.get(THEME_NAME) or _theme.THEMES[_theme.DEFAULT]
        self._rev = {}
        for k in _theme.TOKENS:
            try:
                c = C(t[k])
                self._rev[(c.R, c.G, c.B)] = k
            except Exception:
                pass

    def _tok(self, color):
        """把 Color 反查成令牌名；查不到返回 None。"""
        try:
            return self._rev.get((color.R, color.G, color.B))
        except Exception:
            return None

    def _bind(self, ctrl, prop, color):
        """给控件属性上色并登记令牌，主题切换时自动重放。"""
        name = self._tok(color)
        if name:
            self._binds.append((ctrl, prop, name))
        try:
            if "." in prop:
                head, tail = prop.split(".", 1)
                setattr(getattr(ctrl, head), tail, color)
            else:
                setattr(ctrl, prop, color)
        except Exception:
            pass
        return ctrl

    def _btn_colors(self, b):
        """按当前主题重算按钮的底色/字色/描边/悬停色。"""
        try:
            if getattr(b, "_secondary", True):
                b.BackColor = PANEL2
                b.ForeColor = FG
                b.FlatAppearance.BorderColor = LINE
                b.FlatAppearance.BorderSize = 1
                b._hover_col = PANEL3
                b._leave_col = PANEL2
            else:
                base = getattr(b, "_base_tok", None)
                col = globals()[base] if base else getattr(b, "_base_lit", ACC)
                b.BackColor = col
                b.ForeColor = ACC_FG
                b.FlatAppearance.BorderSize = 0
                b._hover_col = ControlPaint.Light(col, 0.18)
                b._leave_col = col
        except Exception:
            pass

    def _invalidate_tree(self, ctrl):
        """整棵控件树重绘 —— 画布类控件靠 Paint 读全局令牌，必须强制刷新。"""
        try:
            ctrl.Invalidate()
            for c in ctrl.Controls:
                self._invalidate_tree(c)
        except Exception:
            pass

    def _apply_theme_live(self, name):
        """热切换主题：更新全局令牌 → 重放绑定 → 重算按钮 → 全树重绘。

        全程不重启进程，窗口位置、已填内容、日志、大纲全部保留。
        """
        global THEME_NAME
        if name not in _theme.THEMES:
            return False
        _theme.apply(globals(), name, THEME_ROOT)
        THEME_NAME = name
        self._build_rev()

        for ctrl, prop, tok in self._binds:
            try:
                col = globals()[tok]
                if "." in prop:
                    head, tail = prop.split(".", 1)
                    setattr(getattr(ctrl, head), tail, col)
                else:
                    setattr(ctrl, prop, col)
            except Exception:
                pass

        for b in self._buttons:
            self._btn_colors(b)

        # 圆角随主题 RAD 变化：重新裁切 Region，否则换主题只换色、轮廓不变
        for ctrl, radius in getattr(self, "_rounded", []):
            try:
                import System.Drawing.Drawing2D as d2d
                w, h = ctrl.Width, ctrl.Height
                if w <= 0 or h <= 0:
                    continue
                rr = max(0, int(round(radius * self._rad_scale())))
                if rr <= 0:
                    ctrl.Region = None
                    continue
                path = d2d.GraphicsPath()
                d = min(rr, w // 2, h // 2) * 2
                path.AddArc(0, 0, d, d, 180, 90)
                path.AddArc(w - d, 0, d, d, 270, 90)
                path.AddArc(w - d, h - d, d, d, 0, 90)
                path.AddArc(0, h - d, d, d, 90, 90)
                path.CloseFigure()
                ctrl.Region = Region(path)
            except Exception:
                pass

        # 标签选中态、雷达图、模板卡等依赖令牌的绘制全部刷新
        try:
            self._refresh_tabs()
        except Exception:
            pass
        self._invalidate_tree(self)
        self.Refresh()
        return True

    def _refresh_tabs(self):
        """只刷新标签的选中态，不触发内容切换。"""
        for i, lb in enumerate(self.tabs):
            sel = i == self.tab
            lb.ForeColor = ACC if sel else MUTED
            lb.BackColor = TAB_SEL if sel else Color.Transparent

    # ---------- 控件工厂 ----------
    def _rad_scale(self):
        """圆角基准缩放：以 RAD=10 为 1.0。主题之间圆角不同，轮廓性格才不同。"""
        try:
            return float(_theme.texture(THEME_NAME, "RAD", 10)) / 10.0
        except Exception:
            return 1.0

    def _round(self, ctrl, radius=12):
        """圆角容器/控件：Region 裁切，尺寸变化时同步重建。

        radius 是「基准半径」，实际值按主题 RAD 缩放；登记到 _rounded，
        主题切换后重新裁切（否则换主题只换色、轮廓不变，看着仍然单调）。
        """
        def apply(r=radius):
            try:
                import System.Drawing.Drawing2D as d2d
                w, h = ctrl.Width, ctrl.Height
                if w <= 0 or h <= 0:
                    return
                rr = max(0, int(round(r * self._rad_scale())))
                if rr <= 0:
                    ctrl.Region = None
                    return
                path = d2d.GraphicsPath()
                d = min(rr, w // 2, h // 2) * 2
                path.AddArc(0, 0, d, d, 180, 90)
                path.AddArc(w - d, 0, d, d, 270, 90)
                path.AddArc(w - d, h - d, d, d, 0, 90)
                path.AddArc(0, h - d, d, d, 90, 90)
                path.CloseFigure()
                ctrl.Region = Region(path)
            except Exception:
                pass
        apply()
        ctrl.Resize += lambda s, e: apply()
        if not hasattr(self, "_rounded"):
            self._rounded = []
        self._rounded.append((ctrl, radius))
        return ctrl

    def _card(self, parent, x, y, w, h, color=PANEL2, radius=12):
        """卡片容器：圆角面板 + 1px 描边，让卡片与背景有清晰轮廓。
        注意：WinForms 中 Controls.Add 追加 = z 序更低，先加的面板会盖住后加的子控件。
        因此卡片先登记，_build_left 结束后统一 SendToBack 沉底。"""
        p = self._mk_panel(parent, x, y, w, h, color)

        def stroke(sender, e):
            try:
                import System.Drawing.Drawing2D as d2d
                g = e.Graphics
                g.SmoothingMode = d2d.SmoothingMode.AntiAlias
                ww, hh = sender.ClientSize.Width, sender.ClientSize.Height
                if ww <= 2 or hh <= 2:
                    return
                rr = max(0, int(round(radius * self._rad_scale())))
                if rr <= 0:
                    return
                d = min(rr, ww // 2, hh // 2) * 2
                path = d2d.GraphicsPath()
                path.AddArc(1, 1, d, d, 180, 90)
                path.AddArc(ww - 1 - d, 1, d, d, 270, 90)
                path.AddArc(ww - 1 - d, hh - 1 - d, d, d, 0, 90)
                path.AddArc(1, hh - 1 - d, d, d, 90, 90)
                path.CloseFigure()
                g.DrawPath(Pen(LINE, 1), path)
            except Exception:
                pass
        p.Paint += stroke
        if not hasattr(self, "_cards"):
            self._cards = []
        self._cards.append(p)
        return self._round(p, radius)

    def _mk_panel(self, parent, x, y, w, h, color):
        p = Panel()
        p.Location = Point(x, y)
        p.Size = Size(w, h)
        parent.Controls.Add(p)
        return self._bind(p, "BackColor", color)

    def _mk_label(self, parent, text, x, y, w, h=24, color=FG, font=FONT_B, align=None):
        lb = Label()
        lb.Text = text
        lb.Location = Point(x, y)
        lb.Size = Size(w, h)
        lb.Font = font
        # 注意：不要开 AutoEllipsis。实测开启后 Label 会变成不透明底，且部分
        # TopLeft 对齐的标签文字直接不绘制（标题、字段名整片空白）。
        # 宽度不够时的兜底改由布局保证：参数区已从「两行三列」改为「三行」，
        # 模板下拉占满整行，不再有标签被面板右缘切断。
        if align is not None:
            lb.TextAlign = align
        parent.Controls.Add(lb)
        # Label 的"透明"其实是重绘父容器底色。卡片是兄弟节点而非父节点，
        # 所以落在卡片上的标签必须显式指定卡片底色，否则会出现一块比卡片深的色斑。
        if getattr(self, "_label_bg", None) is not None:
            self._bind(lb, "BackColor", self._label_bg)
        return self._bind(lb, "ForeColor", color)

    def _mk_dropdown(self, parent, x, y, w, h, items, idx=0, font=None):
        """主题化下拉框（见 DropDown 类说明：ComboBox 的系统白色箭头盖不掉）。"""
        dd = DropDown()
        dd.Location = Point(x, y)
        dd.Size = Size(w, h)
        dd.Font = font or FONT_SM
        for it in items:
            dd.Items.Add(it)
        parent.Controls.Add(dd)
        self._bind(dd, "BackColor", PANEL2)
        self._bind(dd, "ForeColor", FG)
        dd.SelectedIndex = idx
        return dd

    def _mk_button(self, parent, text, x, y, w, h, handler, color=ACC, primary=False):
        """按钮系统：主按钮实心强调色，次按钮深底描边；圆角 + 悬停反馈。

        悬停色不写死在闭包里 —— 主题切换后要能重算，所以存在按钮对象上，
        由 _btn_colors() 统一按当前主题计算。
        """
        b = Button()
        b.Text = text
        b.Location = Point(x, y)
        b.Size = Size(w, h)
        b.FlatStyle = FlatStyle.Flat
        b.Cursor = Cursors.Hand
        b.Font = FONT_B
        b.FlatAppearance.BorderSize = 0
        b._secondary = not (primary or color in (ACC, OK, ACC2))
        b._base_tok = self._tok(color)
        b._base_lit = None if b._base_tok else color
        b.Click += handler
        b.MouseEnter += lambda s, e: setattr(s, "BackColor", getattr(s, "_hover_col", s.BackColor))
        b.MouseLeave += lambda s, e: setattr(s, "BackColor", getattr(s, "_leave_col", s.BackColor))
        parent.Controls.Add(b)
        self._buttons.append(b)
        self._btn_colors(b)
        self._round(b, 8)
        return b

    # 页型 → (中文名, 色条令牌)。大纲卡片行靠它建立"一眼看懂叙事结构"的视觉层级。
    _PAGE_TYPES = {
        "cover": ("封面", "ACC"),
        "closing": ("收尾", "OK"),
        "image": ("图片", "WARN"),
        "cards": ("卡片", "ACC2"),
        "compare": ("对比", "ACC2"),
        "stats": ("数据", "ACC2"),
        "section": ("章节", "MUTED"),
        "content": ("内容", "MUTED"),
    }

    def _page_meta(self, slide):
        """取某页的（页型名, 色条颜色, 摘要文本）。"""
        t = (slide or {}).get("type", "content")
        name, tok = self._PAGE_TYPES.get(t, ("内容", "MUTED"))
        try:
            col = globals()[tok]
        except Exception:
            col = MUTED
        bits = []
        for k in ("bullets", "left", "right", "cards", "stats"):
            v = (slide or {}).get(k)
            if isinstance(v, list) and v:
                bits.append(f"{len(v)} 项")
                break
        sub = (slide or {}).get("subtitle") or ""
        if not sub:
            for k in ("bullets", "left", "cards", "stats"):
                v = (slide or {}).get(k)
                if isinstance(v, list) and v:
                    x = v[0]
                    sub = x.get("title", "") if isinstance(x, dict) else str(x)
                    break
        tail = " · ".join([b for b in (name, *bits) if b])
        return tail, col, (sub or "")[:40]

    def _style_page_list(self, lb, row_h=46):
        """页列表自绘成卡片行：色条 + 序号 + 标题 + 「页型 · N 项 · 摘要」。

        原来的纯文本行「01 · content · 标题」既不直观也没层级，看不出叙事结构。
        """
        lb.DrawMode = DrawMode.OwnerDrawFixed
        lb.ItemHeight = row_h
        lb.IntegralHeight = False
        lb.Font = FONT_SM
        # ItemHeight 不会被 Form.Scale() 一起放大，必须登记下来在缩放时手动同步，
        # 否则 2x 屏上字号放大了、行高没放大，标题和副行会挤成一团互相裁切。
        if not hasattr(self, "_row_lists"):
            self._row_lists = []
        self._row_lists.append((lb, row_h))

        def draw(sender, e):
            try:
                if e.Index < 0:
                    return
                st = int(e.State)
                sel = (st & int(DrawItemState.Selected)) != 0
                g = e.Graphics
                b = e.Bounds
                g.FillRectangle(SolidBrush(PANEL3 if sel else INPUT), b)
                slides = (self.outline or {}).get("slides") or []
                if e.Index < len(slides):
                    s = slides[e.Index]
                    tail, col, sub = self._page_meta(s)
                    title = str(s.get("title", "") or "（无标题）")
                else:
                    tail, col, sub = "", MUTED, ""
                    title = str(sender.Items[e.Index])
                # 色条：页型一眼可辨
                g.FillRectangle(SolidBrush(col), Rectangle(b.X, b.Y + 4, 3, b.Height - 8))
                # 序号
                g.DrawString(f"{e.Index + 1:02d}", FONT_XS, SolidBrush(DIM),
                             RectangleF(b.X + 10, b.Y + 4, 26, 16), _center_format())
                # 标题
                g.DrawString(title, FONT_B, SolidBrush(FG),
                             RectangleF(b.X + 38, b.Y + 3, b.Width - 46, 20), _center_format())
                # 副行：页型 · N 项 · 摘要
                line = tail + ("　" + sub if sub else "")
                g.DrawString(line, FONT_XS, SolidBrush(MUTED),
                             RectangleF(b.X + 38, b.Y + 24, b.Width - 46, 18), _center_format())
            except Exception:
                pass

        lb.DrawItem += draw
        return lb

    def _style_combo(self, cb):
        cb.FlatStyle = FlatStyle.Flat
        cb.DrawMode = DrawMode.OwnerDrawFixed
        cb.Font = FONT_SM
        cb.ItemHeight = 22

        def draw(sender, e):
            try:
                if e.Index < 0:
                    return
                st = int(e.State)
                sel = (st & int(DrawItemState.Selected)) != 0
                editing = (st & int(DrawItemState.ComboBoxEdit)) != 0
                # 收起状态（编辑区）用常规底色，展开列表里高亮项才用 PANEL3
                back = PANEL3 if (sel and not editing) else PANEL2
                g = e.Graphics
                g.FillRectangle(SolidBrush(back), e.Bounds)
                # 手动垂直居中：实测文字高度再算 y。
                # 不用 TextFormatFlags.VerticalCenter —— 实测在自绘里不生效，
                # 文字会贴到 Bounds 底部被裁掉下半截（探测图已证实）。
                txt = str(sender.Items[e.Index])
                sz = g.MeasureString(txt, sender.Font)
                y = e.Bounds.Y + (e.Bounds.Height - sz.Height) / 2.0
                g.DrawString(txt, sender.Font, SolidBrush(FG),
                             float(e.Bounds.X + 7), float(y))
            except Exception:
                pass

        cb.DrawItem += draw
        self._bind(cb, "BackColor", PANEL2)
        self._bind(cb, "ForeColor", FG)
        return cb

    def _mk_text(self, parent, x, y, w, h, multiline=False, read=False):
        tb = TextBox()
        tb.Multiline = multiline
        tb.ReadOnly = read
        if multiline:
            tb.ScrollBars = ScrollBars.Vertical
        tb.Location = Point(x, y)
        tb.Size = Size(w, h)
        tb.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        tb.Font = FONT
        parent.Controls.Add(tb)
        self._bind(tb, "BackColor", INPUT if not read else PANEL2)
        self._bind(tb, "ForeColor", FG if not read else MUTED)
        return tb

    def _section(self, parent, text, x, y, w, color=ACC):
        """分区标题：左侧竖色条 + 分区字号，建立清晰的信息层级。
        label 同步登记到 self.section_labels，供按状态显隐。"""
        bar = self._mk_panel(parent, x, y + 4, 3, 18, color)
        lb = self._mk_label(parent, text, x + 12, y, w - 12, 24, FG, FONT_H)
        if not hasattr(self, "section_labels"):
            self.section_labels = {}
        self.section_labels[text] = lb
        return bar

    def _build_top(self, top):
        # 品牌区：logo + 标题 + 副标题。
        # 副标题用 MUTED 而非 ACC —— 它是标语不是焦点，用强调色会跟主按钮抢注意力，
        # 三行同权重挤在一起显得杂乱（用户截图反馈过）。字距也收紧。
        self.brand_mark = self._mk_panel(top, 20, 17, 36, 36, BRAND2)
        self._round(self.brand_mark, 10)
        self.brand_mark.Paint += self._paint_brand
        self._mk_label(top, "PPT 工坊", 66, 11, 200, 28, FG, FONT_L)
        self._mk_label(top, "CREATE · ROUTE · RENDER", 67, 41, 240, 16, DIM, FONT_XS)

        # 标签导航：选中态只用「胶囊底色 + 强调色文字」这一个指示器。
        # 不再叠加下划线 —— 两个指示器同时出现反而显得杂乱。
        self.tabs = []
        for i, text in enumerate(["幻灯片", "大纲", "基因", "模板库", "文件"]):
            lb = self._mk_label(top, text, 300 + i * 80, 16, 76, 38, MUTED, FONT_B,
                                ContentAlignment.MiddleCenter)
            lb.Cursor = Cursors.Hand
            lb.BackColor = Color.Transparent
            self._round(lb, 8)
            lb.MouseEnter += lambda s, e: setattr(s, "ForeColor", FG)
            lb.MouseLeave += lambda s, e: setattr(
                s, "ForeColor", ACC if self.tabs.index(s) == self.tab else MUTED)
            lb.Click += lambda s, e, n=i: self._set_tab(n)
            self.tabs.append(lb)

        # 主题选择器：归入右侧操作组（它是全局设置，不该孤悬在中间留出大片空白）
        self.theme_lbl = self._mk_label(top, "主题", -1, -1, 40, 36, MUTED, FONT_SM,
                                        ContentAlignment.MiddleRight)
        self.theme_box = self._mk_dropdown(
            top, -1, -1, 108, 36, list(_theme.THEMES),
            list(_theme.THEMES).index(THEME_NAME))
        self.theme_box.SelectedIndexChanged += self._on_theme_change

        # 右侧操作（次要操作弱化，主操作强调）
        self._mk_button(top, "放映", -1, -1, 84, 36, self._on_present, PANEL2)
        self._mk_button(top, "保存为模版", -1, -1, 118, 36, self._on_save_template, PANEL2)
        self.btn_export = self._mk_button(top, "导出", -1, -1, 88, 36, self._on_export, ACC, primary=True)
        self.top_actions = [c for c in top.Controls if isinstance(c, Button)]
        top.Paint += self._paint_top_line

    def _relayout_top(self, w):
        """顶栏右侧整体靠右排布：主题选择器紧贴操作按钮组。

        所有坐标都是设计坐标，控件位置由 Scale 统一放大，
        不要再混用实际像素（否则缩放后会出现错位）。
        """
        xs = [w - 310, w - 224, w - 106]  # 放映 / 保存 / 导出
        for ctrl, x in zip(self.top_actions, xs):
            ctrl.Location = Point(x, 17)
        # 主题：标签在左、下拉在右，整体紧贴「放映」左侧，留 16px 呼吸间隙。
        # 下拉与按钮同高（36），标签用 MiddleRight 垂直居中，三者一条基线。
        combo_x = xs[0] - 16 - 108
        self.theme_box.Location = Point(combo_x, 17)
        self.theme_lbl.Location = Point(combo_x - 46, 17)

    def _on_theme_change(self, sender, e):
        """切换主题：热切换，不重启进程。

        早期用 Application.Restart() —— 它在 pythonnet 下直接抛
        NotSupportedException，主题根本切不动；后来改成自己拉新进程，
        但那会丢窗口位置和已填内容。现在走令牌重放，窗口状态全部保留。
        """
        try:
            name = str(sender.SelectedItem)
            if name == THEME_NAME:
                return
            if not self._apply_theme_live(name):
                self._log(f"主题切换失败：未知主题 {name}")
                return
            _theme.save_name(name, THEME_ROOT)
            self._log(f"主题已切换 → {name}")
        except Exception as ex:
            # 日志框宽度有限，只留异常类型与消息，不要整段堆栈（会被截断看不见重点）
            self._log(f"主题切换失败：{type(ex).__name__}: {str(ex)[:120]}")
            try:
                with open(os.path.join(OUT_DIR, "error.log"), "a", encoding="utf-8") as f:
                    f.write("主题切换失败\n" + traceback.format_exc() + "\n")
            except Exception:
                pass

    def _paint_top_line(self, sender, e):
        """顶栏底部强调线：按主题的 TOPLINE 风格决定形态。

        风格：glow 渐变发光 / line 等宽细线 / none 不画。
        颜色取自 ACC —— 早期这里写死了青色，换主题后顶栏线不跟着变，是「主题很单调」的成因之一。
        """
        try:
            style = _theme.texture(THEME_NAME, "TOPLINE", "line")
            if style == "none":
                return
            import System.Drawing.Drawing2D as d2d
            g = e.Graphics
            w = sender.ClientSize.Width
            h = sender.ClientSize.Height
            if style == "glow":
                rect = RectangleF(0, h - 2, w, 2)
                brush = d2d.LinearGradientBrush(rect, Color.FromArgb(170, ACC.R, ACC.G, ACC.B),
                                                Color.FromArgb(0, ACC.R, ACC.G, ACC.B), 0.0)
                g.FillRectangle(brush, rect)
            else:
                g.FillRectangle(SolidBrush(Color.FromArgb(110, ACC.R, ACC.G, ACC.B)),
                                RectangleF(0, h - 1, w, 1))
        except Exception:
            pass

    def _build_bottom(self, bottom):
        self._mk_label(bottom, "指令", 20, 20, 52, 26, MUTED, FONT_B)
        self.cmd_box = self._mk_text(bottom, 76, 13, 100, 40)
        self.cmd_box.Text = "例：换成对比表格的版式，并强调风险提示"
        self.btn_send = self._mk_button(bottom, "发送指令", -1, 13, 110, 40, self._on_command, ACC, primary=True)
        self.btn_stop = self._mk_button(bottom, "停止", -1, 13, 80, 40, self._on_stop, PANEL3)

    def _relayout_bottom(self, w):
        cmd_w = w - 76 - 110 - 80 - 46
        self.cmd_box.Size = Size(max(cmd_w, 300), 40)
        self.btn_send.Location = Point(w - 200, 13)
        self.btn_stop.Location = Point(w - 84, 13)

    def _paint_brand(self, sender, e):
        """品牌方块：对角线性渐变 + 圆角。

        早期是「上半 BRAND1、下半 BRAND2」两块硬拼，中间一道生硬的分界线，
        看着像没做完。改成真正的对角渐变后才像一枚 logo。
        """
        try:
            import System.Drawing.Drawing2D as d2d
            g = e.Graphics
            g.SmoothingMode = d2d.SmoothingMode.AntiAlias
            r = sender.ClientRectangle
            brush = d2d.LinearGradientBrush(
                RectangleF(0, 0, r.Width, r.Height), BRAND1, BRAND2, 45.0)
            g.FillRectangle(brush, r)
            # 字用白色实心，压在渐变上靠字重立住
            sf = StringFormat()
            sf.Alignment = StringAlignment.Center
            sf.LineAlignment = StringAlignment.Center
            g.DrawString("P", FONT_XL, SolidBrush(C("FFFFFF")),
                         RectangleF(0, 0, r.Width, r.Height), sf)
        except Exception:
            pass

    def _paint_left_bar(self, sender, e):
        """左栏与中央之间的一条分隔线。"""
        g = e.Graphics
        w = sender.ClientSize.Width
        g.DrawLine(Pen(LINE, 1), w - 1, 0, w - 1, sender.ClientSize.Height)

    def _build_left(self, left):
        w = left.ClientSize.Width
        h = left.ClientSize.Height
        pad = 18
        iw = w - pad * 2
        # 本栏所有卡片都是 PANEL2，落在卡片上的标签统一用卡片底色（见 _mk_label 说明）
        self._label_bg = PANEL2

        # —— 需求卡片（视图职责：输入需求 + 参考资料，本屏唯一主任务是"说清需求"）——
        # 需求由用户自己写；参考资料由系统按需求自动起草，用户可直接改。
        self._card(left, pad - 10, 10, iw + 20, 222, PANEL2, 14)
        self._section(left, "01 · 创作需求", pad, 24, iw, ACC)
        self.req_box = self._mk_text(left, pad, 52, iw, 64, True)
        self.req_box.Font = Font("Microsoft YaHei", 11)
        self.req_box.Text = "做一份关于民航运行控制数字化转型的分享，面向运行控制团队，用于内部培训"

        self._mk_label(left, "参考资料（可改）", pad, 120, iw - 224, 20, MUTED, FONT_SM)
        self._mk_button(left, "自动生成", pad + iw - 218, 116, 92, 26,
                        self._on_draft_ref, PANEL2)
        self._mk_button(left, "+ 添加素材", pad + iw - 120, 116, 120, 26,
                        self._on_add_material, PANEL2)
        self.src_box = self._mk_text(left, pad, 144, iw, 64, True)
        self.mat_label = self._mk_label(left, "", pad, 210, iw, 16, DIM, FONT_SM)

        # —— 参数卡片：三行布局（原来两行三列会把标签和下拉框挤出面板右缘）——
        #   第 1 行：页数 | 信息密度      第 2 行：模板（占满整行，模板名很长）
        #   第 3 行：动态氛围背景 | 时间轴
        self._card(left, pad - 10, 238, iw + 20, 200, PANEL2, 14)
        self._section(left, "02 · 生成参数", pad, 248, iw - 130, ACC)
        self._mk_label(left, "第三行 = 动态观感", pad + iw - 128, 250, 128, 20,
                       DIM, FONT_XS, ContentAlignment.MiddleRight)
        half = (iw - 10) // 2
        rx = pad + half + 10
        self._mk_label(left, "页数", pad, 276, half, 18, MUTED, FONT_SM)
        self._mk_label(left, "信息密度", rx, 276, half, 18, MUTED, FONT_SM)
        self._mk_label(left, "模板（%d 套）" % len(tpl.TEMPLATES), pad, 328, iw, 18, MUTED, FONT_SM)
        self._mk_label(left, "动态氛围背景", pad, 380, half, 18, MUTED, FONT_SM)
        self._mk_label(left, "时间轴", rx, 380, half, 18, MUTED, FONT_SM)

        self.pages_box = self._mk_dropdown(left, pad, 294, half, 28,
                                           ("5", "6", "8", "10", "12", "15", "20"), 2)
        self.density_box = self._mk_dropdown(left, rx, 294, half, 28,
                                             ("演讲型 · 少字", "阅读型 · 详实"), 0)
        self.tpl_ids = [""]
        tpl_names = ["自动识别"]
        for t in tpl.TEMPLATES:
            tpl_names.append(t["name"])
            self.tpl_ids.append(t["id"])
        self.style_box = self._mk_dropdown(left, pad, 346, iw, 28, tpl_names, 0)

        # 动态氛围：与 engine.AMBIENTS 同源，顺序即下拉顺序
        self.amb_ids = list(engine.AMBIENT_KEYS)
        self.amb_box = self._mk_dropdown(left, pad, 398, half, 28,
                                         [engine.AMBIENTS[k]["name"] for k in self.amb_ids], 0)
        self.tl_box = self._mk_dropdown(left, rx, 398, half, 28,
                                        ("手动翻页", "自动播放"), 0)

        # —— 能力编排卡片（两列网格）——
        self._card(left, pad - 10, 444, iw + 20, 160, PANEL2, 14)
        self._section(left, "03 · 能力编排 · 主渲染单选，辅助可叠加", pad, 454, iw, ACC)
        self.cap_area = Panel()
        self.cap_area.Location = Point(pad, 482)
        self.cap_area.Size = Size(iw, 114)
        self._bind(self.cap_area, "BackColor", PANEL2)
        left.Controls.Add(self.cap_area)
        self._fill_caps()

        # —— 操作区：主操作唯一（接受大纲并创作），其余为次级 ——
        self.btn_outline = self._mk_button(left, "生成大纲 →", pad, 612, iw // 2 - 5, 38,
                                           self._on_analyze, PANEL2)
        self.btn_create = self._mk_button(left, "接受大纲并创作", pad + iw // 2 + 5, 612,
                                          iw // 2 - 5, 38, self._on_create, ACC, primary=True)
        self.btn_import = self._mk_button(left, "导入 Word / PPT / 大纲（换模板）", pad, 656, iw, 32,
                                          self._on_import, PANEL2)

        po = adapters.probe_prompt_optimizer()
        self._label_bg = None          # 这一行在卡片之外，回到父面板底色
        self.po_label = self._mk_label(left, f"PromptOptimizer：{'已连接' if po['ok'] else '未找到'}",
                                       pad, 692, iw, 16, OK if po["ok"] else WARN, FONT_SM)

        # 日志吸底：贴左栏底部，与上方 po_label 保留 4px 呼吸间隙
        log_y = h - 54
        self.log_list = ListBox()
        self.log_list.Location = Point(pad, log_y)
        self.log_list.Size = Size(iw, 46)
        self._bind(self.log_list, "BackColor", INPUT)
        self._bind(self.log_list, "ForeColor", MUTED)
        self.log_list.Font = Font("Consolas", 9)
        self.log_list.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        left.Controls.Add(self.log_list)

        # 所有子控件就位后，统一把卡片沉底（WinForms Add 追加 = z 序更低，
        # 卡片必须最后 SendToBack 才不会盖住子控件）
        for card in getattr(self, "_cards", []):
            card.SendToBack()

    def _fill_caps(self):
        """9 个能力按两列网格排布，紧凑对齐。"""
        p = self.cap_area
        p.Controls.Clear()
        cw = p.ClientSize.Width
        col_w = (cw - 20) // 2
        for i, cap in enumerate(caps.CAPABILITIES):
            cb = CheckBox()
            cb.Text = cap["name"]
            cb.Font = FONT_SM
            self._bind(cb, "ForeColor", FG)
            self._bind(cb, "BackColor", PANEL2)
            cb.FlatStyle = FlatStyle.Flat
            cb.Location = Point(10 + (i % 2) * col_w, 2 + (i // 2) * 22)
            cb.Size = Size(col_w - 4, 22)
            cb.Checked = cap["id"] == "html_ppt"
            cb.CheckedChanged += lambda s, e, cid=cap["id"]: self._toggle_cap(cid, s.Checked)
            p.Controls.Add(cb)
            self.checks[cap["id"]] = cb

    # ---------- 动态观感参数（氛围背景 + 时间轴） ----------
    def _visual_params(self):
        """读左栏下拉 → 动态观感参数。非法索引一律回落，绝不让 UI 异常影响渲染。"""
        amb = "none"
        try:
            i = self.amb_box.SelectedIndex
            if 0 <= i < len(self.amb_ids):
                amb = self.amb_ids[i]
        except Exception:
            pass
        try:
            auto = 2.0 if self.tl_box.SelectedIndex == 1 else 0.0
        except Exception:
            auto = 0.0
        return amb, auto

    def _apply_visual_params(self, outline):
        """把动态观感参数写回大纲。氛围与时间轴只影响观感，不动任何正文文字。"""
        amb, auto = self._visual_params()
        outline["ambient"] = amb
        outline["autoplay"] = auto
        outline["timeline"] = True
        return outline

    def _sync_visual_from_outline(self):
        """基因或模板改动后，把大纲里的观感参数回填到下拉，保持界面与产物一致。"""
        try:
            amb = self.outline.get("ambient", "none")
            if amb in self.amb_ids:
                self.amb_box.SelectedIndex = self.amb_ids.index(amb)
            self.tl_box.SelectedIndex = 1 if (self.outline.get("autoplay") or 0) > 0 else 0
        except Exception:
            pass

    def _preview_rect(self, cw, ch):
        """在可用区域内计算 16:9 预览画布的最大尺寸与位置。
        无大纲时页面列表隐藏，画布居中占满；有大纲时给左侧缩略图列让位。"""
        has_deck = bool(self.outline and self.outline.get("slides"))
        left_col = 210 if has_deck else 36
        avail_w = cw - left_col - 40
        avail_h = ch - 110
        pw = avail_w
        ph = int(pw * 9 / 16)
        if ph > avail_h:
            ph = avail_h
            pw = int(ph * 16 / 9)
        px = left_col + (avail_w - pw) // 2
        py = 26
        return px, py, pw, ph

    def _build_center(self, center):
        self.center = center
        cw, ch = center.ClientSize.Width, center.ClientSize.Height

        # ① 幻灯片：缩略图列 + 16:9 画布 + 翻页
        slide = self._mk_panel(center, 0, 0, cw, ch, BG)
        self.slide_head_bar = self._section(slide, "页面", 16, 12, 180, ACC)
        self.slide_head_label = self.section_labels["页面"]
        self.page_list = ListBox()
        self.page_list.Location = Point(16, 42)
        self.page_list.Size = Size(184, ch - 130)
        self._bind(self.page_list, "BackColor", INPUT)
        self._bind(self.page_list, "ForeColor", FG)
        self.page_list.Font = FONT_SM
        self.page_list.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        self._style_page_list(self.page_list)
        self.page_list.SelectedIndexChanged += self._on_select_page
        slide.Controls.Add(self.page_list)

        px, py, pw, ph = self._preview_rect(cw, ch)
        self.preview = Panel()
        self.preview.Location = Point(px, py)
        self.preview.Size = Size(pw, ph)
        self._bind(self.preview, "BackColor", CANVAS)
        self.preview.Paint += self._on_paint
        self._round(self.preview, 12)
        slide.Controls.Add(self.preview)

        cy = py + ph + 14
        self.btn_prev = self._mk_button(slide, "← 上一页", px, cy, 100, 34, self._on_prev, PANEL3)
        self.btn_next = self._mk_button(slide, "下一页 →", px + 108, cy, 100, 34, self._on_next, PANEL3)
        self.page_no = self._mk_label(slide, "0 / 0", px + 220, cy + 5, 120, 26, MUTED, FONT_B)
        self._mk_label(slide, "双击「文件」中的产物可直接打开", px + 350, cy + 6, 320, 24, DIM, FONT_SM)

        # ② 大纲：左侧页列表 + 右侧编辑
        outline = self._mk_panel(center, 0, 0, cw, ch, BG)
        self._section(outline, "页面大纲", 16, 12, 130, ACC)
        self._mk_label(outline, "自动生成 · 选中页即可改", 152, 14, 150, 22,
                       DIM, FONT_XS, ContentAlignment.MiddleLeft)
        self.arc_label = self._mk_label(outline, "还没有大纲 · 左侧写需求 → 生成大纲",
                                        316 + 130, 14, max(200, cw - 316 - 146), 22,
                                        MUTED, FONT_XS, ContentAlignment.MiddleRight)
        self.outline_list = ListBox()
        self.outline_list.Location = Point(16, 42)
        self.outline_list.Size = Size(280, ch - 70)
        self._bind(self.outline_list, "BackColor", INPUT)
        self._bind(self.outline_list, "ForeColor", FG)
        self.outline_list.Font = FONT
        self.outline_list.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        self._style_page_list(self.outline_list)
        self.outline_list.SelectedIndexChanged += self._on_select_page
        outline.Controls.Add(self.outline_list)

        ex = 316
        ew = cw - ex - 20
        self._mk_label(outline, "页标题", ex, 16, 120)
        self.edit_title = self._mk_text(outline, ex, 42, ew, 36)
        self.edit_title.Font = FONT_B
        self._mk_label(outline, "内容（每行一条）", ex, 92, 220)
        self.edit_body = self._mk_text(outline, ex, 118, ew, max(200, ch - 330), True)
        self.btn_save_page = self._mk_button(outline, "保存本页", ex, 118 + max(200, ch - 330) + 12,
                                             120, 36, self._on_save_page, PANEL3)
        # 版面体检：确定性检测，不靠 LLM。放在「保存本页」旁边，因为它检查的正是整份大纲。
        self.btn_audit = self._mk_button(outline, "版面体检", ex + 132,
                                         118 + max(200, ch - 330) + 12,
                                         120, 36, self._on_audit, PANEL2)
        ry = 118 + max(200, ch - 330) + 62
        self._mk_label(outline, "改写指令（附反馈驳回）", ex, ry, 280)
        self.rewrite_box = self._mk_text(outline, ex, ry + 26, ew - 130, 36)
        self.rewrite_box.Text = "改成 5 页阅读型，强调风险提示"
        self.btn_rewrite = self._mk_button(outline, "执行改写", ex + ew - 118, ry + 26, 118, 36,
                                           self._on_rewrite, PANEL2)
        self.change_box = self._mk_label(outline, "", ex, ry + 72, ew, 26, OK, FONT_SM)

        # ③ 文件：产物列表 + 说明
        files = self._mk_panel(center, 0, 0, cw, ch, BG)
        self._section(files, "生成产物", 16, 12, cw - 32, ACC)
        self.result_list = ListBox()
        self.result_list.Location = Point(16, 42)
        self.result_list.Size = Size(cw - 32, 260)
        self._bind(self.result_list, "BackColor", INPUT)
        self._bind(self.result_list, "ForeColor", FG)
        self.result_list.Font = FONT
        self.result_list.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        self.result_list.DoubleClick += self._on_open_result
        files.Controls.Add(self.result_list)
        self._mk_button(files, "打开输出目录", 16, 314, 180, 38, self._on_open_dir, PANEL3)
        note = Label()
        note.Text = ("工作版 HTML：可改字换色、拖拽、画笔批注；_final.html：只读分享版。\n"
                     "PPTX：内置引擎生成，可在 PowerPoint 继续编辑。\n"
                     "宝玉 / PPT 大师 / Open Design：生成任务包或交接文本，需按说明在对应工具完成。")
        note.Location = Point(16, 372)
        note.Size = Size(cw - 32, 120)
        self._bind(note, "ForeColor", MUTED)
        note.Font = FONT_SM
        files.Controls.Add(note)

        # ④ 模板库：列表 + 色卡画布 + 详情 + 套用
        lib = self._mk_panel(center, 0, 0, cw, ch, BG)
        self._section(lib, f"要素匹配 · 模板库 {len(tpl.TEMPLATES)} 套（67 离线 / 17 AI 生图）",
                      16, 10, 620, ACC2)
        self._mk_button(lib, "按需求智能匹配要素", cw - 216, 8, 200, 34, self._on_match_recipe, ACC2)
        self.tpl_list = ListBox()
        self.tpl_list.Location = Point(16, 44)
        self.tpl_list.Size = Size(320, ch - 70)
        self._bind(self.tpl_list, "BackColor", INPUT)
        self._bind(self.tpl_list, "ForeColor", FG)
        self.tpl_list.Font = FONT_SM
        self.tpl_list.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        self.tpl_list.SelectedIndexChanged += self._on_select_template
        self.tpl_list.DoubleClick += self._on_select_template_double
        lib.Controls.Add(self.tpl_list)

        card_w = cw - 356
        self.tpl_card = Panel()
        self.tpl_card.Location = Point(352, 44)
        self.tpl_card.Size = Size(card_w, 320)
        self._bind(self.tpl_card, "BackColor", CANVAS)
        self.tpl_card.Paint += self._on_paint_template
        self._round(self.tpl_card, 12)
        lib.Controls.Add(self.tpl_card)
        self.tpl_detail = self._mk_text(lib, 352, 378, card_w, 84, True, True)
        self.tpl_detail.Font = FONT_SM
        self.tpl_detail_text = ""
        self._mk_button(lib, "套用模板并重新渲染", 352, 476, 220, 40, self._on_apply_template, ACC, primary=True)
        self._mk_label(lib, "双击模板名可直接套用 · 内容不变只换视觉",
                       588, 486, 380, 26, DIM, FONT_SM)
        self._fill_templates()

        # ⑤ 基因：需求 → 10 维设计基因 → 框架/动效/插入方式/结构/交互
        gene = self._mk_panel(center, 0, 0, cw, ch, BG)
        self._section(gene, "设计基因 · 从需求生成基因，再匹配整套要素（Pinterest 式）",
                      16, 10, cw - 32, ACC)
        self._mk_button(gene, "生成设计基因", cw - 216, 8, 200, 34, self._on_gen_dna, ACC)
        # 左：雷达画布
        self.gene_radar = Panel()
        self.gene_radar.Location = Point(16, 44)
        self.gene_radar.Size = Size(360, 360)
        self._bind(self.gene_radar, "BackColor", CANVAS)
        self.gene_radar.Paint += self._on_paint_gene
        self._round(self.gene_radar, 12)
        gene.Controls.Add(self.gene_radar)
        self.gene_lbl_radar = self._mk_label(gene, "十维基因雷达（0~1）", 16, 410, 360, 24, MUTED, FONT_SM,
                                             ContentAlignment.MiddleCenter)
        # 右：基因明细（可编辑值）+ 报告
        self.gene_list = ListBox()
        self.gene_list.Location = Point(392, 44)
        self.gene_list.Size = Size(300, 360)
        self._bind(self.gene_list, "BackColor", INPUT)
        self._bind(self.gene_list, "ForeColor", FG)
        self.gene_list.Font = FONT_SM
        self.gene_list.BorderStyle = getattr(
            __import__("System.Windows.Forms", fromlist=["BorderStyle"]).BorderStyle, "FixedSingle")
        self.gene_list.SelectedIndexChanged += self._on_select_gene
        gene.Controls.Add(self.gene_list)
        self.gene_lbl_level = self._mk_label(gene, "选中维度可微调：低 / 中 / 高", 392, 410, 300, 24, MUTED, FONT_SM)
        self.gene_level = self._mk_dropdown(gene, 392, 438, 180, 30, ("低", "中", "高"), 1)
        self._bind(self.gene_level, "BackColor", INPUT)
        self.gene_level.SelectedIndexChanged += self._on_gene_level
        self.btn_recalc = self._mk_button(gene, "按基因重算要素", 580, 438, 112, 30,
                                          self._on_recalc_gene, PANEL2)
        # 报告区（整套要素 + 依据 + 相似模板）
        self.gene_report = self._mk_text(gene, 712, 44, max(260, cw - 728), 424, True, True)
        self.gene_report.Font = FONT_SM
        self.gene_report.Text = ("点右上角「生成设计基因」开始。\n\n"
                                 "基因从需求与大自动提炼，10 个维度各有中文依据。\n"
                                 "随后自动匹配：模板 / 框架 / 动效 / 元素插入方式 / 结构 / 交互强度。\n\n"
                                 "科技感不只靠配色 —— 会落到动画与插入方式：\n"
                                 "  低 → 渐隐渐显 / 整体淡入\n"
                                 "  中 → 扫描线揭示 / 逐条上浮\n"
                                 "  高 → 故障闪现 / 打字机 / 全息浮现 / 数据流入场")
        # 基因维度权重提示（底部）
        self.gene_lbl_hint = self._mk_label(gene, "微调只改基因与视觉要素，不改动正文文字；点「按基因重算要素」即时更新。",
                                            16, 470, cw - 32, 24, DIM, FONT_SM)

        self.tab_panels = [slide, outline, gene, lib, files]
        self._set_tab(0)

    def _relayout_center(self):
        """窗口尺寸变化时重排中央面板。
        关键：统一用设计坐标（cw=1200/ch=764）计算布局，再乘当前缩放比换算成实际像素。
        绝不能把实际像素宽度与设计差值混算（会导致最大化下控件溢出被裁）。"""
        if not hasattr(self, 'preview'):
            return
        sx, sy = self._applied_sx, self._applied_sy
        X, Y = (lambda v: int(v * sx)), (lambda v: int(v * sy))
        cw, ch = self.DW - self.LEFT, self.DH - self.TOP - self.BOT  # 设计值 1200 x 764

        # 幻灯片：空态隐藏标题列与翻页行，画布垂直居中；内容态左列 + 画布
        has_deck = bool(self.outline and self.outline.get("slides"))
        self.page_list.Visible = has_deck
        self.slide_head_bar.Visible = has_deck
        self.slide_head_label.Visible = has_deck
        for c in (self.btn_prev, self.btn_next, self.page_no):
            c.Visible = has_deck
        self.page_list.Size = Size(X(184), Y(ch - 130))
        px, py, pw, ph = self._preview_rect(cw, ch)
        if not has_deck:
            py = max(20, (ch - ph) // 2)
        self.preview.Location = Point(X(px), Y(py))
        self.preview.Size = Size(X(pw), Y(ph))
        cy = py + ph + 14
        self.btn_prev.Location = Point(X(px), Y(cy))
        self.btn_next.Location = Point(X(px + 108), Y(cy))
        self.page_no.Location = Point(X(px + 220), Y(cy + 5))
        self.preview.Refresh()

        # 大纲：左列表 + 右编辑（标题/内容/保存/改写）
        ew = cw - 316 - 20
        ebh = max(200, ch - 330)
        ry = 118 + ebh + 62
        self.outline_list.Size = Size(X(280), Y(ch - 70))
        self.edit_title.Size = Size(X(ew), Y(36))
        self.edit_body.Size = Size(X(ew), Y(ebh))
        self.btn_save_page.Location = Point(X(316), Y(118 + ebh + 12))
        self.rewrite_box.Size = Size(X(ew - 130), Y(36))
        self.btn_rewrite.Location = Point(X(316 + ew - 118), Y(ry + 26))
        self.change_box.Size = Size(X(ew), Y(26))

        # 文件
        self.result_list.Size = Size(X(cw - 32), Y(260))

        # 模板库
        self.tpl_list.Size = Size(X(320), Y(ch - 70))
        self.tpl_card.Location = Point(X(352), Y(44))
        self.tpl_card.Size = Size(X(cw - 372), Y(320))
        self.tpl_detail.Location = Point(X(352), Y(372))
        self.tpl_detail.Size = Size(X(cw - 372), Y(84))

        # 基因：三列（雷达 / 列表+档位 / 报告）
        self.gene_radar.Location = Point(X(16), Y(44))
        self.gene_radar.Size = Size(X(360), Y(360))
        self.gene_lbl_radar.Location = Point(X(16), Y(410))
        self.gene_lbl_radar.Size = Size(X(360), Y(24))
        self.gene_list.Location = Point(X(392), Y(44))
        self.gene_list.Size = Size(X(300), Y(360))
        self.gene_lbl_level.Location = Point(X(392), Y(410))
        self.gene_level.Location = Point(X(392), Y(438))
        self.btn_recalc.Location = Point(X(580), Y(438))
        self.gene_report.Location = Point(X(712), Y(44))
        self.gene_report.Size = Size(X(max(260, cw - 728)), Y(424))
        self.gene_lbl_hint.Location = Point(X(16), Y(470))
        self.gene_lbl_hint.Size = Size(X(cw - 32), Y(24))

    # ---------- 交互 ----------
    def _toggle_cap(self, cid, checked):
        if checked and cid not in caps.AUXILIARY:
            for k, cb in self.checks.items():
                if k != cid and k not in caps.AUXILIARY and cb.Checked:
                    cb.Checked = False

    def _set_tab(self, n):
        self.tab = max(0, min(4, n))
        for i, p in enumerate(self.tab_panels):
            p.Visible = i == self.tab
        self._refresh_tabs()
        if self.tab == 0 and self.preview:
            self.preview.Refresh()
        if self.tab == 2 and self.tpl_card:
            self.tpl_card.Refresh()

    # ---------- 模板库 ----------
    def _on_match_recipe(self, sender, e):
        """按需求与内容特征匹配一整套要素（模板/版式/图表/密度/字体/转场/素材）。"""
        import recipe
        if not self.outline:
            MessageBox.Show("请先生成或导入大纲；也可先填写左侧需求后点「生成大纲」")
            return
        try:
            self._sync_edit_to_outline()
            hint = self.req_box.Text or ""
            prefer = ""
            idx = self.style_box.SelectedIndex
            if idx > 0 and idx < len(self.tpl_ids):
                prefer = self.tpl_ids[idx]
            r = recipe.recommend(self.outline, hint, prefer)
            self._current_recipe = r
            self.tpl_detail.Text = recipe.format_report(r)
            self.tpl_detail_text = self.tpl_detail.Text
            self._log("=" * 40)
            self._log("要素匹配：" + r["profile"]["scene"] + " · " + str(r["profile"]["pages"]) + " 页")
            for k, v in r["elements"]:
                self._log(f"  {k}：{v}")
            # 高亮推荐模板：同步左侧下拉与模板库列表，预览随之更新
            tid = r["template"]["id"]
            if tid in self.tpl_ids:
                self.style_box.SelectedIndex = self.tpl_ids.index(tid)
            for i, row in enumerate(self._tpl_rows):
                if row and row["id"] == tid:
                    self.tpl_list.SelectedIndex = i
                    break
            self._log("已按推荐模板套用，点「套用模板并重新渲染」生成成品")
        except Exception:
            self._log(traceback.format_exc()[-400:])

    def _fill_templates(self):
        self.tpl_list.Items.Clear()
        self._tpl_rows = []
        for cat in tpl.CATEGORIES:
            items = [t for t in tpl.TEMPLATES if t["category"] == cat]
            if not items:
                continue
            self.tpl_list.Items.Add(f"【{cat}】{len(items)} 套")
            self._tpl_rows.append(None)
            for t in items:
                cap = t.get("capability", "workbench")
                flag = "" if cap == "workbench" else " ·需AI生图"
                self.tpl_list.Items.Add(f"  {t['name']}{flag}")
                self._tpl_rows.append(t)
        if self.tpl_list.Items.Count:
            self.tpl_list.SelectedIndex = 1 if self._tpl_rows[1] else 0

    def _current_template(self):
        idx = self.tpl_list.SelectedIndex
        if idx < 0 or idx >= len(self._tpl_rows):
            return None
        return self._tpl_rows[idx]

    def _on_select_template(self, sender, e):
        t = self._current_template()
        if not t:
            return
        meta = tpl.TRANSITION_NAMES.get(t.get("transition", "fade"), t.get("transition", "fade"))
        cap = t.get("capability", "workbench")
        self.tpl_detail_text = (f"{t['name']} · {t['category']} · 转场：{meta}\n"
                                f"场景：{t['scene']}\n"
                                f"能力：{'离线可渲染 HTML+PPTX' if cap == 'workbench' else '需 ARK_API_KEY 联网生图，软件只出任务包'}\n"
                                f"来源：{t['source']}")
        self.tpl_detail.Text = self.tpl_detail_text
        self.tpl_card.Refresh()

    def _on_paint_template(self, sender, e):
        g = e.Graphics
        r = self.tpl_card.ClientRectangle
        g.Clear(CANVAS)
        t = self._current_template()
        if not t:
            self._txt(g, "选择左侧模板查看配色", FONT_B, SolidBrush(MUTED), 0, r.Height / 2 - 20, r.Width, 40)
            return
        W, H = r.Width, r.Height
        # 顶部色带：背景 / 卡片 / 强调 / 文本
        bands = [("bg", t["bg"]), ("card", t["card"]), ("acc", t["acc"]), ("fg", t["fg"])]
        bw = W // 4
        for i, (_, col) in enumerate(bands):
            brush = SolidBrush(s_color(col, C("333333")))
            g.FillRectangle(brush, i * bw, 0, bw, 70)
        # 模拟一页幻灯片
        x, y, w, h = 24, 92, W - 48, H - 116
        g.FillRectangle(SolidBrush(s_color(t["bg"], C("101827"))), x, y, w, h)
        g.DrawRectangle(Pen(s_color(t["bd"], C("444444")), 1), x, y, w, h)
        self._txt(g, t["name"], FONT_T, SolidBrush(s_color(t["fg"], Color.White)),
                  x + 40, y + 40, w - 80, 70)
        g.FillRectangle(SolidBrush(s_color(t["acc"], C("22D3EE"))), x + 40, y + 120, 150, 8)
        self._txt(g, t["scene"], FONT_B, SolidBrush(s_color(t["mut"], Color.Gray)),
                  x + 40, y + 150, w - 80, 60)
        self._txt(g, "一页一观点 · 大留白 · 统一字体", FONT_SM,
                  SolidBrush(s_color(t["mut"], Color.Gray)), x + 40, y + 220, w - 80, 30)

    def _apply_template(self, t):
        """套用模板：只改 style/transition，内容一字不动。"""
        if not self.outline:
            MessageBox.Show("请先生成或导入大纲")
            return False
        cap = t.get("capability", "workbench")
        if cap != "workbench":
            if MessageBox.Show(
                    f"「{t['name']}」需要联网 + ARK_API_KEY 生图，软件只能生成任务包。\n"
                    "是否仍要生成任务包？", "需外部工具",
                    MessageBoxButtons.YesNo) == DialogResult.No:
                return False
        import recipe
        rec = getattr(self, "_current_recipe", None)
        if rec and rec["template"]["id"] == t["id"]:
            self.outline = recipe.apply(self.outline, rec)
            self._log("已应用要素匹配方案（版式/图表/密度/转场/素材策略）")
        else:
            self.outline = dict(self.outline)
            self.outline["style"] = t["id"]
            self.outline["transition"] = t.get("transition", "fade")
            self.outline["keynote"] = t["id"].startswith("keynote")
        # 同步左侧下拉
        if t["id"] in self.tpl_ids:
            self.style_box.SelectedIndex = self.tpl_ids.index(t["id"])
        self.last_result = None
        self._log(f"套用模板：{t['name']}（{t['id']}）· 转场 {t.get('transition','fade')}")
        if cap != "workbench":
            self._do_create(self.outline, ["baoyu"])
        else:
            self._do_create(self.outline, ["workbench"])
        return True

    def _on_apply_template(self, sender, e):
        t = self._current_template()
        if not t:
            MessageBox.Show("请先在左侧选择一个模板")
            return
        if self._apply_template(t):
            self._set_tab(0)

    def _on_select_template_double(self, sender, e):
        self._on_apply_template(sender, e)

    def _log(self, msg):
        self.log_q.put(str(msg)) if hasattr(self, "log_q") else None

    def _poll(self, sender, e):
        if not hasattr(self, "log_q"):
            return
        n = 0
        while n < 40:
            try:
                msg = self.log_q.get_nowait()
            except queue.Empty:
                break
            self.log_list.Items.Add(msg)
            if self.log_list.Items.Count > 300:
                self.log_list.Items.RemoveAt(0)
            self.log_list.SelectedIndex = self.log_list.Items.Count - 1
            n += 1
        m = 0
        while m < 20:
            try:
                kind, payload = self.q.get_nowait()
            except queue.Empty:
                break
            if kind == "outline":
                self.outline = self._apply_visual_params(payload)
                self._fill_outline()
                self._set_tab(1)
                self._log("大纲已生成 · 请在「大纲」标签校对后点「接受大纲并创作」")
            elif kind == "done":
                self.last_result = payload
                self._fill_results(payload)
                self._set_tab(0)
                self._log("幻灯片已就绪 · 可用左右箭头翻页，或从顶栏导出")
            m += 1

    def _selected_caps(self):
        return [k for k, v in self.checks.items() if v.Checked]

    def _current_brief(self):
        hint = {}
        idx = self.style_box.SelectedIndex
        if idx > 0 and idx < len(self.tpl_ids):
            tid = self.tpl_ids[idx]
            t = tpl.BY_ID.get(tid)
            hint["style_hint"] = t["name"] if t else tid
            hint["template_id"] = tid
        if self.density_box.SelectedIndex == 1:
            hint["density"] = "high"
        try:
            hint["pages"] = int(self.pages_box.SelectedItem or 8)
        except Exception:
            pass
        return studio.analyze_brief(self.req_box.Text or "", self.src_box.Text or "", hint)

    # ---------- 设计基因 ----------
    def _on_gen_dna(self, sender, e):
        """从当前需求 + 大纲生成 10 维基因，并匹配整套要素。"""
        import dna
        text = (self.req_box.Text or "") + " " + (self.src_box.Text or "")[:400]
        # 带上用户在下拉里选的模板作为强先验
        prefer = ""
        idx = self.style_box.SelectedIndex
        if idx > 0 and idx < len(self.tpl_ids):
            prefer = self.tpl_ids[idx]
        try:
            self._genome = dna.build_genome(text, self.outline, prefer_style=prefer)
            self._composed = dna.compose(self._genome)
            self._matches = dna.match_templates(self._genome, top=5)
            # 填充基因列表
            self.gene_list.Items.Clear()
            self._gene_keys = []
            for spec in dna.GENE_SPECS:
                k = spec["key"]
                self._gene_keys.append(k)
                self.gene_list.Items.Add(
                    f"{spec['name']}：{self._genome['levels'][k]} ({self._genome['values'][k]:.2f})")
            if self.gene_list.Items.Count:
                self.gene_list.SelectedIndex = 0
            self.gene_report.Text = dna.format_report(self._genome, self._composed, self._matches)
            self.gene_radar.Refresh()
            self._log("设计基因已生成 · 10 维 + 框架/动效/氛围/插入方式/结构/交互")
            self._log(f"  科技感 {self._genome['levels']['techfeel']} → "
                      f"转场 {dna.tpl.TRANSITION_NAMES.get(self._composed['transition'], self._composed['transition'])} · "
                      f"插入 {dna.INSERT_MODES[self._composed['insertion']]['name']}")
            self._log(f"  动态氛围 {dna.AMBIENT_MODES[self._composed['ambient']]['name']} · "
                      f"{'自动播放' if self._composed['autoplay'] else '手动翻页'}")
            # 基因算出的观感同步到左栏下拉，用户可继续手改
            if self.outline:
                self.outline = dna.apply_genome(self.outline, self._composed)
                self._sync_visual_from_outline()
                self._fill_outline()
        except Exception as ex:
            self._log("基因生成失败：" + str(ex)[:200])

    def _on_select_gene(self, sender, e):
        """选中维度时，下拉同步到该维度当前档位。"""
        if not hasattr(self, "_genome") or not hasattr(self, "_gene_keys"):
            return
        i = self.gene_list.SelectedIndex
        if i < 0 or i >= len(self._gene_keys):
            return
        k = self._gene_keys[i]
        v = self._genome["values"][k]
        self.gene_level.SelectedIndex = 0 if v < 0.34 else (2 if v > 0.66 else 1)

    def _on_gene_level(self, sender, e):
        """微调选中基因维度：低/中/高 → 0.15/0.5/0.85。"""
        import dna
        if not hasattr(self, "_genome") or not hasattr(self, "_gene_keys"):
            return
        i = self.gene_list.SelectedIndex
        if i < 0 or i >= len(self._gene_keys):
            return
        k = self._gene_keys[i]
        self._genome["values"][k] = [0.15, 0.5, 0.85][self.gene_level.SelectedIndex]
        self._genome["levels"][k] = dna.GENE_BY_KEY[k]["lo"] if self.gene_level.SelectedIndex == 0 \
            else (dna.GENE_BY_KEY[k]["hi"] if self.gene_level.SelectedIndex == 2 else dna.GENE_BY_KEY[k]["mid"])
        self._genome["reasons"][k] += f"；手动微调为{self._genome['levels'][k]}"
        self.gene_list.Items[i] = (f"{dna.GENE_BY_KEY[k]['name']}：{self._genome['levels'][k]} "
                                   f"({self._genome['values'][k]:.2f})")
        self.gene_radar.Refresh()

    def _on_recalc_gene(self, sender, e):
        """按当前基因重算要素与模板匹配。"""
        import dna
        if not hasattr(self, "_genome"):
            self._on_gen_dna(sender, e)
            return
        self._composed = dna.compose(self._genome)
        self._matches = dna.match_templates(self._genome, top=5)
        self.gene_report.Text = dna.format_report(self._genome, self._composed, self._matches)
        t = self._composed.get("template")
        if t and t["id"] in self.tpl_ids:
            self.style_box.SelectedIndex = self.tpl_ids.index(t["id"])
        self.gene_radar.Refresh()
        self._log("已按基因重算 · " + f"转场 {self._composed['transition']} / 插入 {self._composed['insertion']}"
                  f" / 氛围 {self._composed['ambient']}")
        if self.outline:
            self.outline = dna.apply_genome(self.outline, self._composed)
            self._sync_visual_from_outline()
            self._fill_outline()

    def _on_paint_gene(self, sender, e):
        """十维基因雷达图（GDI+，全中文标注）。"""
        import dna
        g = e.Graphics
        r = sender.ClientRectangle
        g.Clear(CANVAS)
        if not hasattr(self, "_genome"):
            self._txt(g, "点「生成设计基因」查看雷达", FONT_B, SolidBrush(MUTED),
                      r.Width / 2 - 130, r.Height / 2 - 16, 260, 32)
            return
        vals = self._genome["values"]
        cx, cy = r.Width / 2, r.Height / 2 + 6
        rad = min(r.Width, r.Height) / 2 - 58
        n = len(dna.GENE_SPECS)
        # 背景同心多边形（0.25/0.5/0.75/1.0）
        for ring in (0.25, 0.5, 0.75, 1.0):
            pts = []
            for i in range(n):
                ang = -math.pi / 2 + 2 * math.pi * i / n
                pts.append(PointF(float(cx + math.cos(ang) * rad * ring),
                                  float(cy + math.sin(ang) * rad * ring)))
            try:
                g.DrawPolygon(Pen(GRIDL1, 1), pts)
            except Exception:
                pass
        # 轴线 + 中文标签
        for i, spec in enumerate(dna.GENE_SPECS):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            ex, ey = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
            try:
                g.DrawLine(Pen(GRIDL2, 1), float(cx), float(cy), float(ex), float(ey))
            except Exception:
                pass
            lx, ly = cx + math.cos(ang) * (rad + 26), cy + math.sin(ang) * (rad + 22)
            self._txt(g, spec["name"], FONT_SM, SolidBrush(MUTED),
                      lx - 34, ly - 10, 68, 20)
        # 基因多边形
        pts = []
        for i, spec in enumerate(dna.GENE_SPECS):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            v = vals.get(spec["key"], 0.5)
            pts.append(PointF(float(cx + math.cos(ang) * rad * v),
                              float(cy + math.sin(ang) * rad * v)))
        try:
            brush = SolidBrush(Color.FromArgb(46, 34, 211, 238))
            g.FillPolygon(brush, pts)
            g.DrawPolygon(Pen(ACC, 2), pts)
        except Exception:
            pass
        for p in pts:
            g.FillEllipse(SolidBrush(ACC), p.X - 3, p.Y - 3, 6, 6)

    def _set_text(self, tb, s):
        """给多行 TextBox 赋值。

        WinForms 的 TextBox 只把 \\r\\n 当换行，单独的 \\n 会被吞掉，
        整份参考资料会挤成一行（实测过）。这里统一归一化。
        """
        try:
            tb.Text = (s or "").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
        except Exception:
            pass

    def _on_draft_ref(self, sender, e):
        """按当前需求自动起草参考资料，写进可编辑文本框。

        已有内容不会被覆盖：用户自己写的部分会追加到「我补充的内容」下。
        """
        brief = (self.req_box.Text or "").strip()
        if not brief:
            MessageBox.Show("请先在「创作需求」里写一句话，说明要做什么、给谁看")
            return
        try:
            cur = (self.src_box.Text or "").strip()
            # 已经是自动稿时重新起草：丢掉旧稿，只保留用户手写部分
            if cur.startswith("# 参考资料（自动生成"):
                tail = cur.split("## 我补充的内容", 1)
                cur = tail[1].strip() if len(tail) > 1 else ""
            self._set_text(self.src_box, studio.draft_reference(brief, cur))
            self.src_box.SelectionStart = 0
            self.src_box.ScrollToCaret()
            self._log("参考资料已自动生成 · 可直接在框内修改")
        except Exception:
            self._log("参考资料生成失败：" + traceback.format_exc()[-300:])

    def _on_analyze(self, sender, e):
        # 生成大纲：与创作共用流水线前半段，但只推 outline，不渲染。
        # 参考资料为空时先自动起草一份（用户随后可在框内改，再点一次重新生成）。
        if not (self.src_box.Text or "").strip():
            try:
                self._set_text(self.src_box, studio.draft_reference(self.req_box.Text or ""))
                self._log("参考资料为空 · 已自动起草一份，可修改后重新生成大纲")
            except Exception:
                pass
        brief = self._current_brief()
        selected = self._selected_caps()
        self._log("=" * 40)
        self._log("生成大纲 · " + brief.topic)
        threading.Thread(target=self._do_outline,
                         args=(brief, selected), daemon=True).start()

    def _do_outline(self, brief, selected):
        try:
            b = brief
            r = caps.route(b.to_dict(), selected)
            main = [x for x in (r["primary"] or selected) if x not in caps.AUXILIARY] or ["html_ppt"]
            self._log("① 能力路由：" + " + ".join(main + r["aux"]))
            o = studio.build_outline(b, main[0])
            o = self._inject_material_slides(o)
            tid = (b.extra or {}).get("template_id")
            if tid and tid in tpl.BY_ID:
                o["style"] = tid
                t = tpl.BY_ID[tid]
                o["transition"] = t.get("transition", "fade")
                o["keynote"] = tid.startswith("keynote")
            self.q.put(("outline", o))
            self._log(f"② 叙事大纲：{len(o['slides'])} 页，风格 {o['style']}")
        except Exception:
            msg = traceback.format_exc()[-600:]
            self._log(msg)
            try:
                with open(os.path.join(OUT_DIR, "error.log"), "a", encoding="utf-8") as f:
                    f.write(msg + "\n")
            except Exception:
                pass

    def _on_import(self, sender, e):
        dlg = OpenFileDialog()
        dlg.Filter = ("PPT/大纲/Word|*.pptx;*.docx;*.json;*.md;*.txt"
                      "|Word 文档|*.docx"
                      "|PowerPoint|*.pptx"
                      "|大纲 JSON|*.json"
                      "|Markdown/文本|*.md;*.txt")
        dlg.Title = "导入 Word / PPT / 大纲（导入后选模板套用）"
        if dlg.ShowDialog() != DialogResult.OK:
            return
        path = dlg.FileName
        try:
            outline = self._load_deck(path)
            if not outline or not outline.get("slides"):
                MessageBox.Show("未能从文件提取到内容")
                return
            self.outline = outline
            self.last_result = None
            self._fill_outline()
            self._set_tab(2)
            self._log(f"已导入：{os.path.basename(path)} · {len(outline['slides'])} 页")
            self._log("请在「模板库」选一套模板，双击套用后重新渲染")
        except Exception:
            msg = traceback.format_exc()[-400:]
            self._log("导入失败：" + msg)
            MessageBox.Show("导入失败：" + msg[:200])

    IMG_EXT = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
    DOC_EXT = (".md", ".txt", ".docx", ".pdf", ".pptx")

    def _on_add_material(self, sender, e):
        """添加素材：文档提取文字进素材框，图片登记为素材页。"""
        dlg = OpenFileDialog()
        dlg.Multiselect = True
        dlg.Filter = ("素材文件|*.md;*.txt;*.docx;*.pdf;*.pptx;*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"
                      "|文档|*.md;*.txt;*.docx;*.pdf;*.pptx"
                      "|图片|*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp")
        dlg.Title = "添加素材（文件或图片）"
        if dlg.ShowDialog() != DialogResult.OK:
            return
        ok_docs = ok_imgs = 0
        for path in dlg.FileNames:
            low = path.lower()
            if low.endswith(self.IMG_EXT):
                if os.path.exists(path) and all(m["path"] != path for m in self.materials):
                    self.materials.append({"path": path, "name": os.path.basename(path)})
                    ok_imgs += 1
                continue
            text = self._extract_text(path)
            if text:
                cur = self.src_box.Text or ""
                self._set_text(self.src_box,
                               (cur + ("\n\n" if cur else "") + text[:12000]).strip())
                ok_docs += 1
        self._refresh_mat_label()
        if ok_docs:
            self._log(f"素材文档 {ok_docs} 个：文字已提取进素材框")
        if ok_imgs:
            self._log(f"素材图片 {ok_imgs} 张：生成大纲时将自动插入素材页")
        if not ok_docs and not ok_imgs:
            self._log("素材：没有可识别的文件（支持 md/txt/docx/pdf/pptx 与常见图片）")

    def _refresh_mat_label(self):
        n = len(self.materials)
        if not n:
            self.mat_label.Text = ""
            return
        names = "、".join(m["name"] for m in self.materials[:3])
        more = f" 等{n}张" if n > 3 else ""
        self.mat_label.Text = f"🖼 图片素材{n}张：{names}{more}（生成大纲时自动插入素材页）"

    def _extract_text(self, path):
        """从文档提取纯文本；失败返回空串。"""
        low = path.lower()
        try:
            if low.endswith((".md", ".txt")):
                with open(path, encoding="utf-8", errors="replace") as f:
                    return f.read().strip()
            if low.endswith(".docx"):
                # 复用大纲解析器的结构化读取：标题层级、列表、表格都保留成行
                return "\n".join(b["text"] for b in studio.docx_blocks(path)).strip()
            if low.endswith(".pdf"):
                from pypdf import PdfReader
                rd = PdfReader(path)
                return "\n".join((pg.extract_text() or "") for pg in rd.pages).strip()
            if low.endswith(".pptx"):
                from pptx import Presentation
                prs = Presentation(path)
                out = []
                for slide in prs.slides:
                    for shape in slide.shapes:
                        if shape.has_text_frame:
                            txt = shape.text_frame.text.strip()
                            if txt:
                                out.append(txt)
                return "\n".join(out).strip()
        except Exception:
            self._log(f"读取失败 {os.path.basename(path)}：{traceback.format_exc(limit=1)[-160:]}")
        return ""

    def _inject_material_slides(self, outline):
        """把图片素材作为素材页插到大纲里（结尾页之前）。已有则跳过。"""
        if not self.materials or not outline or not outline.get("slides"):
            return outline
        existing = {s.get("image") for s in outline["slides"] if s.get("type") == "image"}
        news = [{"type": "image", "title": m["name"], "image": m["path"],
                 "caption": f"素材 · {os.path.splitext(m['name'])[0]}"}
                for m in self.materials if m["path"] not in existing]
        if not news:
            return outline
        slides = outline["slides"]
        pos = len(slides)
        for i in range(len(slides) - 1, -1, -1):
            if slides[i].get("type") == "closing":
                pos = i
                break
        outline["slides"] = slides[:pos] + news + slides[pos:]
        return outline

    def _load_deck(self, path: str) -> dict:
        """从 pptx / json / md / txt 读取为统一大纲，不改动原始内容文字。"""
        low = path.lower()
        if low.endswith(".json"):
            with open(path, encoding="utf-8") as f:
                return engine.normalize(json.load(f))
        if low.endswith((".md", ".txt")):
            with open(path, encoding="utf-8", errors="replace") as f:
                return studio.outline_from_markdown(f.read())
        if low.endswith(".docx"):
            # Word 按标题样式/大纲级别还原结构，比纯文本更贴近作者意图
            return studio.outline_from_docx(path)
        if low.endswith(".doc"):
            raise ValueError("暂不支持旧版 .doc，请在 Word 里另存为 .docx 后再导入")
        if low.endswith(".pptx"):
            from pptx import Presentation
            prs = Presentation(path)
            slides = []
            for i, s in enumerate(prs.slides):
                texts = []
                for shp in s.shapes:
                    if shp.has_text_frame:
                        t = shp.text_frame.text.strip()
                        if t:
                            texts.append(t)
                if not texts:
                    continue
                if i == 0:
                    slides.append({"type": "cover", "title": texts[0], "subtitle": texts[1] if len(texts) > 1 else ""})
                elif i == len(prs.slides) - 1:
                    slides.append({"type": "closing", "title": texts[0], "bullets": texts[1:4]})
                else:
                    slides.append({"type": "content", "title": texts[0], "bullets": texts[1:7]})
            if not slides:
                raise ValueError("PPT 中没有可提取的文本")
            return engine.normalize({
                "title": slides[0].get("title", "导入的演示"),
                "subtitle": slides[0].get("subtitle", ""),
                "style": "tech_deepblue",
                "slides": slides,
                "_meta": {"imported_from": path},
            })
        raise ValueError("不支持的文件类型：" + path)

    def _on_create(self, sender, e):
        if not self.outline:
            MessageBox.Show("请先点「生成大纲」并校对")
            return
        # 保存当前编辑再创作
        self._sync_edit_to_outline()
        self._apply_visual_params(self.outline)
        self._log("=" * 40)
        self._log("接受大纲 → 开始创作流水线")
        amb, auto = self._visual_params()
        self._log(f"动态观感：{engine.AMBIENTS[amb]['name']} · "
                  f"{'自动播放' if auto else '手动翻页'}")
        threading.Thread(target=self._do_create,
                         args=(self.outline, self._selected_caps()), daemon=True).start()

    def _do_create(self, outline, selected):
        try:
            o = self._inject_material_slides(dict(outline))
            r = caps.route({"topic": o.get("title", ""), "style_hint": o.get("style", "")}, selected)
            main = [x for x in (r["primary"] or selected) if x not in caps.AUXILIARY] or ["html_ppt"]
            self._log("③ 能力路由：" + " + ".join(main + r["aux"]))
            results = []
            for cap_id in main:
                self._log(f"④ 调用：{caps.BY_ID[cap_id]['name']} · {caps.BY_ID[cap_id]['outputs'][0]}")
                res = studio.render(o, cap_id, OUT_DIR)
                results.append((cap_id, res))
                for line in res.get("logs", [])[:6]:
                    self._log("   " + line)
                self._log(f"   {'成功' if res['ok'] else '失败'}：{len(res.get('files', []))} 个文件")
            for aux in [x for x in selected if x in caps.AUXILIARY]:
                if aux == "prompt_optimizer":
                    p = adapters.probe_prompt_optimizer()
                    self._log("⑤ PromptOptimizer：" + p["logs"][0])
                elif aux == "huashu":
                    res = studio.render(o, "huashu", OUT_DIR)
                    results.append((aux, res))
            self.q.put(("done", results))
        except Exception:
            msg = traceback.format_exc()[-600:]
            self._log(msg)
            try:
                with open(os.path.join(OUT_DIR, "error.log"), "a", encoding="utf-8") as f:
                    f.write(msg + "\n")
            except Exception:
                pass

    def _fill_outline(self):
        self.page_list.Items.Clear()
        self.outline_list.Items.Clear()
        if not self.outline:
            self._update_arc_label()
            return
        for i, s in enumerate(self.outline.get("slides", []), 1):
            icon = "🖼 " if s.get("type") == "image" else ""
            line = f"{i:02d} · {s.get('type','content')} · {icon}{s.get('title','')}"
            self.page_list.Items.Add(line)
            self.outline_list.Items.Add(line)
        if self.page_list.Items.Count:
            self.page_list.SelectedIndex = 0
        self._update_arc_label()
        # 大纲就绪 → 幻灯片页从空态切到内容态（窄列/翻页行重新显示并让位画布）
        try:
            self._relayout_center()
        except Exception:
            pass

    def _update_arc_label(self):
        """把大纲的叙事结构一句话讲清：封面 / 定调 / 主体 / 收尾各几页。"""
        lb = getattr(self, "arc_label", None)
        if lb is None:
            return
        slides = (self.outline or {}).get("slides") or []
        if not slides:
            lb.Text = "还没有大纲 · 左侧写需求 → 生成大纲"
            return
        n = len(slides)
        cover = sum(1 for s in slides if s.get("type") == "cover")
        closing = sum(1 for s in slides if s.get("type") == "closing")
        img = sum(1 for s in slides if s.get("type") == "image")
        body = n - cover - closing
        parts = [f"共 {n} 页", f"封面 {cover}", f"主体 {body}", f"收尾 {closing}"]
        if img:
            parts.append(f"图片 {img}")
        lb.Text = "　·　".join(parts)

    def _current_index(self):
        idx = -1
        if self.tab == 1 and self.outline_list.SelectedIndex >= 0:
            idx = self.outline_list.SelectedIndex
        elif self.page_list.SelectedIndex >= 0:
            idx = self.page_list.SelectedIndex
        if idx < 0 and self.outline and self.outline.get("slides"):
            idx = 0
        return idx

    def _on_select_page(self, sender, e):
        if not self.outline or sender.SelectedIndex < 0:
            return
        # 同步两个列表的选中项
        for other in (self.page_list, self.outline_list):
            if other is not sender and sender.SelectedIndex < other.Items.Count:
                other.SelectedIndex = sender.SelectedIndex
        s = self.outline["slides"][sender.SelectedIndex]
        self.edit_title.Text = s.get("title", "")
        body = s.get("bullets") or [f"{c.get('title','')}：{c.get('desc','')}" for c in s.get("cards", [])] \
               or [x.get("text", "") for x in s.get("items", [])]
        if not body and s.get("type") == "cover" and s.get("subtitle"):
            body = [s["subtitle"]]
        self.edit_body.Text = "\n".join(body)
        self._update_page_no()
        if self.preview:
            self.preview.Refresh()

    def _sync_edit_to_outline(self):
        if not self.outline:
            return
        idx = self.outline_list.SelectedIndex
        if idx < 0 or idx >= len(self.outline.get("slides", [])):
            return
        s = self.outline["slides"][idx]
        s["title"] = self.edit_title.Text
        lines = [x.strip() for x in self.edit_body.Text.splitlines() if x.strip()]
        if s.get("cards"):
            s["cards"] = [{"title": x.split("：")[0], "desc": x.split("：")[-1], "value": f"{j+1:02d}"}
                          for j, x in enumerate(lines)]
        elif s.get("type") == "timeline":
            s["items"] = [{"time": f"阶段 {j+1}", "text": x} for j, x in enumerate(lines)]
        elif s.get("type") == "cover" and lines:
            s["subtitle"] = lines[0]
        else:
            s["bullets"] = lines
        line = f"{idx+1:02d} · {s.get('type','content')} · {s['title']}"
        self.page_list.Items[idx] = line
        self.outline_list.Items[idx] = line
        # 自绘行读的是 outline 数据，但 Items 变了要主动重画，否则行还停在旧内容
        for lb in (self.page_list, self.outline_list):
            try:
                lb.Invalidate()
            except Exception:
                pass
        self._update_arc_label()
        self.last_result = None

    def _on_save_page(self, sender, e):
        self._sync_edit_to_outline()
        self._log("已保存当前页")

    def _on_rewrite(self, sender, e):
        if not self.outline:
            MessageBox.Show("请先生成大纲")
            return
        try:
            o, changes = studio.rewrite(self.outline, self.rewrite_box.Text)
            self.outline = o
            self.last_result = None
            self.change_box.Text = "已改写：" + changes
            self._fill_outline()
            self._log("改写：" + changes)
        except Exception:
            self._log(traceback.format_exc()[-300:])

    def _on_command(self, sender, e):
        text = self.cmd_box.Text.strip()
        if not text:
            return
        if not self.outline:
            MessageBox.Show("请先生成大纲")
            return
        try:
            o, changes = studio.rewrite(self.outline, text)
            self.outline = o
            self.last_result = None
            self._fill_outline()
            self.change_box.Text = "追加指令：" + changes
            self._log("追加指令已应用：" + changes)
        except Exception:
            self._log(traceback.format_exc()[-300:])

    def _on_stop(self, sender, e):
        self._log("已请求停止 · 当前流水线在后台线程，将在安全检查点退出")

    def _on_prev(self, sender, e):
        lb = self.page_list
        if lb.Items.Count and lb.SelectedIndex > 0:
            lb.SelectedIndex -= 1

    def _on_next(self, sender, e):
        lb = self.page_list
        if lb.Items.Count and lb.SelectedIndex < lb.Items.Count - 1:
            lb.SelectedIndex += 1

    def _update_page_no(self):
        if not self.page_no:
            return
        total = len(self.outline.get("slides", [])) if self.outline else 0
        idx = self.page_list.SelectedIndex + 1 if self.page_list.SelectedIndex >= 0 else 0
        self.page_no.Text = f"{idx} / {total}"

    def _fill_results(self, results):
        files = []
        for _, res in results:
            files += res.get("files", [])
        self.files = files
        self.result_list.Items.Clear()
        for f in files:
            self.result_list.Items.Add(f)
        self._update_page_no()

    def _on_open_result(self, sender, e):
        if sender.SelectedIndex < 0:
            return
        path = sender.Items[sender.SelectedIndex]
        if os.path.exists(path):
            os.startfile(path)
        else:
            MessageBox.Show("文件不存在：" + str(path))

    def _on_open_dir(self, sender, e):
        if os.path.isdir(OUT_DIR):
            os.startfile(OUT_DIR)

    def _on_present(self, sender, e):
        html = [f for f in self.files if f.lower().endswith(".html") and "_final" in f.lower()]
        if not html:
            html = [f for f in self.files if f.lower().endswith(".html")]
        if html:
            os.startfile(html[0])
            self._log("放映：" + html[0])
        else:
            MessageBox.Show("尚无幻灯片可放映，请先创作")

    def _on_export(self, sender, e):
        if not self.outline:
            MessageBox.Show("请先生成大纲")
            return
        self._apply_visual_params(self.outline)
        # 导出前体检：有「必改」项先拦一道，别把坏版面交到观众手里
        try:
            import audit as _audit
            findings = _audit.audit_deck(self.outline)
            blocks = [f for f in findings if f.level == _audit.BLOCK]
            if blocks:
                self._show_audit(findings, blocking=True)
                return
            if findings:
                self._show_audit(findings, blocking=False)
        except Exception as ex:
            self._log(f"版面体检跳过：{type(ex).__name__}")
        dlg = SaveFileDialog()
        dlg.Filter = "PowerPoint|*.pptx|Markdown|*.md|JSON|*.json"
        dlg.FileName = (self.outline.get("title") or "演示") + ".pptx"
        if dlg.ShowDialog() == DialogResult.OK:
            path = dlg.FileName
            try:
                if path.lower().endswith(".pptx"):
                    engine.build_pptx(self.outline, path)
                elif path.lower().endswith(".md"):
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(studio.outline_to_markdown(self.outline))
                else:
                    studio.save_outline(self.outline, path)
                self._log("已导出：" + path)
            except Exception as ex:
                MessageBox.Show("导出失败：" + str(ex))

    def _show_audit(self, findings, blocking=False):
        """把体检结果弹给用户。必改项拦截导出，其余只提示。"""
        import audit as _audit
        title = (self.outline or {}).get("title") or "当前大纲"
        rep = _audit.format_report(findings, title)
        sc = _audit.score(findings)
        self._log(f"版面体检：健康分 {sc} · "
                  f"必改 {sum(1 for f in findings if f.level == _audit.BLOCK)} · "
                  f"建议 {sum(1 for f in findings if f.level == _audit.WARN)}")
        head = ("导出已拦截：版面有必改项\n\n" if blocking else "版面体检结果\n\n")
        MessageBox.Show(head + rep + f"\n\n健康分：{sc}/100")

    def _on_audit(self, sender, e):
        """手动触发体检。"""
        if not self.outline:
            MessageBox.Show("请先生成大纲")
            return
        try:
            import audit as _audit
            self._apply_visual_params(self.outline)
            findings = _audit.audit_deck(self.outline)
            self._show_audit(findings, blocking=False)
        except Exception as ex:
            self._log(f"体检失败：{type(ex).__name__}: {str(ex)[:80]}")

    def _on_save_template(self, sender, e):
        if not self.outline:
            MessageBox.Show("请先生成大纲")
            return
        tpl_dir = os.path.join(OUT_DIR, "我的模版")
        os.makedirs(tpl_dir, exist_ok=True)
        path = os.path.join(tpl_dir, (self.outline.get("title") or "演示") + ".json")
        studio.save_outline(self.outline, path)
        self._log("已保存为模版：" + path)

    # ---------- GDI+ 画布 ----------
    @staticmethod
    def _txt(g, text, font, brush, x, y, w, h):
        g.DrawString(str(text if text is not None else ""), font, brush,
                     RectangleF(float(x), float(y), float(w), float(h)))

    def _load_image(self, path):
        """加载图片为 GDI Image（MemoryStream 避免锁文件），带缓存。"""
        if not path or not os.path.exists(path):
            return None
        if path in self._img_cache:
            return self._img_cache[path]
        try:
            import System.IO
            from System.Drawing import Image as GdiImage
            ms = System.IO.MemoryStream(bytes(open(path, "rb").read()))
            img = GdiImage.FromStream(ms)
            self._img_cache[path] = img
            return img
        except Exception:
            return None

    def _on_paint(self, sender, e):
        g = e.Graphics
        r = self.preview.ClientRectangle
        W, H = r.Width, r.Height
        if not self.outline or not self.outline.get("slides"):
            g.Clear(CANVAS)
            g.DrawRectangle(Pen(LINE, 1), 0, 0, W - 1, H - 1)
            k = max(1.0, min(W / 1100.0, H / 560.0))
            # 空态：居中播放徽标 + 三步引导，替代干瘪的 "16:9" 占位
            cx, cy0, r0 = W / 2, H / 2 - 70 * k, 34 * k
            g.FillEllipse(SolidBrush(TAB_SEL), cx - r0, cy0 - r0, r0 * 2, r0 * 2)
            g.DrawEllipse(Pen(ACC, 2), cx - r0, cy0 - r0, r0 * 2, r0 * 2)
            tri = [PointF(cx - r0 * 0.32, cy0 - r0 * 0.5),
                   PointF(cx - r0 * 0.32, cy0 + r0 * 0.5),
                   PointF(cx + r0 * 0.48, cy0)]
            g.FillPolygon(SolidBrush(ACC), tri)
            self._txt(g, "三步开始：填需求 → 生成大纲 → 接受创作",
                      Font("Microsoft YaHei", int(15 * k), FontStyle.Bold),
                      SolidBrush(FG), 0, cy0 + r0 + 26 * k, W, 44 * k)
            self._txt(g, "支持素材文件与图片 · 设计基因自动匹配模板与动效",
                      Font("Microsoft YaHei", int(10 * k)),
                      SolidBrush(MUTED), 0, cy0 + r0 + 76 * k, W, 34 * k)
            self._txt(g, "16 : 9", Font("Consolas", int(11 * k)),
                      SolidBrush(CANVAS if False else DIM), 0, H - 46 * k, W, 30 * k)
            return
        g.DrawRectangle(Pen(LINE, 1), 0, 0, W - 1, H - 1)
        idx = self._current_index()
        s = self.outline["slides"][idx]
        th = DEFAULT_THEME
        try:
            th = engine.THEMES.get(self.outline.get("style", ""), engine.THEMES.get("tech", DEFAULT_THEME))
        except Exception:
            pass
        bg, fg, acc, mut = s_color(th["bg"], Color.White), s_color(th["fg"], Color.Black), \
            s_color(th["acc"], Color.Blue), s_color(th["mut"], Color.Gray)
        g.Clear(bg)
        t = s.get("type", "content")
        sc = min(W / 1280.0, H / 720.0)
        ox, oy = (W - 1280 * sc) / 2, (H - 720 * sc) / 2

        def box(x, y, w, h):
            return (ox + x * sc, oy + y * sc, w * sc, h * sc)

        keynote = bool(self.outline.get("keynote")) or str(self.outline.get("style", "")).startswith("keynote")
        if t == "image":
            # 素材图片页：图片等比适配 + 标题 + 说明
            self._txt(g, s.get("title", ""), FONT_B, SolidBrush(fg), *box(60, 40, 1160, 70))
            g.DrawLine(Pen(acc, 2), ox + 60 * sc, oy + 120 * sc, ox + 1220 * sc, oy + 120 * sc)
            img = self._load_image(s.get("image", ""))
            bx, by, bw, bh = box(80, 160, 1120, 460)
            if img is not None:
                k = min(bw / img.Width, bh / img.Height)
                dw, dh = img.Width * k, img.Height * k
                g.DrawImage(img, bx + (bw - dw) / 2, by + (bh - dh) / 2, dw, dh)
            else:
                g.DrawRectangle(Pen(mut, 2), bx, by, bw, bh)
                self._txt(g, "图片缺失", FONT, SolidBrush(mut), bx, by + bh / 2 - 20, bw, 40)
            cap = s.get("caption", "")
            if cap:
                self._txt(g, cap, FONT_SM, SolidBrush(mut), *box(80, 630, 1120, 40))
            self._update_page_no()
            return
        if keynote:
            # 苹果发布会：大留白 + 一页一观点 + 居中/左对齐大字
            pts = s.get("bullets") or [f"{c.get('title','')}：{c.get('desc','')}" for c in s.get("cards", [])] \
                  or [x.get("text", "") for x in s.get("items", [])]
            if t == "cover":
                self._txt(g, s.get("title", ""), FONT_T, SolidBrush(fg), *box(180, 250, 920, 140))
                g.FillRectangle(SolidBrush(acc), *box(180, 410, 120, 8))
                self._txt(g, s.get("subtitle", ""), FONT_B, SolidBrush(mut), *box(180, 440, 920, 60))
            elif t == "stats":
                self._txt(g, s.get("title", ""), FONT_B, SolidBrush(mut), *box(180, 140, 920, 60))
                for j, st in enumerate(s.get("stats", [])[:3]):
                    self._txt(g, st.get("value", ""), Font("Microsoft YaHei", 40, FontStyle.Bold),
                              SolidBrush(acc), *box(180 + j * 340, 280, 320, 120))
                    self._txt(g, st.get("label", ""), FONT_SM, SolidBrush(mut), *box(180 + j * 340, 410, 320, 50))
            elif t == "content" and len(pts) == 1:
                self._txt(g, s.get("title", ""), FONT_B, SolidBrush(mut), *box(180, 200, 920, 60))
                self._txt(g, pts[0], Font("Microsoft YaHei", 42, FontStyle.Bold),
                          SolidBrush(fg), *box(180, 280, 920, 160))
            else:
                self._txt(g, s.get("title", ""), Font("Microsoft YaHei", 32, FontStyle.Bold),
                          SolidBrush(fg), *box(180, 180, 920, 100))
                y = 320
                for j, b in enumerate(pts[:3]):
                    self._txt(g, b, FONT, SolidBrush(mut), *box(180, y, 920, 60))
                    y += 90
        elif t == "cover":
            self._txt(g, s.get("title", ""), FONT_T, SolidBrush(fg), *box(60, 250, 1160, 110))
            self._txt(g, s.get("subtitle", ""), FONT_B, SolidBrush(acc), *box(60, 380, 1160, 70))
        else:
            self._txt(g, s.get("title", ""), FONT_B, SolidBrush(fg), *box(60, 40, 1160, 70))
            g.DrawLine(Pen(acc, 2), ox + 60 * sc, oy + 120 * sc, ox + 1220 * sc, oy + 120 * sc)
            body = s.get("bullets") or [f"{c.get('title','')}  {c.get('desc','')}" for c in s.get("cards", [])] \
                   or [x.get("text", "") for x in s.get("items", [])]
            y = 170
            for i, b in enumerate(body[:8]):
                self._txt(g, f"{i + 1:02d}", FONT_B, SolidBrush(acc), *box(70, y, 50, 44))
                self._txt(g, b, FONT, SolidBrush(fg), *box(130, y, 1080, 44))
                y += 64
        self._update_page_no()


def _dump_error(text):
    """把异常落到 导出文件/error.log，窗口模式下没有控制台也能查。"""
    try:
        os.makedirs(OUT_DIR, exist_ok=True)
        with open(os.path.join(OUT_DIR, "error.log"), "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass


def _ui_entry():
    """WinForms 消息循环本体，必须在 STA 线程上执行。"""
    try:
        Application.EnableVisualStyles()
        Application.SetCompatibleTextRenderingDefault(False)
        Application.Run(WorkbenchForm())
    except Exception:
        _dump_error(traceback.format_exc())


def main():
    """在独立 STA 线程上跑界面。

    CPython 主线程默认是 MTA 套间，而 OpenFileDialog / SaveFileDialog 底层用的是
    COM 的 IFileDialog：在 MTA 线程上调用 ShowDialog() 会永久阻塞，表现就是
    「点一下导入 / 导出，整个窗口直接卡死」。SetApartmentState 必须在 COM 初始化
    之前调用，而 pythonnet 一 import 就已初始化，所以只能换一条干净的 .NET 线程。
    """
    from System.Threading import Thread as _NetThread, ApartmentState, ThreadStart

    th = _NetThread(ThreadStart(_ui_entry))
    th.SetApartmentState(ApartmentState.STA)
    th.IsBackground = False
    th.Start()
    th.Join()   # 主线程等界面线程收尾，窗口关闭后进程才退出


if __name__ == "__main__":
    try:
        main()
    except Exception:
        _dump_error(traceback.format_exc())
        raise
