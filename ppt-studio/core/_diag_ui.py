# -*- coding: utf-8 -*-
"""诊断：左栏卡片与子控件的实际状态"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import native_app as na
from System.Windows.Forms import Application

Application.EnableVisualStyles()
f = na.WorkbenchForm()
f.Show()

left = f.left_bar
print("left size:", left.ClientSize.Width, left.ClientSize.Height)
for c in left.Controls:
    print(f"  {type(c).__name__:12} vis={c.Visible} rect=({c.Left},{c.Top},{c.Width},{c.Height}) "
          f"text={str(getattr(c,'Text',''))[:16]!r} region={'Y' if c.Region else 'N'}")
cap = f.cap_area
print("cap_area children:", cap.Controls.Count)
print("req_box visible:", f.req_box.Visible, f.req_box.Bounds)
f.Close()
