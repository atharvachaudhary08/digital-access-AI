import json
import math
import re
from importlib.resources import files

from .html import value

CATALOG = json.loads(files("accesscheck").joinpath("data/aria-1.2.json").read_text())
ROLES = CATALOG["roles"]
ATTRIBUTES = CATALOG["attributes"]
CONCRETE_ROLES = {name for name, data in ROLES.items() if not data["abstract"]}


def explicit_role(element):
    return next((token for token in value(element, "role").split() if token in CONCRETE_ROLES), None)


def implicit_role(element):
    name = element.name
    if name == "input":
        kind = value(element, "type").lower() or "text"
        if kind in {"button", "submit", "reset", "image"}:
            return "button"
        if kind in {"checkbox", "radio"}:
            return kind
        if kind == "range":
            return "slider"
        if kind == "number":
            return "spinbutton"
        if kind in {"text", "email", "tel", "url", "search"}:
            return "combobox" if value(element, "list") else ("searchbox" if kind == "search" else "textbox")
        return None
    if name == "select":
        size = value(element, "size")
        return "listbox" if element.has_attr("multiple") or (size.isdigit() and int(size) > 1) else "combobox"
    if name == "a":
        return "link" if element.has_attr("href") else None
    if name == "img":
        return "presentation" if element.has_attr("alt") and not value(element, "alt") else "img"
    if name == "th":
        return "rowheader" if value(element, "scope") in {"row", "rowgroup"} else "columnheader"
    if re.fullmatch("h[1-6]", name):
        return "heading"
    return {"button": "button", "textarea": "textbox", "table": "table", "tr": "row", "td": "cell",
            "ul": "list", "ol": "list", "li": "listitem", "fieldset": "group", "option": "option",
            "progress": "progressbar", "nav": "navigation", "main": "main", "article": "article",
            "aside": "complementary", "dialog": "dialog"}.get(name)


def invalid_value(attribute: str, raw: str) -> bool:
    spec = ATTRIBUTES[attribute]
    kind = spec["type"]
    # Empty ARIA values are treated as undefined by ARIA; not a conformance failure here.
    if not raw:
        return False
    if kind in {"true/false", "true/false/undefined", "tristate", "token", "token list"}:
        tokens = raw.split() if kind == "token list" else [raw]
        return any(token not in spec["values"] for token in tokens)
    if kind == "integer":
        if not re.fullmatch(r"[+-]?\d+", raw):
            return True
        number = int(raw)
        if attribute in {"aria-colcount", "aria-rowcount", "aria-setsize"}:
            return number < -1
        if attribute in {"aria-colindex", "aria-rowindex", "aria-colspan", "aria-level", "aria-posinset"}:
            return number < 1
        if attribute == "aria-rowspan":
            return number < 0
    if kind == "number":
        try:
            return not math.isfinite(float(raw))
        except ValueError:
            return True
    if kind == "ID reference":
        return len(raw.split()) != 1
    return False
