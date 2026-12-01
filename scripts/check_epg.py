#!/usr/bin/env python3
"""Validate channel-map.json IDs against a local XMLTV file (.xml or .xml.gz)."""
import argparse, gzip, json, sys
import xml.etree.ElementTree as ET
from pathlib import Path

def open_xml(path):
    p = Path(path)
    return gzip.open(p, "rb") if p.suffix == ".gz" else p.open("rb")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xmltv", help="Local XMLTV .xml or .xml.gz file")
    ap.add_argument("--map", default="config/channel-map.json")
    args = ap.parse_args()
    data = json.loads(Path(args.map).read_text(encoding="utf-8"))
    with open_xml(args.xmltv) as fh:
        root = ET.parse(fh).getroot()
    xml_ids = {x.get("id") for x in root.findall("channel") if x.get("id")}
    channels = data["channels"]
    present = [c for c in channels if c.get("tvg_id") and c["tvg_id"] in xml_ids]
    absent = [c for c in channels if c.get("tvg_id") and c["tvg_id"] not in xml_ids]
    missing = [c for c in channels if not c.get("tvg_id")]
    print(f"XMLTV channel IDs: {len(xml_ids)}")
    print(f"Matched by existing tvg-id: {len(present)}")
    print(f"IDs not found in XMLTV: {len(absent)}")
    print(f"Channels needing an ID: {len(missing)}")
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
    sys.exit(main())
