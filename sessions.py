"""Auto-saved session persistence and Markdown export for ablit."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


def _strip_large_blobs(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep session JSON lightweight by replacing inline base64 images with markers."""
    cleaned: list[dict[str, Any]] = []
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            new_parts = []
            for p in c:
                if isinstance(p, dict) and p.get("type") == "image_url":
                    url = (p.get("image_url") or {}).get("url", "")
                    if url.startswith("data:image/"):
                        new_parts.append({"type": "text", "text": "[previously attached image]"})
                        continue
                new_parts.append(p)
            m_copy = dict(m)
            m_copy["content"] = new_parts
            cleaned.append(m_copy)
        else:
            cleaned.append(m)
    return cleaned


def _extract_title(messages: list[dict[str, Any]]) -> str:
    for m in messages:
        if m.get("role") == "user":
            c = m.get("content", "")
            if isinstance(c, list):
                texts = [p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text"]
                raw = " ".join(texts).strip()
            else:
                raw = str(c).strip()
            if raw:
                one_line = " ".join(raw.splitlines())
                return one_line[:72] + ("..." if len(one_line) > 72 else "")
    return "(empty session)"


class SessionStore:
    def __init__(self, base_dir: Path) -> None:
        self.sessions_dir = base_dir / "sessions"
        self.chats_dir = base_dir / "chats"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def new_session_id(self) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        short = uuid.uuid4().hex[:6]
        return f"{ts}_{short}"

    def save(
        self,
        session_id: str,
        messages: list[dict[str, Any]],
        model: str,
        effort: str,
        cwd: str,
        system_prompt: str | None,
    ) -> Path | None:
        if not messages:
            return None
        path = self.sessions_dir / f"{session_id}.json"
        now_iso = datetime.now().isoformat(timespec="seconds")
        created_at = now_iso
        if path.exists():
            try:
                prev = json.loads(path.read_text(encoding="utf-8"))
                created_at = prev.get("created_at", now_iso)
            except Exception:
                pass

        payload = {
            "id": session_id,
            "title": _extract_title(messages),
            "created_at": created_at,
            "updated_at": now_iso,
            "cwd": cwd,
            "model": model,
            "effort": effort,
            "system_prompt": system_prompt,
            "messages": _strip_large_blobs(messages),
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def list_recent(self, limit: int = 15) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for f in self.sessions_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                msgs = data.get("messages", [])
                user_turns = sum(1 for m in msgs if m.get("role") == "user")
                items.append(
                    {
                        "id": data.get("id", f.stem),
                        "title": data.get("title", "(untitled)"),
                        "updated_at": data.get("updated_at", ""),
                        "cwd": data.get("cwd", ""),
                        "model": data.get("model", ""),
                        "turns": user_turns,
                        "path": f,
                    }
                )
            except Exception:
                continue
        items.sort(key=lambda x: x["updated_at"], reverse=True)
        return items[:limit]

    def load(self, session_id: str) -> dict[str, Any] | None:
        path = self.sessions_dir / f"{session_id}.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def export_markdown(self, messages: list[dict[str, Any]], model: str) -> Path:
        self.chats_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = self.chats_dir / f"chat_{ts}.md"
        lines = [f"# ablit Chat ({model}) — {datetime.now().isoformat(timespec='seconds')}\n"]
        for m in messages:
            role = str(m.get("role", "")).upper()
            c = m.get("content", "")
            if isinstance(c, list):
                parts = [p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text"]
                text = "\n".join(parts) + "\n*(+ attached image)*"
            else:
                text = str(c)
            if m.get("tool_calls"):
                names = ", ".join(tc["function"]["name"] for tc in m["tool_calls"])
                text = f"{text}\n\n*(tool_calls: {names})*".strip()
            lines.append(f"## {role}\n\n{text}\n")
        out.write_text("\n".join(lines), encoding="utf-8")
        return out
