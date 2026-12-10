<p align="right">
  <a href="./README.md"><img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> EN</a>
  &nbsp;·&nbsp;
  <a href="./README.pt-BR.md"><img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> PT-BR</a>
  &nbsp;·&nbsp;
  <img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> <strong>日本語</strong>
  &nbsp;·&nbsp;
  <a href="./README.zh-CN.md"><img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> 中文</a>
</p>

# ablit

**OpenAI 互換 API すべてに対応する超軽量ローカル CLI コーディングエージェント — Electron 不要・カラー diff・即 `/undo`・自動キー切替。**

OpenAI・OpenRouter・Ollama・LM Studio・Abliteration など任意のエンドポイントに接続し、ファイル編集・grep・Web ドキュメント取得・シェル実行をターミナルから軽快に行えます。

![ablit preview](assets/preview.png)

---

## なぜ ablit なのか

隠しシステムプロンプトによるトークン浪費を排し、`.backups/` 自動バックアップ・マルチキーフェイルオーバー（`/key`）・クリップボード画像貼付（`/paste`）・セッション自動保存を備えています。

| プリセット | Base URL | 既定モデル | API キー |
| :--- | :--- | :--- | :--- |
| `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` |
| `openrouter` | `https://openrouter.ai/api/v1` | `anthropic/claude-sonnet-4` | `OPENAI_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | `llama3.1` | 不要（ローカル） |
| `lmstudio` | `http://localhost:1234/v1` | `local-model` | 不要（ローカル） |

---

## エージェントループ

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

- 書き込み前に必ず `.backups/` へ退避するため `/undo` でいつでも復元できます。

---

## 8 つのローカルツール

| ツール | 機能 |
| :--- | :--- |
| `read_file` / `write_file` / `edit_file` | 行番号付き読込・カラー diff 付き編集（`/undo` 対応） |
| `list_dir` / `find_files` / `grep_files` | Everything `es.exe` 高速検索＆正規表現 grep |
| `fetch_url` | Web ページ・技術文書をクリーンに取得 |
| `run_command` | PowerShell / bash のライブストリーミング実行 |

---

## クイックスタート

```powershell
git clone https://github.com/scarabelotdev/ablit.git "$HOME\ablit"
cd "$HOME\ablit"
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

---

## 主要スラッシュコマンド

`/provider`・`/model`・`/undo`・`/safe`・`/paste`・`/resume`・`/compact`・`/key`・`/guide`。

---

## プライバシー

認証情報・履歴・バックアップ・セッションはすべてローカル保持され `.gitignore` 対象です。

---

## ライセンス

MIT License — 詳細は [LICENSE](LICENSE) を参照してください。
