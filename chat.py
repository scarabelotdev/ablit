#!/usr/bin/env python3
"""ablit — Fast local terminal coding & automation agent for any OpenAI-compatible API."""

from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import sys
import time
from pathlib import Path
from typing import Any

# Ensure UTF-8 on Windows terminals (cmd.exe / Windows Terminal)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

from openai import APIError, BadRequestError, OpenAI
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from keys import (
    PROVIDERS,
    KeyPool,
    ProviderPreset,
    fetch_credits,
    is_billing_error,
    mask_key,
    resolve_provider,
    save_env_var,
)
from sessions import SessionStore
from tools import IS_WINDOWS, SHELL_NAME, TOOLS_SCHEMA, UndoManager, execute_tool, resolve_path

ENV_FILE = BASE_DIR / ".env"
HISTORY_FILE = BASE_DIR / ".history"
BACKUP_DIR = BASE_DIR / ".backups"
GUIDE_FILE = BASE_DIR / "GUIDE.md"

MODEL_ALIASES = {
    "gpt4o": "gpt-4o",
    "mini": "gpt-4o-mini",
    "o3-mini": "o3-mini",
    "sonnet": "anthropic/claude-sonnet-4",
    "llama": "llama3.1",
    "flash": "abliterated-model-large-flash",
    "model": "abliterated-model",
    "large-flash": "abliterated-model-large-flash",
    "base": "abliterated-model",
    "v2": "abliterated-model-large-v2",
    "large-v2": "abliterated-model-large-v2",
}

TEXT_ONLY_MODELS = {"abliterated-model-large-v2"}
EFFORT_LEVELS = ("off", "none", "low", "medium", "high", "max")
MAX_TOOL_ROUNDS = 25

SLASH_COMMANDS = [
    "/help",
    "/guide",
    "/provider",
    "/key",
    "/resume",
    "/undo",
    "/paste",
    "/compact",
    "/retry",
    "/safe",
    "/tools",
    "/cd",
    "/model",
    "/think",
    "/trace",
    "/web",
    "/system",
    "/image",
    "/credits",
    "/clear",
    "/save",
    "/exit",
]

console = Console()


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def encode_image_file(path_str: str) -> tuple[str, str]:
    p = Path(path_str.strip().strip('"').strip("'")).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    mime, _ = mimetypes.guess_type(str(p))
    if not mime or not mime.startswith("image/"):
        mime = "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}", p.name


def grab_clipboard_image() -> tuple[str, str]:
    """Capture an image from the system clipboard (screenshot or copied image file)."""
    from PIL import Image, ImageGrab

    try:
        clip = ImageGrab.grabclipboard()
    except NotImplementedError as exc:
        raise ValueError(
            "Clipboard image capture is not supported on this platform. Use `/image <path>` instead."
        ) from exc

    if clip is None:
        raise ValueError("No image found in clipboard. Take a screenshot and try `/paste` again.")

    if isinstance(clip, list):
        for item in clip:
            p = Path(item)
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
                return encode_image_file(str(p))
        raise ValueError("Clipboard contains file paths, but no supported image file.")

    if isinstance(clip, Image.Image):
        img = clip
        max_side = 2048
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        raw = buf.getvalue()
        b64 = base64.b64encode(raw).decode("ascii")
        label = f"clipboard ({img.width}x{img.height}, {len(raw) // 1024} KB)"
        return f"data:image/png;base64,{b64}", label

    raise ValueError("Unsupported clipboard format.")


def build_system_prompt(custom_system: str | None, tools_on: bool) -> str | None:
    parts = []
    if tools_on:
        os_label = "Windows" if IS_WINDOWS else sys.platform
        find_hint = "Everything MFT / glob" if IS_WINDOWS else "fast recursive search"
        parts.append(
            f"You are a fast, pragmatic local terminal agent on {os_label} (cwd: {Path.cwd()}). "
            f"You have direct tools: read_file, write_file, edit_file, list_dir, find_files ({find_hint}), "
            f"grep_files (regex code search), fetch_url (read web docs/URLs), and run_command ({SHELL_NAME} with live output). "
            "Use your tools directly to inspect, create, edit, search, fetch docs, and run commands instead of telling the user to copy-paste scripts."
        )
    if custom_system:
        parts.append(custom_system)
    return "\n\n".join(parts) if parts else None


def print_help() -> None:
    console.print(
        Panel(
            "[bold]/guide[/bold]                               Open the full user guide in the terminal\n"
            "[bold]/provider[/bold] [dim][preset | https://...][/dim]     List or switch API provider preset live\n"
            "[bold]/key[/bold] [dim][KEY | add | list | use N | rm N][/dim]  Manage API key pool & live failover\n"
            "[bold]/resume[/bold] [dim][N][/dim]                          List or resume auto-saved sessions\n"
            "[bold]/undo[/bold] [dim][N | list][/dim]                    Revert recent file edits/creations\n"
            "[bold]/paste[/bold]                               Attach an image straight from clipboard\n"
            "[bold]/compact[/bold]                             Summarize older turns to save tokens\n"
            "[bold]/retry[/bold]                               Re-run the last turn (e.g. after swapping key/model)\n"
            "[bold]/safe[/bold]                                Toggle \\[Y/n] confirmation before edits/commands\n"
            "[bold]/tools[/bold]                               Toggle local tools (files/shell/fetch)\n"
            "[bold]/cd[/bold] [dim]<dir>[/dim]                            Change working directory\n"
            "[bold]/model[/bold] [dim][alias | model_id][/dim]           Switch active model on the fly\n"
            "[bold]/think[/bold] [dim][off|none|low|medium|high|max][/dim] Set reasoning effort level\n"
            "[bold]/trace[/bold]                               Show/hide live reasoning stream\n"
            "[bold]/web[/bold]                                 Toggle native web search (pauses local tools)\n"
            "[bold]/image[/bold] [dim]<path>[/dim]                        Attach an image file to your next message\n"
            "[bold]/system[/bold] [dim]<text | clear>[/dim]               Set or clear a custom system prompt\n"
            "[bold]/credits[/bold]                             Check USD balance (for supported providers)\n"
            "[bold]/clear[/bold]                               Start a fresh session\n"
            "[bold]/save[/bold]                                Export current conversation to Markdown\n"
            "[bold]/exit[/bold]                                Quit ablit (Ctrl+D)\n"
            "[dim]Press Ctrl+C to interrupt only the active turn or running command.[/dim]",
            title="ablit commands",
            border_style="cyan",
        )
    )


def print_providers_table(current: ProviderPreset) -> None:
    table = Table(title="API Provider Presets (/provider <name | url>)", border_style="bright_black")
    table.add_column("Preset", style="cyan")
    table.add_column("Base URL")
    table.add_column("Default Model", style="dim")
    table.add_column("Key", style="dim")
    table.add_column("Status")
    for preset in PROVIDERS.values():
        active = preset.base_url.rstrip("/").lower() == current.base_url.rstrip("/").lower()
        status = "[bold green]● active[/bold green]" if active else ""
        key_req = "required" if preset.needs_key else "none (local)"
        table.add_row(preset.id, preset.base_url, preset.default_model, key_req, status)
    if current.id == "custom":
        table.add_row("custom", current.base_url, current.default_model, "optional", "[bold green]● active[/bold green]")
    console.print(table)


def _open_stream(client: OpenAI, kwargs: dict[str, Any]) -> Any:
    """Create a streaming completion, gracefully dropping optional params unsupported by some endpoints."""
    attempt = dict(kwargs)
    for _ in range(3):
        try:
            return client.chat.completions.create(**attempt)
        except BadRequestError as exc:
            msg = str(exc).lower()
            if "reasoning_effort" in attempt and "reasoning" in msg:
                attempt.pop("reasoning_effort", None)
                continue
            if "stream_options" in attempt and "stream_options" in msg:
                attempt.pop("stream_options", None)
                continue
            raise
    return client.chat.completions.create(**attempt)


def stream_once(
    client: OpenAI,
    model: str,
    req_messages: list[dict[str, Any]],
    effort: str,
    web_search: bool,
    tools_enabled: bool,
    show_trace: bool,
) -> tuple[str, list[dict[str, Any]], Any]:
    """Single streaming API call with clean terminal output."""
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": req_messages,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if effort and effort != "off":
        kwargs["reasoning_effort"] = effort

    if web_search:
        kwargs["extra_body"] = {"web_search_options": {"search_context_size": "medium"}}
    elif tools_enabled:
        kwargs["tools"] = TOOLS_SCHEMA

    content_parts: list[str] = []
    tool_acc: dict[int, dict[str, Any]] = {}
    usage = None
    thinking_shown = False
    started_content = False

    stream = _open_stream(client, kwargs)
    for chunk in stream:
        if getattr(chunk, "usage", None):
            usage = chunk.usage
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta

        rc = getattr(delta, "reasoning_content", None)
        if rc:
            if show_trace:
                if not thinking_shown:
                    sys.stdout.write("\033[2;3m")
                    thinking_shown = True
                sys.stdout.write(rc)
                sys.stdout.flush()
            elif not thinking_shown:
                sys.stdout.write("\033[2mthinking...\033[0m")
                sys.stdout.flush()
                thinking_shown = True

        txt = getattr(delta, "content", None)
        if txt:
            if thinking_shown and not started_content:
                if show_trace:
                    sys.stdout.write("\033[0m\n\n")
                else:
                    sys.stdout.write("\r" + " " * 14 + "\r")
                sys.stdout.flush()
            started_content = True
            content_parts.append(txt)
            sys.stdout.write(txt)
            sys.stdout.flush()

        tcs = getattr(delta, "tool_calls", None)
        if tcs:
            if thinking_shown and not started_content:
                if show_trace:
                    sys.stdout.write("\033[0m\n")
                else:
                    sys.stdout.write("\r" + " " * 14 + "\r")
                sys.stdout.flush()
                thinking_shown = False
            for tc in tcs:
                idx = tc.index if tc.index is not None else 0
                entry = tool_acc.setdefault(
                    idx,
                    {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                )
                if tc.id:
                    entry["id"] = tc.id
                if tc.function:
                    if tc.function.name:
                        entry["function"]["name"] += tc.function.name
                    if tc.function.arguments:
                        entry["function"]["arguments"] += tc.function.arguments

    if thinking_shown and not started_content:
        if show_trace:
            sys.stdout.write("\033[0m\n")
        else:
            sys.stdout.write("\r" + " " * 14 + "\r")
        sys.stdout.flush()
    elif started_content:
        sys.stdout.write("\n")
        sys.stdout.flush()

    tool_calls = [tool_acc[i] for i in sorted(tool_acc)]
    return "".join(content_parts), tool_calls, usage


def run_agent_turn(
    key_pool: KeyPool,
    provider_box: list[ProviderPreset],
    client_box: list[OpenAI],
    model: str,
    messages: list[dict[str, Any]],
    custom_system: str | None,
    effort: str,
    web_search: bool,
    tools_enabled: bool,
    show_trace: bool,
    state: dict[str, Any],
    undo_mgr: UndoManager,
) -> bool:
    """Execute one user turn with the tool-calling loop and automatic key failover."""
    t0 = time.perf_counter()
    total_in = 0
    total_out = 0
    total_cached = 0
    any_usage = False
    produced_anything = False
    active_tools = tools_enabled and not web_search
    exhausted_keys: set[str] = set()

    try:
        for _round in range(MAX_TOOL_ROUNDS):
            sys_prompt = build_system_prompt(custom_system, active_tools)
            req_messages = (
                [{"role": "system", "content": sys_prompt}] + messages
                if sys_prompt
                else list(messages)
            )

            while True:
                try:
                    content, tool_calls, usage = stream_once(
                        client_box[0],
                        model,
                        req_messages,
                        effort=effort,
                        web_search=web_search,
                        tools_enabled=active_tools,
                        show_trace=show_trace,
                    )
                    break
                except APIError as e:
                    if is_billing_error(e):
                        if key_pool.active_key:
                            exhausted_keys.add(key_pool.active_key)
                        next_key = key_pool.rotate_next(exhausted_keys, base_url=provider_box[0].base_url)
                        if next_key:
                            client_box[0] = OpenAI(base_url=provider_box[0].base_url, api_key=next_key)
                            console.print(
                                f"\n[yellow]↻ Credits/quota exhausted on previous key — rotated to "
                                f"{mask_key(next_key)} automatically.[/yellow]"
                            )
                            continue
                        console.print(
                            "\n[bold red]Credits/quota exhausted across all keys in the pool.[/bold red]\n"
                            "[dim]Add a new key with `/key <YOUR_KEY>` and run `/retry` without losing your chat.[/dim]"
                        )
                        return produced_anything
                    raise

            if usage:
                any_usage = True
                total_in += getattr(usage, "prompt_tokens", 0) or 0
                total_out += getattr(usage, "completion_tokens", 0) or 0
                details = getattr(usage, "prompt_tokens_details", None)
                if details:
                    total_cached += getattr(details, "cached_tokens", 0) or 0

            if tool_calls:
                produced_anything = True
                messages.append(
                    {
                        "role": "assistant",
                        "content": content or "",
                        "tool_calls": tool_calls,
                    }
                )
                for tc in tool_calls:
                    fn_name = tc["function"]["name"]
                    raw_args = tc["function"]["arguments"] or "{}"
                    try:
                        parsed_args = json.loads(raw_args)
                    except json.JSONDecodeError as e:
                        result = f"ERROR: Invalid JSON arguments for {fn_name}: {e}"
                    else:
                        result = execute_tool(fn_name, parsed_args, console, state, undo_mgr)

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": result,
                        }
                    )
                continue

            if content:
                produced_anything = True
                messages.append({"role": "assistant", "content": content})
            break
        else:
            console.print(f"[yellow]Reached limit of {MAX_TOOL_ROUNDS} tool rounds in this turn.[/yellow]")

    except KeyboardInterrupt:
        console.print("\n[yellow]⏹ Turn interrupted.[/yellow]")
    except APIError as e:
        console.print(f"\n[bold red]API error:[/bold red] {e}")
        return produced_anything
    except Exception as e:
        console.print(f"\n[bold red]Error:[/bold red] {e}")
        return produced_anything

    elapsed = time.perf_counter() - t0
    meta = [f"{elapsed:.1f}s"]
    if any_usage:
        cache_str = f" (cached {total_cached})" if total_cached else ""
        meta.append(f"in {total_in}{cache_str} · out {total_out}")
    console.print(f"[dim]{' | '.join(meta)}[/dim]\n")
    return produced_anything


def compact_history(client: OpenAI, model: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    """Summarize older messages to shrink context while preserving the last 2 user turns."""
    user_indices = [i for i, m in enumerate(messages) if m.get("role") == "user"]
    if len(user_indices) <= 2:
        console.print("[dim]Conversation is still too short to compact (minimum 3 turns).[/dim]")
        return None

    split_idx = user_indices[-2]
    older = messages[:split_idx]
    recent = messages[split_idx:]

    transcript_parts: list[str] = []
    for m in older:
        role = m.get("role", "")
        if role == "tool":
            c = str(m.get("content", ""))
            transcript_parts.append(f"[TOOL]: {c[:350]}")
        else:
            c = m.get("content", "")
            if isinstance(c, list):
                c = " ".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text")
            transcript_parts.append(f"[{role.upper()}]: {str(c)[:1500]}")
    transcript = "\n".join(transcript_parts)

    console.print("[dim]Compacting older history...[/dim]")
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Summarize the conversation so far into a dense, factual working brief for an engineering assistant. "
                    "Preserve exact file paths, decisions, errors, commands run, and pending goals. Max 250 words."
                ),
            },
            {"role": "user", "content": transcript[:28000]},
        ],
    )
    summary = (resp.choices[0].message.content or "").strip()
    if not summary:
        return None

    compacted: list[dict[str, Any]] = [
        {"role": "user", "content": f"[Previous context summary]\n{summary}"},
        {"role": "assistant", "content": "Previous context absorbed. Continuing from where we left off."},
    ] + recent
    console.print(
        f"[green]✓ History compacted:[/green] {len(messages)} → {len(compacted)} messages "
        "(last 2 turns preserved verbatim)."
    )
    return compacted


def print_key_table(key_pool: KeyPool, provider: ProviderPreset) -> None:
    rows = key_pool.status_rows(base_url=provider.base_url)
    if not rows:
        console.print("[yellow]No API keys in pool.[/yellow]")
        return
    table = Table(title=f"API Key Pool ({provider.label})", border_style="bright_black")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Key")
    table.add_column("Balance", justify="right")
    table.add_column("Status")
    for r in rows:
        bal = r["balance"]
        if bal is None:
            bal_s = "[dim]n/a[/dim]" if not provider.supports_credits else "[red]error/invalid[/red]"
        else:
            rem = bal[0] - bal[1]
            col = "green" if rem > 0.05 else ("yellow" if rem > 0 else "red")
            bal_s = f"[{col}]${rem:.4f}[/{col}] [dim](/${bal[0]:.2f})[/dim]"
        status = "[bold green]● active[/bold green]" if r["active"] else "[dim]standby[/dim]"
        table.add_row(str(r["index"]), r["masked"], bal_s, status)
    console.print(table)


def print_sessions_table(items: list[dict[str, Any]]) -> None:
    if not items:
        console.print("[dim]No saved sessions yet.[/dim]")
        return
    table = Table(title="Recent Sessions (/resume N)", border_style="bright_black")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Updated", style="dim")
    table.add_column("Turns", justify="right")
    table.add_column("Folder", style="dim")
    table.add_column("Title")
    for idx, it in enumerate(items, start=1):
        ts = it["updated_at"].replace("T", " ")[5:16] if it["updated_at"] else ""
        folder = Path(it["cwd"]).name if it["cwd"] else ""
        table.add_row(str(idx), ts, str(it["turns"]), folder, it["title"])
    console.print(table)


def interactive_setup(provider: ProviderPreset, key_pool: KeyPool) -> ProviderPreset | None:
    """First-run interactive setup when no API key is configured."""
    console.print(
        Panel(
            "[bold cyan]Welcome to ablit![/bold cyan]\n"
            "No API key is configured yet. Pick a provider preset (saved locally in [bold].env[/bold], ignored by Git):\n\n"
            "  [cyan]1[/cyan]. OpenAI          [dim](https://api.openai.com/v1)[/dim]\n"
            "  [cyan]2[/cyan]. OpenRouter      [dim](https://openrouter.ai/api/v1)[/dim]\n"
            "  [cyan]3[/cyan]. Ollama          [dim](http://localhost:11434/v1 — local, no key required)[/dim]\n"
            "  [cyan]4[/cyan]. LM Studio       [dim](http://localhost:1234/v1 — local, no key required)[/dim]\n"
            "  [cyan]5[/cyan]. Abliteration    [dim](https://api.abliteration.ai/v1)[/dim]\n"
            "  [cyan]6[/cyan]. Custom OpenAI-compatible URL",
            border_style="cyan",
        )
    )
    preset_map = {
        "1": "openai",
        "2": "openrouter",
        "3": "ollama",
        "4": "lmstudio",
        "5": "abliteration",
    }
    try:
        choice = input(f"Select provider [1-6, Enter={provider.id}]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return None

    chosen = provider
    if choice in preset_map:
        chosen = PROVIDERS[preset_map[choice]]
        save_env_var(ENV_FILE, "ABLIT_PROVIDER", chosen.id)
        save_env_var(ENV_FILE, "ABLIT_BASE_URL", chosen.base_url)
    elif choice == "6":
        try:
            custom_url = input("Enter base URL (e.g. https://api.example.com/v1): ").strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if not custom_url:
            console.print("[red]No URL provided. Exiting.[/red]")
            return None
        chosen = resolve_provider(base_url_override=custom_url)
        save_env_var(ENV_FILE, "ABLIT_BASE_URL", chosen.base_url)
    elif choice in PROVIDERS:
        chosen = PROVIDERS[choice]
        save_env_var(ENV_FILE, "ABLIT_PROVIDER", chosen.id)
        save_env_var(ENV_FILE, "ABLIT_BASE_URL", chosen.base_url)

    key_pool.base_url = chosen.base_url

    if not chosen.needs_key:
        console.print(f"[green]✓ Configured for {chosen.label}[/green] ({chosen.base_url})\n")
        return chosen

    if chosen.key_url:
        console.print(f"[dim]Get an API key at: {chosen.key_url}[/dim]")
    try:
        new_key = input(f"Paste your {chosen.label} API key: ").strip()
    except (EOFError, KeyboardInterrupt):
        return None
    if not new_key:
        console.print("[red]No API key entered. Exiting.[/red]")
        return None

    key_pool.add_and_activate(new_key)
    bal = fetch_credits(new_key, chosen.base_url)
    if bal:
        console.print(
            f"[green]✓ API key saved![/green] Available balance: [bold green]${bal[0] - bal[1]:.4f}[/bold green]\n"
        )
    else:
        console.print("[green]✓ API key saved to .env.[/green]\n")
    return chosen


def parse_args(argv: list[str]) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "provider": None,
        "base_url": None,
        "model": None,
        "effort": None,
        "web": False,
        "tools": True,
        "safe": False,
        "resume": None,
        "prompt": [],
    }
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-p", "--provider") and i + 1 < len(argv):
            opts["provider"] = argv[i + 1]
            i += 2
        elif a in ("--base-url",) and i + 1 < len(argv):
            opts["base_url"] = argv[i + 1]
            i += 2
        elif a in ("-m", "--model") and i + 1 < len(argv):
            val = argv[i + 1]
            opts["model"] = MODEL_ALIASES.get(val, val)
            i += 2
        elif a in ("-t", "--think") and i + 1 < len(argv):
            opts["effort"] = argv[i + 1]
            i += 2
        elif a in ("-w", "--web"):
            opts["web"] = True
            i += 1
        elif a in ("--no-tools",):
            opts["tools"] = False
            i += 1
        elif a in ("--safe",):
            opts["safe"] = True
            i += 1
        elif a in ("-y", "--auto"):
            opts["safe"] = False
            i += 1
        elif a in ("-r", "--resume"):
            if i + 1 < len(argv) and argv[i + 1].isdigit():
                opts["resume"] = int(argv[i + 1])
                i += 2
            else:
                opts["resume"] = 1
                i += 1
        elif a in ("-h", "--help"):
            console.print(
                "Usage: ablit [-p provider] [--base-url URL] [-m model] [-t off|none|low|medium|high|max]\n"
                "             [-r [N]] [-w] [--safe] [--no-tools] [prompt]\n\n"
                "Options:\n"
                "  -p, --provider NAME   Preset: openai | openrouter | ollama | lmstudio | abliteration\n"
                "  --base-url URL        Custom OpenAI-compatible base URL\n"
                "  -m, --model ID        Model ID or alias (gpt4o, mini, sonnet, llama, flash, v2)\n"
                "  -t, --think LEVEL     Reasoning effort: off | none | low | medium | high | max\n"
                "  -r, --resume [N]      Resume the latest session (or Nth most recent)\n"
                "  --safe                Ask [Y/n] confirmation before file edits or shell commands\n"
                "  -y, --auto            Auto-approve local tools (default, protected by /undo)\n"
                "  -w, --web             Enable provider-native web search (pauses local tools)\n"
                "  --no-tools            Disable local tools (chat only)\n\n"
                "Run without a prompt to start an interactive terminal session.",
                markup=False,
            )
            sys.exit(0)
        else:
            opts["prompt"].append(a)
            i += 1
    return opts


def main() -> int:
    load_env_file(ENV_FILE)
    opts = parse_args(sys.argv[1:])

    try:
        provider = resolve_provider(opts["provider"], opts["base_url"])
    except ValueError as e:
        console.print(f"[bold red]{e}[/bold red]")
        return 1

    key_pool = KeyPool(BASE_DIR, ENV_FILE, provider.base_url)
    if provider.needs_key and not key_pool.active_key:
        if not sys.stdin.isatty():
            console.print(
                f"[bold red]No API key configured for {provider.label}.[/bold red] "
                f"Set OPENAI_API_KEY or ABLIT_API_KEY in {ENV_FILE}, or use `--provider ollama` for local models."
            )
            return 1
        chosen = interactive_setup(provider, key_pool)
        if chosen is None:
            return 1
        provider = chosen

    provider_box = [provider]
    model = opts["model"] or os.environ.get("ABLIT_MODEL") or provider.default_model
    effort = (opts["effort"] or os.environ.get("ABLIT_EFFORT", "off")).lower()
    web_search: bool = opts["web"]
    tools_enabled: bool = opts["tools"]
    show_trace = False
    state: dict[str, Any] = {"auto_approve": not opts["safe"]}

    client_box = [
        OpenAI(
            base_url=provider.base_url,
            api_key=key_pool.effective_key(provider.needs_key),
        )
    ]
    store = SessionStore(BASE_DIR)
    undo_mgr = UndoManager(BACKUP_DIR)

    # One-shot mode: ablit "do X..."
    if opts["prompt"]:
        prompt = " ".join(opts["prompt"])
        msgs: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        ok = run_agent_turn(
            key_pool,
            provider_box,
            client_box,
            model,
            msgs,
            custom_system=None,
            effort=effort,
            web_search=web_search,
            tools_enabled=tools_enabled,
            show_trace=show_trace,
            state=state,
            undo_mgr=undo_mgr,
        )
        return 0 if ok else 1

    # Interactive mode
    session_id = store.new_session_id()
    system_prompt: str | None = None
    messages: list[dict[str, Any]] = []
    pending_images: list[tuple[str, str]] = []
    last_user_payload: Any = None
    resumed_note = ""

    if opts["resume"] is not None:
        recent = store.list_recent(15)
        pick = opts["resume"]
        if 1 <= pick <= len(recent):
            loaded = store.load(recent[pick - 1]["id"])
            if loaded:
                session_id = loaded["id"]
                messages = loaded.get("messages", [])
                model = opts["model"] or loaded.get("model", model)
                effort = opts["effort"] or loaded.get("effort", effort)
                system_prompt = loaded.get("system_prompt")
                saved_cwd = loaded.get("cwd")
                if saved_cwd and Path(saved_cwd).is_dir():
                    os.chdir(saved_cwd)
                resumed_note = f"\n[green]↻ Session resumed:[/green] {loaded.get('title', '')} ({len(messages)} msgs)"
        else:
            resumed_note = "\n[yellow]No saved session found to resume — starting fresh.[/yellow]"

    bal = fetch_credits(key_pool.active_key, provider.base_url) if provider.supports_credits else None
    if not provider.needs_key and not key_pool.active_key:
        auth_str = f"Provider: [cyan]{provider.label}[/cyan] (local)"
    elif bal:
        auth_str = (
            f"Balance: [green]${bal[0] - bal[1]:.4f}[/green] "
            f"({mask_key(key_pool.active_key)}, {len(key_pool.keys)} key(s))"
        )
    else:
        auth_str = f"Key: {mask_key(key_pool.active_key)} ({len(key_pool.keys)} key(s))"

    mode_tag = "[bold green]AUTO[/bold green]" if state["auto_approve"] else "[bold yellow]SAFE[/bold yellow]"
    console.print(
        Panel(
            f"[bold cyan]ablit[/bold cyan] [dim]({provider.label})[/dim]  |  Model: [bold]{model}[/bold]  |  "
            f"Think: [bold]{effort}[/bold]  |  Tools: [bold]{'ON' if tools_enabled else 'OFF'}[/bold] ({mode_tag})\n"
            f"CWD: [dim]{Path.cwd()}[/dim]  |  {auth_str}  |  [bold]/guide[/bold] or [bold]/help[/bold]"
            f"{resumed_note}",
            border_style="bright_black",
        )
    )

    prompt_session = PromptSession(
        history=FileHistory(str(HISTORY_FILE)),
        completer=WordCompleter(SLASH_COMMANDS, ignore_case=True),
    )

    while True:
        try:
            tags = []
            if tools_enabled and not web_search:
                tags.append("auto" if state["auto_approve"] else "safe")
            if web_search:
                tags.append("web")
            if pending_images:
                tags.append(f"img:{len(pending_images)}")
            tag_str = f" [{' '.join(tags)}]" if tags else ""
            raw = prompt_session.prompt(
                HTML(f"<ansicyan><b>you</b></ansicyan><ansibrightblack>{tag_str}</ansibrightblack> ❯ ")
            )
        except KeyboardInterrupt:
            console.print("[dim]Use /exit or Ctrl+D to quit.[/dim]")
            continue
        except EOFError:
            console.print("\n[dim]Goodbye.[/dim]")
            break

        text = raw.strip()
        if not text:
            continue

        # Slash commands
        if text.startswith("/"):
            parts = text.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1].strip() if len(parts) > 1 else ""

            if cmd in ("/exit", "/quit", "/q"):
                console.print("[dim]Goodbye.[/dim]")
                break

            elif cmd == "/help":
                print_help()

            elif cmd == "/guide":
                if GUIDE_FILE.exists():
                    console.print(Markdown(GUIDE_FILE.read_text(encoding="utf-8")))
                else:
                    console.print("[yellow]GUIDE.md not found.[/yellow]")

            elif cmd == "/provider":
                if not arg:
                    print_providers_table(provider_box[0])
                else:
                    try:
                        new_prov = resolve_provider(provider_override=arg)
                    except ValueError as e:
                        console.print(f"[red]{e}[/red]")
                    else:
                        prev_default = provider_box[0].default_model
                        provider_box[0] = new_prov
                        key_pool.base_url = new_prov.base_url
                        if model == prev_default or new_prov.id != "custom":
                            model = new_prov.default_model
                        eff_key = key_pool.effective_key(new_prov.needs_key)
                        if new_prov.needs_key and not eff_key:
                            console.print(
                                f"[yellow]Switched to {new_prov.label}[/yellow] ({new_prov.base_url}), "
                                "but no API key is set yet. Run `/key <YOUR_KEY>`."
                            )
                        else:
                            client_box[0] = OpenAI(base_url=new_prov.base_url, api_key=eff_key)
                            console.print(
                                f"[green]✓ Provider switched to {new_prov.label}[/green] "
                                f"({new_prov.base_url}) | Model: [bold cyan]{model}[/bold cyan]"
                            )

            elif cmd == "/clear":
                messages.clear()
                pending_images.clear()
                last_user_payload = None
                session_id = store.new_session_id()
                console.print("[green]Started a new session.[/green]")

            elif cmd == "/safe":
                state["auto_approve"] = not state["auto_approve"]
                if state["auto_approve"]:
                    console.print("Mode: [bold green]AUTO[/bold green] (executes directly with /undo backups)")
                else:
                    console.print("Mode: [bold yellow]SAFE[/bold yellow] (prompts \\[Y/n] before edits/commands)")

            elif cmd == "/tools":
                tools_enabled = not tools_enabled
                console.print(f"Local tools: [bold]{'ON' if tools_enabled else 'OFF'}[/bold]")

            elif cmd == "/undo":
                if arg.lower() == "list":
                    if not undo_mgr.stack:
                        console.print("[dim]Undo stack is empty.[/dim]")
                    else:
                        for i, e in enumerate(undo_mgr.stack, start=1):
                            tag = "modified" if e["existed"] else "created"
                            console.print(f"[cyan]#{i}[/cyan] [{e['time']}] {e['op']} ({tag}) -> {e['target']}")
                else:
                    n = int(arg) if arg.isdigit() else 1
                    reverted = undo_mgr.undo(n)
                    if not reverted:
                        console.print("[dim]Nothing to undo.[/dim]")
                    else:
                        for line in reverted:
                            console.print(f"[green]↶ {line}[/green]")

            elif cmd == "/key":
                cur_prov = provider_box[0]
                if not arg:
                    bal = fetch_credits(key_pool.active_key, cur_prov.base_url) if cur_prov.supports_credits else None
                    rem_s = f"${bal[0] - bal[1]:.4f}" if bal else "n/a"
                    console.print(
                        f"Active key: [bold cyan]{mask_key(key_pool.active_key)}[/bold cyan] "
                        f"| Balance: [green]{rem_s}[/green] | Pool: {len(key_pool.keys)} key(s)\n"
                        "[dim]Usage: /key <KEY> | /key add <KEY> | /key list | /key use N | /key rm N[/dim]"
                    )
                elif arg.lower() == "list":
                    print_key_table(key_pool, cur_prov)
                elif arg.lower().startswith("add "):
                    new_k = arg[4:].strip()
                    idx, was_new = key_pool.add_key(new_k, activate=False)
                    bal = fetch_credits(new_k, cur_prov.base_url) if cur_prov.supports_credits else None
                    bal_s = f"${bal[0] - bal[1]:.4f}" if bal else "n/a"
                    verb = "Added" if was_new else "Already existed"
                    console.print(f"[green]{verb} as #{idx}[/green] ({mask_key(new_k)}) | Balance: {bal_s}")
                elif arg.lower().startswith("use "):
                    num = arg[4:].strip()
                    if num.isdigit():
                        picked = key_pool.use_index(int(num))
                        if picked:
                            client_box[0] = OpenAI(base_url=cur_prov.base_url, api_key=picked)
                            bal = fetch_credits(picked, cur_prov.base_url) if cur_prov.supports_credits else None
                            rem_s = f"${bal[0] - bal[1]:.4f}" if bal else "n/a"
                            console.print(f"[green]✓ Active key is now:[/green] #{num} ({mask_key(picked)}) | Balance: {rem_s}")
                        else:
                            console.print("[red]Invalid index.[/red]")
                    else:
                        console.print("Usage: /key use <number>")
                elif arg.lower().startswith("rm "):
                    num = arg[3:].strip()
                    if num.isdigit():
                        removed = key_pool.remove_index(int(num))
                        if removed:
                            eff = key_pool.effective_key(cur_prov.needs_key)
                            if eff:
                                client_box[0] = OpenAI(base_url=cur_prov.base_url, api_key=eff)
                            console.print(f"[yellow]Removed:[/yellow] {mask_key(removed)}")
                        else:
                            console.print("[red]Invalid index.[/red]")
                    else:
                        console.print("Usage: /key rm <number>")
                else:
                    new_k = arg.strip()
                    idx, _ = key_pool.add_key(new_k, activate=True)
                    client_box[0] = OpenAI(base_url=cur_prov.base_url, api_key=new_k)
                    bal = fetch_credits(new_k, cur_prov.base_url) if cur_prov.supports_credits else None
                    bal_note = f" | Balance: [green]${bal[0] - bal[1]:.4f}[/green]" if bal else ""
                    console.print(
                        f"[green]✓ Key swapped live (#{idx}):[/green] {mask_key(new_k)}{bal_note} "
                        "(history preserved!)"
                    )

            elif cmd == "/resume":
                recent = store.list_recent(15)
                if not arg:
                    print_sessions_table(recent)
                elif arg.isdigit():
                    pick = int(arg)
                    if 1 <= pick <= len(recent):
                        loaded = store.load(recent[pick - 1]["id"])
                        if loaded:
                            session_id = loaded["id"]
                            messages = loaded.get("messages", [])
                            model = loaded.get("model", model)
                            effort = loaded.get("effort", effort)
                            system_prompt = loaded.get("system_prompt")
                            saved_cwd = loaded.get("cwd")
                            if saved_cwd and Path(saved_cwd).is_dir():
                                os.chdir(saved_cwd)
                            console.print(
                                f"[green]✓ Loaded session #{pick}:[/green] {loaded.get('title', '')} "
                                f"({len(messages)} msgs | cwd: {Path.cwd()})"
                            )
                    else:
                        console.print("[red]Invalid number. Run /resume to see the list.[/red]")
                else:
                    console.print("Usage: /resume or /resume <number>")

            elif cmd == "/paste":
                if model in TEXT_ONLY_MODELS:
                    console.print(
                        f"[yellow]{model} does not accept images.[/yellow] Switch to a vision-capable model with `/model <id>`."
                    )
                else:
                    try:
                        uri, label = grab_clipboard_image()
                        pending_images.append((uri, label))
                        console.print(f"[green]✓ Screenshot attached:[/green] {label}. Type your prompt and press Enter.")
                    except Exception as e:
                        console.print(f"[red]{e}[/red]")

            elif cmd == "/compact":
                try:
                    compacted = compact_history(client_box[0], model, messages)
                    if compacted is not None:
                        messages = compacted
                        store.save(session_id, messages, model, effort, str(Path.cwd()), system_prompt)
                except Exception as e:
                    console.print(f"[red]Failed to compact history:[/red] {e}")

            elif cmd == "/retry":
                if last_user_payload is None:
                    console.print("[dim]No previous turn to retry.[/dim]")
                else:
                    last_u_idx = None
                    for idx in range(len(messages) - 1, -1, -1):
                        if messages[idx].get("role") == "user":
                            last_u_idx = idx
                            break
                    if last_u_idx is not None:
                        messages = messages[:last_u_idx]
                    messages.append({"role": "user", "content": last_user_payload})
                    start_len = len(messages)
                    ok = run_agent_turn(
                        key_pool,
                        provider_box,
                        client_box,
                        model,
                        messages,
                        custom_system=system_prompt,
                        effort=effort,
                        web_search=web_search,
                        tools_enabled=tools_enabled,
                        show_trace=show_trace,
                        state=state,
                        undo_mgr=undo_mgr,
                    )
                    if ok:
                        store.save(session_id, messages, model, effort, str(Path.cwd()), system_prompt)
                    else:
                        del messages[start_len - 1 :]

            elif cmd == "/cd":
                if not arg:
                    console.print(f"Current directory: [bold]{Path.cwd()}[/bold]")
                else:
                    target = resolve_path(arg)
                    if target.is_dir():
                        os.chdir(target)
                        console.print(f"Current directory: [bold cyan]{Path.cwd()}[/bold cyan]")
                    else:
                        console.print(f"[red]Directory not found:[/red] {target}")

            elif cmd == "/model":
                if not arg:
                    console.print(
                        f"Current model: [bold]{model}[/bold] [dim](provider: {provider_box[0].label})[/dim]\n"
                        "Aliases: [cyan]gpt4o[/cyan], [cyan]mini[/cyan], [cyan]o3-mini[/cyan], "
                        "[cyan]sonnet[/cyan], [cyan]llama[/cyan], [cyan]flash[/cyan], [cyan]v2[/cyan] "
                        "(or pass any full model ID)"
                    )
                else:
                    model = MODEL_ALIASES.get(arg.lower(), arg)
                    console.print(f"Model switched to [bold cyan]{model}[/bold cyan]")

            elif cmd == "/think":
                if arg.lower() in EFFORT_LEVELS:
                    effort = arg.lower()
                    console.print(f"Reasoning effort: [bold cyan]{effort}[/bold cyan]")
                else:
                    console.print(
                        f"Current: [bold]{effort}[/bold] | Usage: /think off | none | low | medium | high | max"
                    )

            elif cmd == "/trace":
                show_trace = not show_trace
                console.print(f"Stream reasoning trace: [bold]{'ON' if show_trace else 'OFF'}[/bold]")

            elif cmd == "/web":
                web_search = not web_search
                extra = (
                    " (local tools paused while /web is ON; turn /web OFF and paste a URL to use fetch_url)"
                    if web_search and tools_enabled
                    else ""
                )
                console.print(f"Native web search: [bold]{'ON' if web_search else 'OFF'}[/bold]{extra}")

            elif cmd == "/system":
                if not arg:
                    console.print(f"Current system prompt: [dim]{system_prompt or '(none)'}[/dim]")
                elif arg.lower() == "clear":
                    system_prompt = None
                    console.print("[green]System prompt cleared.[/green]")
                else:
                    system_prompt = arg
                    console.print("[green]System prompt updated.[/green]")

            elif cmd == "/image":
                if not arg:
                    console.print("Usage: /image /path/to/image.png (or /paste to attach from clipboard)")
                elif model in TEXT_ONLY_MODELS:
                    console.print(
                        f"[yellow]{model} does not accept images.[/yellow] Switch to a vision-capable model with `/model <id>`."
                    )
                else:
                    try:
                        uri, fname = encode_image_file(arg)
                        pending_images.append((uri, fname))
                        console.print(f"[green]Image attached ({fname}). Send your message.[/green]")
                    except Exception as e:
                        console.print(f"[red]{e}[/red]")

            elif cmd == "/credits":
                cur_prov = provider_box[0]
                bal = fetch_credits(key_pool.active_key, cur_prov.base_url)
                if bal:
                    rem = bal[0] - bal[1]
                    console.print(
                        f"Active key ({mask_key(key_pool.active_key)}): [bold green]${rem:.4f}[/bold green] remaining "
                        f"(used ${bal[1]:.4f} of ${bal[0]:.2f})"
                    )
                else:
                    console.print(
                        f"[dim]Balance endpoint (/credits) is not available for {cur_prov.label} or could not be reached.[/dim]"
                    )

            elif cmd == "/save":
                if not messages:
                    console.print("[dim]Nothing to export yet.[/dim]")
                else:
                    out = store.export_markdown(messages, model)
                    console.print(f"[green]Exported to:[/green] {out}")

            else:
                console.print(f"[yellow]Unknown command:[/yellow] {cmd} (type /help or /guide)")
            continue

        # Normal user message (text or multimodal)
        if pending_images:
            content_payload: Any = [{"type": "text", "text": text}]
            for uri, _ in pending_images:
                content_payload.append({"type": "image_url", "image_url": {"url": uri}})
            pending_images.clear()
        else:
            content_payload = text

        last_user_payload = content_payload
        messages.append({"role": "user", "content": content_payload})

        start_len = len(messages)
        ok = run_agent_turn(
            key_pool,
            provider_box,
            client_box,
            model,
            messages,
            custom_system=system_prompt,
            effort=effort,
            web_search=web_search,
            tools_enabled=tools_enabled,
            show_trace=show_trace,
            state=state,
            undo_mgr=undo_mgr,
        )
        if ok:
            store.save(session_id, messages, model, effort, str(Path.cwd()), system_prompt)
        else:
            del messages[start_len - 1 :]

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
