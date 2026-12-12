# RADAR V3 多账号工作台
独立雷达用户名/密码注册与登录。服务端对用户 ID 进行强制隔离，密码经独立盐与站点秘密加固后进行 PBKDF2-SHA256 派生，Session 使用 HttpOnly/Secure cookie。每个雷达账号拥有独立的 connector、snapshot、operation 系列记录；每个采集端使用自己的账户目录、SQLite 与 NGA 专属会话配置。公开来源 Bluesky/Mastodon/RSS 使用现有公开端点，NGA 只在用户自己的官方浏览器完成登录。

在本目录运行 `python3 build.py && node test.mjs`，使用 Python 3.12 和 Node.js 24。构建会从仓库中的 Python 源码生成可选的采集端安装包。部署前将 `.openai/hosting.example.json` 复制为 `.openai/hosting.json`，填入自己的项目 ID，设置服务端密钥 `RADAR_PASSWORD_PEPPER` 与 `RADAR_CENTRAL_KEY`。部署到其他域名时，同步调整 `ops/central_collect.py` 和 `connector/connect.py` 的站点地址并重新构建。

现有私人站点与原数据保持原样；新站默认空白，未绑定前不会访问任何个人采集程序。多用户采集端首发 Linux，其他桌面系统待实测。

## V3.1 集中托管公开来源
- 新账号默认开通平台托管，现有未配对账号可以在平台授权页点击启用。NGA 用户仍可选择独立设备（目前没有已验证的官方第三方授权），平台托管拒绝 NGA 登录与采集请求。
- 公共托管服务使用 `RADAR_CENTRAL_KEY`（Sites runtime secret 与服务端内存），只接收已登记托管的账号及该账号白名单操作；每个账号拥有独立 SQLite 工作区。目前试运行最多 8 个托管账号，单账号最多 20 个订阅。
- 中心采集服务源码：原项目 `messageRadar/ops/central_collect.py`；通过标准输入提供服务密钥，启动 `python ops/central_collect.py --daemon`。不持久化服务密钥到项目或打包文件。需常驻计算实例保障全天候运行，当前 Cloud 托管服务随环境在线状态运行。
