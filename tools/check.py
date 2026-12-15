"""Check the catalog: python tools/check.py [--fix] (no dependencies).

Errors (exit 1):
- every file under translations/ is a JSON object with `properties` and `roles`, and no key twice;
- keys are slugs, entries hold only `name`, `states` and `events` (roles only `states`), texts are non-empty;
- state and event values are keys Home Assistant accepts (lowercase letters, digits, `_` and `-`, no
  leading, trailing or doubled `_`/`-`), so a value that passes here does not break a consumer later;
- en.json is the reference: another language has no key, state or event that English lacks, and the
  same {placeholders} as English;
- files are in the canonical layout: 2-space indent, UTF-8 text unescaped, a final newline, properties
  and roles sorted, entry fields in the order name, states, events. States and events keep the order
  they are written in (low to high reads better than alphabetical). `--fix` rewrites the files so.

Warnings (exit 0), also written to the GitHub job summary when run in Actions:
- texts with leading, trailing or doubled spaces;
- a translation identical to the English text when that text has words in it, which is usually an
  untranslated copy (codes such as "E1" or "PM2.5" are not flagged);
- entries English has and another language lacks, counted per language.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(_[a-z0-9]+)*")
# hassfest's translation key rule: the strictest consumer.
VALUE = re.compile(r"(?!.+[_-]{2})(?![_-])[a-z0-9_-]+(?<![_-])")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
WORDS = re.compile(r"[a-z]{2}")
FIELDS = ("name", "states", "events")
errors: list[str] = []
warnings: list[str] = []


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
        elif text != text.strip() or "  " in text:
            warnings.append(f"{where}.{key}: stray spaces in {text!r}")
    return node


def canonical(doc: dict) -> str:
    def entry(node):
        if not isinstance(node, dict):
            return node
        return {field: node[field] for field in FIELDS if field in node} | {
            k: v for k, v in node.items() if k not in FIELDS
        }

    out = {
        section: {key: entry(doc[section][key]) for key in sorted(doc[section])}
        if isinstance(doc.get(section), dict)
        else doc.get(section)
        for section in ("properties", "roles")
        if section in doc
    } | {k: v for k, v in doc.items() if k not in ("properties", "roles")}
    return json.dumps(out, ensure_ascii=False, indent=2) + "\n"


def flatten(path: Path, fix: bool) -> dict[str, str]:
    raw = path.read_text(encoding="utf-8")
    try:
        doc = json.loads(raw, object_pairs_hook=no_duplicates)
    except ValueError as err:
        errors.append(f"{path.name}: {err}")
        return {}
    if not isinstance(doc, dict):
        errors.append(f"{path.name}: not a JSON object")
        return {}
    if raw != canonical(doc):
        if fix:
            path.write_text(canonical(doc), encoding="utf-8")
            print(f"{path.name}: rewritten in the canonical layout")
        else:
            errors.append(f"{path.name}: not in the canonical layout, run python tools/check.py --fix")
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


def summary(missing: dict[str, list[str]]) -> None:
    """Append the warnings and the per-language gaps to the GitHub job summary, if there is one."""
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if not target:
        return
    lines = ["## Translations", "", "| Language | Missing against en.json |", "| --- | --- |"]
    lines += [f"| {lang} | {len(keys)} |" for lang, keys in missing.items()]
    for lang, keys in missing.items():
        if keys:
            lines += ["", f"<details><summary>{lang}: {len(keys)} missing</summary>", "", "```"]
            lines += keys + ["```", "", "</details>"]
    if warnings:
        lines += ["", "### Warnings", ""] + [f"- `{w}`" for w in warnings]
    with open(target, "a", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")


def main() -> int:
    fix = sys.argv[1:] == ["--fix"]
    if sys.argv[1:] and not fix:
        print("usage: python tools/check.py [--fix]")
        return 2
    files = sorted((ROOT / "translations").glob("*.json"))
    english = ROOT / "translations" / "en.json"
    if english not in files:
        errors.append("translations/en.json is missing")
    reference = flatten(english, fix) if english in files else {}
    missing: dict[str, list[str]] = {}
    for path in files:
        if path == english:
            continue
        flat = flatten(path, fix)
        for extra in sorted(flat.keys() - reference.keys()):
            errors.append(f"{path.name}: {extra} is not in en.json")
        for key, text in flat.items():
            if key not in reference:
                continue
            if set(PLACEHOLDER.findall(text)) != set(PLACEHOLDER.findall(reference[key])):
                errors.append(f"{path.name}: {key} has other placeholders than en.json")
            if text == reference[key] and WORDS.search(text):
                warnings.append(f"{path.name}: {key} is the English text {text!r}")
        missing[path.stem] = sorted(reference.keys() - flat.keys())
        if missing[path.stem]:
            warnings.append(f"{path.name}: {len(missing[path.stem])} entries of en.json not translated")
    github = bool(os.environ.get("GITHUB_ACTIONS"))
    for warning in warnings:
        print(f"::warning::{warning}" if github else f"warning: {warning}")
    for error in errors:
        print(f"::error::{error}" if github else error)
    summary(missing)
    if not errors:
        print(f"ok: {', '.join(p.name for p in files)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
