# MuseDispatch

**在 Windows 上，让 Codex 和 DeepSeek Harness 各做一版，交叉审查，再合成一份交付物。**

MuseDispatch 是一个运行在 Windows 上的本地任务调度器。**你可以在 Muse 里自己创建空间、取名并安排分工，再通过 MCP 连接这台电脑上的执行器。**

你可以直接在桌面控制台派单，也可以让 Muse 等支持 MCP 的客户端提交任务、查询进度、核对文件。想知道某个任务到底做到了哪一步，可以打开只读监控页查看记录。

**Windows x64 · 27 个 MCP 工具 · SQLite 任务记录 · 可选 Tailscale 私网接入**

## 6.3 桌面控制台

运行 Start.cmd，或双击系统托盘图标。总览显示队列和执行器检测结果，任务页支持按编号或内容搜索、查看同项目任务及派发接力。成果页读取选中任务的文件清单、进度和日志。连接与设置页集中提供连接助手、首次配置、无人值守和本机授权入口。

6.3 内置适配 Codex 和 DeepSeek Harness，保留现有 MCP 接口与 5.1 的首次配置流程。

## 从下载到打开自己的 Muse 空间

**[下载 Windows x64 安装程序](https://github.com/SYJ4223/MuseDispatch/releases/tag/v6.3.0)** ｜ [安装教程](GUIDE.md)

运行 EXE 后，首次配置向导按画面引导你选择执行器、接入 Tailscale、确认路由及复制 Muse 提示词。安装器未签名，先核对发布页的 SHA-256。缺少 Python 时，安装器会尝试通过 winget 安装。已有安装请选择新目录，保留原有任务。

想让本机 Agent 协助部署，复制第一段。已装好时，首次向导会自动填好第二段的地址和执行器。也可在这里只替换两处花括号，再发给 Muse。最终的空间链接由 Muse 创建成功后返回。

<details>
<summary>第一段 · 发给本机 Agent</summary>

```text
请在这台 Windows 电脑上实际部署 MuseDispatch，并交给 Muse 创建我自己的空间。

项目发布页 https://github.com/SYJ4223/MuseDispatch/releases/latest

1. 下载官方 EXE 和 SHA-256 校验文件，校验后安装到新目录。如发现旧版，保留其配置、任务、端口和数据，迁移前先和我确认。
2. 检查 Codex CLI 和 DeepSeek Harness。优先使用已经安装并登录的执行器，只有一个可用就配单执行器。需要登录或填凭证时，请打开相应界面，由我输入。
3. 在 Windows 上安装并登录 Tailscale，使用连接助手配置私网。下载地址 https://tailscale.com/download/windows 。复用本实例的匹配路由，不开启 Funnel。
4. 实测 MCP 初始化、工具列表、health、capabilities 和 recent，报告真实结果。调用模型可能产生费用，真实派单测试需我确认。
5. 给我实际生成的 HTTPS /mcp 地址、监控入口、token.txt 的位置，以及一份已经填好地址和执行器的 Muse 提示词。参考仓库首页的第二段。凭证只由我填入 Muse 的安全框。最后引导我在 Muse 创建或选用自己的空间，验证连接并从 Muse 取得真实空间链接。
```

</details>

<details>
<summary>第二段 · 发给 Muse</summary>

```text
请为我创建自己的 Muse 空间，并连接本机 MuseDispatch。已有空间时让我指定沿用，没有时先问空间名称。

MCP 地址：{mcp}
协议：Streamable HTTP
鉴权：HTTP Bearer
本机配置的执行器：{agents}

如果 Muse 尚未接入同一 Tailscale 私网，请引导我在 Muse 设置的连接器中接入。参考 https://tailscale.com/blog/meta-muse-ai-agent-tailscale 。优先复用匹配的连接器。需要令牌时请显示安全凭证框，由我填写本机 token.txt。不要在聊天、任务页或日志中保存令牌。

从 Muse 端实测初始化、工具列表、health、capabilities 和 recent，根据 health.enabled 及 capabilities 判断可用执行器。单执行器不使用 collaborate。首次只读自检，不派单。

在我的空间创建「任务台」，展示真实执行器、任务编号、状态和最后同步时间。空间支持时加手动刷新与详情。数据为空就显示空列表。无法直接调用连接器时，说明哪些查询可以通过 Muse 对话完成。

完成后，返回实际创建或更新的可打开 Muse 空间链接、连接验收结果和未完成事项。若空间无法创建或拿不到链接，报告实际原因和可用入口，不编造网址，也不要把 MCP 地址当作空间链接。
当实际工具列表包含 plan_submit、plan_status、plan_cancel 时，只有我明确要求自动拆解才提交计划，先说明调用次数、时限以及是否允许换执行器。notifications 可在支持定时查询的空间内检查已结束任务，按任务编号去重。如果空间无法定时查询，请告诉我可在监控页查看完成提醒。
```

</details>

## 源码包三步部署

**[下载 Windows 源码 ZIP](https://github.com/SYJ4223/MuseDispatch/archive/refs/tags/v6.3.0.zip) · [安装、登录和排错教程](GUIDE.md)**

| 步骤 | 你要做什么 | 程序会做什么 |
| --- | --- | --- |
| 1 · 电脑安装 | 完整解压到个人目录，双击 `Install.cmd` | 检查 Python，安装项目依赖，运行自测，打开连接助手并识别执行器 |
| 2 · 接入私网 | 在电脑和 Muse 分别登录同一 Tailscale 网络，点「一键连接 Tailscale 私网」 | 检查域名和端口，新增路由前请你确认，验证本机和私网 /mcp |
| 3 · 连接 Muse | 点「复制 Muse 提示词」，发给 Muse。在可信的 Bearer 密钥框填入本机 token.txt 的内容 | 提示词带有本机私网地址，要求 Muse 验证工具并接入你创建的空间 |

只想在电脑上用，选「启动本机模式」再打开控制台。以后双击 Connect.cmd 重开助手，Start.cmd 直接开控制台。

首次安装需联网。Codex 和 DeepSeek Harness 需要另行安装、登录并具备模型权限。私网模式需要可用的 Tailscale 连接和 Muse 自定义连接器。服务自检不会派单，两个 worker 在线也不能证明模型可用。请在目标空间查回一条本机真实任务，确认连接生效。

**已有版本请先备份并使用新目录。** 旧实例占用 /mcp 时向导会停止，不会接管现有路由。详见 [升级与迁移](GUIDE.md#升级与迁移)。

## 可选 · 登录后无人值守

首次自检成功后，双击 **Unattended.cmd**，也可在连接助手点「无人值守」。选择是否在登录 Windows 后静默启动、服务意外退出后自动重启。接电防自动休眠可以单独选择，默认全部关闭。

电脑必须保持开机、登录和联网。可关闭 Codex、DeepSeek Harness 的界面和调度控制台，命令行与登录凭证仍需有效。通过手机的私网监控页查看在线和守护状态，或请 Muse 调用 health。[设置、验证和关闭](GUIDE.md#无人值守)

## 先看一个例子

假设你想做一个能双击打开的读书记录网页。在桌面控制台点「新任务」，选择「双方案协作」，交付文件名填 `final.html`，输入下面的需求。

> 制作单文件读书记录网页。可以添加书名和阅读进度，按阅读状态筛选，刷新后保留记录。支持手机和桌面布局，离线可用。请测试空书名、重复书名和刷新恢复。

```mermaid
flowchart TD
    Start["桌面控制台或你创建的 Muse 空间"] --> Queue["MuseDispatch"]
    Queue --> A["Codex · A 版"]
    Queue --> B["DeepSeek Harness · B 版"]
    A --> Review["DeepSeek Harness 对比两份副本"]
    B --> Review
    Review --> Merge["Codex 根据审查意见合并"]
    Merge --> Verify["核对 final.html 和测试结果"]
```

两份草稿使用不同工作区。打开「协作流程」可以逐步查看任务和产物。一次完整协作最多派出四个子任务，会使用相应的模型额度。只要改一份现有文件时，可以直接选一个执行器，之后再接力。

**收到回复和通过验收是两件事。** 例如上面的任务，至少要确认文件存在、能打开、添加记录后刷新仍在。只看到 `done` 时，先检查结果和文件。

## 快速开始

| 你想做什么 | 从哪里开始 |
| --- | --- |
| 查看或修改源码 | 下载本仓库，按下方源码方式运行 |
| 给已有调度器配套使用 Codex Skill | 使用 [skills/muse-dispatch](skills/muse-dispatch/SKILL.md)，或下载 Release 中的 Skill 压缩包 |

### 手动安装（已用 Install.cmd 时跳过）

准备 Windows x64、Python 3.12（含 Tk 和 pip）。在仓库根目录打开 PowerShell，依次执行以下命令。首次安装依赖需要联网。

```powershell
.\Setup.cmd
.\Configure.cmd
.\Start.cmd
```

`Configure.cmd` 可选，用于首次启动前检查环境和设置端口。已有实例运行时，请为新实例选择其他端口。PDF 文本提取使用 pypdf。服务启动后，点击「工具中心」查看执行器状态，点击「网页监控」查看进度。查看码可通过 Tools.cmd 的选项 5 获取。

### 需要另外准备什么

| 功能 | 外部条件 |
| --- | --- |
| Codex 派单 | 可从 PATH 调用、已登录且支持所需沙箱参数的 `codex.exe` |
| DeepSeek Harness 派单 | Node.js、`@deepseek-ai/dsh`、可调用的 `dsh.cmd` 和可用的模型凭证 |
| 工作区网页检查 | Microsoft Edge，使用隔离的离线网页环境 |
| 音视频流信息 | PATH 中可用的 `ffprobe.exe` |
| 远程接入 | 可访问本机私网服务的客户端，例如同一 Tailscale 网络中的设备 |

DeepSeek Harness 是执行器，MCP 中的路由名为 `deepseek`。项目附带的 [harness.yml](harness.yml) 默认选择 `qwen3.8-flash`，推理强度为 `high`。实际模型可用性取决于你的供应商配置和账户权限。

## 在自己创建的 Muse 空间里使用

1. 在 Muse 中创建一个空间，名称由你决定，例如「读书计划」。也可以选择已有空间。
2. 分别在电脑和 Muse 中登录同一 Tailscale 网络，再按[新手教程](GUIDE.md)配置自定义 MCP 连接器。
3. 先在 Muse 聊天里进行只读测试，再从空间查询一条已知任务并进行小额派单测试。空间无法调用连接器时，可从聊天派单。

空间的名称、成员和工作流程由你在 Muse 中设置。MuseDispatch 负责在本机执行任务和记录结果。只用桌面控制台时，可以跳过空间配置。

### 连接地址与鉴权

本机 MCP 地址默认为 `http://127.0.0.1:18797/mcp`。在客户端的密钥字段配置 `token.txt` 中的 Bearer 令牌。远端客户端需要能访问这台电脑的私网地址，不能直接使用它自己的 `127.0.0.1`。详见[私网接入、备份与插件配置](GUIDE.md)。

连接后可以先让助手执行一次只读检查。

> 请刷新 MuseDispatch 工具列表，调用 health、capabilities、catalog、plugin_catalog 和 recent。只报告实际返回的服务版本、执行器状态、可用插件和最近任务数量。不要派单，不要读取任务正文或触发桌面操作。

## 27 个 MCP 工具

| 用途 | 工具 |
| --- | --- |
| 服务与能力 | `health` · `capabilities` · `catalog` · `plugin_catalog` |
| 路由与任务 | `route` · `submit` · `status` · `recent` · `task_progress` · `task_logs` · `task_cancel` |
| 项目与协作 | `project_history` · `project_memory` · `collaborate` · `workflow_status` · `workflow_cancel` |
| 文件与验收 | `artifacts` · `browser_check` · `task_review` |
| 本机授权 | `desktop_request` · `desktop_control` · `plugin_request` · `action_status` |

## 数据和授权

- 本机保存任务记录、工作区和审批结果。模型执行时，任务内容和所选资料可能发送给模型提供商。请只导入允许共享的副本。
- `viewer.txt` 用于查看监控页，`token.txt` 可用于派单及读取结果。请分开保管。切勿上传运行目录、数据库、日志、备份或带令牌的截图。
- 桌面操作与插件请求需要在本机逐次确认，10 分钟后失效。当前支持窗口管理和指定应用中的按钮操作。普通模型派单使用独立的授权机制。
- 可选本地 MCP 插件由用户配置固定命令和参数。插件以本机用户权限运行，请先检查来源及其文件、网络访问行为。
- 仓库不含模型账号、个人历史、第三方插件凭证或预设的 Muse 空间。项目可独立使用桌面控制台。

## 自检与反馈

服务启动后，在项目目录执行以下命令，检查未授权访问是否被拒绝、MCP 初始化和工具清单是否正常。

```powershell
.\venv\Scripts\python.exe -B -X utf8 check.py
```

自检会显示最近任务，请在分享输出前脱敏。反馈问题时请附上 Windows 版本、安装方式、复现步骤和脱敏后的错误。不要附上完整数据库、密钥或私人项目文件。

## 许可

项目原创代码与配套 Skill 采用 [MIT 许可](LICENSE)。允许修改、分发和商用，分发副本或实质性部分时须保留版权和许可声明。第三方组件按各自许可提供，详见[依赖说明](THIRD_PARTY.md)。


## 6.3 计划接力

新任务选「自动拆解」。从零开始时写清要生成的内容。修改现有项目时可选文件，或先在任务列表选一条已结束的任务，再使用该项目的副本。仅复制允许的格式，最多 100 个文件、64 MiB。每个计划的执行和汇总步骤共用工作区。

含糊的网页打开请求会提示补充。进入「拆解计划 → 补充并续做」，写明完整目标并按需补文件。续做使用新预算、跳过已完成步骤，原计划保留。改变目标请另建计划。汇总结束后点「打开成果目录」，核实内容后再验收。

MCP 使用 plan_submit 的 sources 指定已结束任务编号和相对文件名列表。用 plan_status 查看 reason、continued_by 和汇总后的 artifacts。仅经用户同意后用新 request_id、完整 task 和 resume_from（受阻计划编号）续做。若没有新输入文件，沿用已有工作副本；补文件时将现有成果及新文件复制到新目录的 inputs 下。不要重复提交。


## 6.3 私网文件交付

在「任务与项目」选择已结束的任务，进入「成果与日志」选文件，点「授权 30 分钟」并确认，再复制私网链接。保留全局分享关闭。同一任务只允许一份现行授权，换文件会替换原授权。到期、撤销或文件内容不符时拒绝下载。每个文件最多 16 MiB。已下载的数据无法收回。

Muse 查询 artifacts(job_id)，直接展示指定文件的 delivery_url，缺失时提示在电脑授权。不要走 MuseLink，不要拼接本机路径。私网浏览器打开链接，用户自行输入监控查看码。链接不含密钥。查看码仍能访问监控记录，只供自己和可信人员使用。只打开可信的单文件 HTML，隔离预览不支持依赖其他文件的站点。
