## AICodeMirror 积分查询与钉钉通知 CLI

一个用于登录 AICodeMirror，抓取仪表板积分并通过钉钉自定义机器人发送提醒的命令行工具。支持可选的“加签”方式，以及按阈值 `MIN_CREDIT` 触发“积分不足”提醒。

### 功能概览
- **登录并抓取积分**：自动访问 `/api/auth/csrf`、`/api/auth/callback/credentials`、`/dashboard`，解析当前积分与总积分。
- **钉钉机器人推送**：支持仅 `access_token` 或 `access_token + 加签` 两种配置。
- **阈值控制**：当当前积分 `<= MIN_CREDIT` 时发送“积分不足提醒”；未配置或不可解析时默认总是推送（保持兼容）。

### 目录结构（关键文件）
- `credit_cli.py`：主命令行程序。
- `requirements.txt`：依赖清单。
- `.gitignore`：忽略本地环境、缓存、日志等。

### 前置条件
- Python 3.8+（建议 3.10+）。
- 可访问 AICodeMirror 与钉钉开放接口的网络环境。

### 安装
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

### 配置环境变量（.env）
在项目根目录创建 `.env` 文件（已在 `.gitignore` 中忽略）。你也可以先从示例复制：
```bash
cp .env.example .env
# Windows PowerShell
copy .env.example .env
```
然后按需填写以下变量：
```env
# 必填：钉钉自定义机器人 access_token
DINGTALK_WEBHOOK_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# 选填：若你的机器人开启“加签”，需同时配置
DINGTALK_SIGN_SECRET=SECxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# 选填：积分阈值，只有当 current <= MIN_CREDIT 时才推送
# 未配置或不可解析（非整数）时，保持“总是推送”的兼容行为
MIN_CREDIT=50
```

加签签名算法遵循钉钉官方文档（HMAC-SHA256 对 `timestamp\nsecret` 签名，结果 Base64，并以 `timestamp`、`sign` 作为查询参数追加到 webhook）：
[`https://open.dingtalk.com/document/orgapp/custom-robots-send-group-messages`](https://open.dingtalk.com/document/orgapp/custom-robots-send-group-messages)

### 使用
```bash
python credit_cli.py <用户名> <密码> --base-url https://www.aicodemirror.com
```

执行后：
- 终端会打印“当前积分/总积分”。
- 当满足推送条件时，会向钉钉群发送文本消息，标题为“AICodeMirror 积分不足提醒”。

示例输出：
```text
当前积分: 42
总积分: 1000
```

### 推送与阈值逻辑说明
- 若设置了 `MIN_CREDIT` 且为整数：当 `current <= MIN_CREDIT` 时推送。
- 若未设置或不可解析：默认仍会推送（与历史行为兼容）。
- 推送失败会在终端输出提示（例如未配置 token、网络异常等）。

### 定时任务（可选）
以 cron 为例（Linux/macOS）：
```bash
crontab -e
```
加入一条（每小时第 5 分执行）：
```cron
5 * * * * cd /Users/<you>/Project/maxoyed/aicodemirror-credit-notify && /Users/<you>/Project/maxoyed/aicodemirror-credit-notify/.venv/bin/python credit_cli.py <用户名> <密码> --base-url https://www.aicodemirror.com >> logs/cron.log 2>&1
```
提示：确保 `.venv` 路径与项目路径正确，建议将日志重定向到 `logs/`（该目录可在 `.gitignore` 中已忽略）。

### 故障排查
- **登录或抓取失败**：检查用户名/密码是否正确、是否需要额外二次验证、网络是否可达、`--base-url` 是否正确。
- **未能提取到积分信息**：网站页面结构可能变动；可将 `dashboard` HTML 保存排查或提供给维护者更新解析逻辑。
- **钉钉推送未成功**：检查 `.env` 中 token/secret 是否正确、网络是否可达、机器人是否在群内、是否命中安全设置（关键字、IP 等）。
- **代理/公司网络**：可能需要配置系统/环境代理，或在允许的网络环境下执行。

### 开发说明（简要）
- Webhook URL 根据环境变量动态拼接；若配置了 `DINGTALK_SIGN_SECRET` 则自动加上 `timestamp` 与 `sign`。
- 请求体采用 `{"msgtype": "text", "text": {"content": "..."}}` 格式；响应 `errcode == 0` 视为成功。

### 参考
- 钉钉自定义机器人发送群消息文档：[`https://open.dingtalk.com/document/orgapp/custom-robots-send-group-messages`](https://open.dingtalk.com/document/orgapp/custom-robots-send-group-messages)


### 许可证
本项目采用 MIT License，版权归属 © 2025 maxoyed。
详情参见 [LICENSE](./LICENSE)。


