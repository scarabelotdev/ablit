"""Local agent tools for ablit: files, diff+undo, fast find, regex grep, fetch_url, live run_command."""

from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup
from rich.console import Console
from rich.markup import escape

IS_WINDOWS = sys.platform == "win32"

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "Library",
    "Temp",
    "Obj",
    "Builds",
    "dist",
    "build",
    ".next",
    ".cache",
}

BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".psd",
    ".mp3", ".wav", ".ogg", ".mp4", ".webm", ".avi", ".mov",
    ".zip", ".7z", ".rar", ".tar", ".gz", ".exe", ".dll", ".pdb",
    ".jar", ".class", ".pyc", ".so", ".bin", ".pdf", ".ttf", ".otf", ".woff", ".woff2",
    ".db", ".sqlite", ".sqlite3", ".unitypackage", ".fbx", ".blend",
}

SHELL_NAME = "PowerShell" if IS_WINDOWS else "shell"

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read text from a local file with line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Absolute or relative file path."},
                    "start_line": {"type": "integer", "description": "Optional 1-based start line."},
                    "end_line": {"type": "integer", "description": "Optional 1-based end line (inclusive)."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a local file (creates parent directories and saves an undo backup).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Absolute or relative file path."},
                    "content": {"type": "string", "description": "Full UTF-8 text content to write."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace an exact substring inside an existing file (saves an undo backup).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to edit."},
                    "old_text": {"type": "string", "description": "Exact existing text to replace."},
                    "new_text": {"type": "string", "description": "Replacement text."},
                    "replace_all": {"type": "boolean", "description": "Replace all occurrences (default false)."},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List files and subdirectories in a folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path (defaults to current working dir)."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_files",
            "description": "Fast file search by filename or glob pattern (uses Everything MFT on Windows when available, otherwise recursive walk).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Filename fragment or glob pattern (e.g. '*.py' or 'PlayerController')."},
                    "path": {"type": "string", "description": "Optional root folder to scope search."},
                    "max_results": {"type": "integer", "description": "Max files to return (default 40)."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep_files",
            "description": "Search text or regex inside files recursively and return matching lines with file paths and line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regex or literal text pattern to search for."},
                    "path": {"type": "string", "description": "Directory or file path to search (defaults to cwd)."},
                    "file_glob": {"type": "string", "description": "Optional filename filter like '*.py' or '*.ts'."},
                    "ignore_case": {"type": "boolean", "description": "Case-insensitive search (default true)."},
                    "max_matches": {"type": "integer", "description": "Max matching lines to return (default 60)."},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "Fetch a webpage, API doc, or raw URL and extract clean readable text without disabling local tools.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "HTTP/HTTPS URL to fetch."},
                    "max_chars": {"type": "integer", "description": "Max characters to return (default 14000)."},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": f"Run a {SHELL_NAME} command with live streamed output and return stdout/stderr + exit code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": f"{SHELL_NAME} command to execute."},
                    "cwd": {"type": "string", "description": "Optional working directory."},
                    "timeout": {"type": "integer", "description": "Timeout in seconds (default 180)."},
                },
                "required": ["command"],
            },
        },
    },
]


def resolve_path(path_str: str) -> Path:
    p = Path(path_str).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve()


class UndoManager:
    """Stores pre-modification snapshots so /undo can cleanly revert file writes and edits."""

    def __init__(self, backup_dir: Path) -> None:
        self.backup_dir = backup_dir
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.stack: list[dict[str, Any]] = []

    def snapshot_before(self, target: Path, op: str) -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        existed = target.exists()
        backup_path: Path | None = None
        if existed:
            safe_name = f"{ts}_{target.name}"
            backup_path = self.backup_dir / safe_name
            shutil.copy2(target, backup_path)
        self.stack.append(
            {
                "time": datetime.now().strftime("%H:%M:%S"),
                "op": op,
                "target": str(target),
                "existed": existed,
                "backup_path": str(backup_path) if backup_path else None,
            }
        )

    def undo(self, count: int = 1) -> list[str]:
        results: list[str] = []
        for _ in range(max(1, count)):
            if not self.stack:
                break
            entry = self.stack.pop()
            target = Path(entry["target"])
            if entry["existed"] and entry["backup_path"]:
                bkp = Path(entry["backup_path"])
                if bkp.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(bkp, target)
                    results.append(f"restored: {target}")
                else:
                    results.append(f"backup missing for: {target}")
            else:
                if target.exists():
                    target.unlink()
                    results.append(f"removed (newly created file): {target}")
                else:
                    results.append(f"already absent: {target}")
        return results


def print_colored_diff(console: Console, old_text: str, new_text: str, path: Path, max_lines: int = 36) -> None:
    diff_lines = list(
        difflib.unified_diff(
            old_text.splitlines(),
            new_text.splitlines(),
            fromfile=f"a/{path.name}",
            tofile=f"b/{path.name}",
            lineterm="",
            n=2,
        )
    )
    if not diff_lines:
        return
    shown = diff_lines[:max_lines]
    for line in shown:
        if line.startswith("+++") or line.startswith("---"):
            console.print(line, style="dim", markup=False)
        elif line.startswith("@@"):
            console.print(line, style="cyan", markup=False)
        elif line.startswith("+"):
            console.print(line, style="green", markup=False)
        elif line.startswith("-"):
            console.print(line, style="red", markup=False)
        else:
            console.print(line, style="dim", markup=False)
    if len(diff_lines) > max_lines:
        console.print(f"[dim]... (+{len(diff_lines) - max_lines} more diff lines)[/dim]")


def confirm_action(console: Console, label: str, detail: str, state: dict[str, Any]) -> bool:
    if state.get("auto_approve", True):
        return True
    console.print(f"[bold yellow]⚡ {label}:[/bold yellow] {detail}")
    try:
        ans = input("   Allow? [Y/n/a=auto] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    if ans in ("a", "all", "auto"):
        state["auto_approve"] = True
        console.print("[dim]   Auto mode re-enabled (use /safe to pause).[/dim]")
        return True
    return ans in ("", "y", "yes")


def _tool_find_files(args: dict[str, Any], console: Console) -> str:
    query = args["query"].strip()
    scope_raw = args.get("path")
    max_results = max(1, min(int(args.get("max_results") or 40), 200))
    scope_dir = resolve_path(scope_raw) if scope_raw else None
    console.print(f"[dim]🔎 find_files {query}" + (f" in {scope_dir}" if scope_dir else "") + "[/dim]")

    # Try Everything CLI (`es.exe`) first on Windows for instant MFT speed
    es_bin = shutil.which("es") if IS_WINDOWS else None
    if es_bin:
        es_args = [es_bin, "-n", str(max_results)]
        if scope_dir:
            es_args.append(f'"{scope_dir}\\"')
        es_args.append(query)
        try:
            proc = subprocess.run(
                es_args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
                if lines:
                    return "\n".join(lines[:max_results])
        except Exception:
            pass

    # Cross-platform fallback: Python walk scoped to scope_dir or cwd
    root = scope_dir or Path.cwd()
    if not root.is_dir():
        return f"ERROR: Directory not found: {root}"
    is_glob = any(ch in query for ch in "*?[")
    q_low = query.lower()
    matches: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            if is_glob:
                if Path(fname).match(query):
                    matches.append(str(Path(dirpath) / fname))
            elif q_low in fname.lower():
                matches.append(str(Path(dirpath) / fname))
            if len(matches) >= max_results:
                return "\n".join(matches)
    return "\n".join(matches) if matches else f"No files matching '{query}' in {root}"


def _tool_grep_files(args: dict[str, Any], console: Console) -> str:
    pattern = args["pattern"]
    target = resolve_path(args.get("path") or ".")
    file_glob = args.get("file_glob")
    ignore_case = args.get("ignore_case", True)
    max_matches = max(1, min(int(args.get("max_matches") or 60), 250))

    console.print(f"[dim]🔎 grep_files /{pattern}/ in {target}[/dim]")

    flags = re.IGNORECASE if ignore_case else 0
    try:
        regex = re.compile(pattern, flags)
    except re.error as e:
        return f"ERROR: Invalid regex: {e}"

    files_to_scan: list[Path] = []
    if target.is_file():
        files_to_scan = [target]
    elif target.is_dir():
        for dirpath, dirnames, filenames in os.walk(target):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                p = Path(dirpath) / fn
                if p.suffix.lower() in BINARY_EXTS:
                    continue
                if file_glob and not p.match(file_glob):
                    continue
                files_to_scan.append(p)
    else:
        return f"ERROR: Path not found: {target}"

    hits: list[str] = []
    for p in files_to_scan:
        try:
            if p.stat().st_size > 2_000_000:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                rel = str(p)
                try:
                    rel = str(p.relative_to(target)) if target.is_dir() else p.name
                except ValueError:
                    pass
                snippet = line.strip()
                if len(snippet) > 220:
                    snippet = snippet[:220] + "..."
                hits.append(f"{rel}:{lineno}: {snippet}")
                if len(hits) >= max_matches:
                    hits.append(f"... [stopped at {max_matches} matches]")
                    return "\n".join(hits)
    return "\n".join(hits) if hits else f"No matches for '{pattern}' in {target}"


def _tool_fetch_url(args: dict[str, Any], console: Console) -> str:
    url = args["url"].strip()
    max_chars = max(500, min(int(args.get("max_chars") or 14000), 40000))
    console.print(f"[dim]🌐 fetch_url {url}[/dim]")
    try:
        r = httpx.get(
            url,
            follow_redirects=True,
            timeout=20.0,
            headers={"User-Agent": "ablit-cli/2.0 (https://github.com/scarabelotdev/ablit)"},
        )
        ctype = (r.headers.get("content-type") or "").lower()
        body = r.text
        if "html" in ctype or "<html" in body[:500].lower():
            soup = BeautifulSoup(body, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "aside"]):
                tag.decompose()
            title = soup.title.string.strip() if soup.title and soup.title.string else ""
            raw_text = soup.get_text("\n")
            lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            cleaned = (f"# {title}\n\n" if title else "") + "\n".join(lines)
        else:
            cleaned = body
        if len(cleaned) > max_chars:
            cleaned = cleaned[:max_chars] + "\n... [truncated]"
        return f"HTTP {r.status_code} ({r.url})\n\n{cleaned}"
    except Exception as e:
        return f"ERROR fetching {url}: {type(e).__name__}: {e}"


def _build_shell_argv(cmd: str) -> list[str]:
    if IS_WINDOWS:
        return ["powershell", "-NoProfile", "-Command", cmd]
    bash_bin = shutil.which("bash")
    if bash_bin:
        return [bash_bin, "-lc", cmd]
    return ["/bin/sh", "-c", cmd]


def _tool_run_command(args: dict[str, Any], console: Console, state: dict[str, Any]) -> str:
    cmd = args["command"]
    cwd = str(resolve_path(args["cwd"])) if args.get("cwd") else str(Path.cwd())
    timeout = max(5, min(int(args.get("timeout") or 180), 900))

    if not confirm_action(console, "run_command", f"[{cwd}] {cmd}", state):
        return "REJECTED by user."

    console.print(f"[bold cyan]▶[/bold cyan] [dim][{escape(cwd)}][/dim] {escape(cmd)}")
    proc = subprocess.Popen(
        _build_shell_argv(cmd),
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    chunks: list[str] = []
    timed_out = False

    def reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            chunks.append(line)
            sys.stdout.write(f"\033[2m  {line}\033[0m")
            sys.stdout.flush()

    t = threading.Thread(target=reader, daemon=True)
    t.start()

    start_time = time.monotonic()
    try:
        while proc.poll() is None:
            if time.monotonic() - start_time > timeout:
                timed_out = True
                proc.kill()
                break
            time.sleep(0.05)
    except KeyboardInterrupt:
        proc.kill()
        t.join(timeout=1.0)
        console.print("\n[yellow]⏹ Command interrupted (Ctrl+C).[/yellow]")
        out = "".join(chunks).strip()
        if len(out) > 12000:
            out = out[-12000:]
        return f"INTERRUPTED by user (Ctrl+C).\n{out}"

    t.join(timeout=2.0)
    rc = proc.returncode if proc.returncode is not None else -1
    out = "".join(chunks).strip()
    if len(out) > 14000:
        out = out[:4000] + "\n... [middle truncated] ...\n" + out[-9500:]

    if timed_out:
        console.print(f"[red]✗ timed out after {timeout}s[/red]")
        return f"ERROR: Command timed out after {timeout}s.\n{out}"

    color = "green" if rc == 0 else "red"
    console.print(f"[{color}]✓ exit {rc}[/{color}]")
    return f"EXIT_CODE: {rc}\n{out}"


def execute_tool(
    name: str,
    args: dict[str, Any],
    console: Console,
    state: dict[str, Any],
    undo_mgr: UndoManager,
) -> str:
    try:
        if name == "read_file":
            p = resolve_path(args["path"])
            console.print(f"[dim]🔧 read_file {p}[/dim]")
            if not p.is_file():
                return f"ERROR: File not found: {p}"
            text = p.read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            start = max(1, int(args.get("start_line") or 1))
            end = int(args.get("end_line") or len(lines))
            sliced = lines[start - 1 : end]
            out = "\n".join(f"{i}: {line}" for i, line in enumerate(sliced, start=start))
            if len(out) > 36000:
                out = out[:36000] + "\n... [truncated]"
            return out or "(empty file)"

        if name == "list_dir":
            p = resolve_path(args.get("path") or ".")
            console.print(f"[dim]🔧 list_dir {p}[/dim]")
            if not p.is_dir():
                return f"ERROR: Directory not found: {p}"
            entries = sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
            lines = []
            for e in entries[:200]:
                suffix = "/" if e.is_dir() else f" ({e.stat().st_size} B)"
                lines.append(f"{e.name}{suffix}")
            if len(entries) > 200:
                lines.append(f"... +{len(entries) - 200} more")
            return "\n".join(lines) or "(empty directory)"

        if name == "write_file":
            p = resolve_path(args["path"])
            content = args["content"]
            old_text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
            existed = p.is_file()
            line_count = content.count("\n") + 1
            if not confirm_action(console, "write_file", f"{p} ({line_count} lines)", state):
                return "REJECTED by user."
            undo_mgr.snapshot_before(p, "write_file")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8", newline="\n")
            action_tag = "updated" if existed else "created"
            console.print(
                f"[green]✓ {action_tag}:[/green] {escape(str(p))} ({line_count} lines) "
                f"[dim]\\[undo #{len(undo_mgr.stack)}][/dim]"
            )
            if existed:
                print_colored_diff(console, old_text, content, p)
            return f"OK: Wrote {len(content)} chars ({line_count} lines) to {p}"

        if name == "edit_file":
            p = resolve_path(args["path"])
            old_text = args["old_text"]
            new_text = args["new_text"]
            replace_all = bool(args.get("replace_all", False))
            if not p.is_file():
                return f"ERROR: File not found: {p}"
            raw = p.read_text(encoding="utf-8", errors="replace")
            count = raw.count(old_text)
            if count == 0:
                return "ERROR: old_text not found in file."
            if not confirm_action(console, "edit_file", f"{p} ({count} match(es))", state):
                return "REJECTED by user."
            undo_mgr.snapshot_before(p, "edit_file")
            updated = raw.replace(old_text, new_text) if replace_all else raw.replace(old_text, new_text, 1)
            p.write_text(updated, encoding="utf-8", newline="\n")
            replaced_n = count if replace_all else 1
            console.print(
                f"[green]✓ edited:[/green] {escape(str(p))} ({replaced_n}x) "
                f"[dim]\\[undo #{len(undo_mgr.stack)}][/dim]"
            )
            print_colored_diff(console, raw, updated, p)
            return f"OK: Replaced {replaced_n} occurrence(s) in {p}"

        if name == "find_files":
            return _tool_find_files(args, console)

        if name == "grep_files":
            return _tool_grep_files(args, console)

        if name == "fetch_url":
            return _tool_fetch_url(args, console)

        if name == "run_command":
            return _tool_run_command(args, console, state)

        return f"ERROR: Unknown tool '{name}'"
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"
