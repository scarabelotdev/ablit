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

**Agente local ultraleve de código e automação no terminal para qualquer API compatível com OpenAI — zero Electron, zero prompt escondido inchado, diffs coloridos e /undo instantâneo.**

Abra o terminal, digite `ablit` e deixe qualquer modelo (OpenAI, OpenRouter, Ollama, LM Studio, Abliteration ou URL customizada) ler arquivos, aplicar diffs cirúrgicos com backup automático, rodar grep, ler documentação web e executar comandos com saída ao vivo.

![ablit preview](assets/preview.png)

---

## Por que usar o ablit?

Projetado para máxima velocidade em hardware modesto: sem interface pesada, com pool de múltiplas chaves e failover automático (`/key`), visão por clipboard (`/paste`), modo seguro opcional (`/safe`) e sessões salvas localmente (`ablit -r`).

| Preset de Provedor | Base URL | Modelo Padrão | Chave de API |
| :--- | :--- | :--- | :--- |
| `openai` *(padrão)* | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` ou `ABLIT_API_KEY` |
| `openrouter` | `https://openrouter.ai/api/v1` | `anthropic/claude-sonnet-4` | `OPENAI_API_KEY` ou `ABLIT_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | `llama3.1` | Nenhuma (local) |
| `lmstudio` | `http://localhost:1234/v1` | `local-model` | Nenhuma (local) |
| `abliteration` | `https://api.abliteration.ai/v1` | `abliterated-model-large-flash` | `OPENAI_API_KEY` ou `ABLIT_API_KEY` |

---

## Loop do Agente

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

- **Reversível por padrão:** Toda escrita cria snapshot automático em `.backups/` — digite `/undo` para reverter na hora.
- **Failover de chaves (`/key`):** Se uma chave estourar cota no meio do turno, o `KeyPool` troca automaticamente e termina a resposta.

---

## 8 Ferramentas Locais Integradas

| Ferramenta | Função | Segurança |
| :--- | :--- | :--- |
| `read_file` | Lê arquivos numerados por linha com slice opcional | Somente leitura |
| `write_file` / `edit_file` | Criação e edição cirúrgica com diff unificado colorido | Backup automático em `.backups/` |
| `list_dir` / `find_files` | Listagem limpa e descoberta rápida (MFT `es.exe` + walk) | Somente leitura |
| `grep_files` | Busca regex recursiva ignorando `.git`, `node_modules` e binários | Somente leitura |
| `fetch_url` | Lê páginas web e docs direto como texto limpo | Sem perder ferramentas locais |
| `run_command` | Executa PowerShell / bash com streaming ao vivo | `Ctrl+C` mata só o comando |

---

## Início Rápido

```powershell
git clone https://github.com/scarabelotdev/ablit.git "$HOME\ablit"
cd "$HOME\ablit"
powershell -ExecutionPolicy Bypass -File .\install.ps1
```
Abra uma nova aba do terminal e digite `ablit` (ou `ablit -p ollama -m llama3.1` para rodar 100% local).

---

## Comandos Slash Principais

- `/provider` e `/model` — Troca provedor e modelo ao vivo.
- `/undo` e `/safe` — Reverte edições recentes ou exige confirmação `[Y/n]`.
- `/paste` e `/image <caminho>` — Cola screenshots direto do clipboard pro modelo.
- `/resume` e `/compact` — Retoma sessões salvas ou compacta turnos antigos.

---

## Privacidade & Solução de Problemas

- `.env`, `keys.json`, `.backups/`, `.history` e `sessions/` ficam 100% locais e no `.gitignore`.
- Se `ablit` não for reconhecido após instalar, abra uma nova janela do terminal para recarregar o `PATH`.

---

## Licença

Licença MIT — veja [LICENSE](LICENSE).
