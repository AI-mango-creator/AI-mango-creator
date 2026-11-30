# T24 · 阿里云在线试穿验收

日期：2026-11-28。分支：`codex/t24-aliyun-tryon`。本轮接入、离线回归与真实在线结果验收完成；未同步GitHub或开启公网付费服务。

## 结果与边界

现有首页入口已接入北京阿里云万相 `wan2.7-image`。本机后端启用真实提供方，首页有一件明确标注“阿里云官方示例·蓝色上衣（非商品）”的官方示例素材，无平台合作或成交价格。保留上传、明确同意、异步状态、原图切换、私有历史和删除；不修改衣柜推荐或私人衣物。

生成通过本应用API验收脚本发起；浏览器随后以同设备读取真实任务和结果，未再次点击收费提交。测试共2次生成提交、无自动生成重试：第1次远端成功但下载域名被白名单拒绝，本地如实失败；第2次远端成功、本地完成并下载1,031,907字节PNG（768×1365）。第2次提交在旧分阶段timeout下耗时30,400ms，超过本地脚本25秒等待；随后只读查询同一任务恢复结果，总任务延迟49,010ms，未创建第3次任务。

据此补充经过认证响应实际返回的精确域名 `dashscope-f4de.oss-accelerate.aliyuncs.com`，继续拒绝任意OSS/重定向；并把阿里云HTTP改为可取消的绝对20秒期限，而非每连接阶段各20秒。最终客户端对第2个既有任务只读查询、下载再次成功，文件哈希与原结果相同；新增绝对超时取消单测通过。最终代码未再执行收费提交：不能把旧30秒提交描述成最终20秒限制下的实测提交成功。慢网可能返回“结果未知”，不会自动重复收费。

## 真实用量与素材

- 本轮统一预算库：项目忽略的 `data/app.db`，固定账本ID `t24-initial`；最终spent=2、unit_fen=20、limit_fen=300，剩余1次；跨隔离库/设备共用账本，删除不返还次数。
- 用户上限3次/3元；按官方每张0.20元，2次按收费估算0.40元（3次上限0.60元），**未查询到实际账单，也未验证账户免费余额**。符合资格账户50张新人额度/90天是官方政策，不代表本账号已获赠。价格来源：[阿里云模型价格](https://help.aliyun.com/zh/model-studio/model-pricing)。
- 原生异步协议：[万相图像生成与编辑API](https://help.aliyun.com/zh/model-studio/wan-image-generation-and-editing-api-reference)。不装SDK、不下载本地模型。
- 人物为[官方示例](https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20250626/ubznva/model_person.png)，服饰为[官方蓝色上衣示例](https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20250626/epousa/short_sleeve.jpeg)。未使用截图中的他人照片或私人衣柜来公开演示。
- 实际观看输入/输出：蓝色短袖、圆领、交叉下摆得到体现；人物正面姿态、深色长发、浅色背景、米色百褶裙与白鞋大致保留。脸部、身体和非目标区域有生成变化，不能声称像素一致、身份精度或尺码合身；这是单示例验收，不是效果准确率评测。
- 第二任务查询usage.image_count=1；日志仅记脱敏request_id、版本、操作和耗时，不含密钥/Base64/完整签名链接。结果下载的内部HTTP日志也已隐藏地址。

## 验证命令与真实输出

全量原始输出保存在 [t24-checks.txt](t24-checks.txt)。使用仓库Python和用户Node，不使用应用内置运行时。

```text
make test
421 passed in 4.33s
 Test Files  13 passed (13)
      Tests  84 passed (84)
make lint
All checks passed!
cd web && npx tsc --noEmit
npm --prefix web run build
✓ built in 405ms
.venv/bin/python -m ruff check scripts/verify_aliyun_tryon.py
All checks passed!
```

- `git diff --check` exit0；134项冻结文件哈希全部不变；旧cases/prompt/断言未删、未skip、未放宽。
- 新回归覆盖统一预算/重放/账本缺失拒绝、提供方双向同意、旧FASHN凭据、签名URL日志隐藏、UNKNOWN、只读429维持原任务、绝对20秒取消；原API和并发删除测试继续通过。
- 编译后JS扫描当前真实key，匹配0；`.env`与本地人物/输出/运行数据受忽略，不进入Git。
- 日常8000端口的服饰目录和提供方配置均HTTP200，示例已导入正式目录；在线配置enabled=true、remaining=1。日常5173预览有响应不稳定情况，隔离5184预览正常，本轮未终止日常服务器。

## 浏览器375×812人工检查

独立Chromium预览5184→本机8024隔离API；真实任务仍扣唯一正式预算。截图与结果仅保存在本机忽略目录 `data/verification/t24-2026-11-28/`，不纳入公开Git。

| 本地文件 | 实际检查 |
|---|---|
| t24-result-ui.png | 真实结果大图、AI标识、返回控件、来源说明 |
| t24-controls-ui.png | 显示阿里云、剩余1次、明确同意说明、完成1/1 |
| t24-original-ui.png | 原图/真实结果切换 |
| t24-history-ui.png | 我的→生成历史中的真实成功任务 |
| t24-loading-ui.png | 浏览器仅延迟GET，展示loading，未调用生成 |
| t24-error-ui.png | 浏览器仅注入GET网络失败，展示中文error与重试 |
| t24-empty-ui.png | 切到无素材分类，展示真实empty |
| tryon-result.png | 真实生成原文件，已观看并与输入比较 |

实测 `innerWidth=375`、`document.documentElement.scrollWidth=375`。结果切原图、切回结果、详情返回首页均PASS；历史正确呈现。loading/error为明确的浏览器故障注入，不冒充线上故障或真实生成数据。未测试Safari真机或多样本服饰效果。

## 文件清单与原因

| Git可见文件（相对仓库） | 修改原因 |
|---|---|
| AGENTS.md | 人类批准的在线试穿/预算限定例外，已单独提交 |
| docs/decisions.md | D16提供方与预算决策，已单独提交 |
| app/models.py | 原生响应、任务提供方、用量与账本结构 |
| app/migrations/010_aliyun_tryon.sql | 只增加提供方列与预算表 |
| app/db.py | 跨库原子预留、显式初始化、缺账本拒绝 |
| app/llm/client.py | 唯一出口的原生异步请求、预检、下载、20秒期限与脱敏日志 |
| app/services/tryon.py | 提供方路由、明确同意、状态映射与只读限流处理 |
| app/routers/tryon.py | 公开无密钥的配置接口与同意版本字段 |
| app/tests/test_db.py | 精确检查清单增加预算模型，保留旧断言 |
| app/tests/test_aliyun_tryon_db.py | 持久化/跨库预算与失败保护回归 |
| app/tests/test_aliyun_tryon_client.py | 请求协议、旧提供方、日志、UNKNOWN与绝对期限回归 |
| app/tests/test_aliyun_tryon_api.py | 本应用API完整成功、同意和查询429回归 |
| .env.example | 后端占位配置与固定预算路径说明 |
| prompts/tryon_edit.v1.md | 固定双图换衣提示，原识别/编排prompt不变 |
| scripts/verify_aliyun_tryon.py | 显式在线验收、只允许本机Aliyun、初始化及中文超时说明 |
| web/src/lib/tryonApi.ts | 配置读取、确认版本传递 |
| web/src/lib/tryonApi.test.ts | 新配置与确认版本回归，旧断言保留 |
| web/src/pages/ProductDetail.tsx | 动态提供方/余额、禁用未就绪确认及提交后刷新 |
| web/src/pages/Settings.tsx | 必要的同功能隐私修正：接收方不再错误地只写FASHN |
| docs/superpowers/specs/2026-11-28-aliyun-tryon-design.md | 已批准设计与最终验收指向 |
| docs/superpowers/plans/2026-11-28-aliyun-tryon.md | 执行清单完成状态 |
| docs/tasks.md | T24状态与实测证据 |
| CHANGELOG.md | 分段实施与最终影响 |
| docs/reports/t24-aliyun-tryon.md | 本报告 |
| docs/reports/t24-checks.txt | 脱敏全量检查命令输出 |

数据结构未修改WardrobeItem/原case字段，因此cases无需改变。新增prompt从无到有：图1服饰、图2人物，限定替换指定品类并保留其他区域；不接受任意用户prompt。原识别与编排prompt diff为空，不影响原case。

A5/B4/C8分别落地；审查修复按后端7文件、前端/验收脚本3文件分提交，单次未超过8代码/配置/数据文件。Settings为本次同意与隐私接收方的一致性修复，无新增功能范围。运行配置和本地素材不在Git文件清单内；未重写Git历史或上传任何求职材料。

## 遗留

新人资格/账单未核实；试穿效果不保证服饰细节、身份或合身。供应商若再更换结果主机将如实失败，需核对后补充精确允许域名。慢网20秒取消可能留下远端已受理但本机未知的任务，仍保守占一次预算，禁止自动重新提交。公开分享模式禁用付费试穿。剩余额度用完需人类另行批准，程序不会重置账本或购买额度。
