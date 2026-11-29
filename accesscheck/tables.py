"""Conservative layout-table exclusions; these heuristics are not certification."""
import re

from .aria import explicit_role
from .html import hidden, value

DATA_ROLES = {"table", "grid", "treegrid"}
HEADER_ROLES = {"columnheader", "rowheader"}


def is_table(element):
    return element.name == "table" or explicit_role(element) in DATA_ROLES


def owned_elements(table):
    # Nested tables are evaluated independently, never supplying outer headers.
    return [e for e in table.find_all(True)
            if not hidden(e) and e.find_parent(is_table) is table]


def layout_reason(table, owned):
    """Require structural evidence; width, border, or nesting alone is insufficient."""
    if explicit_role(table) in DATA_ROLES:
        return None
    data_markup = any(e.name in {"caption", "thead", "tfoot", "th"}
                      or explicit_role(e) in HEADER_ROLES
                      or e.has_attr("headers") or e.has_attr("scope") for e in owned)
    if data_markup or any(value(table, a) for a in ("summary", "aria-label", "aria-labelledby", "aria-describedby")):
        return None
    cells = [e for e in owned if e.name in {"td", "th"}]
    rows = [e for e in owned if e.name == "tr"]
    if len(rows) == 1 and len(cells) == 1:
        return "single-cell content wrapper without data-table markup"
    presentation = sum(table.has_attr(a) for a in ("cellpadding", "cellspacing", "bgcolor", "width", "height"))
    if presentation < 2:
        return None
    # A cell occupied only by a tiny image is strong evidence of a spacer/border.
    # Unlike filename guessing, this requires actual numeric dimensions.
    for cell in cells:
        if cell.get_text(strip=True):
            continue
        children = list(cell.find_all(True))
        if len(children) != 1 or children[0].name != "img":
            continue
        image = children[0]
        dimensions = [value(image, a).lower() for a in ("width", "height")]
        if not value(image, "alt") and any(re.fullmatch(r"(?:[0-5])(?:px)?", size) for size in dimensions):
            return "spacer-image cell combined with multiple presentation attributes"
    # An outer frame whose cells contain only nested tables/empty content.
    if cells and table.find("table") is not None:
        wrapper_only = True
        for cell in cells:
            if cell.find("table") is None:
                if cell.get_text(strip=True) or cell.find(True) is not None:
                    wrapper_only = False
            else:
                for text in cell.find_all(string=True):
                    if text.strip() and text.find_parent("table") is table:
                        wrapper_only = False
        if wrapper_only:
            return "nested-table wrapper combined with multiple presentation attributes"
    return None


def check_tables(result, doc, visible, add):
    for table in (e for e in visible if is_table(e)):
        if explicit_role(table) in {"none", "presentation"}:
            reason = "explicit presentation role"
            owned = []
        else:
            owned = owned_elements(table)
            reason = layout_reason(table, owned)
        if reason:
            result.excluded_count += 1
            result.notes.append(f"Excluded {doc.location(table)} from header checks: {reason}.")
            continue
        result.evaluated_count += 1
        doc.mark([table])
        if any(e.name == "th" or explicit_role(e) in HEADER_ROLES for e in owned):
            continue
        if explicit_role(table) in DATA_ROLES:
            add(result, doc, table, "Explicit data-table role has no header elements.")
        else:
            add(result, doc, table,
                "No header elements detected; insufficient evidence to exclude this as layout. "
                "Verify whether its cells represent related data requiring headers.", True)
