# PPT 工坊

基于 WinForms（pythonnet）的离线 PPT 创作工作台：需求 → 设计基因 → 叙事大纲 → 模板匹配 → HTML / PPTX 渲染。

## 目录

- `ppt-studio/` — 主项目
  - `core/` — 创作内核、界面、模板、主题与版面体检
  - `dist/PPT工坊.exe` — 已打包的 Windows 桌面程序
  - `dist/PPT工坊_网页便携版.html` — 免安装网页版
  - `使用说明.md` / `ARCHITECTURE.md` / `UI设计升级方案.md` — 使用与架构文档
- `.workbuddy/memory/` — 项目开发记录

## 快速开始

- 桌面版：下载 `dist/PPT工坊.exe`，双击运行（Windows）。
- 源码运行：需 Python 3.13 + pythonnet + `python-pptx` + `pypdf` + `Pillow`，执行 `python core/native_app.py`。
- 重新打包：`pyinstaller PPT工坊.spec`（在 `ppt-studio/` 目录内）。

## 能力

- 创作需求 / 参考资料自动起草，均可手工修改
- 导入 Word（.docx）、PPTX、Markdown、JSON 作为大纲
- 84 套模板、12 套界面主题且支持热切换
- 六种动态氛围、时间轴自动播放、3D 转场
- 大纲卡片化呈现与版面体检（导出前拦截必改项）

## 说明

界面主题配置保存在程序同目录的 `工作台主题.txt`。素材与导出文件位于 `导出文件/`。
