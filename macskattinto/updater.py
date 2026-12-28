# -*- coding: utf-8 -*-
"""Kézi GitHub Release frissítés-ellenőrzés (csak szabványos könyvtár, háttérszálból hívható)."""
import json
import re
import urllib.error
import urllib.request

from . import config


def parse_version(tag):
    """'v1.2.3' / '1.2.3' -> (1, 2, 3) összehasonlítható tuple."""
    nums = [int(n) for n in re.findall(r"\d+", str(tag or ""))]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])


def check_latest_release(current_version=None, repo=None, timeout=6.0):
    """Visszatér egy dict-tel: {'status': 'up_to_date'|'update'|'error', 'latest', 'url', 'error'}."""
    cur = current_version or config.APP_VERSION
    slug = repo or config.GITHUB_REPO
    api_url = f"https://api.github.com/repos/{slug}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"Macskattinto/{cur}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        tag = str(data.get("tag_name") or "").strip()
        html_url = str(data.get("html_url") or f"https://github.com/{slug}/releases/latest")
        if not tag:
            return {"status": "error", "latest": "", "url": html_url, "error": "Érvénytelen válasz a GitHub-tól."}
        if parse_version(tag) > parse_version(cur):
            return {"status": "update", "latest": tag, "url": html_url, "error": ""}
        return {"status": "up_to_date", "latest": tag, "url": html_url, "error": ""}
    except urllib.error.URLError as exc:
        return {"status": "error", "latest": "", "url": "", "error": f"Hálózati hiba: {exc.reason}"}
    except Exception as exc:
        return {"status": "error", "latest": "", "url": "", "error": str(exc)}
