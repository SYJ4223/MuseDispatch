# 第三方组件

本仓库和配套 Skill 以源码形式发布。MIT 许可适用于项目原创部分。Setup.cmd 会在本地创建虚拟环境，从用户配置的 Python 软件源安装 requirements.txt 中的依赖及其传递依赖。

下表记录测试环境的直接依赖。未固定版本的库在其他机器上可能不同，请以安装版本的许可文件为准。

| Python 包 | 测试版本 | 软件包元数据声明 |
| --- | --- | --- |
| mcp | 1.30.0 | MIT |
| pywin32 | 312 | PSF | 
| psutil | 7.2.2 | BSD-3-Clause |
| uvicorn | 0.58.0 | BSD-3-Clause |
| starlette | 1.11.2 | BSD-3-Clause |
| playwright | 1.65.3 | Apache-2.0 |
| python-docx | 1.2.0 | MIT |
| openpyxl | 3.1.5 | MIT |
| python-pptx | 1.0.2 | MIT |
| pypdf | 7.3.1 | BSD-3-Clause |
| Pillow | 13.0.0 | MIT-CMU |

Codex、DeepSeek Harness、Node.js、Edge、Tailscale、ffprobe 和模型服务由使用者按需另行配置。项目许可不授予第三方软件、服务或商标的权利。此版本未分发 Python、预装环境或 Windows 安装程序。
