# SelfDiff · 见己

**English** · [简体中文](README.zh-CN.md) · [Quick start](#one-click-setup-prompt) · [Supported inputs](#supported-inputs) · [Privacy](docs/privacy.en.md)

**“I always procrastinate.” What about the project you started the same day?**

If you plan work in AI chats, use your chat history for self-reflection. Read your original messages and counterexamples side by side, then revise your conclusion without losing the quotes behind it.

<p align="center">
  <img src="docs/images/demo-evidence.png" width="370" alt="Two synthetic conversations mention comparing options without starting. Each links to the original message.">
  <img src="docs/images/demo-revision.png" width="370" alt="The reviewer selects partial agreement and adds that a clear goal makes it possible to start on the same day.">
</p>

> “When requirements are vague, I keep comparing options. **When the goal is clear, I usually start the same day.**”
>
> The person in this [fictional profile](docs/images/demo.png) added that distinction after reviewing the messages.

<a id="one-click-setup-prompt"></a>

## Quick start

**Language support.** The interface and fictional demo use Simplified Chinese. The v0.1.2 wheel below uses Chinese for analysis and export labels. For English output, [build from source](#develop) and choose [English for a new analysis or export](#output-language).

Paste this into a local coding assistant. The fictional demo needs no model or chat history.

```text
Follow the Quick start at https://github.com/wind127/selfdiff in a fresh local workspace, open the fictional profile and verify that its supporting messages are visible without importing my chats, calling a model or sharing the one-time link.
```

### Run

Use Python 3.10+. The wheel bundles the UI, so Node.js is not required. In a fresh directory, run `python -m venv .venv` and activate the environment (`.\.venv\Scripts\Activate.ps1` on Windows PowerShell or `. .venv/bin/activate` on macOS/Linux).

```sh
python -m pip install https://github.com/wind127/selfdiff/releases/download/v0.1.2/selfdiff-0.1.2-py3-none-any.whl
python -m selfdiff.cli serve --no-open
```

Open the one-time link printed in the terminal on this device. Keep it private. Each restart generates a new link.

- **Try the fictional profile first.** Choose **体验示例 → 个人档案** (Demo → Profile). Look for 12 synthetic conversations from 3 sources. Open **查看依据与反例** (Evidence and counterexamples) beneath the finding about comparing options before starting. You can review the original messages, choose **部分符合** (partly agree), add a condition and save. The demo has its own workspace.
- **Use your own data later.** Choose **导入我的会话** (Import my conversations) in the personal workspace only when you are ready. Import and search work offline. Analyzing your own conversations requires a compatible model.

The server listens on `127.0.0.1:8765` and stores data in `~/.selfdiff` by default. Stop with `Ctrl+C`. To restart, activate the same environment and run `selfdiff serve --no-open`.

<details>
<summary>Import my own conversations and check the analysis</summary>

### Personal setup

1. [Run the app](#run) in a dedicated environment, reusing the private data folder. Use the wheel for standard inputs. [Build from source](#develop) for English output or handpicked RecallNest selections. Only import [files](#supported-inputs) the user selects; skip history scans.
2. Choose **导入我的会话** to preview messages and dates. Confirm the import, search an approved phrase and check it after restart. If no file was provided, open the import page and report that selection is pending.
3. Reuse [model settings](#use-your-own-conversations). Ask locally only for missing endpoints, models or required keys; supply secrets in the process environment, outside chat. Obtain permission before testing a connection or running analysis.
4. Report import and analysis status separately, along with the storage path and restart command.

</details>

## Features

- **Six profile dimensions** — goals and values, thinking and decisions, learning and collaboration, action and results, interests, and change. Missing evidence stays blank.
- **Verified quotes** — validates exact quote, role, version and workspace; recurring patterns require at least two independent conversations instead of an invented confidence score.
- **Human revision** — confirm, partially agree, reject, rewrite and reopen findings while preserving revision history and rejected topic keys.
- **Belief check** — test a self-belief against supporting, opposing and contextual evidence.
- **Period comparison** — compare two UTC date windows (`scope.period_summary` records `a_seconds`, `b_seconds`, `gap_seconds` and `earlier`), rejecting overlapping or incomplete windows and keeping unknown timestamps out of temporal claims.
- **Controlled exports** — full JSON/Markdown archives, plus explicitly reviewed HTML share cards without automatic raw quotes or source links.

## Output language

Both controls default to Simplified Chinese. Each applies to the current form.

- In **个人档案** (Profile), expand **选择分析范围** (Select scope) and choose **English** under **分析语言 / Analysis language**. The same control appears in **判断对照** (Belief check) and **时间比较** (Period comparison). The model receives the language request for both extraction and review. Results depend on the provider. Check the scope before starting a paid request.
- At the bottom of **个人档案**, select **English** under **导出语言 / Export language** for Markdown headings and HTML share card labels. Export works locally. It leaves your summary, saved findings, revisions, quotations and JSON data in their original form.

## Use your own conversations

Import and search work offline. Analysis requires an OpenAI-compatible `/chat/completions` endpoint with JSON-object output (HTTPS or loopback HTTP). Pass `SELFDIFF_API_KEY` via the server process environment; SelfDiff never persists or echoes it to the UI.

```powershell
# Windows PowerShell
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

`SELFDIFF_BASE_URL` and `SELFDIFF_MODEL` are optional defaults. See [model setup](docs/quickstart.md#配置分析模型).

## Supported inputs

| Source | Tested format family |
| --- | --- |
| RecallNest (source build) | Single `recallnest.selection.v1` JSON of handpicked, timestamped user messages |
| Codex | JSONL `session_meta`/`response_item` text messages or event-only records |
| Claude Code | JSONL user/assistant messages and text blocks (tool results excluded) |
| WorkBuddy | JSONL `type:message` with `role`/`content` |
| ChatGPT | Official `conversations.json`/ZIP with a conversation ID and a complete parent chain from `current_node` |
| Claude web | Official `conversations.json`/ZIP with a conversation ID and `chat_messages` |
| DeepSeek, Doubao, Qwen Office & others | Normalized JSON or explicit `User:`/`Assistant:` Markdown/text |

In the current source build, optional message IDs that are null or blank use the same position fallback as missing IDs. Keep the file order stable or supply explicit IDs. Preview rejects conflicting versions of the same message in one import. If an older import merged several messages, reimport the original file into a new workspace to verify the count. Existing history stays intact.

There is no browser credential extraction, whole-disk crawl or cloud-account history scanner. See [import formats](docs/import-formats.md).

## Handpicked RecallNest review flow

With a current source build, you can import a handpicked `recallnest.selection.v1` file (preview first, optionally verify `--expect-sha256` before `--confirm`), compare two UTC periods, confirm a rewritten single-line summary, and export a `selfdiff.memory-review.v1` file for local review in `codex-memory-kit` (`preview-selfdiff`):

Save the export as `selection.json` in the current directory. These commands store the workspace in the `SelfDiff` folder under your home directory.

```powershell
$workspace = Join-Path $HOME SelfDiff
python -m selfdiff.cli import --source recallnest --path ./selection.json --data-dir $workspace
python -m selfdiff.cli import --source recallnest --path ./selection.json --data-dir $workspace --confirm
python -m selfdiff.cli serve --data-dir $workspace
```

## Privacy and limits

Data, evidence and revisions remain in local SQLite. Model calls run only when started by you, sending selected user messages and candidate findings to your configured provider. No account, CDN, telemetry or automatic sharing.

Findings reflect imported chats—not your complete real-world identity—and require your review. Assistant output, quotes and role-play do not establish personal facts. Deleting a conversation clears derived insights, revisions, snapshots and analysis caches in that workspace without deleting external files.

## Develop

[Offline evaluation and replay](evals/QUALITY.md) checks selection import and conflict rules on synthetic cases. Use Python 3.10+ and Node.js 22.12+. From a local checkout, activate a dedicated virtual environment and run the following commands.

```sh
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
npm --prefix web ci
npm --prefix web run build
python -m selfdiff.cli serve
```

Stop the local server with Ctrl+C before running the checks.

```sh
python -m pytest -q
npm --prefix web run typecheck
```

Install Chromium via `npx playwright install chromium` in `web/`, then run `npm run test:e2e` (uses synthetic chats and a local mock HTTP model).

[Development](docs/development.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

[![Local-first](https://img.shields.io/badge/privacy-local--first-007f72?style=flat-square)](#privacy-and-limits) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3265bc?style=flat-square)](#run) [![Release v0.1.2](https://img.shields.io/badge/release-v0.1.2-2b7a4b?style=flat-square)](https://github.com/wind127/selfdiff/releases/tag/v0.1.2) [![MIT](https://img.shields.io/badge/license-MIT-536579?style=flat-square)](LICENSE) [![CI](https://github.com/wind127/selfdiff/actions/workflows/ci.yml/badge.svg)](https://github.com/wind127/selfdiff/actions/workflows/ci.yml)
