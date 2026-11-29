"""Conservative static naming helpers; not a browser accessibility tree."""
from collections import defaultdict
import re

from bs4 import BeautifulSoup, Comment, NavigableString, Tag


def value(element: Tag, attribute: str) -> str:
    raw = element.get(attribute, "")
    return " ".join(raw) if isinstance(raw, list) else str(raw or "").strip()


def hidden(element: Tag) -> bool:
    return any(
        node.has_attr("hidden") or value(node, "aria-hidden").lower() == "true"
        or node.name in {"script", "style", "template"}
        or (node.name == "input" and value(node, "type").lower() == "hidden")
        for node in [element, *element.parents] if isinstance(node, Tag)
    )


class Document:
    def __init__(self, html: str | bytes):
        self.soup = BeautifulSoup(html, "html.parser")
        self.elements = list(self.soup.find_all(True))
        self.evaluated: set[int] = set()
        self.ids: dict[str, list[Tag]] = defaultdict(list)
        self.labels: dict[str, list[Tag]] = defaultdict(list)
        self.ordinals: dict[int, int] = {}
        counts = defaultdict(int)
        for element in self.elements:
            counts[element.name] += 1
            self.ordinals[id(element)] = counts[element.name]
            if value(element, "id"):
                self.ids[value(element, "id")].append(element)
            if element.name == "label" and value(element, "for"):
                self.labels[value(element, "for")].append(element)

    def mark(self, elements):
        self.evaluated.update(id(e) for e in elements if e is not None and e is not self.soup)

    def text(self, element: Tag, include_hidden: bool = False) -> str:
        def walk(node):
            if isinstance(node, Comment):
                return ""
            if isinstance(node, NavigableString):
                return str(node)
            if not isinstance(node, Tag) or node.name in {"script", "style", "template"}:
                return ""
            if not include_hidden and hidden(node):
                return ""
            if node.name == "img":
                return value(node, "alt")
            if node is not element and value(node, "aria-label"):
                return value(node, "aria-label")
            return " ".join(walk(child) for child in node.children)
        return " ".join(walk(element).split())

    def name(self, element: Tag, *, content: bool = False, seen=None) -> str:
        seen = set() if seen is None else seen
        if id(element) in seen:
            return ""
        seen = seen | {id(element)}
        references = value(element, "aria-labelledby").split()
        targets = [self.ids[ref][0] for ref in references if ref in self.ids]
        if targets:
            # Follow the reference's own text/name, not another labelledby chain.
            return " ".join(value(t, "aria-label") or self.text(t, include_hidden=True)
                            or value(t, "alt") or value(t, "title") for t in targets).strip()
        if value(element, "aria-label"):
            return value(element, "aria-label")
        if element.name in {"input", "select", "textarea", "button", "meter", "progress", "output"}:
            labels = list(self.labels.get(value(element, "id"), []))
            wrapper = element.find_parent("label")
            if wrapper is not None and (not wrapper.has_attr("for") or value(wrapper, "for") == value(element, "id")):
                labels.append(wrapper)
            label_name = " ".join(self.text(label) for label in labels).strip()
            if label_name:
                return label_name
        if element.name == "fieldset":
            legend = element.find("legend", recursive=False)
            if legend is not None and self.text(legend):
                return self.text(legend)
        if element.name == "input":
            kind = value(element, "type").lower()
            if kind == "image":
                return value(element, "alt") or value(element, "title")
            if kind in {"button", "submit", "reset"}:
                return value(element, "value") or ({"submit": "Submit", "reset": "Reset"}.get(kind, "")) or value(element, "title")
        if content:
            text = self.text(element)
            if text:
                return text
        return value(element, "title")

    def location(self, element: Tag) -> str:
        if element is self.soup:
            return "document"
        identifier = value(element, "id")
        if (len(self.ids.get(identifier, [])) == 1 and len(identifier) <= 48
                and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", identifier)):
            return f"{element.name}#{identifier}"
        return f"{element.name}[{self.ordinals[id(element)]}]"

