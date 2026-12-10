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

**あらゆる OpenAI 互換 API に対応する、超軽量ローカルターミナルコーディング＆自動化エージェント。**

低メモリ・Electron 不要・隠れた巨大プロンプトなし。ターミナルで `ablit` を起動するだけで、ファイル読書き、カラー diff＋即時 `/undo`、高速検索、ドキュメント取得、ライブシェル実行まで完結します。

![ablit preview](assets/preview.png)

---

## 主な特徴

- **マルチプロバイダー対応:** **OpenAI** / **OpenRouter** / **Ollama** / **LM Studio** / **Abliteration** / 任意の `OPENAI_BASE_URL` に対応。
- **8 つの組み込みローカルツール:** `read_file`, `write_file`, `edit_file`, `list_dir`, `find_files`（Windows では Everything MFT 高速検索）, `grep_files`, `fetch_url`, `run_command`。
- **安全設計 (`/undo` & `/safe`):** すべての編集前に `.backups/` へ自動スナップショットを保存。
- **複数 API キー自動フェイルオーバー (`/key`)**・**クリップボード画像貼り付け (`/paste`)**・**会話自動保存 (`ablit -r`)**。

---

## クイックスタート

```powershell
# Windows (1 コマンド)
git clone https://github.com/scarabelotdev/ablit.git "$HOMEblit"; cd "$HOMEblit"; powershell -ExecutionPolicy Bypass -File .\install.ps1
```

```bash
# macOS / Linux
git clone https://github.com/scarabelotdev/ablit.git ~/ablit && cd ~/ablit && pip install -r requirements.txt && cp .env.example .env
python3 ~/ablit/chat.py
```

## ライセンス

[MIT](LICENSE)
