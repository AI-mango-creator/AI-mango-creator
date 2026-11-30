# T23 · Liquid Glass 导航改造验收

日期：2026-11-21。完成 A6→B3 实现、独立审查及隔离 Chrome 验收。保留现有 React/Vite 框架、品牌色、功能与导航路径。代码位于 codex/t23-liquid-glass；未发布或同步 GitHub。

## 文件与用途

| 文件 | 用途 |
|---|---|
| AGENTS.md | 经人类批准的主题/透明度/动效限定例外；独立提交69757e5 |
| web/src/components/GlassSurface.tsx | 公共 regular/clear 容器、圆形/胶囊按钮、按当前偏好决定滚动方式 |
| web/src/components/BottomNav.tsx | 保留四入口及子页选中映射，改用悬浮公共玻璃容器 |
| web/src/components/PersonalContent.tsx | 我的中心共用返回按钮与标题胶囊 |
| web/src/styles.css | 材质/主题、安全区、固定栏间距、减少透明度/动效及实色回退；正文保持清晰背景 |
| web/src/pages/ProductDetail.tsx | 玻璃返回/标题及照片上的clear试穿按钮，保留全部试穿逻辑 |
| web/src/pages/PostDetail.tsx | 返回与作者/关注分组、悬浮互动栏；评论滚动服从系统偏好 |
| web/src/pages/Wardrobe.tsx | 公共添加按钮、衣橱操作组；导入滚动服从系统偏好 |
| web/src/lib/glassNavigation.test.tsx | 7项按钮语义、入口/选中映射及滚动偏好回归 |
| web/index.html | viewport-fit=cover和浅深色主题元信息 |
| docs/superpowers/specs/2026-11-21-liquid-glass-design.md | 已批准设计与A6/B3范围 |
| docs/superpowers/plans/2026-11-21-liquid-glass.md | 实施步骤与完成记录 |
| docs/tasks.md、CHANGELOG.md | 任务状态、真实证据与变更说明 |
| 本报告、t23-liquid-glass/ | 命令输出、37张截图与测量JSON |

A段提交827af9a，6个代码/配置文件；B段31d9763，3个代码文件。最终审查修复仅修改已批准的styles.css。未更改后端、数据结构、API、prompt/cases、评测标准或依赖。

## 命令与结果

人类终端同样可运行：

```sh
zsh -ilc 'make test && make lint && cd web && npm run build'
```

最终输出原文摘录：

```text
409 passed in 4.88s
 Test Files  13 passed (13)
      Tests  83 passed (83)
All checks passed!
cd web && npx tsc --noEmit
✓ built in 444ms
```

完整输出：[checks.txt](t23-liquid-glass/checks.txt)。A段全量409+83/lint通过；B段全量409+83/lint/build420ms通过；最终审查CSS修复后再次全量验证。新增7项Vitest先因公共模块缺失失败、实现后通过。旧测试与期望未删改。134项冻结证据/prompt/cases SHA256重算：`{"frozen":134,"mismatches":[]}`。git diff --check通过。

## 首页核心场景

同一隔离数据、375×812、浅色，图片来自项目原有衣物素材；仅临时目录与临时库中导入9项，UI明确写明“隔离验收素材/暂无平台合作”，不是已接入的平台商品。已有用例衣柜14件只灌入隔离设备。正式data与原分享服务未操作，临时库没有llm.log，未发起模型或真实试穿。

| 滚动前（scrollY=0） | 滚动后（scrollY=480） |
|---|---|
| ![滚动前](t23-liquid-glass/home-before.png) | ![滚动后](t23-liquid-glass/home-after.png) |

实看两张截图：底栏下方原图从灰黑/浅色鞋图变成衣物与卡片文字区域，底栏随之透出明暗，背景细节被柔化，前景图标、标签和选中底色保持锐利。没有额外不透明页脚垫在图片与底栏之间。

- 底栏矩形x=16、y=724、width=343、height=76，底部留12px。
- computed background `rgba(255,253,255,0.66)`；backdrop-filter `blur(24px) saturate(1.35)`。
- 容器与前景button的filter均为none，前景未整体blur。
- 最大滚动时末卡底699.98 < 底栏顶724，间距24.02px；scrollWidth375。
- 商品详情滚动250px，照片实际经过返回圆钮与标题胶囊下方：[product-scrolled-light.png](t23-liquid-glass/product-scrolled-light.png)。

## 导航、主题、三态与安全区

隔离环境：本机Chrome headless/CDP，375×812；首页与衣橱另测480×812。每个截图实际查看或对应布局测量，主要流程Runtime异常0。

- 浅/深色分别实际点击：首页、衣橱、AI搭配、社区、帖子、我的、设置；商品返回首页、帖子返回社区、设置返回我的、搭配返回衣橱通过。15项主要流程截图均scrollWidth=375。
- 34px模拟底部安全区：底栏bottom46px（12+34），375和480下首页末卡底665.98/666.06 < 底栏顶690。
- 衣橱14件真实隔离API：375/480下末卡底584.31 < 操作栏顶614，操作栏底680 < 导航顶690，末卡和两栏无相互遮挡。
- 减少透明度：底栏变为实色rgb(250,247,252)，backdrop-filter none。增强对比+深色：实色rgb(48,41,54)，filter none。
- 常规深色：底栏rgba(39,32,46,0.7)，保留blur24；内容卡片/表单切换深色系统背景。
- 减弱动态效果：商品试穿、帖子说点什么/查看评论、衣橱导入共4次真实点击，捕获3个scrollIntoView和1个scrollTo均behavior auto；按钮transitionDuration 0s。普通偏好下helper返回smooth，偏好改变即时读取。
- 不支持滤镜的回退：Chrome本身支持backdrop-filter；验收以CSSOM激活实现中既有@supports负分支声明并关闭滤镜，实色背景与无blur通过。此项为回退渲染模拟，不声称在旧Safari实测。
- 首页loading/error/empty：用CDP暂停/503/空数组注入标签页请求，保留UI三态和重试；没有写入正式API假数据。
- 公共详情三态：积分loading/error/empty同法注入，消息使用真实隔离空列表，实际返回我的。7张三态截图scrollWidth375。

所有测量原文：[measurements.json](t23-liquid-glass/measurements.json)。截图目录含light/dark、safe、三态、审查回归等37张。

## 独立审查与修复

独立整分支只读审查发现2组Important，修复前逐项复现，CSS一次修复后行为复验：

1. 天气实际类名forecast-card未被旧dark规则覆盖。修复前近白字落在白色渐变/日期白底；修复后卡片rgb(33,29,38)、未选日期rgb(44,38,51)、文字rgb(241,234,246)，保留已选品牌渐变。成功态使用明确标记的本标签页天气夹具，未调用外部预报。
2. 体型/OOTD已选态及衣柜缺图占位漏配。修复前体型文字对比1.078，修复后9.944；OOTD已选背景改为主题强调底，图像占位改为rgb(44,38,51)，文字rgb(189,176,198)。仅点击编辑，不保存人物档案或OOTD。

另在作者视觉验收阶段修复社区白底及clear材质选择器优先级；clear按钮最终实际blur16，regular为blur24。

## 边界与决策

- 已完成Web代码与上述Chrome预览验收；真实iPhone Safari未测试，系统“减少透明度”到浏览器媒体查询的映射可能有差异。这是保留的验证边界，不能将模拟称为真机验收。
- 沿用已建立的功能分支和当前工作目录，用户本地开发预览随代码更新；验收库/端口独立。未新建worktree复制依赖，未动原分享服务。
- 保留功能分支供查看，未自动合并main、发布或推送GitHub。无遗留Minor审查项。
