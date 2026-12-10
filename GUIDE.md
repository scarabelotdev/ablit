# `ablit` Practical Guide

A fast, lightweight local terminal agent compatible with any OpenAI-style API endpoint (OpenAI, OpenRouter, Ollama, LM Studio, Abliteration, or custom gateways).
No bloated Electron wrapper, no hidden mega-prompt burning tokens, and direct access to your files and shell.

---

## 1. Launching from the Terminal

- **`ablit`** — starts a clean interactive session (local tools ON in auto mode + `/undo` backups active).
- **`ablit -p openrouter`** — starts using a specific provider preset (`openai`, `openrouter`, `ollama`, `lmstudio`, `abliteration`).
- **`ablit --base-url http://localhost:8000/v1 -m my-model`** — connects to any custom OpenAI-compatible server.
- **`ablit -r`** — immediately resumes the most recent session (restoring history and working directory).
- **`ablit -r 2`** — resumes the 2nd most recent session.
- **`ablit --safe`** — prompts `[Y/n]` confirmation before editing files or running shell commands.
- **`ablit "summarize git status and fix failing tests"`** — one-shot mode (runs, prints output, exits).
- **`ablit -m gpt4o -t high "debug this race condition"`** — selects model and reasoning effort upfront.

---

## 2. Built-in Local Tools (8 Tools)

When you ask for practical work, `ablit` acts directly instead of telling you to copy-paste scripts:

1. **`read_file`** — reads local files with exact line numbers and optional line ranges.
2. **`write_file`** — creates or overwrites files (prints a colored unified diff + saves a pre-edit backup).
3. **`edit_file`** — performs targeted substring replacements (colored diff + automatic backup).
4. **`list_dir`** — lists directory contents sorted by folders and file sizes.
5. **`find_files`** — finds files rapidly by name or glob (uses Everything CLI `es.exe` on Windows when available, with automatic cross-platform Python fallback).
6. **`grep_files`** — recursively searches text or regex patterns across source files, returning `file:line: snippet`.
7. **`fetch_url`** — fetches webpages, API docs, or raw URLs as clean text **without disabling local tools**.
8. **`run_command`** — executes shell commands (PowerShell on Windows, `bash`/`sh` on macOS & Linux) with **live streamed output** (`Ctrl+C` interrupts only the running command).

---

## 3. Safety & Rollback (`/undo` and `/safe`)

By default, `ablit` runs in **AUTO** mode so multi-step edits stay fast:
- Every file creation or edit snapshots the previous state into `.backups/`.
- If an edit misses the mark:
  - **`/undo`** — reverts the last file edit (restores previous content or removes a newly created file).
  - **`/undo 3`** — reverts the last 3 file modifications.
  - **`/undo list`** — lists every entry in the current session's undo stack.
- Want manual approval before every write or shell command? Run **`/safe`**. Toggle **`/safe`** again (or press `a` at the `[Y/n/a=auto]` prompt) to return to AUTO mode.

---

## 4. Provider Presets & Live Switching (`/provider`)

Switch backends at any time without restarting your terminal:

| Preset | Base URL | Default Model | API Key |
|---|---|---|---|
| `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | Required |
| `openrouter` | `https://openrouter.ai/api/v1` | `anthropic/claude-sonnet-4` | Required |
| `ollama` | `http://localhost:11434/v1` | `llama3.1` | Not required |
| `lmstudio` | `http://localhost:1234/v1` | `local-model` | Not required |
| `abliteration` | `https://api.abliteration.ai/v1` | `abliterated-model-large-flash` | Required |

- **`/provider`** — displays the presets table and highlights the active endpoint.
- **`/provider ollama`** — switches immediately to your local Ollama server.
- **`/provider https://your-gateway.example/v1`** — switches to any custom OpenAI-compatible URL.

---

## 5. Multi-Key Pool & Auto-Failover (`/key`)

You can register multiple API keys via `.env` (`ABLIT_API_KEYS=key1,key2`) or interactively with `/key`. If one key hits a billing/quota error mid-turn, `ablit` **automatically rotates to the next available key** and continues without losing conversation history.

- **`/key`** — displays the active masked key and balance (on providers exposing `/credits`).
- **`/key <NEW_KEY>`** — adds and activates the key immediately without resetting the chat.
- **`/key add <BACKUP_KEY>`** — adds a backup key in standby.
- **`/key list`** — lists all keys in the pool with live status.
- **`/key use 2`** — manually switches to key `#2`.
- **`/key rm 2`** — removes key `#2` from the pool.
- **`/retry`** — replays the last user turn (handy right after swapping a key or model).

---

## 6. Sessions, Compaction & Vision (`/resume`, `/compact`, `/paste`)

- **Auto-save:** every completed turn is automatically saved to `sessions/`.
- **`/resume`** — lists your 15 most recent sessions; **`/resume 1`** loads session `#1`.
- **`/compact`** — summarizes older turns into a dense engineering brief while keeping the last 2 turns verbatim to save input tokens.
- **`/paste`** — attaches an image directly from your system clipboard (e.g., `Win+Shift+S` on Windows or `Cmd+Ctrl+Shift+4` on macOS). Type your prompt and press Enter.
- **`/image path/to/screenshot.png`** — attaches an image file from disk.
- **`/save`** — exports the current session to a timestamped Markdown file in `chats/`.

---

## 7. Models, Reasoning & Navigation

- **`/model <id | alias>`** — switches models live. Built-in aliases: `gpt4o`, `mini`, `o3-mini`, `sonnet`, `llama`, `flash`, `model`, `v2` (or pass any raw model ID).
- **`/think off | none | low | medium | high | max`** — adjusts reasoning effort (`off` omits the parameter for maximum compatibility across non-reasoning models).
- **`/trace`** — toggles live streaming of `reasoning_content` tokens.
- **`/web`** — toggles provider-native web search (pauses local tools while ON; to read a specific URL with local tools active, keep `/web` OFF and paste the link so `fetch_url` handles it).
- **`/cd <path>`** — changes the agent's working directory mid-session.
- **`/system <text | clear>`** — sets or clears a custom system prompt.
- **`/credits`** — queries `/credits` balance on supported providers (OpenRouter, Abliteration).
- **`/clear`** — starts a new blank session.
- **`/exit`** or **`Ctrl+D`** — exits `ablit`.
