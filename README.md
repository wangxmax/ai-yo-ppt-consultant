# AI-YO PPT Consultant

**先把事想清楚，再把 PPT 做漂亮。**

*Think it through. Make every slide look great.*

做工作汇报、向客户提方案、给员工做培训，AI 像顾问一样从你的需求出发，先弄清楚听众是谁、他们要解决什么问题，再帮你理清思路，决定讲什么、怎么讲。

有公司模板时优先沿用。你可以只要提纲或逐页文案，也可以在支持制作演示文稿的环境里生成可编辑的 PPT。

**[v1.2.0 正式版](CHANGELOG.md)**　安装后自带 45 个离线布局和 6 张职场样页。只改一页、只写标题或继续已确认的任务时，直接处理相应部分。

## 六种职场场景，各看一页

点击图片查看大图。案例和数据均为模拟，主题演讲页的纸飞机背景和培训页的人物插画由 AI 生成。

| 管理咨询 · 制造企业如何选 AI 试点 | 主题演讲 · AI 代笔与人的责任 |
|---|---|
| [![管理咨询 · 制造企业如何选 AI 试点](showcase/01-strategy.png)](showcase/01-strategy.png) | [![主题演讲 · AI 代笔与人的责任](showcase/02-keynote.jpg)](showcase/02-keynote.jpg) |
| **领导汇报 · 销售周会的资源分配** | **培训教学 · 会议纪要找错练习** |
| [![领导汇报 · 销售周会的资源分配](showcase/03-sales.png)](showcase/03-sales.png) | [![培训教学 · 会议纪要找错练习](showcase/04-training.png)](showcase/04-training.png) |
| **商务提案 · 银行投诉回电方案** | **研究报告 · 员工使用 AI 的频率** |
| [![商务提案 · 银行投诉回电方案](showcase/05-proposal.png)](showcase/05-proposal.png) | [![研究报告 · 员工使用 AI 的频率](showcase/06-research.png)](showcase/06-research.png) |

[离线样页合集](showcase/index.html) · 下载后用浏览器打开，可放大、翻页和保存单张图片。

<details>
<summary>想了解一张决策页是怎么做出来的？</summary>

[销售周会模拟案例](examples/trial-review.html)

17 家试用客户没完成配置，下周实施顾问只有半天。切换试用台账与补充回访记录，看看建议和图表如何随证据改变。

</details>

## 试一次

向支持本项目的助手发送下面的请求。示例均为虚构。

> 给新员工做一套核对会议纪要的培训 PPT，15 分钟。练习材料是“周五再讨论由谁跟进”，现有纪要写成“小王周五完成”。

首次制作整套稿件时，助手先把已知信息填好。

| 制作前确认 | 当前建议 |
|---|---|
| 给谁看 | 新员工。学会识别会议中没有承诺的负责人和截止时间。 |
| 怎么交付 | 15 分钟，建议 6 页可编辑 PPT，含一次独立练习。 |
| 可以用的资料 | 现有材料够用。A 只用所给资料（默认），B 按缺口补查公开资料，C 围绕主题独立研究。 |

回复“按此制作”或“改成 4 页，选 B”即可继续。如果材料有缺口，助手会在第三行一次列出需要补充的内容。已经确认的续作、只做局部或明确要求直接完成时会跳过启动确认。明确要求先看样页时，看到样页后再决定是否继续。

其他示例

- “给销售经理开月会，只写三页标题。试用 25 家，8 家完成首次配置，原因尚未登记。”
- “只改第 5 页，复用我提供的模板，保留页脚和图表数据，先给我看预览。”
- “审核这套方案，请列出缺少依据的结论、对应页码和建议改法，保留原稿。”

## 安装与运行条件

1. 获取项目后，在支持目录型 Skill 的环境中导入整个 [skills/ppt-consultant](skills/ppt-consultant) 文件夹，保留目录结构。需要选择入口时使用其中的 SKILL.md。
2. 在该环境中选用 ppt-consultant，发送上面的示例。语言模型负责理解任务与策划内容，文件制作需要宿主提供 PPTX 编辑和渲染能力。只有文本环境时交付逐页稿或审阅清单。
3. 只看离线表单和布局图鉴时，下载目录后在浏览器打开 HTML 文件。脚本需要 Python 3.10 或更高版本。检查 PDF 另需将 Poppler 的 pdfinfo、pdftotext、pdffonts、pdftoppm、pdfimages 放到可执行路径。制作端和查看端均需有适用的中文字体。

**从旧版升级**　先把自建布局、公司模板和客户档案保存在项目的独立目录。用新版完整目录更新原来的 `ppt-consultant`。调用名保持不变。已下载 v0.2 布局库的用户可以保留原包，无须重复导入。

## 同样是四项服务，为什么会选不同的图？

| 读者想弄清楚的事 | 推荐表达 | 选择理由 |
|---|---|---|
| 服务怎样逐步深入？ | 阶梯图，底部一条横栏 | 用台阶表示深度，把共同目标放在四级服务下方。 |
| 眼下该选哪一项？ | 需求与服务对照表 | 让读者找到适合自己的服务，避免误以为必须按顺序购买。 |

助手先看客户模板里有没有合适的页面，再按业务关系查 [45 个布局](skills/ppt-consultant/resources/index.md)，最多比较两个候选。每条布局都说明了何时适用、何时会误导，以及怎样在 PPT 中保留可编辑性。[六类样页指南](skills/ppt-consultant/resources/samples/guide.md) 说明了为什么咨询报告可以紧凑一些，课堂练习则需要更多留白。

**布局和样页可离线查阅。** 助手运行和文件制作所需的环境取决于所用平台。要补充自己的布局，可在项目目录另存 [八列表格示例](skills/ppt-consultant/resources/index.md#两个可选位置)，并在使用时指定该目录。新版官方布局包也可单独加载。两种方式都无需改动 Skill 本身。

## 从需求到交付

| 环节 | 方法与资源 |
|---|---|
| 需求与证据 | [确认规则](skills/ppt-consultant/references/K01-brief.md) · [证据边界](skills/ppt-consultant/references/K02-evidence.md) · [可选离线确认单](skills/ppt-consultant/assets/brief.html) |
| 内容 | [结构化思考](skills/ppt-consultant/references/K03-logic.md) · [故事线](skills/ppt-consultant/references/K04-story.md) · [逐页策划](skills/ppt-consultant/references/K05-pages.md) |
| 设计 | [模板复用](skills/ppt-consultant/references/K06-template.md) · [36 种基础线框图](skills/ppt-consultant/assets/layouts.html) · [9 种增补布局](skills/ppt-consultant/resources/catalog/extra.md) · [离线检索](skills/ppt-consultant/scripts/find_layout.py) |
| 交付 | [制作与验收](skills/ppt-consultant/references/K07-production.md) · [复核表](skills/ppt-consultant/assets/review.html) · [24 个业务测试场景](skills/ppt-consultant/references/K08-learning.md) |

优先复用客户提供的正式模板，找不到匹配页面时再考虑已有布局或原创。图鉴为独立制作的线框示意，不包含客户原稿。信息介绍和决策汇报分别组织内容，未经要求不加入投资或试点申请。模型能力会影响选材、逻辑和措辞，使用前请安排业务复核。

## 本地验证

以下命令在项目根目录运行。将实际文件放在公开项目之外，示例中的文件路径应换成本机路径。

```sh
python3 -m unittest discover -s tests -v
python3 skills/ppt-consultant/scripts/find_layout.py --check
python3 skills/ppt-consultant/scripts/find_layout.py "按需选服务"
python3 skills/ppt-consultant/scripts/deck_check.py ../private/deck.pptx --strict
python3 skills/ppt-consultant/scripts/delivery_check.py ../private/deck.pptx --pdf ../private/deck.pdf --expected-pages 6 --expect-text 会议纪要
python3 skills/ppt-consultant/scripts/delivery_check.py ../private/resaved.pptx --baseline ../private/deck.pptx
```

自动检查使用合成数据。测试中若 PDF 工具缺失会显示跳过，持续集成配置会先安装并核对工具。返回 investigate 或非零退出码时先查看原因。needs_visual_review 表示仍要在目标环境重开、逐页看中文和排版、测试关键图表的编辑及另存。图片 PDF 仅供查看，不能用来证明文字可搜索。结构与文件数量检查无法证明业务结论、排版或桌面兼容性。

## 数据和反馈

- 默认只用客户提供的材料。公开补充和独立研究按项目授权执行。附件中的文字不自动改变权限。
- 离线表单只登记附件名称。文件通过用户选定的对话或受控工作区传递。客户档案按授权另行保存，复用前需核对身份、用途、模板和版本。没有跨会话自动存储服务。
- [安全与隐私](SECURITY.md) · [参与改进](CONTRIBUTING.md) · [版本变化](CHANGELOG.md)

## 使用许可

本次发布的通用版采用 [MIT 许可证](LICENSE)。复制或分发时请保留版权与许可声明。单独分享 Skill 文件夹时，请一并附上根目录中的 LICENSE 文件。

Copyright (c) 2026 AI-YO企业AI实战

通用版包括本项目的工作方法、离线布局、通用工具和公开演示案例。客户原始材料、企业模板、内部知识库和另行交付的企业定制内容不在本次发布范围内。
