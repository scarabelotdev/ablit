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

**适配任意 OpenAI 兼容接口的超轻量本地终端编程与自动化代理。**

极低内存占用、零 Electron、无冗余隐藏系统提示词。打开终端运行 `ablit`，即可让模型直接读写文件、应用带彩色 Diff 且支持 `/undo` 秒回滚的修改、正则检索代码、抓取网页文档并流式执行 Shell 命令。

![ablit preview](assets/preview.png)

---

## 核心特点

- **全接口兼容：** 内置 **OpenAI**、**OpenRouter**、**Ollama**、**LM Studio**、**Abliteration** 及自定义 `OPENAI_BASE_URL` 预设。
- **开箱即用 8 项本地工具：** `read_file`、`write_file`、`edit_file`、`list_dir`、`find_files`（Windows 自动调用 Everything `es.exe`）、`grep_files`、`fetch_url`、`run_command`。
- **默认高效、随时可逆（`/undo` + `/safe`）：** 每次修改自动备份到 `.backups/`，支持一键回滚或逐步确认。
- **多 Key 自动容灾切换（`/key`）**、**剪贴板截图识图（`/paste`）**、**本地会话自动续聊（`ablit -r`）**。

---

## 快速开始

```powershell
# Windows 一键安装
git clone https://github.com/scarabelotdev/ablit.git "$HOMEblit"; cd "$HOMEblit"; powershell -ExecutionPolicy Bypass -File .\install.ps1
```

```bash
# macOS / Linux
git clone https://github.com/scarabelotdev/ablit.git ~/ablit && cd ~/ablit && pip install -r requirements.txt && cp .env.example .env
python3 ~/ablit/chat.py
```

## 开源协议

[MIT](LICENSE)
