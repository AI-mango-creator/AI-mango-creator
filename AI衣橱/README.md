# 算法衣橱 · Wardrobe Copilot

面向出门前需要从已有衣柜中快速选衣的通勤人群，输入衣柜照片、温度和场合，输出可执行搭配、属性理由与缺件提示。当前是P0验证原型，开发时间2026.11至今，未整体结项：照片上传→识别入库→用户确认→真实编排已接通，支持单品删除和方案图片预览；换一套交互待完成。

**[打开在线 App（支持手机）](https://39.105.35.227/)** · [最新发布与验证记录](docs/reports/t17-sync-20261208.md)

当前体验服务部署在阿里云，无需开发电脑保持开机。项目范围、完成度和实测证据见[任务板](docs/tasks.md)，功能与限制见下文；localhost 地址仅用于本地开发。当前为 Web 体验版，尚未上架 App Store。`make share`仅作为本机临时测试的备选方式。

## 我的中心与每日穿搭

底栏“我的”提供生成历史、收藏、发布、私密OOTD和衣柜搭配。每日首次访问按北京时间记10积分；进入“积分 → 每日登录”点击后显示服务端确认的领取结果，当天重复点击不重复加分。积分不能充值或抵扣AI调用。OOTD可保存穿搭照片或自有方案，默认仅自己可见。顶部可打开档案、积分明细、收到的互动及设置；设置支持头像昵称、反馈和清空当前空间数据。清空同时删除积分流水，今天已领取的积分不补发。

截至2026-12-08，全量507项后端测试、121项前端测试及lint/build通过。手机号验证码登录、绑定原资料和会话恢复已接入；游客可继续使用，首次登录明确选择绑定原资料或使用新空间。短信服务由后端控制发送额度；拼多多消费者账号登录尚未接入。详见[T36登录与天气](docs/reports/t36-phone-login-local-weather.md)、[T37导入修复](docs/reports/t37-wardrobe-upload-repair.md)、[T38每日积分](docs/reports/t38-daily-login-points.md)。

## 发链接给朋友测试

直接分享 **https://39.105.35.227/**。上传衣物后先逐件确认，再输入温度和场合生成搭配；“我的”提供手机号登录入口。游客资料关联当前浏览器，请保留浏览器数据，登录时按页面提示绑定原资料。AI识别、搭配及试穿受服务端额度限制，付费试穿需主动确认。

若要单独开启本机临时分享，见[临时测试指南](docs/10-临时测试指南.md)。其电脑常开、临时地址轮换及独立测试库规则只适用于该临时模式。

## 30 秒跑起来

前提：已安装Python 3.11、Node 22 LTS，仓库依赖已就绪，`.env`已填写有效API配置。在仓库根目录执行：

```bash
make seed
make dev
```

打开 [http://127.0.0.1:5173](http://127.0.0.1:5173)。`make dev`同时启动后端8000、前端5173，Ctrl-C一起退出；前端通过Vite代理访问`/api`。`make seed`幂等灌入legacy隔离区，普通设备不可见；新设备衣柜为空，不会自动收到测试衣物。需演示基准衣柜时，仅在本地显式用下文`seed --owner-id`。

打开后先进入蓝色磨砂背景首页，可查看服饰体验目录、天气和AI搭配入口。“衣橱”页可选择/拖入衣物照片自动建档，失败保留照片并原地重试；可编辑品类、子类、颜色、材质、图案；在衣橱顶部切到“AI搭配”，以18℃、通勤生成方案。上传后每件先待确认，点“这是对的”或编辑五字段保存后再参与搭配；confidence仅辅助。新设备先建档确认再生成；请求统一携带设备UUID，编排实际调用模型。授权、限流、超时或解析错误进入规则降级时显示基础搭配黄条；其他失败显示中文错误提示；候选不足显示缺件卡。

卡片右上角可删除单品，二次确认后硬删除历史引用并清理空方案；共用照片最后一件引用删除后才清理，失败保留卡片。方案按上装/下装/鞋展示缩略图，冷天外套继续显示；图片加载或解码失败转品类·子类文字块，原理由保留。[T15截图及验收边界](docs/reports/t15-experience.md)有完整说明。

### 首页与真实天气

四个主页面采用蓝色磨砂背景与透明玻璃导航。首页展示服饰体验目录、品类筛选和动态搭配横幅；天气支持主动使用当前位置，已允许定位时自动刷新，也可手选城市。首页显示当前天气，详情展示七天预报，可将所选日期最低温带入搭配并手动修改。定位拒绝或超时可改选城市；位置仅在本次使用期间保留。数据来自Open-Meteo，商业发布前需配置可商用服务权益。真实天气及定位边界见[T36报告](docs/reports/t36-phone-login-local-weather.md)；历史视觉证据见[T19报告](docs/reports/t19-home-weather.md)。

### 服饰试穿体验与授权商品目录

首页提供服饰体验目录，衣物建档入口在衣橱内。授权商品展示品类、风格、来源、商品链接及放大的拼团价格；后端通过拼多多官方接口刷新报价，页面不再显示固定核验日期。刷新与网络存在延迟，具体SKU、领券条件及成交价以商品页为准。私人衣柜搭配始终从本人已确认衣物中选择。

点开服饰后可选择本人/获许可的人像照片，确认处理说明后开始试穿；支持异步任务、处理中、结果/原图切换、失败保留输入与本人删除。已接入阿里云万相，试穿供外观参考。云端目录已加入10件获得展示及AI试穿授权的男女款羽绒服，男女各5件。详见[T24真实结果验收](docs/reports/t24-aliyun-tryon.md)、[T33商品导入记录](docs/reports/t33-down-jackets.md)。

阿里云通过后端`.env`中的`TRYON_PROVIDER=aliyun`、`DASHSCOPE_API_KEY`及固定`TRYON_BUDGET_DB`配置，参考[环境模板](.env.example)和[T24报告](docs/reports/t24-aliyun-tryon.md)。已批准两批共6次、费用上限合计6元，跨设备共用持久账本，另受单设备每天3次约束。公开分享模式禁用付费试穿。提交结果不明时占用预算并提供只读查询，生成由用户主动确认。照片与结果按设备隔离，供应商处理说明在设置隐私中提供。

目录由开发者在本地导入有使用权的素材，不会抓取淘宝/拼多多/闲鱼。准备本地JSON数组，例如下列模板（真实填写来源与使用权，不要照抄占位）：

```json
[{"id":"your-top","title":"实际素材名称","category":"tops","photo":"./your-photo.jpg","source_label":"实际来源","rights_note":"实际使用权说明"}]
```

支持`tops`、`bottoms`、`one-pieces`；图片JPG/PNG/WebP、不超过10MB。先检查，再明确应用：

```bash
.venv/bin/python -m scripts.import_tryon_catalog /absolute/path/manifest.json
.venv/bin/python -m scripts.import_tryon_catalog /absolute/path/manifest.json --apply
```

默认导入`data/app.db`；分享模式使用独立`data/share/app.db`，需显式加`--db data/share/app.db`。不把人物、结果、私有素材或真实key提交GitHub。离线接口与23张375×812截图见[T21报告](docs/reports/t21-tryon-experience.md)，其中供应商结果为明确标注的测试注入，不是真人试穿。

### 真实社区

底栏为“首页 / 衣橱 / 社区 / 我的”，AI搭配合并到衣橱顶部。社区包含关注、全部、搭配、投票四栏；右上角相机可发布穿搭照片、衣橱搭配、穿搭投票或“买不买”。帖子详情支持关注、点赞、评论和投票，每设备每帖一票、提交后不可更改；本人可删帖撤回。

其他测试者只会看到你主动发布的图片副本与文字，私人衣柜、设备UUID和身材资料不会随帖公开。删除私人单品不会撤回已发布副本；删帖或清空当前空间数据才会撤回。游客清除浏览器存储可能失去管理旧帖的能力；手机号登录与原资料绑定说明见[T36报告](docs/reports/t36-phone-login-local-weather.md)。新社区初始为空，不预灌参考图中的作者、照片或互动数字。

[T20验收报告](docs/reports/t20-community.md)记录双设备真实发布/互动/清空、34张375×812截图，以及故障注入下的保留草稿与图片占位。社区无需调用模型。

### 身材资料与衣橱分类

“身材资料”页可填写身高（cm）、体重（kg），从X/A/T-Y/H/O五种带示意图的体型中选择；可留空或清除。资料按设备保存，只供搭配理由参考，不作为硬性筛选或合身保证。

衣橱支持全部、上装、下装、裙装、套装、鞋子、包包、首饰、配饰、未分类十个入口。外套归上装，半身裙与连衣裙归裙装；未分类须选择归属并填写具体品类名称，上装/裙装另明确搭配位置。套装、包包、首饰本轮仅收纳，不新增推荐槽位。资料与分类的[测试及手机截图](docs/reports/t18-profile-categories.md)已记录；新识别v3和带资料编排v2尚未做真实模型复测。

### 首次准备

首次准备需要uv；已有`.venv`和`web/node_modules`时保留现状。仅在缺失时准备，Python依赖使用锁定版本：

```bash
test -x .venv/bin/python || uv venv --python 3.11 --seed .venv
make setup
test -d web/node_modules || (cd web && npm ci)
cp -n .env.example .env
```

编辑`.env`，填写`DASHSCOPE_API_KEY`、账户对应的OpenAI兼容`DASHSCOPE_BASE_URL`及`DASHSCOPE_MODEL`。已验证文本模型为`qwen3.8-flash`；识别使用`qwen3.8-omni-flash`。密钥只由后端读取，不进入前端。

健康检查与单次真实生成：

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/api/outfits \
  -H 'X-Device-ID: <设备UUID>' \
  -H 'content-type: application/json' \
  -d '{"temp_c":18,"occasion":"commute"}'
```

将`<设备UUID>`替换为浏览器Network请求头中的X-Device-ID；设备ID只由deviceId.ts管理，组件不直接读localStorage。照片请求也带设备头，前端以blob显示。健康响应为`{"status":"ok"}`。生成响应含方案或结构化缺件、`latency_ms`、`degraded`、`degrade_reason`、`prompt_version`；真实模型调用会消耗API额度。

## 实测结果与口径

用例集29条：R识别9条、B组合10条、C边界/注入5条、A素材未备5条。A单独列跳过，不计可跑24例；规则来自同一份[cases.json](cases/cases.json)。

| 证据 | 结果 | 如何理解 |
|---|---|---|
| [官方单次v1](docs/reports/eval_v1.md) / [v2](docs/reports/eval_v2.md) | 各20/24，N=1 | 冻结的单次基线，无逐轮提升结论 |
| [v3组合重复采样](docs/reports/eval_v3.md) | B累计21/30，N=3 | 每例报通过次数/3；B03/B05/B10各0/3，其余七例各3/3 |
| v3识别与边界 | R8/9；C5/5 | R只读既有v2单次录制；C为单次纯规则或客户端层注入 |
| [识别repeatability](docs/reports/t11-repeatability.md) | R02/R03各2/3，各n=3 | 小样本观测；R03单次转绿不足以证明稳定修复 |
| v3生成链路耗时 | 4178–14054ms，n=30 | 2026-11-13 16:29:33–16:33:33，+08:00，含重试；不是HTTP端到端P95统计 |
| v3最终方案 | 90套，衣柜外ID=0 | 32次客户端尝试，30个生成场景最终均未降级 |
| [T5-D2历史上传到卡片](docs/reports/t5d-upload-chain.md) | 9/9；5411–8880ms，n=9 | 当时选图→模型→入库→卡片；T13已新增逐件确认，含确认耗时未另测，不用旧值代表当前完整建档 |
| [T13隔离与确认](docs/reports/t13-data-isolation.md) | 九张初始待确认9/9，确认后false9/9 | 真实模型仍有R02错分类；这是确认状态验收，不是属性准确率；额度9、模型尝试12 |
| [T15删除与缩略图](docs/reports/t15-experience.md) | 新增4后端+5前端测试；七张375×812截图无溢出 | 删除和照片使用临时库真实接口，编排为验收进程client层离线注入；不计新增真实模型验收 |

v3归因按样本分别统计：R单次IN=1；B的BENCH=3、T9依赖=6。B03的现有属性无法表达其外套断言，expect保持原样；B05/B10等待T9交互。不同分母不相加为“通过数/24”。[原文目录](docs/reports/raw/compose_v3/)包含每轮请求结果、重试反馈与聚合，可逐条复核。

## 验证与评测

```bash
make test
make lint
```

2026-12-02当前源码全量结果为429 pytest + 86 Vitest通过，lint及生产构建通过，来源见[任务板](docs/tasks.md)。单测使用离线注入覆盖失败路径，历史真实评测的B类走过滤→编排→client.chat；单元测试通过数与模型评测分母分别统计。

以下为已完成v3的溯源命令：

```bash
.venv/bin/python -m scripts.evaluate --repeats 3 \
  --recognition-dir docs/reports/raw/recognition_v2 \
  --output docs/reports/eval_v3.md --raw-dir docs/reports/raw
```

`--repeats`默认1，官方基线使用1；大于1仅对B类生效。`make eval`也是单次入口。已有报告或部分原文会触发拒绝覆盖，不发新模型请求；已提交的报告可直接读取。识别prompt最多到v2，本轮不出v3。

## 当前交付边界

- **已验证**：本地双服务、衣柜GET/PATCH/单品DELETE、规则筛选、真实编排API与方案页、硬约束校验、缺件卡、可关闭降级黄条、方案图片预览、375px截图及版本化评测；T15图片故障和编排注入边界单独标注。
- **照片建档已验证**：九张真实浏览器上传、识别、校正审计入库及卡片渲染；同draft重传不重复建档。375px无溢出，失败保留照片/占位可原地重试；所有上传均走逐件确认，置信度只辅助展示。
- **待完成**：T9换一套与排除交互；完整60秒演示尚未录制，仍缺T9交互。T12文档已整理，整体保持🟡。
- **未测量**：人工可穿率、HTTP端到端P95、完整首次建档耗时；不填写相应成效数字。
- **部署边界**：T14配置保留在独立codex/t14-ready分支，Docker未构建验证，未合入main；没有公开线上地址。本轮作品材料补齐不推进部署。

## 文件入口

| 文件 | 用途 |
|---|---|
| [AGENTS.md](AGENTS.md) | 项目约束与验收纪律 |
| [任务板](docs/tasks.md) | 进度和真实命令证据 |
| [决策](docs/decisions.md) / [技术方案](docs/03-MVP与技术方案.md) | 设计依据与当前实现边界 |
| [cases.json](cases/cases.json) | 唯一基准衣柜、过滤规则及用例断言 |
| [评测脚本](scripts/evaluate.py) | 重放识别、真实组合、失败注入与重复采样 |

## 仅本地开发：认领历史数据

T13迁移将无归属旧数据明确标为`legacy`，普通设备不能查询。新设备不会自动收到原有24件测试衣物。
以下脚本**仅本地开发**，不提供线上API；认领会把legacy四张业务表归到指定设备。先备份，再执行：

```bash
# 默认dry-run，只打印件数，不写库
.venv/bin/python -m scripts.claim_legacy --device-id <uuid>
# 明确确认后才执行
.venv/bin/python -m scripts.claim_legacy --device-id <uuid> --apply
```

新设备的开发基准衣柜可以用`.venv/bin/python -m scripts.seed --owner-id <uuid>`生成；默认`make seed`仍隔离归legacy，不对新设备公开。

设备数据清空接口：`DELETE /api/wardrobe/items`，必须带本设备`X-Device-ID`；删除四张业务表及照片，当日匿名额度保留至次日0点。[隐私说明](docs/08-隐私政策.md)。

T13已完成：[隔离/配额/确认报告](docs/reports/t13-data-isolation.md)。识别20张/编排30次按北京时间每日重置，设备清空保留当日匿名额度；对外ID不含设备UUID，业务响应禁止缓存。历史`scripts/e2e_probe.py`尚未适配设备头，不作为当前验收入口。
