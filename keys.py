"""Provider presets, key pool manager, credit checks, and auto-failover for ablit."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


@dataclass(frozen=True)
class ProviderPreset:
    id: str
    label: str
    base_url: str
    default_model: str
    needs_key: bool
    supports_credits: bool
    key_url: str


PROVIDERS: dict[str, ProviderPreset] = {
    "openai": ProviderPreset(
        id="openai",
        label="OpenAI",
        base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        needs_key=True,
        supports_credits=False,
        key_url="https://platform.openai.com/api-keys",
    ),
    "openrouter": ProviderPreset(
        id="openrouter",
        label="OpenRouter",
        base_url="https://openrouter.ai/api/v1",
        default_model="anthropic/claude-sonnet-4",
        needs_key=True,
        supports_credits=True,
        key_url="https://openrouter.ai/keys",
    ),
    "ollama": ProviderPreset(
        id="ollama",
        label="Ollama (Local)",
        base_url="http://localhost:11434/v1",
        default_model="llama3.1",
        needs_key=False,
        supports_credits=False,
        key_url="https://ollama.com",
    ),
    "lmstudio": ProviderPreset(
        id="lmstudio",
        label="LM Studio (Local)",
        base_url="http://localhost:1234/v1",
        default_model="local-model",
        needs_key=False,
        supports_credits=False,
        key_url="https://lmstudio.ai",
    ),
    "abliteration": ProviderPreset(
        id="abliteration",
        label="Abliteration",
        base_url="https://api.abliteration.ai/v1",
        default_model="abliterated-model-large-flash",
        needs_key=True,
        supports_credits=True,
        key_url="https://abliteration.ai",
    ),
}

DEFAULT_PROVIDER = "openai"


def is_local_url(url: str) -> bool:
    low = url.lower()
    return any(host in low for host in ("localhost", "127.0.0.1", "0.0.0.0", "[::1]"))


def detect_provider_from_url(base_url: str) -> ProviderPreset | None:
    norm = base_url.strip().rstrip("/").lower()
    for preset in PROVIDERS.values():
        if preset.base_url.rstrip("/").lower() == norm:
            return preset
    return None


def resolve_provider(
    provider_override: str | None = None,
    base_url_override: str | None = None,
) -> ProviderPreset:
    """Resolve active provider preset from CLI overrides and environment variables."""
    if base_url_override:
        clean_url = base_url_override.strip().rstrip("/")
        matched = detect_provider_from_url(clean_url)
        if matched:
            return matched
        return ProviderPreset(
            id="custom",
            label="Custom Endpoint",
            base_url=clean_url,
            default_model=os.environ.get("ABLIT_MODEL") or "gpt-4o-mini",
            needs_key=not is_local_url(clean_url),
            supports_credits=False,
            key_url="",
        )

    if provider_override:
        key = provider_override.strip().lower()
        if key in PROVIDERS:
            return PROVIDERS[key]
        if key.startswith(("http://", "https://")):
            return resolve_provider(base_url_override=provider_override)
        raise ValueError(
            f"Unknown provider '{provider_override}'. "
            f"Available presets: {', '.join(PROVIDERS)} (or pass a full https:// URL)."
        )

    env_url = (
        os.environ.get("ABLIT_BASE_URL", "").strip()
        or os.environ.get("OPENAI_BASE_URL", "").strip()
    )
    if env_url:
        return resolve_provider(base_url_override=env_url)

    env_provider = os.environ.get("ABLIT_PROVIDER", "").strip().lower()
    if env_provider in PROVIDERS:
        return PROVIDERS[env_provider]

    return PROVIDERS[DEFAULT_PROVIDER]


def mask_key(key: str) -> str:
    if not key:
        return "(none)"
    if key == "local":
        return "local (no key)"
    if len(key) <= 12:
        return key[:4] + "..."
    return f"{key[:8]}...{key[-4:]}"


def fetch_credits(
    api_key: str,
    base_url: str,
    timeout: float = 8.0,
) -> tuple[float, float] | None:
    """Return (total_credits, total_usage) in USD if the provider exposes /credits, else None."""
    if not api_key or api_key == "local":
        return None
    preset = detect_provider_from_url(base_url)
    if preset is not None and not preset.supports_credits:
        return None
    try:
        r = httpx.get(
            f"{base_url.rstrip('/')}/credits",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )
        if r.status_code != 200:
            return None
        payload = r.json()
        data = payload.get("data", payload) if isinstance(payload, dict) else {}
        if not isinstance(data, dict):
            return None
        if "total_credits" not in data and "total_usage" not in data:
            return None
        return float(data.get("total_credits", 0.0)), float(data.get("total_usage", 0.0))
    except Exception:
        return None


def is_billing_error(exc: Exception) -> bool:
    """Detect depleted credits, quota exhaustion, or billing errors from API exceptions."""
    status = getattr(exc, "status_code", None)
    if status == 402:
        return True
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error") or body
        if isinstance(err, dict):
            etype = str(err.get("type", "")).lower()
            code = str(err.get("code", "")).lower()
            if any(tok in etype or tok in code for tok in ("billing", "credit", "balance", "insufficient", "quota")):
                return True
    msg = str(exc).lower()
    return any(
        needle in msg
        for needle in (
            "billing_error",
            "insufficient_credits",
            "insufficient credit",
            "insufficient_quota",
            "exceeded your current quota",
            "credit balance",
            "out of credits",
            "payment required",
            "spend limit",
        )
    )


def save_env_var(env_file: Path, var_name: str, value: str) -> None:
    """Insert or update a single KEY=VALUE entry inside .env without touching other lines."""
    os.environ[var_name] = value
    lines: list[str] = []
    replaced = False
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            if raw.strip().startswith(f"{var_name}="):
                lines.append(f"{var_name}={value}")
                replaced = True
            else:
                lines.append(raw)
    if not replaced:
        lines.append(f"{var_name}={value}")
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


class KeyPool:
    """Local multi-key pool with environment synchronization and automatic failover."""

    def __init__(self, base_dir: Path, env_file: Path, base_url: str) -> None:
        self.base_dir = base_dir
        self.env_file = env_file
        self.base_url = base_url
        self.pool_file = base_dir / "keys.json"
        self.keys: list[str] = []
        self.active_index: int = 0
        self._load()

    def _collect_env_keys(self) -> list[str]:
        found: list[str] = []
        multi = os.environ.get("ABLIT_API_KEYS", "").strip()
        if multi:
            for item in multi.split(","):
                k = item.strip()
                if k and k not in found:
                    found.append(k)
        for var in ("ABLIT_API_KEY", "OPENAI_API_KEY", "ABLIT_KEY"):
            k = os.environ.get(var, "").strip()
            if k and k not in found:
                found.append(k)
        return found

    def _load(self) -> None:
        had_pool = self.pool_file.exists()
        if had_pool:
            try:
                data = json.loads(self.pool_file.read_text(encoding="utf-8"))
                self.keys = [k.strip() for k in data.get("keys", []) if isinstance(k, str) and k.strip()]
                self.active_index = int(data.get("active_index", 0))
            except Exception:
                self.keys = []
                self.active_index = 0

        env_keys = self._collect_env_keys()
        if env_keys:
            primary = env_keys[0]
            if primary not in self.keys:
                self.keys.insert(0, primary)
                self.active_index = 0
            elif not had_pool:
                self.active_index = self.keys.index(primary)
            for extra in env_keys[1:]:
                if extra not in self.keys:
                    self.keys.append(extra)

        if self.keys:
            self.active_index = max(0, min(self.active_index, len(self.keys) - 1))
            self._save()

    def _save(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        payload = {"active_index": self.active_index, "keys": self.keys}
        self.pool_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        if self.keys:
            self._sync_env(self.keys[self.active_index])

    def _sync_env(self, active_key: str) -> None:
        os.environ["ABLIT_API_KEY"] = active_key
        target_var = "ABLIT_API_KEY"
        if self.env_file.exists():
            text = self.env_file.read_text(encoding="utf-8")
            for candidate in ("ABLIT_API_KEY", "OPENAI_API_KEY", "ABLIT_KEY"):
                if any(ln.strip().startswith(f"{candidate}=") for ln in text.splitlines()):
                    target_var = candidate
                    break
        save_env_var(self.env_file, target_var, active_key)

    @property
    def active_key(self) -> str:
        if not self.keys:
            return ""
        return self.keys[self.active_index]

    def effective_key(self, needs_key: bool) -> str:
        """Return active API key, or a placeholder token for local key-free endpoints."""
        if self.active_key:
            return self.active_key
        return "" if needs_key else "local"

    def add_key(self, key: str, activate: bool = False) -> tuple[int, bool]:
        """Add a key to the pool. Returns (1-based index, was_new)."""
        key = key.strip()
        if key in self.keys:
            idx = self.keys.index(key)
            if activate:
                self.active_index = idx
                self._save()
            return idx + 1, False
        self.keys.append(key)
        idx = len(self.keys) - 1
        if activate or len(self.keys) == 1:
            self.active_index = idx
        self._save()
        return idx + 1, True

    def add_and_activate(self, key: str) -> tuple[int, bool]:
        return self.add_key(key, activate=True)

    def use_index(self, one_based_idx: int) -> str | None:
        idx = one_based_idx - 1
        if 0 <= idx < len(self.keys):
            self.active_index = idx
            self._save()
            return self.keys[idx]
        return None

    def remove_index(self, one_based_idx: int) -> str | None:
        idx = one_based_idx - 1
        if not (0 <= idx < len(self.keys)):
            return None
        removed = self.keys.pop(idx)
        if self.keys:
            if self.active_index >= len(self.keys):
                self.active_index = len(self.keys) - 1
            elif idx < self.active_index:
                self.active_index -= 1
        else:
            self.active_index = 0
        self._save()
        return removed

    def rotate_next(self, exhausted: set[str], base_url: str | None = None) -> str | None:
        """Pick the next non-exhausted key (preferring one with a positive balance when supported)."""
        url = base_url or self.base_url
        candidates = [(i, k) for i, k in enumerate(self.keys) if k not in exhausted]
        if not candidates:
            return None

        for i, k in candidates:
            bal = fetch_credits(k, url, timeout=5.0)
            if bal is not None and (bal[0] - bal[1]) > 0.0001:
                self.active_index = i
                self._save()
                return k

        i, k = candidates[0]
        self.active_index = i
        self._save()
        return k

    def status_rows(self, base_url: str | None = None) -> list[dict[str, Any]]:
        url = base_url or self.base_url
        rows = []
        for i, k in enumerate(self.keys):
            bal = fetch_credits(k, url, timeout=6.0)
            rows.append(
                {
                    "index": i + 1,
                    "masked": mask_key(k),
                    "active": i == self.active_index,
                    "balance": bal,
                }
            )
        return rows
