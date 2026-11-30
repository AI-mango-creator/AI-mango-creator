# T24 · AI试穿接入阿里云万相

日期：2026-11-28。状态：人类已批准A→C连续实施，接入和限定验收完成，见 docs/reports/t24-aliyun-tryon.md。以下调研/设计文字保留设计时语境。独立builder check结论nothing important left；固定唯一预算库/预算ID与ATTACH方案已复核，无需新增产品决策。

## 需求与已确认资源

保留现有首页服饰的AI试穿入口、人物上传、异步状态、结果原图切换、私有历史与删除，接入真实模型。用户指定优先阿里云，也允许推荐其他性价比高且最好有新人额度的服务。本次真实验收最多3次，总费用不超过人民币3元；照片许可沿用此前“本人或获许可照片”。

后端已有DASHSCOPE_API_KEY与北京地域配置，仅检查配置状态，未展示密钥。对现有官方兼容接口只读GET /models返回200/191项，证明连通和认证；列表未含试衣/图像编辑模型，不能据此断言原生图像API不可用。本轮尚未发出任何图像生成调用。正式库体验目录0项、试穿任务0项。

## 方案与取舍

推荐阿里云万相wan2.7-image（北京），采用原生REST异步图像编辑。官方当前0.20元/张，符合条件账户50张新人额度（有效期90天）；已有账户的资格、剩余与到期未核实，不承诺免费。锁定每请求n=1、关闭组图；3次保守按付费仅0.60元，仍设本轮3元硬预算边界，不为用完预算主动多生成。

考虑过的其他路线：wan2.7-image-pro为0.50元/张、相同异步接法，首次接入优先低成本标准版；Qwen图像编辑支持多图，但当前文档不支持异步，和每HTTP≤20秒及现有任务结构不合；旧aitryon/plus文档已跳转且基础版页面出现下线提示，不选为新默认。FASHN为专用试衣，当前API必须先买额度、最低7.50美元；网页/手机赠送10积分与API额度分开，不适合本轮预算。模型选择是实施者建议，待用户批准。

万相是通用编辑模型而非专用服饰物理仿真。必须拿真实输出检查人物身份/姿态、服饰颜色/款式、非目标区域；不保证logo逐像素、尺码合身或严格只改局部。未达到效果不能把HTTP成功当产品验收通过，也不自动换模型重复收费。

官方依据（2026-11-28实查）：
- https://help.aliyun.com/zh/model-studio/wan-image-generation-and-editing-api-reference
- https://help.aliyun.com/zh/model-studio/wan-image-edit
- https://help.aliyun.com/zh/model-studio/model-pricing
- https://docs.fashn.ai/getting-started/api-setup
- https://help.fashn.ai/plans-and-pricing/api-pricing

## 约束修订与范围

先单独提交AGENTS限定修订：T24允许将托管试穿接至阿里云万相的双图受限编辑；仅人物+选定服饰，非随机生图，人物与服饰Base64直传、不上传第三方存储；生成结果由供应商签名URL只读取回本地。允许本轮真实验收3次/≤3元，既有每HTTP≤20秒、无自动生成重试、最多30次状态查询/120秒/间隔≥2秒与原推荐P2保持。再单独提交D16决策，保留D14的历史背景。

不新增登录、平台采集/交易、外部数据库/SDK、本地模型，不更改旧推荐、prompt/cases、评测标准或134项冻结证据。只新增版本化试穿prompt，不修改原识别/编排prompt；报告贴新prompt摘要并说明旧case无字段变化。models仅新增试穿协议/账本及任务提供方信息，原WardrobeItem字段与cases不变。

## 路径与数据

### 配置与协议

- 明确配置TRYON_PROVIDER=aliyun；使用后端DASHSCOPE_API_KEY，独立TRYON_BASE_URL允许北京原域名或北京业务空间域名。初次可从现有北京DASHSCOPE_BASE_URL提取origin，禁止任意主机、HTTP、路径凭据、查询及重定向。旧FASHN函数与配置保留用于存量任务兼容，不同时给新任务双发。
- 新增GET /api/tryons/config：有设备头，返回可用状态、提供方/模型/版本、照片说明和本轮剩余次数，不返回凭据/私有URL。未配置或未启用时中文说明，不伪装已接通。
- 新任务在数据库记录provider_version/provider_base_url；迁移010为旧任务填FASHN默认。新旧任务按记录分发，切换当前配置不把旧任务ID发给另一个供应商。前端version允许两种，历史仍是本地快照读取，不触发供应商查询。
- 旧tryon_configuration/submit/status调用契约和旧离线测试保留；新增阿里云原生协议及分发。旧配置可保留FASHN路径；切换提供方后提交必须有一致的consent_version，旧FASHN请求无该字段兼容。原API票据/幂等/设备隔离不变。

### 真实生成

1. 前端读取活动提供方配置，选人物图并勾选对应阿里云处理说明。请求携带consent_version，后端与配置不一致时提交前拒绝、要求重新确认。
2. 校验当前有权体验服饰、人物/服饰格式与尺寸，原有JPG/PNG/WebP≤10MB；万相额外要求宽高240–8000、比例1:8–8:1、不透明PNG，使用标准库解析头部完成预检，不添加依赖。预检失败中文返回，不扣额度、不调用生成。
3. 在同一SQLite事务保留job、设备日额度、本轮全局预算。重复请求先按owner/ticket/hash回放原job；配额耗尽、配置缺失或预算用尽不得有模型提交。
4. 固定wan2.7-image、n=1、enable_sequential=false、size=1K、watermark=true、seed=42；图1服饰、图2人物（输出比例参考最后一张），固定版本prompt要求将指定服饰穿到图2人物，保留脸/体型/姿态/背景及非目标衣物。不接受用户任意prompt或前端改模型/张数。
5. POST /api/v1/services/aigc/image-generation/generation，X-DashScope-Async: enable，≤20秒，无生成自动重试。结构化Pydantic验证task_id及状态，保留request_id用于脱敏排错，禁止日志保存密钥、图片Base64、完整签名URL或供应商敏感原文。
6. GET /api/v1/tasks/{id}映射PENDING/RUNNING/SUCCEEDED/FAILED/CANCELED/UNKNOWN到现有中文状态；同一任务总观察120秒/最多30次，阿里云查询间隔至少4秒，客户端可沿用2秒读取本地状态。超时/未知不自动新生成，不声称远端已取消。
7. 成功时从结构化choices取唯一image URL；只允许HTTPS、无用户信息/非默认端口、明确允许的阿里云结果主机（官方示例北京结果OSS域名），不跟随跳转、不附Authorization，不拉任意URL。流式≤10MB、≤20秒，验图片真实格式后按设备保存本地。下载瞬断保留原任务ID，观察预算内可重试只读查询/下载，不再生成。坏结果/未知主机中文失败，不能显示完成无图片。
8. 清空/删除与在途提交/下载竞态沿用owner锁与最终行存在性检查，不复活照片。任务、结果私有，不自动发布社区；原匿名额度不因删除重置。

### 本轮全局预算

新增tryon_provider_budgets（SourcedModel）按固定预算ID保存已保留次数与单位成本（本轮20分）、上限3次/300分；跨设备、进程/重启、删除/清空均不重置。同事务先保留额度再调用；提交失败或未知保守计入一次，不自动退款以免回包丢失导致超额。已知本次单张官方价格上限20分，3次最多60分；价格变化或不匹配必须在发请求前停下。只读查询/下载不扣新生成次数。新增预算ID/提高限额须用户另行授权；首轮只计划1次，另两次仅效果/接入排错确需时使用。

唯一预算库由后端.env固定TRYON_BUDGET_DB（默认正式data/app.db），预算ID固定为本轮t24-initial，不能随APP_DATA_DIR或设备改变。隔离job库通过SQLite ATTACH访问该预算库，在同一事务保留job/设备额度/预算；同库时不重复attach。预算库必须是本机非WAL文件库以维持跨文件原子提交，不满足则提交前中文失败，不静默切到新账本。单测显式使用tmp预算库，不能读取/写入真实预算。正式切换仍读同一本账本，不复制余额。

验收配置写入本机忽略的.env，只追加明确的试穿提供方/预算参数，不改现有识别编排配置，不输出或提交密钥。真实测试先隔离库，生成用量占用同一预算账本（不得换库绕过3次限制）；后续正式环境激活时扣除已用次数，只留下本轮余额。禁止自动开启公网付费入口；分享模式默认禁用新增阿里云生成，除非另行明确启用。

## 入口可用与素材

正式体验目录目前为空。批准后使用已有导入工具准备一件阿里云官方API文档示例上衣，标注“阿里云官方示例·非商品/暂无合作”，记录来源；不复制或公开私人衣柜。模型验收先用官方文档的演示人物+服饰（下载到隔离本地、预览核对后使用），生成记录与人物/结果不进入Git。已只读取得官方接口示例：人物https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20250626/ubznva/model_person.png（RGB PNG720×1280），上衣https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20250626/epousa/short_sleeve.jpeg（JPEG1191×942）；均HTTP200并预览过。仅按接口示例用于开发验收，不将人物/输出放入公开Git。官方示例不能下载或权限不明时停止素材步骤，改请用户指定获许可图片，不擅用截图中的他人照片。

商品详情沿用Liquid Glass布局，加载/空/错与重试保留；动态展示当前阿里云模型、AI生成/非尺码保证，照片确认说明不再写FASHN的60分钟规则。阿里云任务数据与结果URL有效期24小时不等于输入或供应商元数据全部删除，不承诺本机删除等于云端删除。

## 分段文件（批准后A→B→C连续）

A · 5文件：
1. app/models.py：新增原生协议/预算模型及任务提供方字段、版本联合；保留原衣物模型。
2. app/migrations/010_aliyun_tryon.sql：增列及预算表，无DROP/删列，兼容迁移重放。
3. app/db.py：事务保留provider与预算、原请求优先回放。
4. app/tests/test_aliyun_tryon_db.py（新增）：旧库升级/重放、并发/跨设备上限、删后与重启预算保持。
5. app/tests/test_db.py：仅精确检查清单增加新预算表，旧断言保留。

B · 4文件：
1. app/llm/client.py：阿里云配置、预检、异步协议、下载与日志；所有供应商HTTP唯一出口。
2. app/tests/test_aliyun_tryon_client.py（新增）：原生请求/状态/HTTP错误、URL/大结果/坏图/日志/禁止重试等离线回归。
3. .env.example：公开占位配置和本轮预算说明，无真实key。
4. prompts/tryon_edit.v1.md（新增）：固定双图试衣指令，与旧prompt隔离。

C · 8文件：
1. app/services/tryon.py：分发/预算/同意校验、状态与结果、在途删除；兼容旧FASHN。
2. app/routers/tryon.py：配置元信息接口及consent_version表单字段，既有路径不变。
3. app/tests/test_aliyun_tryon_api.py（新增）：完整异步API、真实临时SQLite、权限/重放/预算/旧任务/竞态。
4. web/src/lib/tryonApi.ts：读取提供方配置与传递确认版本。
5. web/src/lib/tryonApi.test.ts：仅新增提供方配置/确认/坏回包测试，旧测试不删改。
6. web/src/pages/ProductDetail.tsx：动态模型与同意文案、可用/预算提示，保留流程/视觉。
7. scripts/verify_aliyun_tryon.py（新增）：默认只读预检；显式启用才经本应用API发真实试穿，保留同一预算/脱敏证据，不绕过client或次数。
8. 本机.env（仅运行配置、不进Git）：明确启用阿里云与预算，不改原识别/编排key。

文档：独立AGENTS、D16决策提交，设计/计划、tasks、CHANGELOG、reports/t24-aliyun-tryon.md及必要截图，不计入各段代码上限。所有阶段全量make test/lint通过再继续，最终build与375×812。

## 验收与完成定义

- 新增测试先RED后GREEN，旧409 pytest/83 Vitest基线不删改、无skip/放宽；make test、make lint、npm run build。
- 375×812实际点击官方示例服饰→选人物→对应供应商同意→提交→排队/生成→真实结果→查看原图/历史；loading/empty/error、缺配置/预算耗尽、返回路径检查。无横向滚动，Liquid Glass导航不回退。
- 真实生成成功不等于效果达标：核对人物身份/姿态、衣物颜色/轮廓与非目标区，记录真实耗时、次数、预算预留与usage图片数；不填写虚假费用实付值（账单可能延迟），免费余额未核实则写未核实。
- 新/旧任务按自己的提供方处理，历史只读、异设备404、同票据不重复POST、清空不重置预算/不复活图，密钥不进入bundle/日志/报告；哈希核对134旧证据不变。
- 若阿里云拒绝该模型/权限不足、达到3次或3元、输出不合格：停止新增生成，保留可读失败/证据，记录实际未完成项，不自动购买/升级/换提供方。
- 任务/实测证据/CHANGELOG更新后提交，当前仅接入任务，不自动同步GitHub或启动隧道。
