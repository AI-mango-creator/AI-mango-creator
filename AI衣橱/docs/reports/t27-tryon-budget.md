# T27 · 人类授权追加3次试穿

2026-11-30，用户在明确获知原3次耗尽后，批准“再追加3次”；沿用提出的新增费用上限3元。此任务只增加额度，不自动试穿。T25仍待设计批准。

## 文件与行为

- AGENTS.md：独立提交585a1b7，记录追加批次与新增费用边界，保留原已用记录/单设备每日3次。
- docs/decisions.md：独立提交028da52，记录D16.1追加决定和3代码文件范围。
- app/db.py：仅接受已批准的固定t24-initial与t27-20261130两批；跨库事务内选取活动批次并扣次；显式operator初始化新批，不暴露HTTP发额度接口、不按日期/设备重置。
- app/services/tryon.py：返回当前授权批次余量；用完后明确中文提示并禁用新生成。
- app/tests/test_tryon_budget_extension.py：新增3项回归，验证原额未满/丢失拒绝、初始化幂等、并发跨库设备最多3次、重启不重发和配置用完提示。
- docs/tasks.md、CHANGELOG.md、本报告及t27-checks.txt：实际状态和证据。

无数据库结构变化，无迁移；沿用TryonProviderBudget每批3次/300分的模型与表约束，无WardrobeItem/cases字段变化。原有测试不修改，不改变生成模型、张数、提示词、前端与其他AI配额。

## 验证

新增回归先3 failed（追加能力不存在），后9项相关测试通过。最终命令及输出详见[t27-checks.txt](t27-checks.txt)：

```text
make test
428 passed in 4.24s
 Test Files  13 passed (13)
      Tests  84 passed (84)
make lint
All checks passed!
npm --prefix web run build
✓ built in 396ms
```

检查后备份真实库到忽略目录data/backups/t27-before-grant.db，显式追加一次，数据库记录：

```text
t24-initial: spent=3, unit_fen=20, limit_fen=300
t27-20261130: spent=0, unit_fen=20, limit_fen=300
```

现有8000真实配置接口GET200、enabled=true、remaining=3；375×812独立浏览器读取同一后端显示“阿里云万相 wan2.7-image · 本轮剩余3次”，width=scrollWidth=375。未点击收费提交，并在浏览器防御性拦截任何意外生成POST。截图仅本机忽略路径data/verification/t27-2026-11-30/budget-ui.png，不包含人物照片。

134个冻结文件哈希全不变，git diff --check通过。真实生成0次；没有检查或宣称阿里云账户实付账单/免费余额。本轮仅额度变更，没有重测上传/生成结果三态，相关回归与T26证据仍保留；新批用完的配置错误状态由新增测试覆盖。

## 价格及边界

核对[官方价格](https://help.aliyun.com/zh/model-studio/model-pricing)：北京wan2.7-image仍0.20元/张，固定每次n=1，新增3张按付费估算0.60元，低于本次3元预算；这不是实际扣费证明。此前3次记录不减少，新批没有自动退款或按日续期。单设备每天3次限制保持，若当天已达到该上限需次日使用剩余全局额度。新增额度之后若用户自行试穿，余量会据实减少；本报告记录的是开放时状态。
