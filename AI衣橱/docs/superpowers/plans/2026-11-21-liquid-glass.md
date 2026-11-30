# T23 Liquid Glass Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 首页内容自然滑过清晰、透色且柔化背景的悬浮导航，并统一主要控件。

**Architecture:** 保留现有 React 页面、品牌与导航，公共 GlassSurface/GlassButton 提供材质语义，styles.css 统一主题和安全区。三个显式平滑滚动调用消费同一 motion-aware 参数函数。

**Tech Stack:** React18、TypeScript、Vite、Tailwind、Vitest；不新增依赖。

**Spec:** docs/superpowers/specs/2026-11-21-liquid-glass-design.md（用户已批准A6→B3与AGENTS限定例外，连续执行）。

## Global Constraints

- AGENTS修订独立提交；A6与B3各自全量make test/lint通过。
- 375×812、最大480居中，保留全部入口和真实数据路径。
- 不改后端、prompt/cases/冻结134项或AI预算，不发真实试穿，不同步GitHub。
- 使用现有本机Node与.venv，保留node_modules。
- 按现有codex/t23-liquid-glass功能分支在当前工作目录实施，隔离验收另用临时库/端口，不操作原有分享服务。

## Review Focus

1. 图片跨越底栏时，背景真正被模糊而非前景；用浏览器前后截图与像素/计算样式验证。
2. 衣橱双固定栏和底部安全区叠加时，最后内容完整可达；375/480与模拟安全区测量。
3. 深色内容和表单避免低对比白底灰字；实际浏览主要页截图。
4. 减少透明度和不支持滤镜时仍可读，减弱动态效果时三个JS调用无平滑滚动；媒体模拟与行为验证。
5. 保留选中态映射/按钮语义，商品、帖子及我的详情返回原页面；组件测试与真实浏览器交互。

## Task 1: A 公共导航与材质（6文件）

**Files:** styles.css、components/GlassSurface.tsx、components/BottomNav.tsx、components/PersonalContent.tsx、lib/glassNavigation.test.tsx、index.html，均位于web。

**Interfaces:** GlassSurface({as?:'div'|'nav'|'header'|'footer'|'h1',material?:'regular'|'clear',...HTMLAttributes<HTMLElement>}); GlassButton({material?,shape?:'circle'|'capsule',...ButtonHTMLAttributes<HTMLButtonElement>}); motionScrollBehavior():ScrollBehavior，按window.matchMedia动态判断、SSR回退auto。

- [x] 写测试：GlassButton默认type=button防误提交，disabled/aria语义；BottomNav在outfits/profile子页选中父入口，四入口回调仍传正确Page；motion helper在reduce=true返回auto，false返回smooth，SSR返回auto。底栏/按钮使用SSR渲染与React元素回调，无新增DOM依赖。
- [x] 运行定向Vitest，确认新增模块缺失失败。
- [x] 实现公共组件与底栏/PersonalHeader；regular blur24px+saturate(1.35)，light fill白色约0.66/dark深色约0.7，背景高光与轻阴影；照片clear较透明。前景不filter。
- [x] styles.css集中覆盖旧控件规则。底栏左右16px、底部12px+safe-bottom、高72px左右；选中品牌胶囊、44px触摸目标。普通内容实色，light/dark tokens；支持reduce transparency/contrast/motion及无backdrop回退。现有卡片/页面保留布局。
- [x] index.html加viewport-fit=cover及主题元信息；更新文档状态并运行make test、make lint。
- [x] 提交A段，记入ledger与真实输出。

## Task 2: B 详情与衣橱（3文件）

**Files:** web/src/pages/ProductDetail.tsx、PostDetail.tsx、Wardrobe.tsx。

**Interfaces:** 消费Task1组件与motionScrollBehavior；原事件、禁用状态、API、history语义不变。

- [x] 在预览中记录原详情/衣橱显式smooth在reduce下仍smooth的行为，作为浏览器RED；组件motion函数已有Task1回归测试。
- [x] 商品返回/标题用公共玻璃，照片AI试穿按钮clear，scrollIntoView使用motion helper。
- [x] 帖子返回圆形玻璃，作者/关注共享胶囊；底部互动共享悬浮玻璃，两个scrollIntoView使用motion helper。原收藏/赞/评论/删除逻辑不动。
- [x] 衣橱相关工具共享玻璃胶囊，固定操作栏公共材质，导入滚动使用motion helper。
- [x] 运行make test、make lint、npm run build；更新任务/变更记录后提交B段。

## Task 3: 浏览器验收与整分支审查

**Files:** docs/reports/t23-liquid-glass.md与截图、docs/tasks.md、CHANGELOG.md；只修A/B批准范围内问题。

- [x] 隔离临时数据库、目录、Vite与Chrome，使用已有素材构造显式标注的验收目录，不写正式data。
- [x] 375×812同首页滚动前/后截图；确认背景透色、前景锐利、最后卡片底边高于底栏。
- [x] 375/480宽度、浅深色、减少透明度、减弱动态效果、不支持滤镜回退、模拟safe-bottom34px验收；保存测量与截图，区分模拟/真机。
- [x] 首页/详情loading empty error、四底栏切换、衣橱子导航、商品/社区/我的详情返回；记录Runtime异常与scrollWidth。
- [x] 独立全分支代码审查；重要问题一次修复并以行为RED→GREEN复验，新增改动后全量test/lint/build。
- [x] 核对134冻结文件sha256，git diff --check，任务状态与实测证据，提交文档。保留功能分支，不自动推送/发布；保留用户可用本地预览。

完成：A827af9a、B31d9763；最终CSS审查回归与37张预览图见 docs/reports/t23-liquid-glass.md。实现者按已批准连续执行，未重复请求批准。
