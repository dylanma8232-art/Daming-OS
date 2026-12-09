"""Zero-dependency version check and self-update support for Daming OS.

Allows local installations (Muse / MuseBot / OpenClaw / Python agents) to detect
newer GitHub releases or tags and upgrade cleanly via ``daming-os update``.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

DEFAULT_REPO = "dylanma8232-art/Daming-OS"
_GITHUB_API_BASE = "https://api.github.com/repos"


def parse_version(raw: str) -> Tuple[int, ...]:
    """Parse a semantic version or tag like 'v2.1.0' into a comparable integer tuple."""
    cleaned = str(raw or "").strip().lstrip("vV")
    nums = [int(part) for part in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """Return True when ``latest`` is strictly newer than ``current``."""
    a, b = list(parse_version(latest)), list(parse_version(current))
    width = max(len(a), len(b))
    a.extend([0] * (width - len(a)))
    b.extend([0] * (width - len(b)))
    return tuple(a) > tuple(b)


def _fetch_json(url: str, timeout: float = 5.0) -> Any:
    if not url.startswith("https://api.github.com/"):
        raise ValueError(f"refusing non-GitHub-API update URL: {url}")
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "daming-os-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_latest_tag(repo: str = DEFAULT_REPO, *, timeout: float = 5.0,
                     fetcher: Optional[Callable[[str, float], Any]] = None) -> Dict[str, Any]:
    """Fetch newest version from GitHub releases and tags, picking whichever is higher."""
    get_json = fetcher or _fetch_json
    candidates = []
    try:
        release = get_json(f"{_GITHUB_API_BASE}/{repo}/releases/latest", timeout)
        if isinstance(release, dict) and release.get("tag_name"):
            candidates.append({
                "tag": str(release["tag_name"]),
                "url": str(release.get("html_url") or f"https://github.com/{repo}/releases"),
                "source": "release",
            })
    except Exception:
        pass

    try:
        tags = get_json(f"{_GITHUB_API_BASE}/{repo}/tags?per_page=20", timeout)
        if isinstance(tags, list) and tags:
            names = [str(item.get("name", "")) for item in tags if isinstance(item, dict) and item.get("name")]
            if names:
                best = max(names, key=parse_version)
                candidates.append({
                    "tag": best,
                    "url": f"https://github.com/{repo}/releases/tag/{best}",
                    "source": "tag",
                })
    except Exception:
        pass

    if not candidates:
        raise RuntimeError(f"no releases or tags found for {repo}")
    return max(candidates, key=lambda item: parse_version(item["tag"]))


def _read_cache(cache_path: Path, ttl_seconds: float) -> Optional[Dict[str, Any]]:
    if not cache_path.exists():
        return None
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and (time.time() - float(data.get("checked_at", 0))) < ttl_seconds:
            return data
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return None
    return None


def _write_cache(cache_path: Path, data: Dict[str, Any]) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=str(cache_path.parent),
            prefix=".update-check.", suffix=".tmp", delete=False,
        ) as tmp:
            tmp_path = tmp.name
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, cache_path)
    except OSError:
        pass


def check_for_update(current_version: str, *, repo: str = DEFAULT_REPO,
                     cache_path: Optional[str] = None, ttl_seconds: float = 86400.0,
                     force: bool = False, timeout: float = 5.0,
                     fetcher: Optional[Callable[[str, float], Any]] = None) -> Dict[str, Any]:
    """Check GitHub for a newer Daming OS version (fail-open offline, 24h cached)."""
    cache_file = Path(cache_path) if cache_path else None
    if cache_file and not force:
        cached = _read_cache(cache_file, ttl_seconds)
        if cached and cached.get("current_version") == current_version:
            return {**cached, "cached": True}

    try:
        latest_info = fetch_latest_tag(repo, timeout=timeout, fetcher=fetcher)
        latest_tag = latest_info["tag"]
        latest_clean = latest_tag.lstrip("vV")
        available = is_newer_version(latest_clean, current_version)
        result: Dict[str, Any] = {
            "ok": True,
            "repo": repo,
            "current_version": current_version,
            "latest_version": latest_clean,
            "latest_tag": latest_tag,
            "update_available": available,
            "release_url": latest_info["url"],
            "source": latest_info["source"],
            "upgrade_command": "daming-os update",
            "checked_at": time.time(),
            "cached": False,
        }
        if cache_file:
            _write_cache(cache_file, result)
        return result
    except Exception as exc:
        return {
            "ok": False,
            "repo": repo,
            "current_version": current_version,
            "latest_version": None,
            "update_available": False,
            "error": str(exc),
            "cached": False,
        }


def apply_update(current_version: str, *, repo: str = DEFAULT_REPO,
                 force: bool = False, dry_run: bool = False,
                 cache_path: Optional[str] = None,
                 fetcher: Optional[Callable[[str, float], Any]] = None,
                 runner: Optional[Callable[..., Any]] = None) -> Dict[str, Any]:
    """Check for a newer version and upgrade the local installation via pip."""
    check = check_for_update(current_version, repo=repo, cache_path=cache_path,
                             force=True, fetcher=fetcher)
    if not force and not check.get("update_available", False):
        return {
            **check,
            "updated": False,
            "message": "already up to date" if check.get("ok") else "update check failed; use --force to upgrade anyway",
        }

    target_tag = check.get("latest_tag")
    spec = f"daming-os @ git+https://github.com/{repo}.git" + (f"@{target_tag}" if target_tag else "")
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade", spec]
    if dry_run:
        return {
            **check,
            "updated": False,
            "dry_run": True,
            "command": cmd,
        }

    exec_fn = runner or subprocess.run
    proc = exec_fn(cmd, capture_output=True, text=True, timeout=180)
    ok = getattr(proc, "returncode", 1) == 0
    return {
        **check,
        "ok": ok,
        "updated": ok,
        "command": cmd,
        "stdout": (getattr(proc, "stdout", "") or "")[-1000:],
        "stderr": (getattr(proc, "stderr", "") or "")[-1000:],
    }
