"""Check the catalog: python tools/check.py (no dependencies).

- every file under translations/ is a JSON object with `properties` and `roles`, and no key twice;
- keys are slugs, entries hold only `name`, `states` and `events` (roles only `states`), texts are non-empty;
- en.json is the reference: another language has no key, state or event that English lacks, and the
  same {placeholders} as English.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(_[a-z0-9]+)*")
VALUE = re.compile(r"[A-Za-z0-9_.+-]+")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
errors: list[str] = []


def no_duplicates(pairs):
    keys = [key for key, _ in pairs]
    for key in {k for k in keys if keys.count(k) > 1}:
        errors.append(f"duplicate key {key!r}")
    return dict(pairs)


def texts(where: str, node, allowed_keys) -> dict[str, str]:
    """`where` maps strings to non-empty strings; returns it."""
    if not isinstance(node, dict):
        errors.append(f"{where}: not an object")
        return {}
    for key, text in node.items():
        if not allowed_keys.fullmatch(key):
            errors.append(f"{where}: bad key {key!r}")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{where}.{key}: empty or not a string")
    return node


def flatten(path: Path) -> dict[str, str]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)
    except ValueError as err:
        errors.append(f"{path.name}: {err}")
        return {}
    flat: dict[str, str] = {}
    if set(doc) != {"properties", "roles"}:
        errors.append(f"{path.name}: top level must be exactly properties and roles")
    for section, allowed in (("properties", {"name", "states", "events"}), ("roles", {"states"})):
        for key, entry in doc.get(section, {}).items():
            where = f"{path.name}:{section}.{key}"
            if not SLUG.fullmatch(key):
                errors.append(f"{where}: key is not a slug")
            if not isinstance(entry, dict) or not entry or set(entry) - allowed:
                errors.append(f"{where}: holds {sorted(entry) if isinstance(entry, dict) else entry!r}, allowed {sorted(allowed)}")
                continue
            if "name" in entry:
                texts(where, {"name": entry["name"]}, re.compile("name"))
                flat[f"{section}.{key}.name"] = entry["name"]
            for part in ("states", "events"):
                for value, text in texts(f"{where}.{part}", entry.get(part, {}), VALUE).items():
                    flat[f"{section}.{key}.{part}.{value}"] = text
    return flat


def main() -> int:
    files = sorted((ROOT / "translations").glob("*.json"))
    english = ROOT / "translations" / "en.json"
    if english not in files:
        errors.append("translations/en.json is missing")
    reference = flatten(english) if english in files else {}
    for path in files:
        if path == english:
            continue
        flat = flatten(path)
        for extra in sorted(flat.keys() - reference.keys()):
            errors.append(f"{path.name}: {extra} is not in en.json")
        for key, text in flat.items():
            if key in reference and set(PLACEHOLDER.findall(text)) != set(PLACEHOLDER.findall(reference[key])):
                errors.append(f"{path.name}: {key} has other placeholders than en.json")
    for error in errors:
        print(error)
    if not errors:
        print(f"ok: {', '.join(p.name for p in files)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
