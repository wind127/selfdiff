# SelfDiff · 见己

**Two stalled projects. Does that mean you always procrastinate?**

[简体中文](https://github.com/wind127/selfdiff/blob/main/README.zh-CN.md) · [One-click setup](#one-click-setup-prompt) · [Install and run](#run) · [Supported inputs](#supported-inputs) · [Privacy](docs/privacy.en.md)

If you plan projects in AI chats, SelfDiff lets you check that belief against your own words. Trace a finding back to the messages, look for exceptions and write a more precise account. Your original quotes and earlier revisions stay available.

<p align="center">
  <img src="docs/images/demo-evidence.png" width="370" alt="Two synthetic conversations mention comparing options without starting. Each links to the original message.">
  <img src="docs/images/demo-revision.png" width="370" alt="The reviewer selects partial agreement and adds that a clear goal makes it possible to start on the same day.">
</p>

> “When requirements are vague, I keep comparing options. **When the goal is clear, I usually start the same day.**”
>
> The person in this [fictional profile](docs/images/demo.png) added that distinction after reviewing the messages.

## One-click setup prompt

**Language support.** The interface and fictional demo use Simplified Chinese. The v0.1.2 wheel below uses Chinese for analysis and export labels. For English output, [build from source](#develop) and choose [English for a new analysis or export](#output-language).

Paste into an assistant with local terminal access. Import and search run locally. Analysis needs a compatible model.

```text
Install https://github.com/wind127/selfdiff locally and verify that the personal workspace opens without importing my chats.
```

### Personal setup

1. [Run the app](#run) in a dedicated environment, reusing the private data folder. Use the wheel for standard inputs. [Build from source](#develop) for English output or handpicked RecallNest selections. Only import [files](#supported-inputs) the user selects. Skip history scans.
2. Choose **导入我的会话** to preview the messages and dates. Confirm the import, search for an approved phrase and check it after restart. If the input is missing, open the import page and report that selection is pending.
3. Reuse [model settings](#use-your-own-conversations). Ask locally only for a missing URL, model or required key. Supply secrets in the process environment, outside chat. A connection test can cost money. Analysis sends selected messages to the provider. Obtain permission to test, preview the scope and analyze only approved material.
4. Report import and analysis status separately, including the storage path and restart command. Check job status and coverage. Inspect citations when findings exist. Flag any missing authorization or settings while keeping local search available.

## Run

Use Python 3.10+. The wheel includes the UI, so you can skip Node.js. In a new folder, create a virtual environment with `python -m venv .venv`. Activate with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `. .venv/bin/activate` on macOS and Linux.

```sh
python -m pip install https://github.com/wind127/selfdiff/releases/download/v0.1.2/selfdiff-0.1.2-py3-none-any.whl
python -m selfdiff.cli serve
```

When the browser opens, choose **导入我的会话** to import your data. If needed, use the one-time terminal link locally. Each restart creates a new link. Keep it private.

**Optional demo.** Choose **体验示例 → 个人档案 → 查看依据与反例** to inspect prewritten findings in a separate fictional workspace. Select **部分符合** (partly agree) to save a revision.

The server listens on `127.0.0.1:8765` and stores data in `~/.selfdiff` by default. Stop with `Ctrl+C`. To restart, activate the same environment and run `selfdiff serve`.

## Features

- Six profile dimensions: goals and values, thinking and decisions, learning and collaboration, action and results, interests, and change. Missing evidence stays missing.
- Exact quote, role, version and workspace validation. Recurring patterns need at least two independent conversations, not a confidence score.
- Confirm, partially agree, reject, rewrite, and reopen findings. Preserve your revision history and rejected topic keys.
- Challenge a self-belief using supporting, opposing and contextual evidence.
- Compare two date windows, keeping unknown timestamps out of temporal conclusions.
- Full JSON/Markdown exports; separate, explicitly reviewed HTML share cards without automatic raw quotes or source links.
- Single-worker analysis with progress, cancellation, interruption handling and coverage reporting.

## Output language

Both controls default to Simplified Chinese. Each applies to the current form.

- In **个人档案** (Profile), expand **选择分析范围** (Select scope) and choose **English** under **分析语言 / Analysis language**. The same control appears in **判断对照** (Belief check) and **时间比较** (Period comparison). The model receives the language request for both extraction and review. Results depend on the provider. Check the scope before starting a paid request.
- At the bottom of **个人档案**, select **English** under **导出语言 / Export language** for Markdown headings and HTML share card labels. Export works locally. It leaves your summary, saved findings, revisions, quotations and JSON data in their original form.

## Use your own conversations

Import and search work offline. Analysis requires your own compatible model endpoint and model name. Supply `SELFDIFF_API_KEY` in the server process environment when needed; the app neither persists nor reads it back to the UI. `SELFDIFF_BASE_URL` and `SELFDIFF_MODEL` are optional environment defaults. HTTPS endpoints and loopback HTTP endpoints are supported. The provider must support `/chat/completions` and JSON-object output.

## Supported inputs

| Source | Tested format family |
|---|---|
| RecallNest (current source build) | One `recallnest.selection.v1` file of selected, timestamped user messages |
| Codex | JSONL session_meta/response_item text messages, or event-only records |
| Claude Code | JSONL user/assistant messages and text blocks; tool results excluded |
| WorkBuddy | JSONL type:message with role/content, directly or in message |
| ChatGPT | Official conversations.json/ZIP with a conversation ID and a complete parent chain from current_node |
| Claude web | Official conversations.json/ZIP with a conversation ID and chat_messages |
| DeepSeek, Doubao, Qwen Office and others | Normalized JSON or explicit User:/Assistant: Markdown/text |

Optional message IDs that are null or blank use the same position fallback as missing IDs. Keep the file order stable or supply explicit IDs. Preview rejects conflicting versions of the same message in one import. If an older import merged several messages, reimport the original file into a new workspace to verify the count. Existing history stays intact.

These adapters target fixture-tested format families. There is no browser credential extraction, whole-disk crawl, or native cloud-account history scanner. Unknown formats produce warnings/errors rather than invented support.

## Privacy and limits

Data, evidence and revisions remain in local SQLite. Model calls occur only after you start them, sending selected user messages and candidate findings to your configured provider. There is no account, CDN, default telemetry or automatic public sharing.

Findings reflect imported material, not your complete real-world identity. They need your review. Assistant-generated output is not proof of your ability or action; quotes, hypotheticals and role-play are not personal facts. Heuristics and models can still misclassify content. No clinical diagnosis or unsupported personality/ability ranking is provided.

Deleting a conversation conservatively clears generated insights, revisions, snapshots and analysis caches in that workspace, preventing indirect remnants. Remaining sources can be reanalyzed. External source files and previously downloaded exports are not deleted.

## Develop

Use Python 3.10+ and Node.js 22.12+. From a local checkout, activate a dedicated virtual environment and run the following commands.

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

Install Chromium with `npx playwright install chromium` from `web/`, then run `npm run test:e2e`. Browser tests use synthetic conversations and a local fake HTTP model, with a test-only key replacing inherited credentials. They validate the application, not a live provider or psychological inference quality.

See [development](docs/development.md), [contributing](CONTRIBUTING.md), and [MIT license](LICENSE).
