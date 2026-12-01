#!/usr/bin/env python3
"""Validate M3U channel IDs against a local XMLTV file (.xml or .xml.gz)."""
import argparse
import difflib
import gzip
import io
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def normalize_name(value):
    value = unicodedata.normalize("NFKC", value or "").casefold()
    # Ignore common quality suffixes when comparing channel display names.
    value = re.sub(r"\b(?:uhd|4k|8k|hdr|fhd|hd|sd)\b", "", value)
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value)


def read_xml(path):
    p = Path(path)
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, "rb") as fh:
        raw = fh.read()

    cleaned, removed_controls = re.subn(
        rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", raw
    )
    if not cleaned.lstrip().startswith(b"<?xml") and not cleaned.lstrip().startswith(b"<tv"):
        preview = cleaned[:160].decode("utf-8", errors="replace")
        raise ValueError(
            "Downloaded file does not look like XMLTV. "
            f"First bytes: {preview!r}"
        )

    # Repair bare ampersands without double-escaping valid XML entities.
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
                context = row_text[max(0, column - 160):column + 160]
                detail = f"\nContext (repr): {context!r}"
        raise ValueError(
            f"XMLTV parse failed after removing {removed_controls} control byte(s) "
            f"and escaping {escaped_ampersands} bare ampersand(s): {exc}.{detail}"
        ) from exc

    return root, removed_controls, escaped_ampersands


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xmltv", help="Local XMLTV .xml or .xml.gz file")
    ap.add_argument("--map", default="config/channel-map.json")
    args = ap.parse_args()

    data = json.loads(Path(args.map).read_text(encoding="utf-8"))
    root, removed_controls, escaped_ampersands = read_xml(args.xmltv)

    xml_ids = set()
    names_by_id = defaultdict(set)
    ids_by_name = defaultdict(set)
    programme_counts = defaultdict(int)
    for channel in root.findall("channel"):
        channel_id = channel.get("id")
        if not channel_id:
            continue
        xml_ids.add(channel_id)
        for node in channel.findall("display-name"):
            display_name = "".join(node.itertext()).strip()
            if display_name:
                names_by_id[channel_id].add(display_name)
                key = normalize_name(display_name)
                if key:
                    ids_by_name[key].add(channel_id)

    for programme in root.findall("programme"):
        channel_id = programme.get("channel")
        if channel_id:
            programme_counts[channel_id] += 1

    discontinued = [c for c in data["channels"] if c.get("epg_status") == "channel_discontinued"]
    ignored = [c for c in data["channels"] if c.get("epg_status") == "ignored_no_epg"]
    channels = [c for c in data["channels"] if c.get("epg_status") not in ("channel_discontinued", "ignored_no_epg")]
    present = [c for c in channels if c.get("tvg_id") and c["tvg_id"] in xml_ids]
    present_with_programmes = [c for c in present if programme_counts.get(c["tvg_id"], 0) > 0]
    channels_with_programmes = sum(1 for channel_id in xml_ids if programme_counts.get(channel_id, 0) > 0)
    absent = [c for c in channels if c.get("tvg_id") and c["tvg_id"] not in xml_ids]
    missing = [c for c in channels if not c.get("tvg_id")]

    print(f"XMLTV channel IDs: {len(xml_ids)}")
    print(f"Matched by existing tvg-id: {len(present)}")
    print(f"Matched channels with programme entries: {len(present_with_programmes)}")
    print(f"Matched channels without programme entries: {len(present) - len(present_with_programmes)}")
    print(f"XMLTV channels with programme entries: {channels_with_programmes}")
    print(f"IDs not found in XMLTV: {len(absent)}")
    print(f"Channels needing an ID: {len(missing)}")
    print(f"Channels marked discontinued: {len(discontinued)}")
    print(f"Channels ignored by configuration: {len(ignored)}")
    print(f"Forbidden XML control bytes removed: {removed_controls}")
    print(f"Bare ampersands escaped: {escaped_ampersands}")

    # Name-based suggestions are diagnostic only; they never overwrite IDs.
    unresolved = absent + missing
    print("\nName-based matching suggestions (review before changing IDs):")
    exact_count = 0
    for c in unresolved:
        candidates = []
        for value in (c.get("tvg_name"), c.get("name")):
            key = normalize_name(value)
            if key:
                candidates.extend(sorted(ids_by_name.get(key, set())))
        candidates = list(dict.fromkeys(candidates))
        if candidates:
            exact_count += 1
            details = []
            for candidate_id in candidates:
                labels = ", ".join(sorted(names_by_id[candidate_id])[:3])
                details.append(f"{candidate_id} ({labels})")
            print(f'- EXACT | {c["name"]} | ' + " ; ".join(details))
            continue

        source_names = [c.get("tvg_name", ""), c.get("name", "")]
        scored = {}
        for source_name in source_names:
            key = normalize_name(source_name)
            if not key:
                continue
            for xml_name, candidate_ids in ids_by_name.items():
                score = difflib.SequenceMatcher(None, key, xml_name).ratio()
                if score >= 0.72:
                    for candidate_id in candidate_ids:
                        if score > scored.get(candidate_id, (0, ""))[0]:
                            label = ", ".join(sorted(names_by_id[candidate_id])[:2])
                            scored[candidate_id] = (score, label)
        best = sorted(scored.items(), key=lambda item: item[1][0], reverse=True)[:3]
        if best:
            suggestions = " ; ".join(
                f"{candidate_id} ({score:.2f}, {label})"
                for candidate_id, (score, label) in best
            )
            print(f'- REVIEW | {c["name"]} | {suggestions}')
        else:
            print(f'- NO NAME MATCH | {c["name"]} [{c["group"]}]')

    print(f"\nExact name matches among unresolved playlist entries: {exact_count}")

    if absent:
        print("\nIDs not found:")
        for c in absent:
            print(f'- {c["name"]}: {c["tvg_id"]}')
    if missing:
        print("\nNo tvg-id in source:")
        for c in missing:
            print(f'- {c["name"]} [{c["group"]}]')

    # Existing-ID and missing-ID gaps remain non-zero until reviewed and fixed.
    return 1 if absent or missing else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, EOFError, ValueError, ET.ParseError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
