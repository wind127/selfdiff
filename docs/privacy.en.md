# Privacy and data retention

**English** · [简体中文](privacy.md)

## On your device

SelfDiff serves the interface on the local loopback address. It uses local assets, system fonts and a fictional demo. There is no cloud account, automatic sync or default telemetry. The demo has a separate workspace and uses prewritten findings.

Keep the one-time launch URL private. It opens a local session with an HttpOnly, SameSite cookie. The API checks the host, origin when present and a token for writes. Do not expose this personal service through port forwarding, a reverse proxy or a public network address.

The browser remembers the workspace ID and current page. The server keeps task status and confirmed imports, including message versions, in SQLite under your data directory (by default `~/.selfdiff`). Protect that directory and any backups.

## Import and updates

Choose the files or directories to import. SelfDiff does not collect browser credentials or fetch account histories. The web service holds up to three unconfirmed previews in memory. Confirmation expires after 30 minutes. The original files stay unchanged.

When you reimport a complete conversation export, the current branch replaces the previous one. Older versions remain available for checking citations. New analyses use the active versions. Findings that rely on replaced messages or removed branches become invalid. Snapshots retain the findings, evidence and revisions recorded when you saved them.

## Model requests

Import, search, edits, deletion and export work without model calls. A connection test sends a short request without conversation data and may incur a charge.

Before starting an analysis, belief check or period comparison, check your selection and the provider's fees and retention policy. Model requests can include the following data.

- Selected user messages, workspace ID, conversation and message IDs, message versions, sources, timestamps and content types.
- The selected scope and output language. Belief checks also send your claim. Period comparisons send the theme, both date ranges and details such as the gap between them.
- During review, candidate findings, quotes and context from the selected messages. Profile analyses and belief checks without source or date filters may also send existing topic keys and review statuses from the current workspace.

Set `SELFDIFF_API_KEY` in the server process environment. SelfDiff stores the endpoint and model name in SQLite, keeps the key out of those settings and omits credentials and request bodies from provider errors shown in the UI. Keep secrets out of URLs, model names, source text and reports.

Cancelling a job stops subsequent requests. A request already sent may still cost money. SelfDiff checks quotations and scope before showing findings. It reviews at most 64 candidate groups per run. If a run is incomplete, try a narrower selection. After you reject a finding, new candidates require explicit review.

## Exports and deletion

- JSON and Markdown exports can contain original quotes, your revisions and snapshots. Keep them private. English export labels leave saved text unchanged.
- An HTML share card contains the public summary you enter and approve. The app does not automatically attach source text, paths, conversation links, IDs or dates. Inspect your text before sharing. SelfDiff does not publish the file.
- A RecallNest memory review contains your confirmed revision and source references. It is a separate plain-text JSON file. Keep it private even though it omits the raw quotes.
- Deleting a conversation removes its message versions and clears **all** derived findings, revisions, evidence, snapshots and analysis caches in that workspace. Some invalidated records remain without their content. Earlier jobs cannot restore deleted findings. You can analyze the remaining conversations again.
- You control the original files, previously downloaded exports and backups. Deleting data in SelfDiff does not erase those copies or recall material already sent to a provider.
