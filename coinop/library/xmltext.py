"""XML helpers shared by the es_systems.cfg and gamelist.xml parsers.

ElementTree is strict, and real gamelists written by scrapers sometimes contain a
bare '&' or HTML-only entities such as &eacute; or &nbsp;. parse_file() tries a
strict parse first, then a sanitized one, and gives up on the file (returns None,
logs a warning) only if both fail.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from html.entities import name2codepoint
from typing import Optional

log = logging.getLogger("coinop.library")

_XML_ENTITIES = {"amp", "lt", "gt", "quot", "apos"}

# '&' followed by something that is not a complete entity reference.
_BARE_AMP = re.compile(r"&(?!(?:#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);)")
_NAMED_REF = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")
_ENCODING_DECL = re.compile(r"^(\s*<\?xml[^>]*?)\s+encoding\s*=\s*([\"'])[^\"']*\2", re.IGNORECASE)
# Characters XML 1.0 does not allow anywhere, even escaped.
_INVALID_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")

# Entities left in text after parsing (double-escaped scraper output).
_LEFTOVER_NAMED = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " "}
_LEFTOVER_REF = re.compile(r"&(#[xX][0-9a-fA-F]{1,8}|#[0-9]{1,8}|[A-Za-z]{2,8});")


def _named_to_numeric(match) -> str:
    name = match.group(1)
    if name in _XML_ENTITIES:
        return match.group(0)
    code = name2codepoint.get(name)
    if code is None:
        # Unknown entity: keep it visible as literal text.
        return "&amp;" + name + ";"
    return "&#%d;" % code


def sanitize(text: str) -> str:
    """Make common scraper mistakes well-formed: bare '&', HTML named entities,
    stray control characters. The encoding declaration is dropped because the
    result is re-encoded as UTF-8."""
    s = _ENCODING_DECL.sub(r"\1", text, count=1)
    s = _INVALID_CHARS.sub("", s)
    s = _BARE_AMP.sub("&amp;", s)
    s = _NAMED_REF.sub(_named_to_numeric, s)
    return s


def parse_bytes(data: bytes, label: str = "<xml>") -> Optional[ET.Element]:
    """Root element of the document, or None (with a warning) if it cannot be read."""
    try:
        return ET.fromstring(data)
    except ET.ParseError as first_error:
        text = data.decode("utf-8", errors="replace")
        if text.startswith("﻿"):
            text = text[1:]
        try:
            root = ET.fromstring(sanitize(text).encode("utf-8"))
        except ET.ParseError as second_error:
            log.warning("skipping malformed XML %s: %s (after cleanup: %s)", label, first_error, second_error)
            return None
        log.warning("recovered malformed XML %s: %s", label, first_error)
        return root


def parse_file(path: str) -> Optional[ET.Element]:
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        log.warning("cannot read %s: %s", path, e)
        return None
    return parse_bytes(data, path)


def _decode_leftover(match) -> str:
    body = match.group(1)
    if body[0] == "#":
        try:
            code = int(body[2:], 16) if body[1:2] in ("x", "X") else int(body[1:])
            if 0 < code <= 0x10FFFF:
                return chr(code)
        except ValueError:
            pass
        return match.group(0)
    return _LEFTOVER_NAMED.get(body, match.group(0))


def decode_entities(s: str) -> str:
    """Decodes &amp; &lt; &gt; &quot; &apos; &nbsp; &#NN; &#xNN;. Unknown ones stay as written."""
    if "&" not in s:
        return s
    return _LEFTOVER_REF.sub(_decode_leftover, s)


def clean(raw: str) -> str:
    """Trim whitespace and decode entities still present in the text."""
    s = (raw or "").strip()
    if "&" not in s:
        return s
    return decode_entities(s).strip()


def element_text(el: ET.Element) -> str:
    """Direct text of an element (its own text plus the tails of its children),
    ignoring text inside nested child elements, as the reference parser did."""
    parts = [el.text or ""]
    for child in el:
        parts.append(child.tail or "")
    return "".join(parts)


def child_fields(el: ET.Element) -> dict:
    """{tag: cleaned text} for the direct children of el; the first occurrence wins."""
    out = {}
    for child in el:
        tag = child.tag
        if not isinstance(tag, str) or tag in out:
            continue
        out[tag] = clean(element_text(child))
    return out
