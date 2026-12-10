# ablit

Small terminal coding agent for any OpenAI-compatible chat completions API (`openai`, `openrouter`, `ollama`, `lmstudio`, `abliteration`, or a custom `--base-url`).

Streams responses directly in the terminal and exposes eight local tools with automatic pre-edit file snapshots (`.backups/`) for `/undo`.

## Local Tools

| Tool | Behavior |
| :--- | :--- |
| `read_file` | 1-based line-numbered file reads with optional line ranges (truncated at 36k chars) |
| `write_file` / `edit_file` | Creates/edits files with colored unified diffs; saves a pre-edit copy in `.backups/` |
| `list_dir` / `find_files` | Directory listing and filename search (uses Everything `es.exe` on Windows when present, Python walk fallback) |
| `grep_files` | Recursive regex/text search skipping `.git`, `node_modules`, and binaries |
| `fetch_url` | Fetches web pages or raw docs as plain text without disabling local tools |
| `run_command` | Runs PowerShell (Windows) or `bash`/`sh` (macOS/Linux) with live output; `Ctrl+C` terminates only the child command |

## Setup

### Windows

```powershell
git clone https://github.com/scarabelotdev/ablit.git "$HOME\ablit"
cd "$HOME\ablit"
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

### macOS / Linux

```bash
git clone https://github.com/scarabelotdev/ablit.git ~/ablit
cd ~/ablit && pip install -r requirements.txt && cp .env.example .env
python3 chat.py
```

## Examples

```bash
ablit                                   # interactive session
ablit -r                                # resume most recent local session
ablit -p ollama -m llama3.1             # local Ollama endpoint (no key)
ablit -p openrouter -m sonnet           # OpenRouter preset
ablit --safe                            # prompt [Y/n] before writes & shell commands
ablit "explain the error in server.log" # one-shot mode
```

Inside chat: `/provider`, `/model`, `/undo`, `/safe`, `/key` (multi-key failover pool), `/paste` (clipboard image), `/resume`, `/compact`, `/guide`. See [GUIDE.md](GUIDE.md) for the full command list.

## Local Storage

`.env`, `keys.json`, `.history`, `.backups/`, `sessions/`, and `chats/` stay local and are excluded by `.gitignore`.

## License

MIT — see [LICENSE](LICENSE).
