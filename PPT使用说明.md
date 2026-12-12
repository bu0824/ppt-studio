# PPT 六合一 · 使用说明

一句话做 PPT，不用记六个 Skill 的名字。调度器 `ppt-alliance` 会自动选 1 个或并列调用多个 Skill。

## 你要做的：只说一句话

直接对 WorkBuddy 说需求，例如：

| 你说 | 系统自动做 |
| --- | --- |
| 「做一份 12 页的签派放行流程汇报 PPT」 | 走 PPT Master，产出可编辑 PPTX |
| 「把这份 PPT 改成网页版，能投屏的」 | 走 Frontend Slides 的 PPTX 转网页 |
| 「做个瑞士极简风格的技术分享」 | 走归藏 PPT（风格 B） |
| 「按我们品牌做，先看看几个方向」 | 走花叔设计，先出 3 个方向让你选 |
| 「做个手绘科普图解的课件」 | 走宝玉，先确认生图密钥，产出图片型 PPTX |
| 「做个能现场改字、带讲稿的演示」 | 走 Lewis html-ppt |
| 「既要 PPTX 又要网页版」 | 并列走 PPT Master + Frontend Slides |
| 「做完还要手机翻页遥控」 | 追加 scroll-remote 场景，生成遥控链接 |

系统最多问你 2 个问题（格式 + 风格），能从话里推断就不问。说「按默认 / 你定 / 直接做」就完全不问。

## 调度器怎么选（了解即可）

| 你的诉求 | 用的 Skill |
| --- | --- |
| 可编辑 PPTX、工作汇报、提案、课件 | PPT Master（`ppt-master-studio`） |
| 先看风格再定、零依赖单文件网页、PPTX 转网页 | Frontend Slides（`frontend-slides`） |
| 瑞士极简 / 克莱因蓝 / 电子杂志、发布会分享 | 归藏 PPT（`guizang-ppt-skill`） |
| 品牌视觉、出 3 个设计方向、甲方模板、评审 | 花叔（`huashu-design`） |
| 知识科普、社媒图文、图多、图片型 PPTX | 宝玉（`baoyu-slide-deck`，需 `ARK_API_KEY`） |
| 网页可编辑、画笔批注、BI 图表、讲稿、单页修订 | Lewis html-ppt（`html-ppt-skill`） |

## 想自己控制大纲

调度器会先把需求写成一份共享大纲，所有 Skill 都读它。你也可以先建骨架再填：

```bash
python "C:/Users/Jeremiah Valeska/.workbuddy/skills/ppt-alliance/scripts/init_brief.py" "项目名" --dir output/ppt --format pptx --pages 12
```

生成目录：

```
output/ppt/项目名/
├── brief.md        填受众、用途、风格、素材路径
├── outline.json    填每页标题、要点、讲解词
├── pptx/           PPTX 产物
├── web/            网页产物
├── images/         图片素材
└── remote/         手机遥控场景
```

填好后说「按这份大纲做 PPT」即可。

## 手机遥控怎么用

1. 电脑浏览器：`http://127.0.0.1:8790`（服务已启动）
2. 手机连**同一个 WiFi**，打开 `http://192.168.31.72:8790`
3. 点右上角「放映」→ 控制链接发手机、放映链接开大屏
4. 手机滑动翻页，往回滚倒放，可拖动/缩放舞台

服务重启命令（绑定 `0.0.0.0` 手机才能访问）：

```bash
cd "C:/Users/Jeremiah Valeska/WorkBuddy/2026-12-04-00-03-59/scroll-remote/worker"
npx wrangler dev --local --ip 0.0.0.0 --port 8790
```

## 硬约束（系统会自动遵守）

- 数据、引文、条款必须有来源，不虚构
- 花叔的 3 方向门 100% 不跳过
- 归藏的瑞士风/杂志风不能混用
- 宝玉生成的是整图 PPTX，文字不能在 PPT 里改（要可改字请选 PPT Master 或 Lewis）
- 缺依赖（生图密钥、Chrome、引擎）会如实说明，不会假装完成
- 切换 WiFi 后手机 IP 会变，用 `ipconfig` 查新地址

## 文件位置

- 调度器：`C:\Users\Jeremiah Valeska\.workbuddy\skills\ppt-alliance\`
  - `SKILL.md` 决策核心
  - `references/routing-matrix.md` 路由与大纲转换规则
  - `references/composition-recipes.md` 5 个组合配方与冲突禁令
  - `scripts/init_brief.py` 大纲脚手架
- scroll-remote：`C:\Users\Jeremiah Valeska\WorkBuddy\2026-12-04-00-03-59\scroll-remote\`
