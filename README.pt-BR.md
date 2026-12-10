<p align="right">
  <a href="./README.md"><img src="./assets/flags/us.svg" width="16" align="absmiddle" alt="EN" /> EN</a>
  &nbsp;·&nbsp;
  <img src="./assets/flags/br.svg" width="16" align="absmiddle" alt="PT-BR" /> <strong>PT-BR</strong>
  &nbsp;·&nbsp;
  <a href="./README.ja.md"><img src="./assets/flags/jp.svg" width="16" align="absmiddle" alt="日本語" /> 日本語</a>
  &nbsp;·&nbsp;
  <a href="./README.zh-CN.md"><img src="./assets/flags/cn.svg" width="16" align="absmiddle" alt="中文" /> 中文</a>
</p>

# ablit

**Um agente de código e automação ultraleve no terminal para qualquer API compatível com OpenAI.**

Baixo consumo de RAM, zero Electron, sem prompts ocultos gigantes queimando seus tokens — abra o terminal, digite `ablit` e deixe o modelo ler arquivos, aplicar diffs coloridos com `/undo` instantâneo, buscar código com regex, ler documentação web e rodar comandos de shell ao vivo.

![ablit preview](assets/preview.png)

---

## Por que `ablit`?

- **Qualquer endpoint OpenAI-compatible** — presets prontos para **OpenAI**, **OpenRouter**, **Ollama**, **LM Studio**, **Abliteration** ou qualquer `OPENAI_BASE_URL` customizado.
- **8 ferramentas locais nativas** — `read_file`, `write_file`, `edit_file` (com diff colorido), `list_dir`, `find_files` (usa Everything `es.exe` no Windows + fallback multiplataforma), `grep_files`, `fetch_url` e `run_command` em streaming.
- **Rápido por padrão, reversível por design (`/undo` + `/safe`)** — toda escrita cria backup automático em `.backups/`. Desfaça com `/undo` ou ligue `/safe` para confirmar cada ação `[Y/n]`.
- **Pool multi-chave com failover automático (`/key`)** — alterna automaticamente em erros de cota/saldo.
- **Visão via clipboard (`/paste`) & sessões salvas (`ablit -r`)**.

---

## Instalação Rápida

### Windows (1 Comando)
```powershell
git clone https://github.com/scarabelotdev/ablit.git "$HOMEblit"; cd "$HOMEblit"; powershell -ExecutionPolicy Bypass -File .\install.ps1
```

### macOS & Linux
```bash
git clone https://github.com/scarabelotdev/ablit.git ~/ablit && cd ~/ablit && pip install -r requirements.txt && cp .env.example .env
python3 ~/ablit/chat.py
```

### Uso Diário
```bash
ablit                                      # Nova sessão interativa
ablit -r                                   # Retomar última sessão
ablit -p ollama -m llama3.1                # 100% local via Ollama
ablit -p openrouter -m sonnet              # OpenRouter + Claude Sonnet
ablit --safe                               # Modo de confirmação passo a passo
```

## Licença

[MIT](LICENSE)
