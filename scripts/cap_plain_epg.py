#!/usr/bin/env python3
"""Keep the plain XMLTV companion under the GitHub file limit."""
import argparse
import datetime as dt
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr


def xmltv_time(value):
    # XMLTV timestamps may omit seconds and/or the UTC offset.
    if not value:
        return None
    m = re.fullmatch(r"(\d{12})(\d{2})?(?:\s+(Z|UTC|GMT|[+-]\d{4}))?", value.strip())
    if not m:
        return None
    try:
        date = m[1] + (m[2] or "00")
        offset = m[3] if m[3] and m[3][0] in "+-" else "+0000"
        return dt.datetime.strptime(date + offset, "%Y%m%d%H%M%S%z")
    except ValueError:
        return None


def write_window(source, dest, start, end):
    events = ET.iterparse(source, events=("start", "end"))
    _, root = next(events)
    if root.tag != "tv":
        raise ValueError("Expected a <tv> root in merged XMLTV")
    attrs = "".join(f" {key}={quoteattr(value)}" for key, value in root.attrib.items())
    depth = 1
    programmes = 0
    with dest.open("wb") as out:
        out.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<tv{attrs}>\n'.encode())
        for event, elem in events:
            if event == "start":
                depth += 1
                continue
            if depth == 2:
                keep = True
                if elem.tag == "programme":
                    begins = xmltv_time(elem.get("start"))
                    stops = xmltv_time(elem.get("stop"))
                    # Include programmes that begin before the window but overlap it.
                    keep = begins is not None and begins < end and (
                        begins >= start or (stops is not None and stops > start)
                    )
                    programmes += keep
                if keep:
                    elem.tail = None
                    out.write(ET.tostring(elem, encoding="utf-8") + b"\n")
                root.remove(elem)
            depth -= 1
        out.write(b"</tv>\n")
    return programmes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path, help="Merged plain XML to cap in place")
    parser.add_argument("--max-bytes", type=int, default=100 * 1024 * 1024)
    args = parser.parse_args()
    size = args.xml.stat().st_size
    if size <= args.max_bytes:
        print(f"Plain EPG unchanged ({size} bytes)")
        return

    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=1)
    temp = args.xml.with_name(args.xml.name + ".capped")
    try:
        for days in (7, 3, 1):
            end = now + dt.timedelta(days=days)
            count = write_window(args.xml, temp, start, end)
            size = temp.stat().st_size
            if count and size <= args.max_bytes:
                temp.replace(args.xml)
                print(f"Plain EPG window: {start.isoformat()} to {end.isoformat()}, "
                      f"{count} programmes, {size} bytes")
                return
        parser.exit(1, "Could not fit a nonempty plain EPG below the GitHub file limit\n")
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
