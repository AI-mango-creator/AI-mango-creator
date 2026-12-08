# 短信认证开通与服务器授权

2026-12-06。

## 已验证结果

1. 号码认证控制台的短信认证、融合认证均显示“已开启”。赠送签名“恒创联众”和登录/注册模板 `100001` 可用。
2. 用户完成阿里云本人安全验证，创建 `WardrobeSmsRole`。其信任策略仅允许 `ecs.aliyuncs.com` 扮演角色。
3. 创建并绑定自定义策略 `WardrobeSmsVerifyOnly`；源码核对仅含 `dypns:SendSmsVerifyCode` 与 `dypns:CheckSmsVerifyCode`，资源 `*` 为这两个 API 的授权范围。控制台显示 1 次绑定成功、0 次失败。
4. 在 ECS `i-2zedhkvx7q998f7jgxjl`（39.105.35.227）授予该角色。
5. 云助手以 `wardrobe` 用户执行官方 IMDSv2 令牌流程，临时凭据返回 Success，必需字段齐全；没有输出或保存临时凭据内容。
6. 保存服务端 `data/sms-auth.json`，文件权限 0600；仅含角色、签名、模板及关闭的发送开关。初始发送额度 0。

云助手结果摘要：

```json
{"instance_role":"WardrobeSmsRole","temporary_credentials_available":true,"config_saved":true,"sms_sent":0,"sending_enabled":false,"config_mode":"0o600"}
```

`systemctl is-active wardrobe.service` 返回 `active`，同一命令的 HTTPS 健康检查成功，整个云助手命令成功退出。

## 尚未完成

登录页、后端账号会话、游客资料绑定和定位天气仍待按实施方案开发；本报告不表示 App 已可手机号登录。没有发送短信、购买套餐或调整 AI 额度，没有改动业务数据库。

## 官方参考

- 短信认证：https://help.aliyun.com/zh/pnvs/getting-started/sms-authentication-service-novice-guide
- ECS 实例角色：https://help.aliyun.com/zh/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance
- 元数据加固模式：https://help.aliyun.com/zh/ecs/user-guide/view-instance-metadata
