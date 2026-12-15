# SelfDiff · 见己

**Two stalled projects. Does that mean you always procrastinate?**

If you plan projects in AI chats, SelfDiff lets you check that belief against your own words. Trace a finding back to the messages, look for exceptions and write a more precise account. Your original quotes and earlier revisions stay available.

[One-click setup](#one-click-setup-prompt) · [Try the demo](#run) · [Supported inputs](#supported-inputs) · [Privacy](docs/privacy.md) · [中文说明](README.md)

<p align="center">
  <img src="docs/images/demo-evidence.png" width="370" alt="Two synthetic conversations mention comparing options without starting. Each links to the original message.">
  <img src="docs/images/demo-revision.png" width="370" alt="The reviewer selects partial agreement and adds that a clear goal makes it possible to start on the same day.">
</p>

> “When requirements are vague, I keep comparing options. **When the goal is clear, I usually start the same day.**”
>
> The person in this [fictional profile](docs/images/demo.png) added that distinction after reviewing the messages.

## One-click setup prompt

Paste into an assistant with local terminal access. The demo needs no model key.

```text
Install the https://github.com/wind127/selfdiff release in a new venv. Start locally with a fresh data folder, verify the demo and give me the restart command.
```

## Run

Use Python 3.10+. The wheel includes the UI, so you can skip Node.js. In a new folder, create a virtual environment with `python -m venv .venv`. Activate with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `. .venv/bin/activate` on macOS and Linux.

```sh
python -m pip install https://github.com/wind127/selfdiff/releases/download/v0.1.1/selfdiff-0.1.1-py3-none-any.whl
python -m selfdiff.cli serve
```

If your browser does not open automatically, use the one-time link in your terminal. In the Chinese UI, choose **体验示例 → 个人档案 → 查看依据与反例** to check the quotes. Choose **部分符合** (partly agree) and save your own revision. The demo uses a separate workspace with prewritten findings. [Analyzing your own chats](#use-your-own-conversations) requires a model.

The server listens on `127.0.0.1:8765` and stores data in `~/.selfdiff` by default. Stop with `Ctrl+C`. To restart, activate the same environment and run `selfdiff serve`.

## Features

- Six profile dimensions: goals and values, thinking and decisions, learning and collaboration, action and results, interests, and change. Missing evidence stays missing.
- Exact quote, role, version and workspace validation. Recurring patterns need at least two independent conversations, not a confidence score.
- Confirm, partially agree, reject, rewrite, and reopen findings. Preserve your revision history and rejected topic keys.
- Challenge a self-belief using supporting, opposing and contextual evidence.
- Compare two date windows, keeping unknown timestamps out of temporal conclusions.
- Full JSON/Markdown exports; separate, explicitly reviewed HTML share cards without automatic raw quotes or source links.
- Single-worker analysis with progress, cancellation, interruption handling and coverage reporting.

## Use your own conversations

Import and search work offline. Analysis requires your own compatible model endpoint and model name. Supply `SELFDIFF_API_KEY` in the server process environment when needed; the app neither persists nor reads it back to the UI. `SELFDIFF_BASE_URL` and `SELFDIFF_MODEL` are optional environment defaults. HTTPS endpoints and loopback HTTP endpoints are supported. The provider must support `/chat/completions` and JSON-object output.

## Supported inputs

| Source | Tested format family |
|---|---|
| RecallNest (current source build) | One `recallnest.selection.v1` file of selected, timestamped user messages |
| Codex | JSONL session_meta/response_item text messages, or event-only records |
| Claude Code | JSONL user/assistant messages and text blocks; tool results excluded |
| WorkBuddy | JSONL type:message with role/content, directly or in message |
| ChatGPT | Official conversations.json/ZIP, following current_node's selected branch |
| Claude web | Official conversations.json/ZIP with chat_messages and human/assistant senders |
| DeepSeek, Doubao, Qwen Office and others | Normalized JSON or explicit User:/Assistant: Markdown/text |

These adapters target fixture-tested format families. There is no browser credential extraction, whole-disk crawl, or native cloud-account history scanner. Unknown formats produce warnings/errors rather than invented support.

## Privacy and limits

Data, evidence and revisions remain in local SQLite. Model calls occur only after you start them, sending selected user messages and candidate findings to your configured provider. There is no account, CDN, default telemetry or automatic public sharing.

Findings reflect imported material, not your complete real-world identity. They need your review. Assistant-generated output is not proof of your ability or action; quotes, hypotheticals and role-play are not personal facts. Heuristics and models can still misclassify content. No clinical diagnosis or unsupported personality/ability ranking is provided.

Deleting a conversation conservatively clears generated insights, revisions, snapshots and analysis caches in that workspace, preventing indirect remnants. Remaining sources can be reanalyzed. External source files and previously downloaded exports are not deleted.

## Develop

Python 3.10+, Node.js 22.12+. Activate a dedicated virtual environment first:

```sh
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
npm --prefix web ci
python scripts/build_release.py
python -m pytest -q
npm --prefix web run typecheck
```

Install Chromium with `npx playwright install chromium` from `web/`, then run `npm run test:e2e`. Browser tests use synthetic conversations and a local fake HTTP model, with a test-only key replacing inherited credentials. They validate the application, not a live provider or psychological inference quality.

See [development](docs/development.md), [contributing](CONTRIBUTING.md), and [MIT license](LICENSE).
