# PPT 工坊 · 应用框架设计

把 6 个 PPT Skill、Open Design、PromptOptimizer 提炼成一个软件：
**一句话需求 → 能力路由 → 叙事大纲 → 真实 Skill 渲染 → 输出 / 改写**。

## 一、设计原则

1. **不假装集成**：每条能力写清真实输入、真实产出、依赖与不能做什么。能本机出成品就调渲染器；需要外部服务/人工确认就生成可执行的任务包，不把任务包冒充成品。
2. **能力注册表驱动**：路由与 UI 只认 `core/capabilities.py`，加能力只改表 + 加适配器。
3. **统一大纲是中枢**：所有渲染器吃同一份统一大纲，各适配器负责转换到目标格式。
4. **离线优先**：离线能做的（需求解析、大纲生成、HTML/PPTX 渲染、任务包）全在本机；需要联网/人工的明确标注。

## 二、分层架构

```
一句话需求 + 原始素材
        │
        ▼
① 需求解析 studio.analyze_brief()      ← 规则化，离线；PromptOptimizer 可选增强
        │  Brief(topic/audience/pages/density/style_hint/source)
        ▼
② 能力路由 capabilities.route()        ← 关键词命中 / 用户勾选
        │  primary[1~2] + aux[]
        ▼
③ 叙事大纲 studio.build_outline()      ← 钩子→定调→主体→转折→收束
        │  统一 outline.json（可编辑、可改写）
        ├── studio.rewrite()  ← 自然语言改写指令
        ▼
④ 适配器 adapters.render()
   ├─ html_ppt    → build_deck.js            → 工作版 HTML + _final.html
   ├─ guizang     → 真实模板填充              → 单文件横向翻页 HTML
   ├─ frontend    → 固定 1920×1080 舞台       → 零依赖 HTML
   ├─ baoyu       → 逐页 prompt + 合并脚本    → 任务包
   ├─ ppt_master  → brief.md                  → 工作单
   ├─ huashu      → 三方向门任务卡            → 辅助
   └─ open_design → 交接文本 + 拉起工作台     → 外部工具
        ▼
⑤ 双壳交付
   ├─ EXE：WinForms 原生窗口 + GDI 预览 + 后台线程
   └─ 网页便携版：单 HTML + 内置 JS 引擎
```

## 三、能力矩阵（真实边界）

| 能力 | mode | 真实产出 | 依赖 / 限制 |
|---|---|---|---|
| Lewis 可编辑演示 | `local_render` | 工作版 HTML（可编辑/批注）+ 只读成品 + 讲稿 | Node.js + skill node_modules；改内容须改大纲重跑 |
| 归藏 · 杂志/瑞士风 | `local_render` | 单文件 HTML（真实模板） | 风格 A/B 不可混用；主题色封闭预设 |
| Frontend Slides | `local_render` | 固定舞台零依赖 HTML | 不因手机改版；禁 display:none 切页 |
| 宝玉 · 整图幻灯片 | `task_bundle` | 逐页 prompt + 合并脚本 | 生图需联网 + ARK_API_KEY；PPTX 文字不可改 |
| PPT 创作大师 | `task_bundle` | brief.md 工作单 | 引擎首次下载约 23MB |
| 花叔 Design | `assisted` | 三方向门任务卡 | 方向必须人工确认 |
| Open Design | `external_tool` | 交接文本 + 拉起工作台 | 端口动态；不代替人在 UI 里操作 |
| PromptOptimizer | `service` | 需求优化入口 | stdio MCP（本机 `I:/PromptOptimizer`），WorkBuddy 侧调用 |

## 四、模块职责

- `core/capabilities.py`：能力注册表、路由、风格别名解析。
- `core/studio.py`：`Brief` 数据类、需求解析、叙事大纲生成、自然语言改写、渲染调度。
- `core/adapters.py`：8 条适配器。真实渲染或任务包生成，绝不伪造产物。
- `core/engine.py`：内置 HTML/PPTX 渲染与 Markdown 解析（兜底与 PPTX 导出）。
- `core/native_app.py`：WinForms 创作工作台。四步向导、能力勾选、大纲编辑、GDI 预览、后台线程 + Timer 轮询跨线程回传。
- `dist/PPT工坊_网页便携版.html`：同框架的网页版，内置 JS 规则引擎，不依赖 Node。

## 五、线程与跨线程模型

渲染器（Node 脚本）可能跑 10–30 秒，必须在后台线程执行以避免 UI 卡死。WinForms 控件只能在 UI 线程访问，因此：

1. `_on_create` 在 UI 线程把 brief / 选中能力取出来；
2. 后台线程只做纯 Python 工作（大纲、渲染、任务包）；
3. 结果放入 `queue`，UI 线程 `Timer` 每 140ms 轮询并更新日志/产物列表。

**踩过的坑**：后台线程直接读 `TextBox.Text` 会抛跨线程异常，创作静默失败；异常已落盘到 `导出文件/error.log` 便于诊断。

## 六、双壳

- **EXE**：PyInstaller 打 `core/native_app.py`。纯原生控件、无 HTTP 端口、无浏览器、无 WebView2。曾尝试 pywebview/WebView2 但本机初始化失败（`0x8007139F` 白屏），已废弃。
- **网页便携版**：单 HTML 双击即用，走内置 JS 引擎，导出 HTML/JSON/Markdown；完整 Skill 渲染留给 EXE。

## 七、为什么不强行离线做 AI 生成

离线跑 LLM 需打包几百 MB~数 GB 模型，质量与速度都受限。离线走规则引擎 + 模板，联网通过 WorkBuddy 桥接（任务包直接可交给对应 Skill）。这是诚实的能力边界。

## 八、目录

```
ppt-studio/
  core/
    capabilities.py  # 能力注册表与路由
    studio.py        # 创作内核（需求→大纲→渲染→改写）
    adapters.py      # 8 条 Skill 适配器
    native_app.py    # EXE 入口：原生工作台
    engine.py        # 内置渲染 / PPTX / Markdown 解析
    launcher.py      # 旧版本地服务入口（保留备查）
  dist/
    PPT工坊.exe
    PPT工坊_网页便携版.html
    导出文件/
  ARCHITECTURE.md
  使用说明.md
```
