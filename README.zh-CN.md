# SelfDiff · 见己

[English](README.md) · **简体中文** · [一键部署](#一键部署-prompt) · [支持的来源](#来源支持范围) · [隐私](docs/privacy.md)

**「我总是拖延。」那次当天就开工的项目怎么算？**

习惯在 AI 对话里规划工作？用见己回看聊天记录，做一次有原话可查的自我分析。把支持判断的消息和反例放在一起，改写结论时保留原话和每一次修订。

<p align="center">
  <img src="docs/images/demo-evidence.png" width="370" alt="两次合成对话都提到反复比较方案，可以点回原话核对">
  <img src="docs/images/demo-revision.png" width="370" alt="选择部分符合，补充条件，目标明确时当天就能动手">
</p>

> 「需求不清楚时，我会反复比较方案。**目标明确时，我通常当天就能动手。**」
>
> 这是[虚构档案](docs/images/demo.png)里本人补充的条件。你也可以改写判断，原话会保留。

<a id="一键部署-prompt"></a>

## 快速开始

**语言支持**　界面和合成示例使用简体中文。下方 v0.1.2 发布包使用中文分析和中文导出说明。需要英文输出时，请按[源码安装](#开发与验证)构建当前版本，再选择[分析与导出语言](#分析与导出语言)。

把下面这句话复制给能使用终端的本机助手。体验虚构档案无需模型或个人聊天记录。

```text
请按 https://github.com/wind127/selfdiff 的快速开始在本机新工作区安装，打开虚构档案并确认能查看判断依据中的原话，不导入我的聊天、不调用模型、不分享一次性链接。
```

### 立即运行

使用 Python 3.10+，发布包自带界面，无需 Node.js。建议先在空目录运行 `python -m venv .venv`。Windows PowerShell 用 `.\.venv\Scripts\Activate.ps1` 激活，macOS / Linux 用 `. .venv/bin/activate`。

```sh
python -m pip install https://github.com/wind127/selfdiff/releases/download/v0.1.2/selfdiff-0.1.2-py3-none-any.whl
python -m selfdiff.cli serve --no-open
```

请在本机打开终端给出的一次性链接，不要分享。每次重启都会生成新链接。

- **先体验虚构档案。** 选「体验示例」→「个人档案」，应看到 12 段合成会话、3 个来源。在「有时，比较方案占用了动手的时间」下选择「查看依据与反例」，核对会话原话。想试试修订时，选「部分符合」，补充条件后保存。示例使用独立工作区。
- **需要时再用自己的数据。** 准备好后，在个人工作区选择「导入我的会话」。导入和检索可以离线完成，分析自己的会话需要兼容模型。

服务默认监听 `127.0.0.1:8765`，资料保存在 `~/.selfdiff`。按 `Ctrl+C` 停止。下次激活同一个环境，运行 `selfdiff serve --no-open` 即可。

<details>
<summary>导入自己的会话并验证分析结果</summary>

### 个人档案部署

1. 按[立即运行](#立即运行)复用独立环境和私有数据目录。一般使用发布包。需要英文输出或 RecallNest 手选摘录时，按[源码安装](#开发与验证)构建。只导入本人指定的[记录](#来源支持范围)，不扫描历史目录。
2. 在「导入我的会话」检查预览和日期，确认后保存。搜索一条获准发言，重启后核对仍能找到。没有指定文件时，打开个人导入页，提示选择并注明尚未导入。
3. 分析前复用[模型设置](#用自己的会话)，只补缺失的地址、模型名和服务必需的密钥。密钥仅在本机进程环境设置，不发给助手。测试连接可能收费，分析会向所选服务发送范围内的发言。获得授权后测试连接、预览范围，再按确认的范围启动分析。
4. 分别报告导入和分析状态、资料目录及重启命令。核对分析任务状态和覆盖范围，有发现时打开引用复查。缺配置或授权时注明待完成的步骤，保留可用的本机资料库。

</details>

## 用原话检验自己的判断

- **六维个人档案**：目标与价值、思考与决策、学习与协作、行动与成果、兴趣主线、阶段变化。资料不足时留空。
- **有原文的洞察**：校验消息身份、版本、发言人和精确引文；反复模式至少需要两个独立会话。
- **本人修订**：符合、部分符合、不符合、自己的表述与理由；驳回主题不会被同键重跑覆盖。
- **自我判断对照**：为一个具体判断寻找支持、反例与情境，不把未找到反例当成反例不存在。
- **两个时期比较**：比较观点和选择，区分观点改变、情境补充、模型误解与来源用途变化。
- **可控导出**：JSON、Markdown 完整档案；另行选择、编辑和确认后下载不附原话的 HTML 分享卡。

## 分析与导出语言

两个选项默认使用简体中文，分别作用于当前表单。

- 在「个人档案」展开「选择分析范围」，将「分析语言」设为 English。「判断对照」和「时间比较」也有同一选项。提取和复核都会向模型明确请求英文输出，实际效果取决于模型。发起付费请求前请核对范围。
- 在「个人档案」底部将「导出语言」设为 English，可让 Markdown 标题和 HTML 分享卡说明使用英文。导出在本机完成，保留已有发现、修订、原文引语、手写摘要和 JSON 数据。

## 用自己的会话

真实资料的导入、搜索和管理不需要模型。分析需在“模型设置”填写兼容接口地址与模型名；需要密钥时，在启动服务的进程环境设置 `SELFDIFF_API_KEY`。支持云端 HTTPS 接口和本机 HTTP 接口（如本机模型提供的兼容服务）。供应商需支持 `/chat/completions` 和 JSON 对象输出。

```powershell
# Windows PowerShell：密钥值由你自己填写，应用不持久化它
$secureKey = Read-Host 'API key' -AsSecureString
Set-Item Env:SELFDIFF_API_KEY ([pscredential]::new('selfdiff', $secureKey).GetNetworkCredential().Password)
python -m selfdiff.cli serve
```

```bash
# Bash (macOS / Linux)
read -r -s -p 'API key: ' SELFDIFF_API_KEY
printf '\n'
export SELFDIFF_API_KEY
python -m selfdiff.cli serve
```

也支持 `SELFDIFF_BASE_URL`、`SELFDIFF_MODEL` 环境变量。具体步骤见[模型配置说明](docs/quickstart.md#配置分析模型)。

## 来源支持范围

| 来源 | 导入方式 | 边界 |
|---|---|---|
| RecallNest（当前源码版） | 单个 `recallnest.selection.v1` JSON | 保留手选消息的来源、版本和时间，只接受有时间的用户发言 |
| Codex | 指定 JSONL 文件或目录 | 测试覆盖 session_meta、response_item 文本消息和事件记录；优先使用规范消息轨道 |
| Claude Code | 指定项目 JSONL | user/assistant/message 与文本块；排除工具结果、元信息和压缩摘要 |
| WorkBuddy | 指定 JSONL | type:message、role/content 或 message 内嵌结构；未知变体不猜测 |
| ChatGPT | 官方 conversations.json / ZIP | 需有会话标识，沿 current_node 的完整父链导入所选分支 |
| Claude 网页 | 官方 conversations.json / ZIP | 需有会话标识和 chat_messages，支持 human/assistant、text/content 结构 |
| DeepSeek、豆包、千问办公及其他 | 标准 JSON、带 User:/Assistant: 标记的 Markdown/文本 | **通用导入，未实现云端账号全历史扫描** |

当前源码版会把可选消息标识中的 null 或空白当作缺失值，按记录位置区分消息。请保留原有顺序，或提供稳定标识。一次预览中，同一消息出现不同版本会提示冲突。若旧版已将多条发言合并，可在新资料空间重新导入原文件，核对发言条数。原有历史不会自动改写。

原生适配指测试覆盖的格式族，并非各客户端未来版本的兼容保证。没有角色边界的文本不会直接用于个人事实分析。请先用导入预览检查范围。参见[格式示例](docs/import-formats.md)。

## 比较两个时期时先核对时间范围

比较任务的 `scope.period_summary` 记录 A、B 的持续秒数（`a_seconds`、`b_seconds`）、间隔秒数（`gap_seconds`）和哪个时期更早（`earlier`）。按 UTC 计算，保留输入顺序。首尾相接的时期允许比较，重叠、缺起止值或使用布尔时间戳会提示修正。持续时间只说明观察窗口，不能代替发言样本量。

## 从 RecallNest 手选摘录到离线复核

预览会给出 `selection_sha256`。可将 RecallNest 或本工具预览的这个值作为 `--expect-sha256 <64位值>` 与 `--confirm` 一起使用。核对的是本次解析的文件字节，改名不影响结果。校验失败时不会初始化资料库。两次命令间文件被修订或格式化后请重新预览。

以下功能使用当前源码及重新构建的界面。请在 RecallNest 用 `export-selfdiff` 选取发言。SelfDiff 的“会话资料”中选择“RecallNest 手选摘录 JSON”，核对消息数量与时间范围后确认。此入口不读目录、ZIP 或整库导出。也可以使用 CLI。

先将导出的文件保存为当前目录的 `selection.json`。以下命令把资料库存入个人主目录下的 `SelfDiff` 文件夹。

```powershell
$workspace = Join-Path $HOME SelfDiff
python -m selfdiff.cli import --source recallnest --path ./selection.json --data-dir $workspace
python -m selfdiff.cli import --source recallnest --path ./selection.json --data-dir $workspace --confirm
python -m selfdiff.cli serve --data-dir $workspace
```

第一条命令只预览，不创建资料库。第二条确认写入，多个个人资料空间请加 `--workspace-id`。这一预览默认值仅适用于 `recallnest` 来源。重复导入相同记录会去重，再次选取部分消息不会移除以往摘录。来源冲突、同版本内容不一致或版本回退会撤销本批导入。更高版本替换当前引用后，旧证据支持的发现无法继续导出。

1. 只想查看原文时，在“会话资料”里查阅即可。分析会把符合范围的发言发给配置的模型。要隔离本次材料，建议使用独立数据目录，尤其是在同一来源下有多批摘录时。
2. 在“时间比较”选择分析来源“RecallNest 手选摘录 JSON”，指定两个都有发言的时期。日期按 UTC 计算，包含开始日、排除结束日。更改来源或时期需重新确认。选择“全部来源”会纳入其他来源。
3. 到“个人档案”打开对应发现，核对证据并改写为 400 字以内的单行摘要。选择“符合”，保存后点击“下载待复核 JSON”。要求证据全部来自现行 RecallNest 摘录，支持证据须被识别为本人自述。不能直接沿用预填的模型描述。导出前请去掉个人信息，检测只能拦截部分常见敏感格式。
4. 下载的 `selfdiff.memory-review.v1` 文件含本次修订、确认状态与来源索引，保留支持、反例和情境关系。不会附带引用原文、修订理由、模型分析或整库内容。用 codex-memory-kit 的 `preview-selfdiff` 在本机复核。文件为明文快照，日后撤回修订或更新来源不会收回已下载的副本。

## 数据与分析边界

资料、引用、修订和快照保存在本机 SQLite。应用不设账号、不默认上传或遥测；分析时仅将所选用户发言及候选发现发送到你配置的模型。预览中的批次数不等于供应商账单。前端、字体和示例无需 CDN。

AI 会话只是现实生活的一个侧面。候选发现等待本人审阅；不会生成智商、疾病诊断或人格/执行力排名。助手输出、引文、角色扮演与无依据的模型断言不能作为用户亲自陈述的证据。启发式分类和模型判断仍可能出错，请检查原文与情境。

删除会话后，为避免间接引用残留，当前资料空间内的生成洞察、修订、快照和分析缓存一并清除；剩余资料可重新分析。外部原始文件和你已经下载的导出文件不受应用删除操作影响。

## 开发与验证

[离线评测与复跑方法](evals/QUALITY.md)使用合成样例检查摘录导入与冲突。

需要 Python 3.10+、Node.js 22.12+。以下为源码安装；Windows 用 `.venv\Scripts\python.exe`，macOS/Linux 用 `.venv/bin/python`。

```sh
git clone https://github.com/wind127/selfdiff.git
cd selfdiff
python -m venv .venv
# 激活虚拟环境后执行
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
npm --prefix web ci
npm --prefix web run build
python -m selfdiff.cli serve
```

```sh
python -m pytest -q
npm --prefix web run typecheck
cd web
npx playwright install chromium
npm run test:e2e
```

端到端测试使用独立临时资料与本机假 HTTP 模型，不使用你的真实模型密钥或私聊。测试验证应用流程与引用规则，**不等于真实供应商联通或个人分析质量已获验证**。

[开发说明](docs/development.md) · [贡献指南](CONTRIBUTING.md) · [MIT License](LICENSE)

[![本地优先](https://img.shields.io/badge/privacy-local--first-007f72?style=flat-square)](#数据与分析边界) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3265bc?style=flat-square)](#立即运行) [![Release v0.1.2](https://img.shields.io/badge/release-v0.1.2-2b7a4b?style=flat-square)](https://github.com/wind127/selfdiff/releases/tag/v0.1.2) [![MIT](https://img.shields.io/badge/license-MIT-536579?style=flat-square)](LICENSE) [![CI](https://github.com/wind127/selfdiff/actions/workflows/ci.yml/badge.svg)](https://github.com/wind127/selfdiff/actions/workflows/ci.yml)
