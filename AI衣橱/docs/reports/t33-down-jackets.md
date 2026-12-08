# T33 十件男女款羽绒服云端导入

2026-12-05。用户要求从拼多多选取并导入10件150～1500元羽绒服；按男款5件、女款5件执行。用户明确确认本批商品图已获App展示及提交阿里云AI试穿的授权。

## 实际导入商品

以下为官方接口核验的拼团价格快照，具体SKU、当前价格及购买条件以商品页为准。

| 类别 | 商品 | 价格 | 商品链接 |
|---|---|---:|---|
| 男款 | 【捡漏】李宁正品轻薄羽绒服男款保暖鸭绒运动连帽抗风防寒保暖 | ¥398.88 | [商品页](https://p.pinduoduo.com/VXIkWfoY?sc=EFAC) |
| 男款 | 【骆驼】男装羽绒服男2026冬季新款连帽加绒加厚保暖防寒面包服外套 | ¥499.00 | [商品页](https://p.pinduoduo.com/rnJkjV5N?sc=EFAC) |
| 男款 | 【樊振东同款】安踏防泼水多彩羽绒服男冬短款鸭绒外套连帽运动服 | ¥228.15 | [商品页](https://p.pinduoduo.com/HP8kjbGQ?sc=EFAC) |
| 男款 | 【adidas】 600蓬连帽鸭绒保暖运动休闲面包羽绒服男款沙漠棕JV6189 | ¥445.00 | [商品页](https://p.pinduoduo.com/xO2kWtVs?sc=EFAC) |
| 男款 | 【361°】男士连帽羽绒服2026秋冬防风保暖不臃肿通勤御寒短款羽绒服 | ¥289.99 | [商品页](https://p.pinduoduo.com/dMSkWTLm?sc=EFAC) |
| 女款 | 【YAYA】鸭鸭雪花2026新休闲时尚简约短款云朵小个子羽绒服女冬季连帽 | ¥329.00 | [商品页](https://p.pinduoduo.com/QQykeBN9?sc=EFAC) |
| 女款 | it:CHOCOOLATE美式短款羽绒服女秋冬季小个子加厚面包服90白鸭绒 | ¥698.00 | [商品页](https://p.pinduoduo.com/DXekDBz2?sc=EFAC) |
| 女款 | 【Gap】女装秋季款胶印logo宽松立领短款羽绒服休闲外套793715 | ¥310.00 | [商品页](https://p.pinduoduo.com/2tQkjqcD?sc=EFAC) |
| 女款 | 【元气泡芙系列】坦博尔2026年新款羽绒服女短款连帽保暖蓄热外套 | ¥532.00 | [商品页](https://p.pinduoduo.com/dR8kSMPF?sc=EFAC) |
| 女款 | 【陈都灵同款】轻松／森马羽绒服女冬防泼水90绒子2026新款长外套 | ¥518.99 | [商品页](https://p.pinduoduo.com/4qLkoHKN?sc=EFAC) |

## 获取与校验

- 复用已绑定的多多进宝应用和备案PID，通过官方网关调用商品搜索、商品详情与链接生成接口。首次搜索未携带PID被拒绝，补齐后成功；男款26条、女款30条候选，经标题与详情筛选剔除棉服、童装和重复款。
- 商品详情接口以单个goods_sign核验，保存商品ID、标题、价格和官方主图；推广链接逐款生成，不通过爬虫抓取App页面。没有修改账户权限或增加交易功能。
- 原海澜之家候选主图、缩略图及所查相册图片均为现有预检不支持的透明PNG，改选同价格区间的361°男款。该款搜索价269.99元，详情核验价289.99元，按详情价格导入。
- 最终价格228.15～698元，10个商品ID唯一，男款5/女款5；全部归入上装，男款带menswear标签。女款在全部/上装展示，本轮没有新增女装筛选按钮。
- 10张授权主图均通过现有图片和阿里云输入格式预检，总计1,587,040字节。格式预检不代表试穿生成效果验收，本轮没有提交收费生成。
- 图片由ECS直接从官方图片域名下载到自有文件系统，页面继续调用自有后端图片接口；PDD密钥未传入前端或云端。

## 云端执行证据

在现有专用服务用户下运行现有目录导入器，写入前使用SQLite备份接口保存云端数据库，素材SHA256全部核对。目录由2项增加为12项，原两项保留。

```text
dry_run: {checked: 10, inserted: 0}
asset_hashes_checked: 10
first_import: {checked: 10, inserted: 10}
repeat_import: {checked: 10, inserted: 0}
catalog_before: 2
catalog_after: 12
private_counts_unchanged: [57, 1]
budget_unchanged: [[t24-initial,3,20,300],[t27-20261130,1,20,300]]
integrity: ok
```

云端清单和素材目录：`/opt/wardrobe/shared/data/catalog-imports/down-jackets-20261205/`，备份位于同一data目录下的backups，仅服务用户可读。本机保留核验原始响应、最终清单和10张实际服务图片于Git忽略的 `data/catalog-imports/down-jackets-20261204/`；没有重新启用本机旧账本或将这些商品加入私人衣橱推荐。

## 实测验证

```text
Live catalog products: 12; new products: 10; men/women: 5/5
Validated prices/links/self-hosted images: 10
Total new image bytes: 1587040
Local manifest dry-run: {'checked': 10, 'inserted': 0}
Remaining trial budget: 2
make test
429 passed in 5.17s
Test Files 15 passed (15)
Tests 86 passed (86)
make lint
All checks passed!
tsc --noEmit: exit 0
```

- HTTPS公网目录12项，10件新品的ID、价格、商品链接和男款标志与官方详情核验记录一致；逐件下载自有后端图片并重新通过格式预检。
- 375×812实际查看全部目录及12张已加载图片，innerWidth/scrollWidth均为375；男装筛选6项，含本次5件及原马甲。
- 实际打开361°商品详情，显示289.99元、2026-12-05核验、正确拼多多短链、剩余2次试穿；未选人物照或触发生成。
- 实际看到详情加载态、帽子分类空态并返回全部目录。已有错误处理代码未变，本轮没有在生产环境注入故障。
- 本轮仅修改运营数据与文档，未改前后端代码或生产包，未重复构建。

## 连接问题与边界

- 本机到云端和图片CDN一度出现TLS连接中断，云助手也报Network Error；查到青山全局模式和虚拟网卡接管。经用户明确允许，临时切换规则模式后重新打开控制台成功，完成后已恢复原全局模式。未改系统代理开关、虚拟网卡开关或TLS校验。
- 手机入口：[算法衣橱](https://39.105.35.227/)。本机全局代理曾影响访问；手机可用正常直连网络打开。手机实机尚未验收，不把浏览器375px检查称为真机验收。
- 导入的是已授权体验目录，不是私人衣橱单品；未新建自动定时选品同步，不消费剩余试穿次数。
- 价格为核验日快照，不承诺实时库存、所有SKU同价或优惠一直有效。
- 项目在执行期间被移动到 `/Users/yuanying/Desktop/简历/算法衣橱`；本次验证与文档归档使用新位置。
