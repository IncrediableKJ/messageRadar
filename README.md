# 个人信息雷达

项目包含 Python 采集服务、单用户控制台和多用户 Web 工作台。SQLite 保存采集水位、原文版本、证据和通知回执。

- [多用户工作台](sites/radar-workspace/) 提供账号密码登录、订阅管理、平台授权与消息中心。集中采集服务由 [ops/central_collect.py](ops/central_collect.py) 启动。公开来源支持平台托管，NGA 需要用户独立授权。
- 本地单用户版提供响应式 Web 控制台与 CLI。Docker 服务 `radar` 运行后台任务，`web` 提供控制台与 JSON API，两者共用持久化数据库。

## 默认配置

调度器只处理 `active` 订阅。NGA 作者回复列表可能以 HTTP 200 返回登录提示。此时需要完成授权和覆盖核验。

默认通知渠道为站内收件箱。数据库、浏览器会话和访问密钥保存在本地 `var/` 目录，持续采集需要宿主机保持在线。

## Web 控制台

桌面、平板和手机使用同一个响应式界面。当前视觉设计采用 Taste Skill 2.5.1 的 white-link-blue 色板、Geist 字体和其微交互模块；在桌面用双栏阅读器呈现正文与证据，窄屏转为底部详情面板。提供雷达总览、带证据的时间线、订阅管理、消息中心、运行监控与生效配置。订阅支持新增、暂停、恢复、立即同步、连通检查和覆盖核验。消息已读状态存入 SQLite，多端共享。

首次安装：

```bash
./ops/start-web.sh
docker compose ps
```

Web 服务监听部署机的 3000 端口。访问时使用本机文件 `var/web-access.key` 中的私有密钥解锁会话。密钥不得提交源码、发送给外部人员或放入 URL。重新部署保留 var 目录。CLI 仍与往日一样可用。

Cloud 环境可在配置中为 3000 增加 owner-only HTTP Preview，从电脑或手机访问；SSH 转发适用于当前使用 Codex Desktop 的电脑。自托管跨设备使用时，由部署者配置 HTTPS 和可信的私有访问入口。

应用右上角可切换「实时 / 回放」。回放库自动生成并与生产库隔离，其中的五条回复、一条实质补充及其父帖均为合成样本。回放不修改生产订阅。实际运行和平台连接状态始终以实时空间为准。

本地执行 UI 验收后，截图写入 `reports/web/taste/`。Web 服务包含访问密钥会话验证、固定 API 路由和写请求来源校验。敏感模型与渠道配置仍由服务部署管理，Web 仅读取非敏感生效配置。

## 使用

在本项目目录执行以下命令。

```bash
./ops/start-web.sh
docker compose ps
docker compose exec -T radar python -m radar.cli sub list
docker compose exec -T radar python -m radar.cli health
docker compose exec -T radar python -m radar.cli inbox list
docker compose exec -T radar python -m radar.cli report --days 7
```

在部署机上查看可复现的示例收件箱：

```bash
docker compose exec -T radar python -m radar.cli --db /app/var/demo/golden.db inbox list
```

源码包中不含运行库。在其他机器上生成新的隔离示例，按返回的 database 路径查看收件箱：

```bash
docker compose exec -T radar python -m radar.cli replay
```

Cloud 使用 compose.override.yaml 挂载本机公共 CA 信任包。普通 Docker 主机使用 `docker compose -f compose.yaml up -d --build`。Python 本地运行需要 3.12 或更新版本，也可执行 `uv sync --locked`，用 `uv run radar` 代替容器内入口。

## 来源与准入

| 来源 | 已实现的接入 | 可用性条件 |
|---|---|---|
| Bluesky | DID、作者回复流、原生游标、线程上文 | 官方 AppView 可见性、分页及额度 |
| Mastodon | 实例内账号 ID、公开 statuses、Link 分页与父对象 | 配置实例主机、指定实例可见性 |
| RSS / Atom | 条目解析、条件 GET、修订、弱标识标记 | 获准的官方 HTTPS Feed，主题模式 |
| NGA | UID 解析、登录提示识别、可辨识的公开帖子 HTML 解析 | 作者列表可访问、作者与帖子 ID 均可确认、真实样本通过。解析器仅在合成 HTML 上验证过帖子格式 |

`allowed_hosts` 为明确授权的目的地主机。新增订阅前在 config.toml 配置。重启进程加载变更。源可声明独立 scope，以 `[scopes.NAME]` 的 host 和 token_env 绑定读凭证。公共读取使用 public scope。

```bash
uv run radar source probe feed https://blog.python.org/feeds/posts/default
uv run radar sub add feed https://blog.python.org/feeds/posts/default --topic all
uv run radar source probe bluesky TARGET --samples independent.json
uv run radar sub add bluesky TARGET --topic person --channel inbox
uv run radar sync SUB_ID
uv run radar sub pause SUB_ID
uv run radar sub resume SUB_ID
uv run radar feed list
uv run radar event show OBSERVATION_ID
```

独立核验文件是一组对象，每项包含 ref（公开回复链接或规范对象 ID）和 case。人物准入要求 third_party 与 nested 两类独立已知样本全部命中。采集器只拿作者身份和游标。单次无样本试读只确认接口可读。主题订阅可用 all 或大小写无关的字面关键词，开启 --instant 可逐条提示。首次订阅按本地生效时间起算。人工暂停期间的内容默认不补发。

## NGA 专属授权与常态化监听

NGA 作者记录页要求本人正常登录。雷达的 NGA 授权服务使用独立 Chromium 用户目录 `var/nga-session/profile/`，与 Codex 内置浏览器及其他个人浏览器完全分离。只在 NGA 官方登录页面完成授权，不填写雷达表单或聊天中的用户名、密码、验证码。该目录权限限制为当前部署用户，初始化时关闭浏览器密码保存；会话由浏览器管理，与业务 SQLite 数据分开保存，不进入项目压缩包或数据库备份。

### 第一次授权（无需运行终端命令）

部署时，运行 `uv sync --extra nga --locked` 安装项目浏览器依赖，执行 `./ops/install-nga-launcher.sh` 注册用户级桌面快捷方式。脚本使用项目自己的 Python，避免图形终端和部署终端环境不同导致缺少依赖。

首次没有已授权会话时，只在 **Codex 云端桌面** 点击 **Radar NGA 授权**（桌面或应用菜单），在自动开启的专属浏览器中完成 NGA 官方登录。Web 工作台和 Codex 内置浏览器均不是雷达的 NGA 登录入口。返回 Web「订阅管理 → 连接 NGA」，面板只检查和显示实际连接状态；检测到官方登录完成迹象时自动确认一次，也可手动点击「已登录，检查连接」。已授权会话直接复用。独立的两个公开回复样本通过覆盖核验后，订阅成为 active。

此步骤不需要复制浏览器凭证。当前尚未验证 NGA 提供第三方官方 OAuth，因此首次人工登录仍需在专属浏览器中完成。桌面快捷方式不读取或借用其他浏览器会话。

重启时，若 NGA 会话仍有效：

```bash
./ops/start-nga-session.sh --headless
```

启动整个项目的 `ops/start-web.sh` 会在存在未撤回的专属 profile 时尝试恢复该后台服务。服务保持已登录状态的实际时长由 NGA 决定。站点拒绝访问、限流或会话过期时，停止或退避；需要重新授权时，点击桌面快捷方式即可安全切换图形授权模式。不会自动尝试密码或绕过站点校验。

「断开授权」清除此专属浏览器的会话 Cookie，并保存撤回标记、暂停所有 NGA 的活跃采集。用户再次启动交互授权时才清除撤回标记。其他个人浏览器的会话不受影响。跨设备 Web 控制台只能检查和管理上述后台会话，不能读取访问设备上的浏览器凭证。

授权浏览器与容器之间使用部署机的私有 Unix socket，固定操作和固定 NGA 站点路径，返回候选回复链接；后台仍用匿名请求确认每条回复的公开性、作者身份和正文，避免采入登录后才可读的非公开内容。

## 分析、渠道与费用

默认走本地规则。首报的 30 秒截止从落库起算。晚到的上文会触发证据复核，形成实质变化后追加更新。股票规则保留未决标的并区分作者自述、计划及转述。可导入带 market、symbol、name、aliases 四列的获准证券词表；aliases 是 JSON 数组。运行 `uv run radar symbols import FILE.csv`，然后重启工作进程。

可选配置示例在 ops/model-and-channel.example.toml。小模型或大模型使用兼容 chat/completions 的 HTTPS 接口，仅处理获准来源。配置两个单价、daily_limit_micros、模型名与环境变量引用后才会调用。使用 `radar usage` 查询预留、已结算及未知费用。

Webhook 使用 HTTPS POST，载荷包含 id、kind、notice，并携带 Idempotency-Key。普通接收端返回成功 HTTP 状态即可确认受理，可在 JSON 中返回 id。支持查询或编辑的接收端可显式配置 lookup_url（GET，含 {key}，返回 accepted 和 id）、edit_url（POST，含 {id}）。投递不明时保留记录并有限重试。实际渠道的幂等和送达能力需接收端联调。接入邮箱或微信时可对接相应的获准 Webhook 网关。

日报默认在上海时间 21 点发往订阅目的地。`radar digest` 提供预览，`radar digest --send` 生成当日发送义务。接受回执后才推进摘要水位。

## 备份、恢复与验收

```bash
uv run radar backup /absolute/new-snapshot.db
uv run radar restore /absolute/new-snapshot.db --dest /absolute/new-restore.db
uv run radar --db /absolute/new-restore.db health
uv run radar dead
uv run python -m unittest discover -s tests -v
uv run radar --db /tmp/radar-quality.db evaluate fixtures/quality.json
docker compose exec -T radar python - < ops/verify_live.py
```

restore 使用新路径，并将恢复库标为 frozen，供人工核对未知投递和权限。每日在线备份位于 var/backups，默认保留 7 天。生产迁移前保留现有一致性快照和配置。运维时需检查主机磁盘、心跳时间、last_ok、最老待发义务、死信与限流。恢复库中的历史通知需要结合原接收端回执核对。

reports/ 保存真实源连通、隔离回放、测试和部署验收记录。质量夹具为合成数据。正式质量线需要人工复核的独立样本；真实时效需要有效订阅、真实事件和至少七天的观测窗口。
