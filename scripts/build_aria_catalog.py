"""Build the bundled catalog from a locally downloaded W3C ARIA 1.2 snapshot.

Usage: python scripts/build_aria_catalog.py /path/to/spec.html
Source: https://www.w3.org/TR/2023/REC-wai-aria-1.2-20230606/
"""
import json
import sys
from pathlib import Path

from bs4 import BeautifulSoup


def build(source: str) -> dict:
    soup = BeautifulSoup(source, "html.parser")
    roles = {}
    for section in soup.select("section.role"):
        abstract = section.select_one(".role-abstract")
        roles[section["id"]] = {
            "abstract": bool(abstract and abstract.get_text(strip=True).lower() == "true"),
            "supported": sorted({a["href"][1:] for a in section.select(
                '.role-properties a[href^="#aria-"], .role-inherited a[href^="#aria-"], .role-required-properties a[href^="#aria-"]'
            )}),
            "prohibited": sorted({a["href"][1:] for a in section.select('.role-disallowed a[href^="#aria-"]')}),
        }
    attributes = {}
    for section in soup.select("section.state, section.property"):
        value = section.select_one(".state-value, .property-value")
        if not value:
            continue
        attributes[section["id"]] = {
            "type": value.get_text(" ", strip=True),
            "values": [v.get_text(" ", strip=True).split(" (")[0] for v in section.select(".value-name")],
        }
    return {"version": "WAI-ARIA 1.2 (2023-06-06)",
            "source": "https://www.w3.org/TR/2023/REC-wai-aria-1.2-20230606/",
            "license": "https://www.w3.org/copyright/document-license/",
            "roles": roles, "attributes": attributes}


if __name__ == "__main__":
    catalog = build(Path(sys.argv[1]).read_text())
    assert len(catalog["roles"]) > 80 and len(catalog["attributes"]) > 45
    destination = Path(__file__).resolve().parents[1] / "accesscheck/data/aria-1.2.json"
    destination.write_text(json.dumps(catalog, indent=2) + "\n")
