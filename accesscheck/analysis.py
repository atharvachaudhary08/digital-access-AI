"""Sixteen independent checks over retrieved HTML, without AI or JavaScript."""
import logging
import re
from collections import defaultdict

from .aria import ATTRIBUTES, ROLES, explicit_role, implicit_role, invalid_value
from .html import Document, hidden, value
from .models import Analysis, Finding, RuleResult
from .tables import check_tables

log = logging.getLogger(__name__)
RULE_NAMES = [
    "Image alternative text", "Button names", "Form labels", "Link names",
    "Heading hierarchy", "Page title", "Document language", "Video caption tracks",
    "Iframe names", "Table headers", "Duplicate HTML IDs", "ARIA validity",
    "ARIA references", "Tab order", "Image button names", "Fieldset legends and radio groups",
]


def add(result, doc, element, reason, verify=False):
    result.findings.append(Finding(
        reason=reason, location=doc.location(element), html=str(element),
        context=doc.text(element.parent if element.parent is not None else element)[:500],
        requires_verification=verify,
        finding_id=f"{result.rule_id}-{len(result.findings) + 1}",
        tag=element.name if element.name != "[document]" else "document",
    ))


def controls(doc):
    return [e for e in doc.elements if not hidden(e) and (
        e.name in {"select", "textarea"} or (e.name == "input" and
        value(e, "type").lower() not in {"hidden", "submit", "reset", "button", "image"}))]


def run_rule(number, result, doc, notes):
    visible = [e for e in doc.elements if not hidden(e)]
    if number in {1, 2, 3, 4, 9, 15}:
        if number == 1:
            elements = [e for e in visible if e.name == "img"]
        elif number == 2:
            elements = [e for e in visible if (e.name == "button" or explicit_role(e) == "button"
                        or (e.name == "input" and value(e, "type").lower() in {"submit", "reset", "button"}))
                        and not (e.name == "input" and value(e, "type").lower() == "image")]
        elif number == 3:
            elements = controls(doc)
        elif number == 4:
            elements = [e for e in visible if (e.name == "a" and e.has_attr("href")) or explicit_role(e) == "link"]
        elif number == 9:
            elements = [e for e in visible if e.name == "iframe"]
        else:
            elements = [e for e in visible if e.name == "input" and value(e, "type").lower() == "image"]
        result.evaluated_count = len(elements)
        doc.mark(elements)
        for e in elements:
            if number == 1:
                if not e.has_attr("alt"):
                    add(result, doc, e, "Missing alt attribute.")
            elif not doc.name(e, content=number in {2, 4}):
                add(result, doc, e, "No accessible name detected in the retrieved HTML.")
    elif number == 5:
        headings = [e for e in visible if re.fullmatch(r"h[1-6]", e.name)]
        result.evaluated_count = len(headings)
        doc.mark(headings)
        previous = None
        for e in headings:
            level = int(e.name[1])
            if previous is not None and level > previous + 1:
                add(result, doc, e, f"Heading jumps from H{previous} to H{level}; verify that the document structure warrants this jump.", True)
            previous = level
    elif number == 6:
        result.evaluated_count = 1
        title = doc.soup.find("title")
        doc.mark([title])
        if title is None or not title.get_text(strip=True):
            add(result, doc, title if title is not None else doc.soup, "Missing or empty page title.")
    elif number == 7:
        result.evaluated_count = 1
        root = doc.soup.find("html")
        doc.mark([root])
        if root is None or not value(root, "lang"):
            add(result, doc, root if root is not None else doc.soup, "Missing or empty lang attribute on the HTML document.")
    elif number == 8:
        videos = [e for e in visible if e.name == "video"]
        result.evaluated_count = len(videos)
        doc.mark(videos)
        for e in videos:
            if not any(value(t, "kind").lower() == "captions" and value(t, "src") for t in e.find_all("track")):
                add(result, doc, e, "No caption track detected; verify whether audio needs captions and whether captions are embedded in the video.", True)
    elif number == 10:
        check_tables(result, doc, visible, add)
    elif number == 11:
        result.evaluated_count = sum(len(group) for group in doc.ids.values())
        doc.mark(e for group in doc.ids.values() for e in group)
        for identifier, elements in doc.ids.items():
            if len(elements) > 1:
                for e in elements:
                    add(result, doc, e, f"Duplicate ID {identifier!r} occurs {len(elements)} times.")
    elif number == 12:
        elements = [e for e in doc.elements if e.has_attr("role") or any(a.startswith("aria-") for a in e.attrs)]
        doc.mark(elements)
        result.evaluated_count = len(elements)
        for e in elements:
            role = explicit_role(e)
            if value(e, "role") and role is None:
                tokens = value(e, "role").split()
                if any(t.startswith(("doc-", "graphics-")) for t in tokens):
                    notes.add("ARIA extension roles (doc- / graphics-) are not validated by the core ARIA 1.2 catalog.")
                else:
                    add(result, doc, e, "No supported concrete WAI-ARIA 1.2 role in role attribute.")
            effective = role or implicit_role(e)
            if effective is None and any(a.startswith("aria-") for a in e.attrs):
                notes.add("Role/attribute compatibility is checked only for explicit core roles and mapped native roles; unmapped elements still receive name/value checks.")
            for attribute in e.attrs:
                if not attribute.startswith("aria-"):
                    continue
                raw = value(e, attribute)
                if attribute not in ATTRIBUTES:
                    if attribute in {"aria-braillelabel", "aria-brailleroledescription", "aria-colindextext", "aria-rowindextext", "aria-description"}:
                        notes.add(f"{attribute} is outside the bundled ARIA 1.2 catalog; validation is not implemented.")
                    else:
                        add(result, doc, e, f"Unknown ARIA attribute: {attribute}.")
                    continue
                if invalid_value(attribute, raw):
                    add(result, doc, e, f"Invalid {attribute} value: {raw!r}.")
                if effective and (attribute in ROLES[effective]["prohibited"] or attribute not in ROLES[effective]["supported"]):
                    add(result, doc, e, f"{attribute} is not supported on role {effective!r}.")
                if attribute == "aria-checked" and raw == "mixed" and effective in {"radio", "menuitemradio", "switch"}:
                    add(result, doc, e, f"aria-checked='mixed' is not supported on role {effective!r}.")
    elif number == 13:
        refs = {a for a, spec in ATTRIBUTES.items() if spec["type"] in {"ID reference", "ID reference list"}}
        elements = [e for e in doc.elements if refs.intersection(e.attrs)]
        doc.mark(elements)
        result.evaluated_count = len(elements)
        for e in elements:
            for attribute in sorted(refs.intersection(e.attrs)):
                missing = sorted({token for token in value(e, attribute).split() if token not in doc.ids})
                if missing:
                    add(result, doc, e, f"{attribute} references missing IDs: {', '.join(missing)}.")
    elif number == 14:
        elements = [e for e in visible if e.has_attr("tabindex")]
        doc.mark(elements)
        result.evaluated_count = len(elements)
        for e in elements:
            raw = value(e, "tabindex")
            if re.fullmatch(r"[+-]?\d+", raw) and int(raw) > 0:
                add(result, doc, e, f"Positive tabindex ({raw}) changes natural keyboard navigation order.")
    elif number == 16:
        applicable = controls(doc)
        fieldsets = [e for e in visible if e.name == "fieldset" and any(c.find_parent("fieldset") is e for c in applicable)]
        result.evaluated_count = len(fieldsets)
        doc.mark(fieldsets)
        flagged = set()
        for e in fieldsets:
            if not doc.name(e):
                add(result, doc, e, "Fieldset has controls but no legend or ARIA group name; verify whether a shared description is needed.", True)
                flagged.add(id(e))
        groups = defaultdict(list)
        for e in applicable:
            if e.name == "input" and value(e, "type").lower() == "radio" and value(e, "name"):
                owner = value(e, "form") or id(e.find_parent("form"))
                groups[(owner, value(e, "name"))].append(e)
        for (_, name), radios in groups.items():
            if len(radios) < 2:
                continue
            doc.mark(radios)
            common = next((p for p in radios[0].parents if p.name == "fieldset" or explicit_role(p) in {"group", "radiogroup"}
                           if all(any(parent is p for parent in r.parents) for r in radios)), None)
            if common is not None and id(common) in flagged:
                continue
            result.evaluated_count += 1
            if common is None or not doc.name(common):
                add(result, doc, radios[0], f"Radio group {name!r} lacks a detectable shared group name; verify whether its purpose needs a group label.", True)


def analyze_html(html: str | bytes, url: str) -> Analysis:
    doc = Document(html)
    results = []
    notes = {"Static HTML only: CSS, JavaScript-rendered content, media quality, and complex table associations are not evaluated.",
             "ARIA validation uses WAI-ARIA 1.2; required-role structure, keyboard behavior, and all HTML/ARIA restrictions are outside this check."}
    for number, name in enumerate(RULE_NAMES, 1):
        result = RuleResult(f"AC-{number:02d}", name)
        try:
            run_rule(number, result, doc, notes)
        except Exception:
            log.exception("Check %s could not finish", result.rule_id)
            result.error = "The checker could not complete this rule; see server logs."
        results.append(result)
    return Analysis(url, results, len(doc.elements), sorted(notes), len(doc.evaluated))
