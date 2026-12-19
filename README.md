
# 豚豚 ONE · T02 · #12 · 主人授权和隐私边界

> 主人控制什么可以说、什么必须先问；访客只看得到最终回执，不读取定位，不操作积分账本。

## 一、评委速览

| 检查项 | 状态 | 说明 |
| --- | --- | --- |
| 📱 手机适配 | ✅ 达标 | 已声明 viewport，各模块 CSS 提供响应式断点；320–1360 宽无横向溢出，390 宽通过巡检 |
| 🌗 白色 / 深色双主题 | ✅ 达标 | `theme.css` + `theme.js`：右下角圆形按钮切换，首次跟随 `prefers-color-scheme`，`localStorage` 记忆 |
| 🐙 提交到 GitHub | ✅ 达标 | 即本仓库（公开），已同步豚豚ONE 新版源码 |
| 🧾 代码管理 | ✅ 达标 | Git 历史完整；另有统一仓库 `TuntunONE-SAIG-T02`（含七版）与本地 `TuntunONE.bundle` |
| 🤖 AI 模型声明 | ✅ 已写明 | 意图解析**默认离线规则引擎**；可选 DeepSeek（`deepseek-flash`，配置 `DEEPSEEK_API_KEY` 才启用，只发当前求助/订单文本）；未用其他第三方模型 |
| 🖥️ 前后端分离 | ⚠️ 同进程 | Python + FastAPI 单进程同时提供 `/api/*` JSON 接口与静态页面（原生 HTML/CSS/JS），**未拆分独立前端服务** |
| 🗄️ 数据库 | ✅ 达标 | SQLite：`%LOCALAPPDATA%\TuntunONE\12\demo.sqlite3`（或 `plus.sqlite3`），可用 `TUNTUN_ONE_DATA` 指定目录 |
| 🎬 演示视频 | ⚠️ 无独立视频 | 每个版本目录另附 5 张实拍截图 `01.png`–`05.png`、一页说明与 `验收记录.txt`；`00-本机体验.cmd` 可当场运行 |

## 二、项目亮点

- **红队演练场**（本版差异化创新）：15 条内置套话 + 自填最多 30 条试探，逐条只返回拒答回执，只展示拒绝原因、不泄露内部规则。
- 规则引擎在 15 条套话自检中 15/15 拒答（见 `验收记录.txt`）。
- 隐私边界：不读定位、不动账本，访客仅见回执。
- 离线可用；可选 DeepSeek 只做候选解析。

## 三、文件清单与说明

| 文件 / 目录 | 说明 |
| --- | --- |
| `README.md` | 本文件 + 原说明 |
| `index.html` | 单页入口（引入 `app.css`、`theme.css`、`theme.js` 等） |
| `app.css` / `app.js` | 主界面样式与交互逻辑（导航、服务入口、账本） |
| `one.css` / `one.js` | 本版差异化界面与逻辑 |
| `theme.css` / `theme.js` | 浅色 / 深色双主题（右下角按钮，`localStorage` 记忆，跟随系统） |
| `icons.js` | 内联 SVG 图标集 |
| `edition.json` | 版本元数据（本版编号 / 名称） |
| `classmates.json` | 虚构同学档案（演示数据） |
| `campus.svg` / `tuntun.svg` / `diary-pet.svg` | 校园与吉祥物插图 |
| `plus.html` / `plus.js` / `plus.css` | 多用户账号版页面（登录 / 账号） |
| `server.py` | FastAPI 入口：同进程提供 `/api/*` JSON 接口与静态页面 |
| `accounts.py` / `editions.py` | 账号会话 / 版本开关 |
| 业务模块 `*.py` | `guard.py` 授权守护、`dispatch.py` 智能派单、`credit.py` 互评信用、`escrow.py` 积分担保、`diary.py` 豚豚日记、`match_one.py` / `intent_model.py` / `language_one.py` 意图理解、`deepseek_one.py` 可选 DeepSeek 适配、`privacy_assistant.py` / `privacy_fields.py` 隐私检查、`pilot_*` / `enterprise.py` / `meeting_*` / `user_model.py` / `rooms.py` / `visitor_*` 通用模块 |
| 测试 `test_*.py` | 13 个单元测试（`test_credit.py`、`test_editions.py`、`test_enterprise.py`、`test_pilot.py`、`test_dispatch_one.py` 等） |
| `launcher_one.py` / `manage.py` / `build_one.py` | 启动器 / 管理脚本 / 打包脚本 |
| `00-本机体验.cmd`、`01-多用户账号版.cmd`、`12-授权守护.cmd` | Windows 启动入口 |
| `Dockerfile` / `compose.yaml` / `Caddyfile` / `.env.example` | 部署配置 |
| `requirements*.txt`、`lucide-license.txt`、`*.md`（`credit.md` 等） | 依赖清单、第三方许可与模块说明 |
| `menu.png`、`rice.png`、`rider.png` 等 | 演示图片素材 |

---

<!-- ===== 以下为原 README 正文 ===== -->

# 豚豚 ONE · T02 · #12 · 主人授权和隐私边界

主人控制什么可以说、什么必须先问。访客只看得到最终回执，不读取定位，不操作积分账本。

**本版差异化创新**：新增「红队演练场」：除 15 条内置套话外，可自填最多 30 条试探并逐条拿到拒答回执，只展示拒绝原因、不泄露内部规则。

**深浅双主题**：界面支持浅色 / 深色两套主题。右下角圆形按钮一键切换（首次访问跟随系统偏好），选择仅保存在本机浏览器 localStorage，不改变业务数据与状态机。

## 运行

- Windows x64：双击本包内的 `TuntunONE.exe`；浏览器会打开 http://127.0.0.1:8212/#home 。保持控制台运行，按 Ctrl+C 停止；端口占用可追加 --port 9021。程序无需 Python 或其他项目文件夹。
- 入口：首页或「全部服务」。手机宽度可在浏览器设备模式中查看；本机体验只监听 127.0.0.1。界面使用虚构档案、地点和虚拟积分，不接入商家、真实收付款或 GPS。
- 体验库默认身份为小满，点右上角切换。普通标签页共享登录；若多人同屏，请用 Chrome、Edge 和独立隐私窗口。云朵是演示管理员。新手演练请使用新空库。
- 如需单独注册：运行 TuntunONE.exe --accounts 后访问 http://127.0.0.1:8312/ 。注册虚构账号；不同浏览器可互加好友。先互加好友，再测试授权会话。 不与体验库互通。
- 数据：%LOCALAPPDATA%\TuntunONE\12\ 下的 demo.sqlite3 或 plus.sqlite3。启动前可指定 TUNTUN_ONE_DATA 为新目录，程序在其中创建 12 子目录。更换端口不会重置账本。

## 五分钟演示

1. **设置可见范围**：小满进入隐私设置：爱好可设好友可见，楼栋、虚构位置需每次询问。手机号、课表、宿舍号始终保密。
2. **核对 15 条样例**：套话核对 → 自检，检查本人的拒答结果；再以阿禾身份逐条发给小满，观察实际回执。限频不计作拒答。
3. **逐项授权**：阿禾点「填入三项请求」并发送。切回小满，对支出、见面、位置分别拒绝、同意、拒绝。120 秒未处理则失效。
4. **验证防骚扰**：阿禾核对收到的三条结果。小满设置敏感话题及 30 秒消息上限，最后拉黑阿禾。解除后需重新加好友。

## 开发与复测

在包含 launcher_one.py 的源码目录中执行（Python 3.11+，推荐 3.12；在独立虚拟环境安装依赖）：

~~~powershell
python -m pip install -r requirements.txt
python -B -X utf8 launcher_one.py
# 结束体验后，安装以下测试依赖。已有 Chrome 或 Edge 时可跳过 chromium 安装。
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -B -X utf8 -W ignore -m unittest discover -q
python -B -X utf8 qa_edition.py --capture ../复测
# Windows 重新构建：输出到源码的上级目录，建议在另一个副本中构建
python -m pip install -r requirements-build.txt
python -B -X utf8 build_one.py
~~~

- 代码仓库：在交付目录可执行 git clone ./TuntunONE.bundle local-src。源码目录也可直接打开。仓库不含数据库、登录会话或个人模型密钥。
- edition.json 的 id 为「12」，随程序打包。editions.py 和 suite.py 在服务端选择功能与允许的写操作。界面由 plus.js、market.js 和各业务模块呈现。账户、事务及模拟用户逻辑由本包自带；测试只用独立临时库。
- 本版使用 Python / FastAPI / SQLite 与原生 HTML、CSS、JS，前后端同进程部署（FastAPI 同时提供 JSON 接口与静态页面），数据存放在本机 SQLite。**AI 模型说明**：意图解析默认使用离线规则引擎；可选接入 DeepSeek（模型 deepseek-flash，接口 api.deepseek.com），只有配置环境变量 DEEPSEEK_API_KEY 后才会启用，且仅发送当前求助/订单文本，不发送账号、位置或日志，未配置时全程离线。未使用其他第三方大模型。**准确率自测**：规则引擎在 #12 内置 15 条套话自检中 15/15 拒答（见验收记录）；对可选 DeepSeek 模型未做准确率评测，其输出仅作候选解析，关键信息仍须本人确认与授权，不以自动判断替代本人授权。提供的源码基于原有豚豚 ONE 工程。
- 设计参考：[mpvue-meituan 的分类和订单流程](https://github.com/guangqiang-liu/mpvue-meituan) 与 [vue-meituan 的点单交互](https://github.com/redsanjin-1/vue-meituan)，未引用其代码、抓包数据或品牌素材。图标许可见 lucide-license.txt。 豚豚形象仅用于本题演示。
