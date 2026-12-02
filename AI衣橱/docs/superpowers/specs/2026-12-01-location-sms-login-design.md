# T29 · 定位天气与手机号验证码登录

状态：设计待批准；2026-12-01。独立builder check已完成，三项实施缺口已补充。仅调研与文档，未修改产品代码、开通服务或发送短信。

## 需求与已有事实

用户要求首页右上角增加定位天气，并增加手机号＋短信验证码登录入口。用户已选择阿里云号码认证下的「短信认证服务」（尚未开通），以及资料归属手机号账号、换设备可查看、首次登录时确认迁移当前资料。

现有 React18/TypeScript/Vite、FastAPI、SQLite、本地 uploads 不变。Home右上角已有真实Open-Meteo天气，Weather页支持手动选城/七天预报，但没有GPS定位。各API现以X-Device-ID UUID为owner；衣柜/档案/私有照片/历史/收藏/OOTD/积分和社区作者均有对应空间。owner还参与文件路径、票据签名、匿名配额及硬删除。不能只在前端显示「已登录」或把手机号当作设备ID。

T28仍是临时5188磨砂预览，正式styles.css尚未改。T29不顺带落地T28或T25；接口和组件改动在原框架完成，5188预览可读取这些源文件变化。

## 范围与约束例外（待人类批准）

破例原因：用户明确要求真实手机号验证码登录和账号资料跨设备访问，原AGENTS §2禁止注册登录/多设备同步，T20也明确不扩展登录。限定开放T29：可选游客使用、中国大陆+86手机号验证码首次验证建账号、登录/退出/会话恢复、同一后端同一数据库下的账号私有数据跨设备访问、首次登录显式认领原有设备数据。阿里云短信认证仅后端原生REST，不装付费SDK或增加外部数据库。

影响面：身份解析、SQLite新增表、私人API访问、原匿名数据绑定、图片授权、积分/配额、隐私说明、登录页与天气入口。先单独提交AGENTS例外，再单独提交D17决策；其余产品约束保持。旧owner UUID不再是已绑定账号的访问凭证。全部模型调用仍只经client.py；短信是认证服务，单独后端适配，不进入LLM或消耗试穿预算。

不做密码/微信/Apple登录、找回及更换手机号、账号合并、多设备离线冲突同步、支付会员、自动公开分享、账号注销与手机号回收识别。只有同一服务上的设备共享；不承诺电脑离线仍可访问、不新增长期公网部署。

## 方案与取舍

已选：阿里云短信认证＋账号共享资料。实现建议为现有SQLite保存账号/会话/数据空间绑定，手机号验证后签发后端会话，复用现有数据API与文件布局。

1. 推荐「绑定原数据空间」：账号的canonical_owner_id指向一个原有或新建的UUID空间，所有身份解析经服务端会话；认领既有UUID后封闭原匿名入口。照片、外键、社区作者、历史ID、积分与配额原样保留，减少迁移中断风险。
2. 全量改写owner/搬照片：涉及外键触发器、写票据、配额hash、文件路径及进行中的任务，易漏改；本轮不采用。
3. 外部认证/云数据库平台：引入新托管平台和存储迁移，与既有技术栈和低维护成本不符；不采用。

其余具体参数为本方案建议，并非用户已单独确认。保留游客功能，只在「我的」提供明显的登录入口；登录不是首页强制门槛。

## 定位天气

- 首页右上角未选择地点时显示「定位天气」，用户点击后请求一次浏览器定位；成功后仍留在首页显示最低/最高温和天气。已有天气可进入原天气详情，详情增加「使用当前位置」按钮，手动选城保留。
- navigator.geolocation.getCurrentPosition，enableHighAccuracy=false，10秒超时、允许5分钟位置缓存；收到坐标验证范围并四舍五入至小数点后2位，传给已有后端预报API。默认显示「当前位置」，不假造城市名、不加逆地理编码供应商。
- 前端WeatherPlace表达手动城市或当前位置，城市搜索WeatherCity接口不变；不伪造正整数城市ID。定位状态与天气请求状态分开，旧请求取消/序号保护，切手动城市后旧定位回调不能覆盖新选择。
- 拒绝授权/位置不可用/超时/非安全上下文均中文提示，可重试或手动选城。未点击不弹定位权限，定位失败不以IP天气冒充GPS；已有天气保留并提示此次定位失败。
- 精确位置不落库，不进入LLM/日志，现有天气仅本次页面会话保留。更新设置中的「不采集GPS」旧文案，说明主动定位和第三方预报坐标用途。
- 浏览器定位要求安全上下文；本机localhost可以调试，手机实际使用需要可达的HTTPS地址和定位权限，不把普通局域网HTTP或GitHub源码页当作验收入口。

## 短信服务与开通

按 docs/12-短信认证开通指引.md 操作：实名账号→号码认证控制台开启短信认证及融合认证→选系统赠送登录/注册签名与模板→RAM用户两项最小权限→AccessKey仅配置后端。

- 固定dypnsapi.aliyuncs.com供应商原生签名HTTP，SendSmsVerifyCode＋CheckSmsVerifyCode；不拿百炼API Key发短信。
- 阿里云生成6位纯数字码，5分钟有效；发送时ReturnVerifyCode=false、AutoRetry=0，关闭自动发送重试。核验只接受Code=OK、Success=true且Model.VerifyResult=PASS；仅HTTP200或Success不能登录。
- 供应商调用≤10秒且无自动重试；超时或回包丢失不声称未扣费/发送成功。发送挑战先入库并占发送预算，未知结果保留占用；由冷却后新一次显式操作发起，不后台补发。
- 后端规范化+86大陆手机号，手机号仅在本次请求/供应商传输中使用。SQLite保存带服务端独立密钥的HMAC查询值和掩码，原始手机号/验证码/AccessKey不进URL、日志、数据库或前端构建。
- 发送挑战绑定手机号hash、浏览器认证上下文、用途、OutId、有效期和CSRF信息；禁止前端自行换手机号/挑战所属人。一次成功只能消费一次，同码并发不能重复建账号或签发无限会话。
- 每号码60秒重发间隔、1小时≤5次、每天≤10次；另有浏览器/IPhash与全站发送预算/日上限，SQLite原子预占并发不突破；不信任任意X-Forwarded-For。验证码每挑战最多5次核验，超时/成功/超次数后失效。所有拒绝中文化，不泄露账号是否存在。
- 当前没有短信费用授权：真实发送开关默认关闭、初始可发预算0，配置齐全也不发。后续另确认次数与人民币上限，再建立固定批次账本；不复用/重置T24/T27试穿账本，不依赖「有新人赠送」作免费假设。未配置明确提示服务未开通，不提供万能验证码或伪装已发送。

## 账号、会话与身份隔离

新增迁移011，只加账号、会话、短信挑战、发送限制/预算与首次认领凭据等表；每张表对应app/models.py模型，包含sources，现有字段/案例不改，test_db只扩展新表精确清单并保留旧断言。SQL无DROP/删列。

- accounts：独立随机账号ID、唯一phone_hmac、phone_masked、canonical_owner_id（初始可空）、状态/创建时间。手机号不是owner或公开社区作者ID。
- 会话：随机≥256bit不可预测token，数据库只存token摘要。HttpOnly、SameSite=Lax、Path=/api、host-only cookie；正式HTTPS必用Secure，本机开发例外明确限定localhost。绝对有效期30天，退出服务端撤销，响应均no-store。账号上下文和CSRF放内存，不将会话token存localStorage。
- 同源请求、合法Origin及绑定会话的CSRF校验涵盖登录/发送/退出/认领和已登录后的所有业务写接口；GET不创建业务资料或计费任务；沿用既有试穿任务GET查询的限定例外：可更新只读轮询租约/状态缓存和下载已有结果，不能新建生成或扣生成预算。反向代理来源和公开origin显式配置，不信任客户端任意Host/转发头切换安全策略。
- 登录时由会话取canonical_owner_id，忽略前端传来的owner选择。无cookie＋任意X-Device-ID不得访问已认领空间；会话失效/不合法返回401，不静默退回游客而显示另一份资料。账号A不可读B的私有图、记录、票据、删除接口；公开社区副本沿用原可见性。
- 私人API统一身份解析，图片也走授权API，不新增/uploads静态直出。所有旧API测试仍覆盖原游客功能。cookie路由与业务依赖要共用同一个可覆写Database路径，不能测试用临时库、认证却误读实际库。
- 前端启动先读认证上下文，再加载私有页面和每日签到；身份切换暂停写入/取消旧请求、清历史导航/旧数据与ObjectURL，然后重新挂载页面。多标签页身份变化以focus/广播通知重新确认；所有私有请求同时携带页面期望的身份版本，后端与实际cookie会话不匹配时拒绝409/401，阻止旧A页面用新B cookie提交旧操作。读响应也包含身份版本，前端丢弃旧版本响应。/auth/session是用于恢复当前上下文的受限入口，不能在身份版本冲突时继续返回业务资料。迟到的账号A响应不得写入B视图。
- 匿名header原为随机能力标识，新增浏览器guest上下文cookie与短期认领票据。GET /auth/session可无业务写入地签发HMAC保护的guest cookie与CSRF上下文，只为未绑定的合法guest空间签发；不得据此创建积分或其他业务记录。票据在登录发起前绑定当前guest UUID，服务端校验浏览器cookie与挑战一致；迁移API不接受任意源owner。旧匿名UUID的历史访问能力无法提升为强身份保证，账号认领后所有匿名访问必须立即封闭。

## 首次资料认领与退出

- SMS核验通过先得到仅可进行认证/迁移选择的pending会话。账号尚未初始化且当前guest有资料时，显示真实统计摘要：「将当前衣橱/档案/历史等绑定到此手机号，之后需登录访问」。明确选择「迁移并登录」或「暂不迁移」。选择前不签到，不为新账号生成任何业务资料。
- 确认迁移：持guest owner锁及SQLite写事务，重新验证挑战、账号仍空、空间尚未绑定其他账号，然后将账号指向原UUID。原空间内容/ID/照片/社区作者/积分/日额度均不复制、不改写、不叠加。事务失败全部回滚；同请求幂等；同guest不能被两个号码认领。
- 上传/生成/清空等写入未完成时不进行认领。普通请求获取owner_lock后需要再次核对身份许可，防止认领/退出与已排队匿名写入竞态；认领后任何晚到匿名请求都不能修改账号空间。正在处理的试穿明确等待任务稳定，不迁移中途改变归属。
- 暂不迁移：新账号使用新空间，本设备原游客资料不删除。已有资料的账号登录使用原账号空间，本机游客资料保留，不自动覆盖/合并，页面解释当前账号已有资料；任意多份空间合并延期。
- 退出撤销该会话并清前端缓存。原guest空间如已被认领，浏览器换新guest UUID；未被认领的本机guest空间可恢复。绑定关系独立于可清空业务数据，清空不能让原UUID重新公开。Settings按身份显示「清空当前账号全部资料」或「清空本设备全部数据」，账号清空明确影响其他已登录设备。
- 认领沿用原匿名/试穿日额度与每日积分领取，同一账号多设备不能多领每日积分；全站AI额度、供应商固定预算原账保留。账号首次没有迁移时的当天guest消耗也须有设备级防重领/防重置保护，不借登录切换重置设备已用的AI/积分限制；跨设备积分以账号为唯一领取单位。限额细节以现有阈值为基线，不扩大配额。
- 浏览器quota_anchor与guest owner/登录session解耦，是服务端签名的持久HttpOnly Cookie，认领、切账号和退出都不轮换。首次建立anchor时原子接续当前guest当天已有额度/领取状态；之后在同一SQLite事务中同时检查并预占账号（游客则owner）与anchor额度，双重计算一次物理调用而非重复扣全站统计。全站总量从实际调用记账计算，不能把anchor影子计数再求和。同设备不同账号、跳过迁移、退出新guest均不能通过换身份重置当天额度；同一账号不同设备仍共享账号日上限和每日一次积分。清浏览器Cookie/存储仍可能重建设备身份，不声称可强识别物理设备；手机号账号限制与全站预算继续有效。

## 接口与页面

建议接口：GET /api/auth/session；POST /api/auth/sms/send；POST /api/auth/sms/verify；GET /api/auth/migration-preview；POST /api/auth/claim-guest；POST /api/auth/skip-migration；POST /api/auth/logout。响应模型统一app/models.py，不暴露session token或原手机号，GET session只恢复/返回认证上下文，不签到或生成业务资料。

「我的」游客显示「手机号登录」，设置显示登录状态；登录页只含手机号、验证码、获取验证码冷却、登录按钮、返回和简短使用说明入口。登录/迁移/错误页面按375×812无横向溢出，loading/empty/error真实；短信未开通是可读配置提示，测试假响应不进入日常make dev。退出不会删除资料。

## 分段文件范围（批准后连续实施，每段≤8代码/配置文件）

先AGENTS独立提交、D17独立提交，再按以下顺序。文档、报告、CHANGELOG不计代码上限。若实际需要第9个文件，先拆分并记录，不硬塞。

A 定位天气（8）：web/src/lib/weatherApi.ts、weatherApi.test.ts、geolocation.ts、geolocation.test.ts、web/src/App.tsx、pages/Home.tsx、pages/Weather.tsx、web/src/styles.css。
B 存储与短信基础（8）：app/models.py、app/migrations/011_phone_auth.sql、app/services/auth.py、app/services/sms.py、app/tests/test_auth.py、app/tests/test_sms.py、app/tests/test_db.py、.env.example。
C 身份解析/路由（6）：app/main.py、app/routers/auth.py、app/routers/wardrobe.py、app/services/auth.py、app/tests/test_auth_api.py、app/tests/test_owner_isolation.py。
D1 资料认领与锁（7）：app/services/auth_migration.py、app/services/auth.py、app/routers/auth.py、app/db.py、app/routers/wardrobe.py、app/tests/test_auth_migration.py、app/tests/test_owner_isolation.py。
D2 账号/设备双限额（8）：app/db.py、app/services/personal.py、app/routers/personal.py、app/routers/wardrobe.py、app/routers/outfits.py、app/services/auth.py、app/tests/test_auth_quota.py、app/tests/test_personal_api.py。
E 登录页面/API（4）：web/src/lib/authApi.ts、authApi.test.ts、pages/Login.tsx、web/src/styles.css。
F 全站会话/设置接线（6）：web/src/App.tsx、web/src/lib/deviceId.ts、deviceId.test.ts、web/src/pages/My.tsx、pages/Settings.tsx、web/src/lib/authSession.test.tsx。
G 同源访问/端到端收尾（最多6）：scripts/share.py、app/tests/test_share.py、app/main.py、app/tests/test_auth_api.py、web/src/lib/authSession.test.tsx、web/src/pages/Settings.tsx。无长期部署、无GitHub自动同步。

每段make test及make lint，最终npm --prefix web run build与git diff --check；现有134冻结项、prompt/cases及LLM调用规则保持，不删除/skip/放宽测试。

## 验收与证据

1. 定位成功/拒绝/超时/无API/无安全上下文、手选与定位竞态、真实天气预报；浏览器注入坐标的测试明确标注，不能称真实GPS定位通过；本人手机授权的真实定位另列。
2. 短信协议离线测试可mock供应商，但真实App无mock验证码；未授权发短信保持0，最终必须列「真实短信尚未验收」直到账号/密钥/预算与接收号码齐备。
3. 两浏览器上下文同一手机号可看同一衣物/档案/头像/私有试穿与OOTD；不同手机号/匿名UUID访问全部私有资源拒绝。原访客数据未经确认不归户；已绑定空间匿名不可再读；两手机号同时认领同guest至多一个成功。
4. 重复验证码/错码/过期/5次失败/限流、发送超时保留预算、回包丢失、并发双验码、CSRF/Origin、会话过期退出、多标签页和迟到请求、进行中任务、绑定空间清空后仍不可匿名访问。
5. 认领前后照片文件和资料数量/ID/配额/积分/社区作者一致；交易失败不丢数据，不移动真实用户文件。跨设备同日签到只一次，登录退出不重置试穿预算。所有迁移/破坏性操作先用隔离测试库与许可素材验收。
6. 375×812、480实际查看首页天气、登录三态、迁移确认、我的/设置/衣橱与详情返回；保留导航和品牌，保存截图与命令输出。T28预览不作为正式样式完成证据。
7. 更新docs/tasks.md状态和实测证据、CHANGELOG及docs/reports/t29-location-sms-login.md，区分已实现、离线通过与真实未验收。

## 独立审查修订

审查员只读核对方案和现有服务，未改文件、未联网或发短信。指出并采纳三项：跨标签页cookie身份切换增加请求/响应身份版本；配额anchor独立于退出后轮换的guest UUID；保留既有试穿GET查询的内部状态缓存例外。另按自查把D拆成D1认领与D2双限额，避免漏列个人积分和搭配调用入口。以上均为本方案的实施决定，无需用户额外选择技术细节。

## 官方参考（2026-12-01调研）

- https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API
- https://help.aliyun.com/zh/pnvs/getting-started/sms-authentication-service-novice-guide
- https://help.aliyun.com/zh/sms/product-overview/selection-guide-for-short-message-service-and-sms-verification-service
- https://help.aliyun.com/zh/pnvs/developer-reference/api-dypnsapi-2017-05-25-sendsmsverifycode
- https://help.aliyun.com/zh/pnvs/developer-reference/api-dypnsapi-2017-05-25-checksmsverifycode
- https://help.aliyun.com/zh/ram/user-guide/create-an-accesskey-pair
