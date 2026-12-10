<p align="right">
  <img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> <strong>EN</strong>
  &nbsp;·&nbsp;
  <a href="./README.pt-BR.md"><img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> PT-BR</a>
  &nbsp;·&nbsp;
  <a href="./README.ja.md"><img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> 日本語</a>
  &nbsp;·&nbsp;
  <a href="./README.zh-CN.md"><img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> 中文</a>
</p>

# ablit

**A fast, lightweight local terminal coding & automation agent for any OpenAI-compatible API.**

Low RAM footprint, zero Electron overhead, no bloated hidden prompt burning your tokens — just open your terminal, run `ablit`, and let the model read files, apply colored diffs with instant `/undo`, grep your repo, fetch docs, and run live shell commands.

![ablit preview](assets/preview.png)

---

## Why `ablit`

- **Works with any OpenAI-compatible endpoint** — built-in presets for **OpenAI**, **OpenRouter**, **Ollama**, **LM Studio**, **Abliteration**, or any custom `OPENAI_BASE_URL` / `ABLIT_BASE_URL`.
- **8 local tools out of the box** — file read/write/surgical edit (with colored unified diffs), fast file discovery (Everything MFT `es.exe` on Windows + cross-platform walk), regex grep, clean web-doc fetching (`fetch_url`), and live-streamed shell execution.
- **Fast by default, reversible by design (`/undo` + `/safe`)** — every write/edit snapshots the original file into `.backups/` before touching disk. Roll back with `/undo`, or toggle `/safe` for step-by-step `[Y/n]` confirmations.
- **Multi-key pool with automatic failover (`/key`)** — configure backup API keys in `keys.json` or `ABLIT_API_KEYS`; if a key hits billing/quota limits mid-turn, `ablit` rotates cleanly and finishes the task.
- **Clipboard vision & auto-saved sessions** — take a screenshot, run `/paste`, and ask about it. Every session auto-saves locally (`ablit -r` picks up right where you left off).

---

## Agent Loop Architecture

```mermaid
flowchart LR
    U["User Prompt or /paste"] --> C["Streaming Chat Completion (OpenAI-Compatible API)"]
    C -->|"Billing or Quota Error"| K["KeyPool Auto-Failover (/key rotation)"]
    K --> C
    C -->|"Tool Call(s)"| G{"/safe mode?"}
    G -->|"Yes"| A["Confirm [Y/n/a]"]
    G -->|"No (AUTO)"| B["Pre-Edit Snapshot (.backups/ for /undo)"]
    A -->|"Approved"| B
    B --> T["Execute Local Tool (files / grep / fetch / shell)"]
    T -->|"Tool Result"| C
    C -->|"Final Response"| S["Stream Output + Auto-Save Session"]
```

---

## Tool Capabilities

| Tool | What it does | Safety & Platform Notes |
|---|---|---|
| `read_file` | Reads files with 1-based line numbers and optional line slices | Read-only, truncates safely at 36k chars |
| `write_file` | Creates or overwrites files, auto-creating parent folders | Pre-write backup for `/undo` + colored unified diff |
| `edit_file` | Exact single or global substring replacement | Pre-edit backup for `/undo` + colored unified diff |
| `list_dir` | Lists directories and file sizes sorted cleanly | Read-only, capped at 200 entries |
| `find_files` | Fast filename/glob discovery across projects | Uses Everything `es.exe` MFT on Windows; Python walk fallback everywhere |
| `grep_files` | Recursive regex/text search returning `path:line: snippet` | Skips binaries, `.git`, `node_modules`, build folders |
| `fetch_url` | Fetches webpages/docs/raw URLs into clean readable text | Keeps local tools enabled (no mode switch required) |
| `run_command` | Runs shell commands with live streamed output | PowerShell on Windows, `bash`/`sh` on macOS & Linux; `Ctrl+C` kills only the command |

---

## Provider Presets

Configure via `.env`, CLI flags (`-p` / `--base-url`), or live inside chat with `/provider`:

| Preset | Base URL | Default Model | API Key |
|---|---|---|---|
| `openai` *(default)* | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` or `ABLIT_API_KEY` |
| `openrouter` | `https://openrouter.ai/api/v1` | `anthropic/claude-sonnet-4` | `OPENAI_API_KEY` or `ABLIT_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | `llama3.1` | None (local) |
| `lmstudio` | `http://localhost:1234/v1` | `local-model` | None (local) |
| `abliteration` | `https://api.abliteration.ai/v1` | `abliterated-model-large-flash` | `OPENAI_API_KEY` or `ABLIT_API_KEY` |
| `custom` | Any `--base-url` / `OPENAI_BASE_URL` | Configurable (`ABLIT_MODEL`) | Optional for `localhost` |

---

## Quickstart

### Windows (1-Command Setup)

Requires **Python 3.10+** and **Git** ([Windows Terminal](https://apps.microsoft.com/detail/9n0dx20hk701) recommended):

```powershell
git clone https://github.com/scarabelotdev/ablit.git "$HOME\ablit"; cd "$HOME\ablit"; powershell -ExecutionPolicy Bypass -File .\install.ps1
```

`install.ps1` installs dependencies, registers a global `ablit` command in `%USERPROFILE%\.local\bin` (added to your `PATH`), and walks you through setting up `.env`. Open a new terminal tab and run `ablit`.

### macOS & Linux

```bash
git clone https://github.com/scarabelotdev/ablit.git ~/ablit && cd ~/ablit && pip install -r requirements.txt && cp .env.example .env
```

Add your API key (or set `ABLIT_PROVIDER=ollama` for local models) in `.env`, then run:

```bash
python3 ~/ablit/chat.py
```

*(Optional alias for `~/.bashrc` or `~/.zshrc`: `alias ablit="python3 $HOME/ablit/chat.py"`)*

---

## Daily Usage

```bash
ablit                                      # Start a new interactive session
ablit -r                                   # Resume the most recent saved session
ablit -p ollama -m llama3.1                # Run 100% locally against Ollama
ablit -p openrouter -m sonnet              # Use OpenRouter with Claude Sonnet
ablit --safe                               # Require [Y/n] confirmation for writes & commands
ablit "explain the error in server.log"    # One-shot mode (runs and exits)
```

### Slash Commands

| Command | Description |
|---|---|
| `/guide` | Render the full practical guide right inside the terminal |
| `/provider [preset \| url]` | List presets or switch API endpoint live |
| `/model [alias \| id]` | Switch active model (`gpt4o`, `mini`, `sonnet`, `llama`, `flash`, `v2`, or any ID) |
| `/think [off\|none\|low\|medium\|high\|max]` | Control reasoning effort |
| `/trace` | Show or hide live reasoning token stream |
| `/key [KEY \| add \| list \| use N \| rm N]` | Manage API key pool & live key swaps |
| `/retry` | Replay the last turn without losing context |
| `/undo [N \| list]` | Revert recent file writes/edits from `.backups/` |
| `/safe` | Toggle `[Y/n]` confirmation before edits and commands |
| `/tools` | Toggle local agent tools ON/OFF |
| `/paste` | Attach a screenshot directly from your clipboard |
| `/image <path>` | Attach an image file from disk |
| `/resume [N]` | List or reload auto-saved conversations |
| `/compact` | Summarize older turns while keeping the last 2 turns verbatim |
| `/web` | Toggle provider-native web search |
| `/cd <dir>` | Change working directory mid-session |
| `/credits` | Check USD balance on supported providers |
| `/save` | Export the current chat to Markdown (`chats/`) |
| `/exit` | Quit `ablit` (`Ctrl+D`) |

---

## Privacy & Local Storage

Your credentials (`.env`, `keys.json`), shell history (`.history`), pre-edit backups (`.backups/`), and transcripts (`sessions/`, `chats/`) stay **100% local on your machine** and are excluded in `.gitignore`.

For detailed workflows, read [GUIDE.md](GUIDE.md) or run `/guide` inside `ablit`.

## License

[MIT](LICENSE)
