# codex_subscription_client

[![CI](https://github.com/gitliu-my/codex_subscription_client/actions/workflows/ci.yml/badge.svg)](https://github.com/gitliu-my/codex_subscription_client/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

将用户自己的 ChatGPT/Codex 订阅封装为 Python SDK 和仅监听本机的
OpenAI-compatible API，并提供命令行工具与浏览器管理页面。

> [!IMPORTANT]
> 这是非官方实验项目，与 OpenAI 无隶属或背书关系。它使用 Codex 客户端采用的
> OAuth 和后端协议；这些接口不是稳定的第三方公共 API，可能随时变化或停止工作。
> 使用前请自行确认账号、订阅和适用条款允许你的使用方式。不要共享 token、转售
> 账号或用它绕过订阅限制。

当前版本：`0.15.0`（alpha）。项目不依赖本机 Codex CLI，也不经过模型中间商。

## 功能

- OAuth Authorization Code + PKCE 网页登录。
- 本地保存 access/refresh token，并在过期时刷新。
- 实时查询当前账号和客户端 profile 可用的订阅模型。
- [用量统计、请求日志、模型健康、应用配额与可选多节点协作](#用量与配额)。
- 文本、图片和结构化 function calling。
- Python SDK。
- 本地 `/v1/models`、`/v1/responses`、`/v1/chat/completions` 和 `/v1/images/generations`。
- 应用 Key 自助查询：`/v1/usage/view`、`/v1/usage` 和 `/v1/usage/stats`。
- 每个应用独立 API Key，可从 CLI 或本机管理页创建、查看、复制、重命名、
  配置模型/推理档位白名单、禁用和删除；应用 Key 原始值保存在系统安全存储中。
- 宽屏管理 UI：登录、模型选择、服务启停、图片输入，以及订阅直连/本地 API
  双路径测试。
- 终端方向键配置向导，CLI 与浏览器管理页共用默认模型和推理档位。
- macOS arm64 与 Linux x86_64 独立终端程序，使用时不需要 Python 或虚拟环境。

## 快速开始

### Homebrew 安装

首个发布目标是 Apple Silicon macOS。Homebrew 6 需要显式信任第三方 Tap 中的
Formula：

```bash
brew tap gitliu-my/tap
brew trust --formula gitliu-my/tap/csub
brew install gitliu-my/tap/csub
```

更新并重启后台 API：

```bash
brew update
brew upgrade csub
csub --version
csub restart
```

发布维护流程见 [docs/RELEASING.md](docs/RELEASING.md)。

### Linux x86_64 安装

Ubuntu 等 x86_64 Linux 服务器可以安装到当前用户的 `~/.local`，不需要 sudo：

```bash
curl -fsSL \
  https://raw.githubusercontent.com/gitliu-my/codex_subscription_client/main/scripts/install_linux.sh \
  | sh
export PATH="$HOME/.local/bin:$PATH"
```

无桌面服务器执行 `csub login` 时会自动使用手动回调模式。打开终端打印的授权地址，
授权结束后即使浏览器显示无法访问 `localhost`，也只需复制地址栏中的完整地址并粘贴
回终端，不需要在服务器开放 OAuth 端口：

```bash
csub login
csub status
csub models
```

从本机安全访问服务器上的管理页，可以建立 SSH 隧道：

```bash
ssh -L 8320:127.0.0.1:8320 user@server
csub ui --no-browser
```

随后在本机浏览器打开 `http://127.0.0.1:8320`。API 端口同样可以使用
`ssh -L 8317:127.0.0.1:8317 user@server` 转发。

### 从源码运行

```bash
git clone https://github.com/gitliu-my/codex_subscription_client.git
cd codex_subscription_client
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
```

`-e` 是 editable install，修改源码后不需要重复安装。

登录并查看当前订阅实际开放的模型：

```bash
csub login
csub status
csub models
```

直接运行 `csub` 会正常显示命令帮助，不会报缺少参数。`csub status` 同时显示
登录状态、默认模型、本地 API 地址和服务状态；服务状态可能为 `running`、
`stopped`、`key_mismatch` 或 `port_in_use`。

后台启动、停止或重启本地 API：

```bash
csub start
csub status
csub restart
csub stop
```

UI 和这些命令管理同一个后台 API。关闭浏览器或终端管理页不会
停止 API；服务日志保存在 `~/.codex_subscription/api.log`。如果本机存在执行
`csub serve` 的 `~/Library/LaunchAgents/com.gitliu-my.csub-api.plist`，`start` 和
`stop` 会分别加载和卸载该守护任务，同时保留 plist 文件及其备用机配置。
执行 `csub logout` 会先停止本地 API，再删除 OAuth token。

使用方向键选择并保存默认模型和推理档位：

```bash
csub config
```

用 `↑`/`↓` 或 `j`/`k` 移动，回车确认，`q` 或 Esc 取消。模型列表来自当前
订阅的实时接口，并补充当前账号在当前后端显式验证过的模型；第二步显示返回或实测过的推理档位。配置保存后，终端
`ask`、`serve` 和浏览器管理页会共用这套默认值。

脚本环境可以跳过交互菜单：

```bash
csub config \
  --model gpt-5.6-luna \
  --reasoning-effort medium
```

新安装默认使用 `gpt-6-luna` / `high`，升级不会覆盖已保存的设置。
上游会按客户端版本返回不同的模型目录。可用
`CODEX_SUBSCRIPTION_CLIENT_VERSION=0.178.0 csub models --no-login` 临时查询。
管理页和 API 各自读取启动环境，修改后请重启对应进程。使用 LaunchAgent 时，
后台 API 从该任务的 `EnvironmentVariables` 读取覆盖值。

如果上游模型目录尚未列出已开放的新模型，可显式验证并切换：

```bash
csub config --model gpt-6-luna --reasoning-effort high --verify-model --no-login
csub restart
```

`--verify-model` 会消耗一次模型调用，只有完整回复且返回的模型 ID 一致才记录。
记录按账号和后端隔离，保存到 `~/.codex_subscription/verified_models.json`；
仅公布实测过的推理档位与文本能力，不是长期可用性或图片能力承诺。
模型列表读取本身不会触发推理，切换账号也不会沿用另一账号的验证记录。
调用方显式传入的模型、推理档位仍优先于默认值；应用 Key 的权限不会自动扩大。

发送文本或图片：

```bash
csub ask "只回答 OK" \
  --model gpt-5.6-luna \
  --reasoning-effort medium \
  --show-meta

csub ask "描述这张图片" \
  --image /absolute/path/to/image.png \
  --model gpt-5.6-luna
```

设置过默认值后，日常调用可以简化为：

```bash
csub ask "只回答 OK"
```

`--show-meta` 显示请求模型、后端返回模型、推理档位和 response ID。模型自己在
自然语言回答中声称的型号不可靠，应以响应元数据为准。

为不同应用创建独立 API Key：

```bash
csub keys create browser-translator
csub keys create my-agent
csub keys
csub keys reveal csub_live_ab12cd34
csub keys permissions csub_live_ab12cd34 \
  --allow gpt-5.6-luna=low,medium \
  --allow gpt-5.6-sol=low
```

还可以使用 `rename`、`enable`、`disable` 和 `delete --yes` 管理 Key。升级时，原有
单一 Key 会自动登记为“默认兼容 Key”，已有调用不需要立即修改。新 Key 默认只允许
当前配置的模型和推理档位；`create --unrestricted` 或
`permissions KEY --unrestricted` 可显式开放全部权限。

### 独立 CLI 构建

macOS arm64：

```bash
./scripts/build_macos.sh
./scripts/install_macos.sh
```

Linux x86_64：

```bash
./scripts/build_linux.sh
./scripts/package_linux_release.sh
./scripts/install_linux.sh release/csub-linux-x86_64.tar.gz
```

安装后可使用：

- `~/.local/bin/csub`
- `~/.local/lib/csub/`（独立 CLI 运行时）

构建脚本在隔离的 `.build-venv` 中使用 PyInstaller。CLI 使用免解包的 `onedir`
形式安装，避免单文件程序每次启动时等待数秒；运行时仍随程序提供，日常使用无需
安装 Python 或激活虚拟环境。

也可以直接从终端打开管理页：

```bash
csub ui
```

管理页默认位于 `http://127.0.0.1:8320`。配置保存到
`~/.codex_subscription/settings.json`，OAuth token 保存到
`~/.codex_subscription/auth.json`，API Key 元数据保存到权限为 `0600` 的
`~/.codex_subscription/api_keys.db`。应用 Key 原始值在 macOS 存入 Keychain，在 Linux
存入权限为 `0600` 的 `~/.codex_subscription/secrets/`。管理页将服务默认
配置、单次请求调试和应用 Key 权限分别放在 `服务配置`、`API 调试台` 与 `API Keys` 三个
视图中；侧栏显示当前 ChatGPT 姓名，悬停或点击可查看邮箱、订阅类型与 Account ID，
不会显示 OAuth token。控制台中的接口地址由本机端口自动生成，只读并可直接复制。调试台支持文本与
最多四张图片，并可分别验证订阅后端、`/v1/responses` 和
`/v1/chat/completions`。实验台的流式开关会实时显示模型增量，并在完成后显示首字
耗时、总耗时、实时/最终输出速率和输入/输出/总 Token；结果页同时保留文本、原始事件
和脱敏后的实际请求。开启“图片生成”后，实验台会通过 Responses 的
`image_generation` 工具按输出顺序展示文字和图片，并提供质量、尺寸与下载控制。
调试台的系统提示词和用户输入默认留空。没有文本和图片时不会代填测试语句或发起推理；
只选图片也可以测试。调试台填写的内容只属于本次请求。

macOS 上若创建或查看 Key 提示 `User interaction is not allowed`，请先确认
「登录」钥匙串已解锁。如果管理页是通过 SSH 启动的，请退出该管理页进程，
从这台 Mac 的桌面终端重新运行 `csub ui`，然后刷新页面。无需删除已有 Key 或重启 API。
管理页中的 `API Keys` 独立视图可按 Key 配置模型与推理档位白名单，修改后对运行中的
API 服务立即生效。

## 用量与配额

升级前备份用户目录中的配置与 SQLite 数据（停服后备份，或使用 SQLite 在线备份）。
分别重启 API 和管理页。数据库自动增量更新，保留原 Key、权限和历史次数，不回填历史
Token；旧版进程不执行新配额。单机模式无需启动其他组件。

- **概览、用量统计**：按时间、应用、模型、节点和接口筛选。用量统计提供每日明细、
  按应用和请求模型的汇总、缓存命中率趋势、参考费用和缓存净节省。
- **缓存口径**：缓存命中率 = 有读取明细的请求中，缓存读取 Token 总数 ÷ 输入 Token
  总数。未命中输入 = 同一批输入减读取，包含写入。推理已包含在输出中。缓存与推理
  均不重复加入总量。请求详情显示上游报告的 30 分钟及 12 小时写入；无明细显示
  横线，部分有明细的汇总标 †。旧记录不回填。详见 [缓存字段](https://developers.openai.com/api/docs/guides/prompt-caching)。
- **参考费用**：内置 [OpenAI Standard](https://developers.openai.com/api/docs/pricing/)
  2026-12-24 快照（11 个模型，美元 / 百万 Token），按请求模型精确匹配。
  单次输入含缓存超过 272,000 Token，整次使用长上下文价。普通输入、读取、两档
  写入、输出按各自单价计价。缓存净节省为全部按普通输入计价与缓存计价的差值，
  可能为负。未报告写入时按普通输入估算未命中部分；报告写入但时长不明、缺少
  读取或输入输出明细、缺少所需单价的请求不参与估价。部分覆盖标 * 并显示覆盖量。
  `gpt-reserve` 和 `codex-auto-review` 等别名不猜价。
- **自定义价**：在模型管理查看标准价或设置统一单价（覆盖长短上下文，写入价可选），
  取消自定义后恢复内置价格。保留原有自定义价，历史记录按当前价重算。统计为
  API 标准价对照，不模拟加速、地区、独立图片和工具费用，也不代表订阅账单，
  不影响周积分、限流或实际调用。报表不联网获取价格。
- **请求日志**：按结果过滤、翻页查看详情。响应头 `X-Request-ID` 对应详情里的请求 ID。
  API 推理 POST 都有记录，包含拒绝；`/models`、探活、控制、订阅直连、CLI ask 和
  主动验证不计入。推理成功率排除参数、拒绝、排队超时及客户端取消。首字取网关收到的
  首个非空文本增量，不是 HTTP 首包；无文本时不计。生成速率用非推理输出 Token
  除以首字至完成的时长。上游未返回的总用量标为未知，不推算出账单。
- **模型管理**：模型目录、实测能力、最近成功与异常、P95 首字和手动验证。验证按钮
  会在确认后发出一次真实请求。API 调试台可临时指定应用 Key，发送后输入框清空。
- **API Keys**：滑杆图标打开配额。留空不限；达到 80% 在概览和列表提示。默认兼容
  Key 仅供本机兼容和控制，不适用应用配额。使用应用 Key 做限流测试。

```bash
csub keys limits csub_live_ab12cd34
csub keys limits csub_live_ab12cd34 --set '{"daily":1000000,"monthly":9000000,"total":50000000,"rpm":60,"tpm":64000,"concurrency":3,"reserve":1024}'
csub keys limits csub_live_ab12cd34 --set '{}'
```

`--set` **整体替换**，还可传 `expires_at`（Unix 秒，过期返回 403）。按 UTC 自然分钟、
日、月和累计用量结算，图表按浏览器本地时间展示。RPM 在准入时计数，单 Key 并发含
等待全局槽位的请求。限额用尽返回 429。每个 Token 受限请求预留 `reserve`（默认
1024，最多为剩余额度）；按请求开始周期用上游实际总数结算，不重复累加缓存和推理。
上游不能强制输出上限，**在途请求可能超出配额，超限后阻止新请求，不截断 SSE**。
已发出但未收到 usage 的请求保守保留预留数，单独显示，不混入实测 Token。已知
参数错误、排队失败和上游明确拒绝会退回 Token 预留。未配置额度时统计异步写入，
刚开启限额可能有短暂的统计延迟。清空限制不清除账本。统计用于个人运维，不作财务结算。

### 应用 Key 自助查询

升级并重启 API 后，打开 [我的用量](http://127.0.0.1:8317/v1/usage/view)，输入
**自己的应用 Key**。页面由 API 端口提供，不需要启动管理页。查询只读，不发起模型
请求，不扣积分，不占推理并发，也不计入请求统计。超限后仍可查。若多人共用同一把
Key，看到的是这把 Key 的合计数据；需要隔离时请每人单独发 Key。

程序接入使用相同的 Bearer 认证。以下示例从环境变量读取已设置的应用 Key：

```bash
base=http://127.0.0.1:8317/v1
curl -sS -H "Authorization: Bearer $CSUB_API_KEY" "$base/usage"
curl -sS -H "Authorization: Bearer $CSUB_API_KEY" "$base/usage/stats?days=7"
```

| GET 路径 | 返回 |
| --- | --- |
| `/v1/usage` | `status`（`available`、`limited`、`unavailable`）、`reason`、`expires_at`、周积分 `weekly`、原始限额 `limits` 和累计估算 Token `estimated_tokens`。额度可用不保证上游在线。 |
| `/v1/usage/stats?days=7` | 今天、近 7 天（默认）或近 30 天，含今天，按 UTC 自然日。返回 `summary`、`daily`（含空白日）、`by_model`（按 Token 排名前 50，截断标识 `models_truncated`）。 |
| `/v1/usage/view` | 无数据的独立页面，认证后同源读取上面两个接口。页面不把 Key 写入 URL、Cookie 或浏览器存储；退出或离开页面时清空。 |

- 时间戳为 Unix 秒。页面按浏览器本地时间展示到期和重置时刻。
  `weekly: null` 表示没设周预算。否则 `limit_points` 为上限，`used_points` 是已结算
  （含 `estimated_points`），`reserved_points` 是在途预留，`remaining_points` 扣除二者后最低为零。
  `resets_at` 随订阅周窗口同步，**不等于近 7 天图表的截止时间**。快照失效时除了
  上限其余周字段为 `null`；上游额度保护只显示暂不可用，不返回账号总量和已用比例。
  自助页和管理页的积分均显示为整数，非零不足 1 分显示 `<1`；账本和接口保留原精度。
- `limits` 按 `rpm`、`tpm`、`concurrency`、`daily`、`monthly`、`total` 返回
  `used`（含预留）、`limit`、`remaining` 和 `resets_at`。不限额或无固定重置时间时
  对应字段为 `null`。并发只统计登记过租约的请求。
- 各统计行返回请求数、限流和拒绝、Token 明细、缓存、推理、首字均值和 P95、成功请求平均耗时。
  `hit_rate` 和 `success_rate` 是百分数，分别按有明细的输入和实际推理尝试加权；
  没有有效样本时为 `null`。详情不足时看 `missing`、`read_samples` 和 `input_samples`。
  统计只含已落库记录，不把在途或估算 Token 当作实测用量。
- 不接受 Key ID、日志筛选或 URL 密钥。无效或停用返回 401，过期返回 403；
  不支持的查询参数返回 400，计量服务不可用或统计繁忙返回 503。仅传单一密钥、
  没有计量库的嵌入式服务不提供统计。
- 反代时仅在可信的 HTTPS 站点逐条放行这三个路径，保留前缀下的相对路径、
  `Authorization` 和 `days` 参数，禁用缓存和敏感请求头日志。不要转发管理端口、
  `/__csub/` 或分发兼容控制 Key。使用 Hub 时先升级 Hub，再升级工作节点。

### 订阅中心与每周预算

升级后重启 API 和管理页；使用 Hub 时同时升级中心和各工作节点。进入「订阅中心」，
查看最近同步时间、官方周剩余、可选的 5 小时剩余、应用预算及下次重置时间。
在应用行点「配额」，或在 API Keys 点滑杆，设置 0.25、0.5、1、2 Plus 或自定义
整数积分。默认不限，已有 Key 不会自动启用；默认兼容 Key 不适用。CLI 示例：

```bash
csub subscription --sync
csub subscription
csub keys limits csub_live_ab12cd34
csub keys limits csub_live_ab12cd34 --set '{"weekly_points":5000,"rpm":60}'
```

`--set` 会替换所有限额，需一并传入要保留的旧字段；不传 `weekly_points` 表示取消
周预算。首次启用从新请求开始，不追溯旧日志。同一周修改、清空再恢复不会返还已扣积分。

- **本地预算**：1 Plus 是 10,000 本地积分，不是官方固定 Token 额度、美元或购买的
  credits。各 Key 分别记账，可超额分配，不会增加或锁定真实订阅容量。
  从 0.14.0 起，原折算数值表示每份预算的**缓存读取等价 Token**，不再是总 Token。
  原有额度、已扣积分、重置周期和自定义折算数值保留，不追溯。升级后请按实际流量
  复核「订阅中心 → 折算与预留」。日、月、累计和 TPM 限额仍按原始 Token 计算。
- **加权结算**：`积分 = (未缓存输入 × 输入权重 + 缓存读取 + 输出 × 输出权重) × 10000 / 每份折算数`。
  按请求模型选权重，参考 [Codex Standard 积分费率](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business)
  的相对比例，不推算真实订阅百分比。默认 Astra 6.3、Sol 6.2、Terra 6.1 每份分别为
  1.25 亿、2.68 亿、4.75 亿，权重均为 20 : 1 : 100。例：Astra 输入 10 万（含缓存 9 万）、
  输出 1,000，扣 31.2 分。缓存写入包含在未缓存输入内，推理包含在输出内，不另计费。
  其他模型见订阅中心或 `csub subscription` 的 `weights`，未列出的模型按 20 : 1 : 100，
  未设置折算数的使用 `*`（默认 1.25 亿）。不额外区分速度、长上下文、图片和工具费。
- **预留和估算**：按普通输入权重预留，结算时释放预留并按实际用量扣分。缓存明细缺失
  或异常时不打折；只有总量或输入输出与总量不符时按普通输入估算；请求开始后无用量
  时沿用预留估算。估计积分包含在已用积分内。请求被本地拒绝不扣分。
- **周期同步**：不依赖本机 Codex。通过已登录的 csub 读取 ChatGPT 的使用量快照，
  不发起推理；此后端接口并非稳定公共 API。打开订阅中心时如无有效快照会尝试同步；
  有已启用周预算 Key 时 API 或 Hub 每约 60 秒刷新，关闭管理页不影响计量。
  按 604800 秒窗口识别周额度，18000 秒窗口单独展示。旧周结束后需拿到新窗口才恢复。
  提前重置为保守推断：周重置时间推迟超过 60 秒且已用比例下降至少 5 个百分点或
  从非零降至零。仅修改预估日期、仅重置 5 小时、重复同步都不另发预算。
  快照可能漏掉两次采样之间的变化，无法保证识别每一次提前重置。
- **个人预留**：仅对有周预算的 Key 生效。例：设置 30% 后，最近快照中的官方周剩余
  不超过 30% 时暂停新请求；默认 0% 表示周额度用尽时暂停。没有 5 小时窗口的账号
  不做短周期检查。其他客户端的消耗、同步间隔和在途请求可能让实际剩余低于预留。
- **错误**：预算已用尽、触及预留或 5 小时耗尽返回 HTTP 429，`error.code` 分别为
  `weekly_points`、`subscription_reserve`、`subscription_5h`，并附 `remaining_points`
  和 `resets_at`（Unix 秒）。同步失败不会清空余额；快照缺失、已过周界或满 15 分钟
  时，启用周预算的 Key 返回 503，其他 Key 不受影响。流式请求归入准入时的周期，
  未收到用量沿用预留估计，已开始的请求可能超额。

### 可选双机模式

1. 在稳定的中心主机以同一个系统用户运行 `csub hub --port 8330` 和 `csub ui`。
   首次启动产生 `~/.codex_subscription/hub.token`，不要打印或提交它。
   普通统计和限流不需要中心 OAuth。启用订阅周预算时，**中心必须登录作为周期基准的
   订阅账号**；中心按一个账号同步窗口与预留，并统一扣各节点的请求。不会合并多个
   上游账号的官方余额，也不会自动切换账号。单机部署各自记账。使用中心主机创建的应用 Key；
   不会自动迁移其他机器的 Key、Keychain、历史用量或控制凭据。
2. 每台受信工作节点单独登录 ChatGPT。通过安全文件传输给节点分发上述专用文件
   （权限 0600，可用 `CSUB_HUB_TOKEN_FILE` 指定）。通过受保护隧道访问中心回环端口，
   例如在每台工作节点执行 `ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:18330:127.0.0.1:8330 user@hub`。
3. 节点各自以唯一名称运行，如
   `CSUB_NODE=primary CSUB_HUB_PORT=18330 csub serve --no-login`，另一台改成 `backup`。
   持久化部署时把两项环境变量配置在实际运行 serve 的服务管理器中；不要把集群节点
   以无环境变量的单机模式重启。节点模型接口只接受中心应用 Key，本地控制仍使用本机
   控制 Key。管理页的服务配置、模型目录和登录只控制当前机器，统一统计和权限看中心页。
4. 在中心「服务节点」查看心跳、并发、掉报和流量。暂停接流后在下个心跳
   （约 5 秒）停止接收新推理，`/health` 返回 503；恢复后重新接流。外部主备代理
   须自行配置 HTTP 健康检查和备用路由；已建立的流不能迁移。先验证备用健康再维护主机。
5. 中心或隧道不可用时节点拒绝新推理（503），不回退到独立额度。恢复中心和隧道后
   检查心跳及用量；中心是单点，勿部署在可能同时离线的备用机上。普通上报采用有界
   内存队列和有限重试，异常退出或长期断线可能漏记。持有 hub.token 的工作节点均须
   可信；不要公开中心、管理页或控制路由。退出集群前停止分流，再移除节点环境变量。

## 本地 API

启动服务时必须使用 Bearer Key。每个应用应使用 `csub keys create` 生成的独立 Key；
升级前已有的稳定 Key 会作为默认兼容 Key 继续可用。日常使用后台服务：

```bash
csub start
```

需要在当前终端查看服务输出、按 `Ctrl+C` 停止时，使用前台调试模式：

```bash
csub serve \
  --host 127.0.0.1 \
  --port 8317 \
  --model gpt-5.6-luna \
  --reasoning-effort low \
  --max-concurrency 10
```

前台调试时也可以显式覆盖 Key：

```bash
csub serve --api-key 'replace-with-a-long-random-local-key'
```

Responses API：

```bash
curl http://127.0.0.1:8317/v1/responses \
  -H 'Authorization: Bearer <local-api-key>' \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-5.6-luna","input":"只回答 OK"}'
```

实时 SSE 输出：

```bash
curl --no-buffer http://127.0.0.1:8317/v1/responses \
  -H 'Authorization: Bearer <local-api-key>' \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-5.6-luna","input":"写三句话","stream":true}'
```

Chat Completions API：

```bash
curl http://127.0.0.1:8317/v1/chat/completions \
  -H 'Authorization: Bearer <local-api-key>' \
  -H 'Content-Type: application/json' \
  -d '{
    "model":"gpt-5.6-luna",
    "messages":[{"role":"user","content":"只回答 OK"}]
  }'
```

**生成一张图片**

`POST /v1/images/generations` 把提示词交给订阅模型的 Responses
`image_generation` 工具。调用会消耗订阅额度。使用该 Key 有权访问且支持绘图的
订阅模型，省略 `model` 和 `reasoning_effort` 时沿用服务默认值。
接口不会把独立图片模型名自动映射到其他订阅模型。

```bash
curl --fail-with-body http://127.0.0.1:8317/v1/images/generations \
  -H "Authorization: Bearer $CSUB_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-6-luna","prompt":"白底上的蓝色圆形","size":"1024x1024","quality":"low"}' \
  -o image.json
python3 -c 'import base64,json,pathlib; pathlib.Path("image.png").write_bytes(base64.b64decode(json.load(open("image.json"))["data"][0]["b64_json"]))'
```

设置 `CSUB_API_KEY` 后运行示例。成功响应包含 Unix 时间戳 `created` 和
`data[0].b64_json`，上游提供修改后的提示词时还包含 `data[0].revised_prompt`。
服务不托管图片。Siri 大模型的中转绘图可将 `ImageProvider` 设为 `relay`，
`ImageModel` 填上述订阅模型名，`RelayURL` 写到 `/v1`。客户端还需要启用图片回传脚本。

- 必填 `prompt`。只支持单张非流式返回，可省略 `n=1`、`stream=false`、`response_format=b64_json`。
- `size` 可选 `auto`、`1024x1024`、`1536x1024`、`1024x1536`。`quality` 可选 `auto`、`low`、`medium`、`high`。
- `output_format` 支持 `png`（默认）、`jpeg`、`webp`。后两者可设 `output_compression`（0 到 100 的整数）。
  `background` 支持 `auto`、`opaque`、`transparent`，透明背景仅适用于 PNG 和 WebP。具体能力取决于上游模型。
- 参数不支持时返回 `400`。Key 未获授权使用指定模型或档位时返回 `403`。
  上游没有返回可用图片时返回 `502`。需要实时进度时可使用 `/v1/responses` 的流式工具调用。

浏览器扩展来源默认允许 CORS，普通网页来源默认拒绝。确实需要额外网页来源时，可通过
`CODEX_SUBSCRIPTION_ALLOWED_ORIGINS` 传入逗号分隔的完整 Origin；只应添加你信任的
来源。

API 默认最多同时向订阅后端发送 10 个请求，超过上限的请求最多排队 30 秒，之后返回
`429`。可通过管理页或 `--max-concurrency` 调整。OAuth Token 过期时只会有一个请求
执行刷新，其余并发请求复用刷新后的 Token。

### Agent 与请求参数

csub 负责认证、权限和用量控制、协议转换与转发。它不追加自然语言指令，不替 Agent
决定是否运行命令、修改文件或调用哪个函数，也不执行客户端函数。调用方仍须检查模型
返回的工具名称、参数和本机权限；`tool_choice` 不是执行授权。

- 请求指定的模型和推理档位优先，未设置时使用服务配置；Key 不允许时返回 `403`，不换模型或降档。
- 两条文本接口不再默认指定 `tool_choice`、`parallel_tool_calls`、`reasoning.summary`、
  `text.verbosity` 或 `include`。确实需要推理摘要或加密推理内容的 Responses 客户端请显式传
  `"reasoning":{"summary":"auto"}` 或 `"include":["reasoning.encrypted_content"]`。
- 向上游固定使用 `store:false` 和 SSE；本地按 `stream` 返回 JSON 或事件流。
  单独的图片生成接口会按请求选择图片工具，不会在普通对话中自动添加此工具。

**多轮缓存**

Responses 和 Chat（JSON / SSE）依次取首个非空的 `session-id`、`session_id`、
`x-session-id` 请求头或正文 `prompt_cache_key`，按当前 API Key 派生稳定的上游
`session-id`。建议同一对话使用固定值，不同对话换值；反代可能过滤带下划线的头，
优先用连字符。未提供时不会为所有用户拼出公共会话，也不使用每次变化的请求 ID。
原有 `prompt_cache_key` 仍作为正文参数传递，不要在其中填写密钥或个人信息。
会话标识不写入 csub 计量库，不保存对话；每轮仍需传入历史消息。复用还取决于
上游缓存、前缀和工具定义，非命中保证。用 `usage.input_tokens_details.cached_tokens`
（Chat 为 `prompt_tokens_details.cached_tokens`）检查缓存读取；首轮通常为零。

**Chat Completions**

`/v1/chat/completions` 转成 Responses 时保留 `system`、`developer`、`user`、`assistant`
消息的原始顺序、角色和文本分段，不把指令合并到顶层。两个接口遇到 `system` 消息时
仅省略上游不接受的可选 `type: "message"` 标记，不改变角色。函数调用与结果通过原调用 ID 关联；
返回的函数参数字符串不做二次 JSON 编码转换。

| 参数 | csub 行为 |
| --- | --- |
| `tools` | 支持函数工具，保留名称、描述、参数和 `strict`；Chat 未设 `strict` 时按非严格模式转换。 |
| `tool_choice` | 支持 `none`、`auto`、`required`、指定函数、`allowed_tools` 函数子集。无效选择或引用未声明函数返回 `400`，不回退到 `auto`。 |
| `parallel_tool_calls`、`service_tier`、`prompt_cache_key` | 传递显式值，包括 `false`。 |
| `reasoning_effort`、`verbosity`、`response_format` | 转为 `reasoning.effort`、`text.verbosity`、`text.format`；格式支持 `text`、`json_object`、`json_schema`。实际可用性取决于上游。 |
| `stream_options.include_usage` | 为 `true` 时在流末返回上游提供的用量。 |
| `max_tokens`、`max_completion_tokens`、`temperature`、`top_p`、`prompt_cache_retention`、`prompt_cache_options` | 为兼容既有客户端接受并忽略，响应头列出字段名；不限制输出或调节采样。 |
| `store:true`、多结果、旧版 `functions`/`function_call`、未知顶层参数 | 本地返回 `400`；请改用单结果和 `tools`/`tool_choice`。 |

例如指定函数时传 `"tool_choice":{"type":"function","function":{"name":"lookup"}}`，
并在 `tools` 中声明 `lookup`。工具和结构化输出的格式差异见
[OpenAI 迁移指南](https://developers.openai.com/api/docs/guides/migrate-to-responses)。

**Responses**

`/v1/responses` 会实时转发上游 SSE，并从最终事件返回 `usage`。请求参数会先经过明确的
Codex backend 方言转换，不再把未知字段直接透传：

| 参数 | csub 行为 |
| --- | --- |
| `model`、`input`、`tools`、`instructions`、`stream` | 本地解析并构造 backend 请求。 |
| `reasoning`（`effort`/`summary`/`context`/`mode`）、`tool_choice`、`parallel_tool_calls`、`text`（`format`/`verbosity`）、`include`、`service_tier`、`prompt_cache_key` | 校验后传给 backend；保留显式值，不向 `include` 追加项目，空数组也保留。 |
| `store` | 仅接受 `false` 或 `null`；csub 始终使用 `store:false`，不提供持久化 Response 状态。 |
| `max_output_tokens` | 为兼容 OpenAI SDK/DSH 接受并忽略；**不会限制或截断输出**。 |
| `prompt_cache_retention`、`prompt_cache_options` | 接受并忽略；当前不会改变 backend 缓存策略。 |
| `stream_options` | 接受并忽略；Responses 最终事件仍会保留 backend 返回的 `usage`。 |
| `temperature`、`top_p`、`previous_response_id`、`conversation`、`background` 等未实现标准参数 | 在本地返回 `400 invalid_request_error`，避免伪装参数已经生效。 |
| 未知参数 | 在本地返回 `400 invalid_request_error`。 |

对于 Pi 等把系统提示放在 `input` 的 `developer` 或 `system` 消息里的客户端，
csub 保持消息顺序和内容，不再额外注入禁止工具操作的提示。未提供顶层
`instructions` 时向后端传空字符串；显式指令照常保留。模型返回的函数调用由
客户端按其权限执行并回传 `function_call_output`，csub 不执行命令或写入项目文件。

忽略兼容字段时，HTTP 响应头 `X-Csub-Ignored-Request-Fields` 会列出字段名，流式和
非流式请求一致。真正由 Codex backend 或 OAuth 产生的故障仍返回 `502`。因此 DSH
可以继续按标准 Responses 语义发送由 `maxTokens` 映射出的 `max_output_tokens`，但该值
只是兼容提示，不是 csub 的强制 Token 配额。为了让配置更容易辨识，可把 DSH provider
ID 命名为 `csub` 并显式设置 `api: openai-responses`；名称本身不影响协议行为。

本地客户端断开时，csub 会关闭对应的上游响应连接，但远端是否立即终止生成仍由订阅
后端决定。

## Python SDK

```python
from codex_subscription import CodexSubscriptionClient

client = CodexSubscriptionClient(
    model="gpt-5.6-luna",
    reasoning_effort="medium",
)

print(client.generate("只回答 OK"))
print(client.generate("描述图片", images=["/absolute/path/to/image.png"]))

for model in client.list_models():
    print(model.slug, model.input_modalities)
```

底层结构化调用使用 `create_response(input_items, tools, instructions)`，返回
`CodexResponse`，其中包含 `text`、`tool_calls` 和原始 `output_items`。

## 配置

| 变量 | 用途 |
| --- | --- |
| `CODEX_SUBSCRIPTION_MODEL` | 默认模型，新安装默认 `gpt-6-luna`。 |
| `CODEX_SUBSCRIPTION_CLIENT_VERSION` | Codex 客户端版本（默认 `0.178.0`，格式 `x.y.z`），用于模型目录查询和默认 User-Agent。SDK 显式传入的 `client_profile` 优先。 |
| `CODEX_SUBSCRIPTION_REASONING_EFFORT` | 默认推理档，新安装默认 `high`。 |
| `CODEX_SUBSCRIPTION_TOKEN_FILE` | token 文件，默认 `~/.codex_subscription/auth.json`。 |
| `CODEX_SUBSCRIPTION_SECRETS_DIR` | Linux 应用 Key 原始值目录，默认 `~/.codex_subscription/secrets`。 |
| `CODEX_SUBSCRIPTION_TIMEOUT_SECONDS` | 模型请求超时，默认 180 秒。 |
| `CODEX_SUBSCRIPTION_AUTO_LOGIN` | 设为 `0` 时禁止自动打开登录。 |
| `CODEX_SUBSCRIPTION_OPEN_BROWSER` | 设为 `0` 时只打印授权地址。 |
| `CODEX_SUBSCRIPTION_API_KEY` | `serve` 使用的本地 Bearer Key。 |
| `CODEX_SUBSCRIPTION_ALLOWED_ORIGINS` | 额外允许的网页 CORS Origin。 |
| `CODEX_SUBSCRIPTION_FORCE_IPV4` | 设为 `1` 时，出站请求仅使用 IPv4；用于绕过不可达的 IPv6 路由。 |

命令行参数优先级最高，其次是环境变量，再其次是
`~/.codex_subscription/settings.json` 中保存的默认值。

## 安全说明

- API 和管理页只允许监听 `127.0.0.1`/`localhost`；不要通过反向代理公开到网络。
- API 始终要求随机或显式 Bearer Key，`/health` 仅返回最小健康状态。
- 管理页使用随机会话 Cookie、同源检查和 CSRF 请求头，账号详情仅在本机管理页可见。
- 应用 Key 的原始值在 macOS 保存在 Keychain，在 Linux 保存在仅当前用户可读的独立
  密钥文件中；SQLite 只保存不可逆指纹和使用元数据。
  OAuth token 和默认兼容 Key 仍受本机用户权限保护，不要提交、分享或粘贴到 Issue。
- 应用 Key 的模型和推理档位白名单在请求进入订阅后端前校验；越权请求返回 `403`，
  `/v1/models` 只列出该 Key 可访问的模型。
- `0.4.0` 会自动替换旧版固定的 `codex-local-translate` Key。升级后请从管理页重新复制
  Key 到浏览器翻译插件。

详见 [安全模型](docs/SECURITY_MODEL.md) 和 [安全报告策略](SECURITY.md)。

## 当前边界

- OpenAI-compatible API 只实现常用子集，不是完整 OpenAI Platform API。
- `stream=true` 会实时转发文本与工具参数增量；事件片段不保证恰好对应一个字符。
- Responses 只实现上表列出的参数子集；不支持或未知参数会在本地明确返回 `400`。
- 暂未提供 Anthropic `/v1/messages`，不能直接替代 CLIProxyAPI 驱动 Claude Code。
- 按应用 Key 的限流和配额不替代公网入口的认证、连接保护和网络隔离。
- 模型名称、可用推理档位和多模态能力由后端实时返回，不能保证长期不变。

退出登录并删除本项目保存的 token：

```bash
csub logout
```

## 参与贡献

请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。提交安全问题请遵循
[SECURITY.md](SECURITY.md)，不要创建包含凭据的公开 Issue。

## License

[MIT](LICENSE)

### 2026-10-02 接入方式核对

当前实现仍使用旧 Codex OAuth 客户端与 `chatgpt.com/backend-api/codex`。
已验证的模型调用成功不等于已迁移到新的官方第三方授权方案。
OpenAI 新的 [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source)
要求应用独立注册和授权，通过 [公共 Responses API](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)
调用；现有凭据不能据此直接视为已满足新流程。迁移需要重新获得用户授权，
远程托管应用的适用范围应按官方入口确认。本次模型兼容更新没有改变登录方式。

### 单独验证图片能力

模型目录未列出、但已验证文字调用的模型，默认只登记文字输入。
可在当前订阅账号下分别验证图片理解和绘图，不改变默认模型或应用 API Key 权限：

```sh
csub models --verify gpt-6-luna --capability image_input --reasoning-effort high --no-login
csub models --verify gpt-6-luna --capability image_generation --reasoning-effort high --no-login
```

验证会实际调用模型、消耗订阅额度。看图使用随机排列的合成色块，绘图要求返回 PNG；
口头声称支持、请求失败、识别错误或实际返回了另一模型，都不会登记成功。
验证结果仅写本机 `verified_models.json`，按账号和后端隔离，不保存测试图片。
`/v1/models` 的 `metadata.verified_capabilities` 返回已验证的图片能力；
看图成功后 `input_modalities` 包含 `image`，不会因重启或刷新模型列表丢失。
官方模型能力与订阅账号实际可用性不同，验证结果是一次实测记录，未来仍可能变化。

#### macOS 源码运行时回退

如果 Xcode 尚未完成许可确认，PyInstaller 的 `lipo` 打包会失败；不自动接受许可。
可在独立发布目录中用已安装的 Python 3.12 创建 `.venv`，安装项目声明的 `certifi`，
复制 `src/codex_subscription`，由 `csub` 启动脚本设置本目录 `PYTHONPATH=src` 后
执行 `.venv/bin/python -m codex_subscription.cli`。这一方式不依赖 Xcode，也不复用
其他应用的虚拟环境。切换时保留原运行目录，保持 `~/.local/lib/csub/csub` 入口不变；
测试候选入口后再停止旧 API、替换目录并恢复 API/UI。账号、密钥及验证文件仍留在
`~/.codex_subscription`，不得放入发布包。回滚只恢复原运行目录和同一服务入口。
