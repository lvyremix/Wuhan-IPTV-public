#!/usr/bin/env python3
"""Apply the public channel map to a local M3U without uploading stream URLs."""
import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path


def norm(value):
    value = unicodedata.normalize("NFKC", value or "").casefold()
    value = re.sub(r"\b(?:uhd|4k|8k|hdr|fhd|hd|sd)\b", "", value)
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value)


def split_extinf(line):
    parts = re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', line, maxsplit=1)
    if len(parts) != 2:
        return None, None
    return parts[0], parts[1].strip()


def attributes(head):
    return {m.group(1): m.group(3) for m in re.finditer(r'([\w-]+)\s*=\s*(["\'])(.*?)\2', head)}


def replace_tvg_id(head, new_id):
    pattern = re.compile(r'(\btvg-id\s*=\s*)(["\'])(.*?)\2')
    if pattern.search(head):
        return pattern.sub(lambda m: m.group(1) + m.group(2) + new_id + m.group(2), head, count=1)
    return re.sub(r'^(#EXTINF:\s*-?\d+)', lambda m: m.group(1) + f' tvg-id="{new_id}"', head, count=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input_m3u", help="Your local M3U file; it is never uploaded")
    ap.add_argument("output_m3u", help="Path for the mapped M3U output")
    ap.add_argument("--map", default="config/channel-map.json")
    args = ap.parse_args()

    data = json.loads(Path(args.map).read_text(encoding="utf-8"))
    by_name_group = defaultdict(list)
    by_name = defaultdict(list)
    for channel in data["channels"]:
        channel_id = channel.get("tvg_id")
        if not channel_id:
            continue
        names = {channel.get("name", ""), channel.get("tvg_name", "")}
        for name in names:
            key = norm(name)
            if not key:
                continue
            by_name[key].append(channel)
            group_key = (key, norm(channel.get("group", "")))
            by_name_group[group_key].append(channel)

    source = Path(args.input_m3u).read_text(encoding="utf-8-sig").splitlines(keepends=True)
    output = []
    changed = 0
    already_correct = 0
    ambiguous = 0
    unmatched = 0

    for line in source:
        if not line.lstrip().startswith("#EXTINF:"):
            output.append(line)
            continue
        newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        raw = line.rstrip("\r\n")
        head, display_name = split_extinf(raw)
        if head is None:
            output.append(line)
            unmatched += 1
            continue
        attrs = attributes(head)
        names = [attrs.get("tvg-name", ""), display_name]
        group_key = norm(attrs.get("group-title", ""))
        matches = []
        for name in names:
            key = norm(name)
            if key:
                matches.extend(by_name_group.get((key, group_key), []))
        matches = list({(m.get("name"), m.get("group"), m.get("tvg_id")): m for m in matches}.values())
        if not matches:
            for name in names:
                key = norm(name)
                if key:
                    matches.extend(by_name.get(key, []))
            matches = list({(m.get("name"), m.get("group"), m.get("tvg_id")): m for m in matches}.values())

        if len(matches) != 1:
            output.append(line)
            if len(matches) > 1:
                ambiguous += 1
            else:
                unmatched += 1
            continue

        new_id = str(matches[0]["tvg_id"])
        old_id = attrs.get("tvg-id", "")
        if old_id == new_id:
            already_correct += 1
            output.append(line)
        else:
            output.append(replace_tvg_id(head, new_id) + "," + display_name + newline)
            changed += 1

    Path(args.output_m3u).write_text("".join(output), encoding="utf-8")
    print(f"Updated tvg-id: {changed}")
    print(f"Already correct: {already_correct}")
    print(f"Ambiguous entries left unchanged: {ambiguous}")
    print(f"Unmatched entries left unchanged: {unmatched}")
    print(f"Output: {args.output_m3u}")


if __name__ == "__main__":
    main()
