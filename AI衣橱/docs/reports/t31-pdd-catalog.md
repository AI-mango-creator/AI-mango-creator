# T31 单款授权商品接入记录

2026-12-02，用户确认 KELME 马甲主图已获展示及 AI 试穿授权。本次接入本机 App，使用现有目录导入和阿里云试穿入口。

## 商品及展示

- 商品 ID 为 `577127720549`，目录 ID 为 `pdd-577127720549`，归类上装并带男装标签。
- 官方商品详情核验快照为拼团 219 元、券后 218 元，核验日 2026-12-02。页面显示核验日期，实际价格和领券条件以商品页为准。
- 商品页为 https://p.pinduoduo.com/TpXk2pfS?sc=EFAC 。
- 授权主图来源为 https://img.pddpic.com/open-gw/2024-01-03/193fd11e-f425-44e0-9b7d-172ce64aed0b.jpeg 。本机保存原始 800×800 JPEG，43210 字节，SHA256 为 `7b24174f22f042f798a62c50e52ea7f553fa93271e2004ccb634874d482203e9`。
- 本款商品图仅接入阿里云试穿。更换其他提供方后，页面停用生成入口，后端也会拒绝提交。

## 项目文件

| 文件 | 用途 |
|---|---|
| app/models.py | 定义并验证来源链接、价格快照与商品展示结构 |
| app/migrations/011_experience_offers.sql | 增量保存商品展示信息 |
| scripts/import_tryon_catalog.py | 复用目录导入，支持重复导入和按核验日更新 |
| app/services/tryon.py | 返回目录信息并约束授权试穿提供方 |
| app/tests/test_db.py | 验证旧目录兼容、图片一致性、无效价格和链接及提供方限制 |
| web/src/lib/tryonApi.ts | 定义前端商品信息及价格展示 |
| web/src/pages/Home.tsx | 首页展示来源、价格与男装筛选 |
| web/src/pages/ProductDetail.tsx | 展示商品链接并连接试穿流程 |
| docs/tasks.md、CHANGELOG.md | 记录任务状态和影响范围 |

## 本机数据与重新导入

授权图片及导入清单保存于 Git 忽略的 `data/catalog-imports/pdd-577127720549/`。Git 源码提交包含导入能力，其他环境需要另行准备授权素材并执行导入。本次商品价格采用核验快照，后续更新通过相同导入入口完成。

在本机项目根目录执行以下命令可以校验或重复导入。

```sh
.venv/bin/python -m scripts.import_tryon_catalog data/catalog-imports/pdd-577127720549/manifest.json
.venv/bin/python -m scripts.import_tryon_catalog data/catalog-imports/pdd-577127720549/manifest.json --apply
```

重复导入输出 `{"checked": 1, "inserted": 0}`。图片由自有后端读取本地文件，试穿提交沿用现有配额、主动确认和照片处理流程。

## 实测证据

- `make test` 输出 `429 passed`、`Test Files 15 passed (15)`、`Tests 86 passed (86)`。
- `make lint` 输出 `All checks passed!`，TypeScript 检查退出码为 0。
- `cd web && npm run build` 成功构建。
- 本机目录、详情、主图及前端页面均返回 200，主图 SHA256 与核验原图一致。
- 375×812 浏览首页、男装筛选、空分类和商品详情，页面内容宽度为 375。隔离预览验证慢响应及 503 下的加载和重试入口。
- 隔离数据库、测试照片和替身提供方验证试穿 POST 返回 202，类别为 tops，服饰图字节一致。提供方限制回归先失败、修复后通过。
- 本次实测使用测试替身验证生成提交，本机真实试穿预算显示剩余 2 次。真实供应商生成与效果图仍待用户主动提交体验。
