#!/usr/bin/env python3
"""Validate channel-map.json IDs against a local XMLTV file (.xml or .xml.gz)."""
import argparse
import gzip
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def read_xml(path):
    p = Path(path)
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, "rb") as fh:
        raw = fh.read()

    # XML 1.0 forbids these ASCII control bytes (except TAB, LF and CR).
    cleaned, removed_controls = re.subn(
        rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", raw
    )

    if not cleaned.lstrip().startswith(b"<?xml") and not cleaned.lstrip().startswith(b"<tv"):
        preview = cleaned[:160].decode("utf-8", errors="replace")
        raise ValueError(
            "Downloaded file does not look like XMLTV. "
            f"First bytes: {preview!r}"
        )

    # Escape ampersands that do not begin one of XML's five predefined
    # entities or a numeric character reference. This repairs common feed
    # mistakes such as "Blippi & Friends" without double-escaping "&amp;".
    cleaned, escaped_ampersands = re.subn(
        rb"&(?!amp;|lt;|gt;|apos;|quot;|#(?:[0-9]+|x[0-9A-Fa-f]+);)",
        b"&amp;",
        cleaned,
    )

    try:
        root = ET.parse(io.BytesIO(cleaned)).getroot()
    except ET.ParseError as exc:
        match = re.search(r"line (\d+), column (\d+)", str(exc))
        detail = ""
        if match:
            line, column = map(int, match.groups())
            lines = cleaned.splitlines()
            if 1 <= line <= len(lines):
                row_text = lines[line - 1].decode("utf-8", errors="replace")
                start = max(0, column - 160)
                end = min(len(row_text), column + 160)
                context = row_text[start:end]
                detail = (
                    f"\nContext (repr): {context!r}"
                    f"\nContext UTF-8 bytes (hex): {context.encode('utf-8').hex()}"
                    f"\nReported character column: {column}; line length: {len(row_text)}"
                )
        raise ValueError(
            "XMLTV parsing failed after repairing "
            f"{removed_controls} control byte(s) and "
            f"{escaped_ampersands} bare ampersand(s): {exc}.{detail}"
        ) from exc

    return root, removed_controls, escaped_ampersands


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xmltv", help="Local XMLTV .xml or .xml.gz file")
    ap.add_argument("--map", default="config/channel-map.json")
    args = ap.parse_args()

    data = json.loads(Path(args.map).read_text(encoding="utf-8"))
    root, removed_controls, escaped_ampersands = read_xml(args.xmltv)
    xml_ids = {x.get("id") for x in root.findall("channel") if x.get("id")}
    channels = data["channels"]
    present = [c for c in channels if c.get("tvg_id") and c["tvg_id"] in xml_ids]
    absent = [c for c in channels if c.get("tvg_id") and c["tvg_id"] not in xml_ids]
    missing = [c for c in channels if not c.get("tvg_id")]

    print(f"XMLTV channel IDs: {len(xml_ids)}")
    print(f"Matched by existing tvg-id: {len(present)}")
    print(f"IDs not found in XMLTV: {len(absent)}")
    print(f"Channels needing an ID: {len(missing)}")
    print(f"Forbidden XML control bytes removed: {removed_controls}")
    print(f"Bare ampersands escaped: {escaped_ampersands}")

    if absent:
        print("\nIDs not found:")
        for c in absent:
            print(f'- {c["name"]}: {c["tvg_id"]}')
    if missing:
        print("\nNo tvg-id in source:")
        for c in missing:
            print(f'- {c["name"]} [{c["group"]}]')

    return 1 if absent or missing else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, EOFError, ValueError, ET.ParseError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
