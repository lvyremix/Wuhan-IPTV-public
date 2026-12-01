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
    # Some XMLTV feeds contain stray controls inside otherwise valid UTF-8 XML.
    cleaned, removed = re.subn(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", raw)

    if not cleaned.lstrip().startswith(b"<?xml") and not cleaned.lstrip().startswith(b"<tv"):
        preview = cleaned[:160].decode("utf-8", errors="replace")
        raise ValueError(
            "Downloaded file does not look like XMLTV. "
            f"First bytes: {preview!r}"
        )

    try:
        root = ET.parse(io.BytesIO(cleaned)).getroot()
    except ET.ParseError as exc:
        # Include nearby bytes to distinguish bad encoding, truncation and malformed XML.
        match = re.search(r"line (\d+), column (\d+)", str(exc))
        detail = ""
        if match:
            line, column = map(int, match.groups())
            lines = cleaned.splitlines()
            if 1 <= line <= len(lines):
                row = lines[line - 1]
                start = max(0, column - 24)
                end = min(len(row), column + 24)
                detail = f" Nearby bytes (hex): {row[start:end].hex()}"
        raise ValueError(
            f"XMLTV parsing failed after removing {removed} forbidden control byte(s): "
            f"{exc}.{detail}"
        ) from exc

    return root, removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xmltv", help="Local XMLTV .xml or .xml.gz file")
    ap.add_argument("--map", default="config/channel-map.json")
    args = ap.parse_args()

    data = json.loads(Path(args.map).read_text(encoding="utf-8"))
    root, removed = read_xml(args.xmltv)
    xml_ids = {x.get("id") for x in root.findall("channel") if x.get("id")}
    channels = data["channels"]
    present = [c for c in channels if c.get("tvg_id") and c["tvg_id"] in xml_ids]
    absent = [c for c in channels if c.get("tvg_id") and c["tvg_id"] not in xml_ids]
    missing = [c for c in channels if not c.get("tvg_id")]

    print(f"XMLTV channel IDs: {len(xml_ids)}")
    print(f"Matched by existing tvg-id: {len(present)}")
    print(f"IDs not found in XMLTV: {len(absent)}")
    print(f"Channels needing an ID: {len(missing)}")
    print(f"Forbidden XML control bytes removed: {removed}")

    if absent:
        print("\nIDs not found:")
        for c in absent:
            print(f'- {c["name"]}: {c["tvg_id"]}')
    if missing:
        print("\nNo tvg-id in source:")
        for c in missing:
            print(f'- {c["name"]} [{c["group"]}]')

    # Non-zero means incomplete mapping, not necessarily a bad XMLTV file.
    return 1 if absent or missing else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, EOFError, ValueError, ET.ParseError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
