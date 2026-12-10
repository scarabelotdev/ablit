<p align="right">
  <a href="./README.md"><img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> EN</a>
  &nbsp;·&nbsp;
  <a href="./README.pt-BR.md"><img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> PT-BR</a>
  &nbsp;·&nbsp;
  <a href="./README.ja.md"><img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> 日本語</a>
  &nbsp;·&nbsp;
  <img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> <strong>中文</strong>
</p>

# ablit

**支持任意 OpenAI 兼容接口的超轻量本地终端编程 Agent——零 Electron、无臃肿隐藏提示词、彩色 Diff、一键 `/undo` 与多 Key 自动故障转移。**

原生适配 OpenAI、OpenRouter、Ollama、LM Studio、Abliteration 及自定义端点，内置 8 项本地文件/搜索/网页抓取/终端执行工具，开箱即用。

![ablit preview](assets/preview.png)

---

## 为什么选择 ablit？

低内存启动、零多余 Token 税，每次改文件自动备份到 `.backups/`，支持 `/paste` 剪贴板识图、`/safe` 逐步确认与 `ablit -r` 断点续聊。

| 预设服务商 | Base URL | 默认模型 | API Key |
| :--- | :--- | :--- | :--- |
| `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` |
| `openrouter` | `https://openrouter.ai/api/v1` | `anthropic/claude-sonnet-4` | `OPENAI_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | `llama3.1` | 无需（纯本地） |
| `lmstudio` | `http://localhost:1234/v1` | `local-model` | 无需（纯本地） |

---

## 执行循环架构

```mermaid
flowchart LR
    U["Prompt / /paste"] --> C["Streaming Chat Completion (OpenAI-Compatible)"]
    C -->|"Quota Error"| K["KeyPool Auto-Failover (/key)"]
    K --> C
    C -->|"Tool Call"| G{"/safe?"}
    G -->|"Yes"| A["Confirm [Y/n/a]"]
    G -->|"No (AUTO)"| B["Pre-Edit Backup (.backups/ for /undo)"]
    A --> B
    B --> T["Local Tools (files / grep / fetch / shell)"]
    T --> C
    C --> S["Stream Output + Auto-Save Session"]
```

- 每次写入前自动备份原文件，随时 `/undo` 回滚；Key 触发额度上限时自动切换备用 Key。

---

## 内置 8 项本地工具

| 工具 | 功能 |
| :--- | :--- |
| `read_file` / `write_file` / `edit_file` | 行号读取、彩色 Diff 精准替换与自动备份 |
| `list_dir` / `find_files` / `grep_files` | Windows MFT `es.exe` 极速找文件 + 正则检索 |
| `fetch_url` | 抓取文档网页为干净文本 |
| `run_command` | PowerShell / bash 实时流式输出执行 |

---

## 快速开始

```powershell
git clone https://github.com/scarabelotdev/ablit.git "$HOME\ablit"
cd "$HOME\ablit"
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

---

## 常用斜杠命令

`/provider`、`/model`、`/undo`、`/safe`、`/paste`、`/resume`、`/compact`、`/key`、`/guide`。

---

## 隐私与本地存储

`.env`、`keys.json`、`.backups/` 与 `sessions/` 均仅保存在本地并已被 `.gitignore` 保护。

---

## 许可证

MIT 协议 — 详见 [LICENSE](LICENSE)。
