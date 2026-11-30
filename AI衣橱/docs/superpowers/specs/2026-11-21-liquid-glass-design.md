# T23 · Liquid Glass 导航视觉改造

日期：2026-11-21。状态：用户已批准并完成A6/B3实现及Chrome验收；真实iPhone Safari未测。

独立 builder check 已完成：唯一范围问题为 Wardrobe 显式平滑滚动，已纳入 B3；复审结论为“nothing important left”。

## 目的与验收场景

沿用 React 18 / TypeScript / Vite / Tailwind，保留粉紫青品牌色、所有功能、入口、标签及导航路径。以用户给出的 iPhone Liquid Glass 视觉与交互描述为目标，不宣称 Web 等同某一原生系统版本。

主要验收：375×812 首页上下滚动，服饰图片或列表实际从悬浮底栏下方经过；底栏透出背景大致颜色和明暗，下层文字被柔化，上层图标、标签、选中态始终锐利。保存同一首页、同一数据的滚动前后截图，并记录滚动位置。最后一项必须能完整滚到底栏上方。

## 现状与实现选择

现有 BottomNav 是贴底的整宽白色容器；路由由 App 本地状态及各详情页 history 管理。PersonalHeader 已复用于我的中心多个详情；天气、搭配及发布页使用 detail-header，商品和帖子另有标题栏。衣橱还有独立的固定操作栏。主要样式集中在 styles.css。

采用用户指定的 Web 背景模糊方案：公共组件 + 材质变量 + 现有页面类名适配。不更换框架或依赖，不改路由结构。原生 SwiftUI/UIKit API 不适用于本项目；整页玻璃、前景整体 blur/opacity、滚动时 JS 采样以及额外折射渲染均不符合本次目标。

参考 Apple 官方资料：[Materials](https://developer.apple.com/design/human-interface-guidelines/materials)、[Meet Liquid Glass](https://developer.apple.com/videos/play/wwdc2025/219/)。常规导航用 regular 取向，照片上少量按钮用 clear 取向；这是 CSS 视觉近似。

## 公共控件与视觉规则

- 新增 GlassSurface / GlassButton 及共享 motion-aware 滚动参数函数：regular、clear 两种材质，圆形或胶囊按钮；透传原生事件、aria、disabled，默认按钮 type=button。沿用 AppIcon，不新增图标库或 store。
- 材质统一为半透明底色、backdrop-filter 及 -webkit-backdrop-filter 背景模糊/轻微饱和度、细边缘高光和轻阴影。前景无 filter、无整层 opacity。具体模糊半径、色值与几何细节由实现者根据截图调整。
- 底栏完整圆角悬浮，左右约16px呼吸空间，底部距安全区约12px；最大宽度遵循480px容器。保留首页/衣橱/社区/我的及既有 aria-current 映射；选中项用品牌色浅胶囊、清楚的前景色，不仅靠阴影。
- 公共详情标题栏保持原布局与返回含义，采用独立圆形返回按钮及标题胶囊；帖子作者/关注操作按相关性分组。外层透明，不在整条页面背景铺白色遮罩。照片上的试穿按钮采用 clear，加载/禁用文案及流程不变。
- 天气/搭配/发布页的既有标题控件、我的页图标入口、衣橱工具及固定操作栏复用同一材质变量。衣橱操作栏与底栏保留间距，帖子底部互动控件悬浮。保持现有帖子详情/发布时隐藏主底栏的行为。
- 正文、表单、信息流卡片使用清晰系统背景；保留品牌渐变与内容层级，避免每张卡片玻璃化或整页泛白。

## 主题、适配与回退

- CSS prefers-color-scheme 跟随浅/深色；设置 color-scheme，并为内容背景、文字、边框、输入框和导航提供一致主题。现有图片、品牌渐变不反相。不会新增应用主题设置。
- viewport-fit=cover，利用 env(safe-area-inset-*)；内容底部留白按底栏高度+间距+安全区计算，衣橱再加固定操作栏高度。固定控件不产生额外不透明页脚挡住背景。
- prefers-reduced-transparency: reduce 时采用足够不透明底色并去掉模糊；prefers-contrast: more 增强前景与边缘。浏览器不支持 backdrop-filter 时走实色回退。
- prefers-reduced-motion: reduce 时取消非必要缩放/位移/过渡与平滑滚动；现有 scrollIntoView 显式 smooth 路径改为服从偏好。已核对三个显式 smooth 调用点：ProductDetail、PostDetail、Wardrobe。本轮全部通过共享偏好辅助函数改为减少动态效果时即时滚动；不全局覆写浏览器滚动 API。
- 保持44px左右触摸尺寸，375/480px无横向滚动。Web 媒体查询是否自动映射系统“减少透明度”取决于浏览器；测试分别记录媒体查询模拟与实际设备测试边界，不声称未测的 iPhone 真机行为。

## 文件范围（A→B 两段，连续实施）

只读核对发现 Wardrobe 的导入按钮也显式使用平滑滚动，因此共9文件拆为 A6 / B3；每段各自全量 test/lint 后继续。

| 阶段 / 文件 | 改动目的 |
|---|---|
| A · web/src/styles.css | 统一材质、主题、控件分组、安全区/遮挡留白及偏好回退，适配既有页面类名 |
| A · web/src/components/GlassSurface.tsx（新增） | 共享玻璃容器与按钮，保留原生语义 |
| A · web/src/components/BottomNav.tsx | 公共悬浮底栏，保持入口与状态映射 |
| A · web/src/components/PersonalContent.tsx | 公共详情标题栏接入，保留现有数据与操作 |
| B · web/src/pages/ProductDetail.tsx | 商品返回/照片按钮材质与减弱动态效果适配 |
| B · web/src/pages/PostDetail.tsx | 作者操作分组、返回/互动栏材质与减弱动态效果适配 |
| B · web/src/pages/Wardrobe.tsx | 相关工具共享胶囊、固定操作栏接入及导入按钮的减弱动态效果适配 |
| A · web/src/lib/glassNavigation.test.tsx（新增） | 原生按钮/容器语义、标签及选中态映射回归测试 |
| A · web/index.html | 安全区视口与主题基础配置 |

AGENTS.md 单独提交限定例外：本轮允许 Web 浅深色、减少透明度和减弱动态效果适配，其他 P0 限制不变。该提交不与任何产品或文档修改混合。docs/tasks.md、CHANGELOG.md、设计/计划、docs/reports/t23-liquid-glass.md 及验收截图属于文档证据，不计入各段文件上限。

## 验证与完成条件

1. 新增组件测试先失败再实现，使用现有 Vitest/React 服务端渲染及元素事件测试能力，不安装 DOM 测试依赖；不以源码字符串断言替代视觉验证。
2. make test、make lint、web 的 npm run build 全部通过；旧断言不改，冻结134项证据/prompt/cases哈希不变。
3. 隔离本地预览服务和数据库，375×812/480视口。首页有图数据优先使用已有获准素材；如需验收夹具，只写隔离库并在报告标注，不进入正式目录或伪装已合作商品。无真实AI/试穿调用。
4. 实际检查首页滚动前/后、四标签切换、衣橱与搭配子导航、商品返回、帖子详情返回、我的公共详情返回；检查固定控件是否重叠及最后内容可达。保留 loading/empty/error，至少首页三态及公共详情三态截图/记录。
5. 同页面验证浅深色、减少透明度、减弱动态效果和不支持模糊的回退；检查计算样式确认模糊仅作用于背景、文字可读及无横向溢出。记录媒体模拟与真实环境的区别。
6. 更新任务状态、实际命令输出、截图、变更记录；只有实际验证通过的项称完成。暂不发布、同步 GitHub、变更后端接口或重启原有分享服务。

## 不改与风险

不改数据模型、API、AI调用、登录、积分规则、社区交互、私人数据隔离；不加入第三方动画库或外部付费服务。玻璃强度随浏览器合成实现有差异；Chrome预览通过不能替代iPhone Safari真机确认。复杂固定层的安全区与衣橱双栏遮挡必须专项验收。超出上述A6/B3范围的功能性问题记录 backlog。
