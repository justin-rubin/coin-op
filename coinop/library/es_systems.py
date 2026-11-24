"""Parser for EmulationStation's es_systems.cfg."""

from __future__ import annotations

import os

from coinop.library import xmltext


def expand_path(raw: str, home: str) -> str:
    """"~/x" -> "<home>/x"; "~" -> home; anything else unchanged. Trailing slash removed."""
    p = (raw or "").strip()
    if p == "~":
        p = home
    elif p.startswith("~/"):
        p = os.path.join(home, p[2:])
    while len(p) > 1 and p.endswith("/"):
        p = p[:-1]
    return p


def parse_extensions(raw: str) -> list:
    """".zip .7z .ZIP" -> [".zip", ".7z"]: lowercased, leading dot, de-duplicated."""
    out = []
    normalized = (raw or "").replace(",", " ")
    for piece in normalized.split():
        ext = piece.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = "." + ext
        if ext not in out:
            out.append(ext)
    return out


def _finish_system(raw: dict, home: str) -> dict:
    name = raw.get("name", "").strip()
    path = raw.get("path", "").strip()
    if not name or not path:
        return {}
    return {
        "name": name,
        "fullname": raw.get("fullname", "").strip() or name,
        "path": expand_path(path, home),
        "extensions": parse_extensions(raw.get("extension", "")),
        "command": raw.get("command", "").strip(),
    }


def parse(cfg_path: str, home: str) -> list:
    """One dict per <system>: {name, fullname, path, extensions, command}.
    Systems without name or path are skipped; for duplicate names the first wins;
    for repeated fields (several <command>) the first wins."""
    if not os.path.isfile(cfg_path):
        return []
    root = xmltext.parse_file(cfg_path)
    if root is None:
        return []
    result = []
    seen = set()
    candidates = [root] if root.tag == "system" else root.iter("system")
    for el in candidates:
        sys_info = _finish_system(xmltext.child_fields(el), home)
        if not sys_info or sys_info["name"] in seen:
            continue
        seen.add(sys_info["name"])
        result.append(sys_info)
    return result
