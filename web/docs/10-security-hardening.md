# 10 · 安全加固说明

> 针对黑盒测试报告的安全项。全部是后端小改动，没有新增登录 UI/账号体系。

## 已修

| 报告项 | 处理 |
|---|---|
| `/api/corrections` 匿名可读全部反馈（含 contact） | GET 改为必须带 `X-Review-Token`；POST 保留公开反馈，但限流、只保留 500 字内字段 |
| 管理 token 可无限尝试 | 同一 IP 5 分钟内失败 8 次后返回 429；成功后清零 |
| 无安全响应头 | 统一加 `X-Content-Type-Options`、`X-Frame-Options: DENY`、`Referrer-Policy`、`Permissions-Policy`、CSP |
| CORS 过宽 | 默认不发 CORS；只有显式设置 `CORS_ORIGIN` 才允许对应来源；OPTIONS 同步 |
| 服务器版本/堆栈泄露 | 业务异常不返回 traceback；保持统一错误信封 |

## 未修 / 需要条件

### 1. 全站 HTTP，无 TLS

这是当前最大的传输安全问题：token 在 HTTP 明文里。

需要：

- 一个域名（如 `wenmai.example.com`）；
- 域名解析到 `<YOUR_SERVER_IP>`；
- 腾讯云/服务器放行 443；
- 用 Caddy/Let's Encrypt 或 Nginx + certbot 配证书。

没有域名时，不建议用自签名证书（浏览器会警告，答辩体验差）。  
**在有域名之前，不要把管理 token 发给无关人员，也不要在公共 Wi-Fi 下操作管理页。**

### 2. 登录/账号体系

当前仍然是 token，不是账号密码。按你的要求没有加复杂前端登录。  
如果以后要多人协作，建议接学校统一认证或简单的 HTTP Basic + 反向代理，而不是自己写账号表。

## 相关代码

- `backend/server.py`：`Handler.end_headers`、`_check_token`、`_limited`、`/api/corrections`
- 环境变量：`IMPORT_TOKEN`、`REVIEW_TOKEN`、`CORS_ORIGIN`

## 验证

```bash
curl -sI http://<YOUR_SERVER_IP>:5008/ | grep -Ei 'x-frame|x-content|referrer|content-security'
curl -s -o /dev/null -w '%{http_code}\n' http://<YOUR_SERVER_IP>:5008/api/corrections
# 期望 401
curl -s -o /dev/null -w '%{http_code}\n' \
  -H 'X-Review-Token: <REVIEW_TOKEN>' \
  http://<YOUR_SERVER_IP>:5008/api/corrections
# 期望 200
```
