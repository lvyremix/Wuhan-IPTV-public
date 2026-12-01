#!/usr/bin/env python3
"""Merge two XMLTV files, preferring the primary source for duplicate channel IDs."""
import argparse
import gzip
import io
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr


def opener(path):
    return gzip.open if str(path).endswith(".gz") else open


def cleaned_stream(path):
    """Repair common XML defects before parsing."""
    with opener(path)(path, "rb") as fh:
        raw = fh.read()
    raw = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", raw)
    raw = re.sub(
        rb"&(?!amp;|lt;|gt;|apos;|quot;|#(?:[0-9]+|x[0-9A-Fa-f]+);)",
        b"&amp;",
        raw,
    )
    return io.BytesIO(raw)


def root_attributes(path):
    with cleaned_stream(path) as fh:
        for event, elem in ET.iterparse(fh, events=("start",)):
            return dict(elem.attrib)
    return {}


def write_element(out, elem):
    out.write(ET.tostring(elem, encoding="unicode"))
    out.write("\n")


def scan_primary(path, out):
    channel_ids = set()
    programme_channel_ids = set()
    channel_count = 0
    programme_count = 0
    with cleaned_stream(path) as fh:
        for event, elem in ET.iterparse(fh, events=("end",)):
            if elem.tag == "channel":
                channel_id = elem.get("id")
                if channel_id:
                    channel_ids.add(channel_id)
                write_element(out, elem)
                channel_count += 1
                elem.clear()
            elif elem.tag == "programme":
                channel_id = elem.get("channel")
                if channel_id:
                    programme_channel_ids.add(channel_id)
                write_element(out, elem)
                programme_count += 1
                elem.clear()
    return channel_ids, channel_count, programme_count, programme_channel_ids


def append_secondary(path, out, primary_ids, primary_programme_ids):
    secondary_ids = set()
    channel_count = 0
    programme_count = 0
    skipped_channels = 0
    skipped_programmes = 0
    with cleaned_stream(path) as fh:
        for event, elem in ET.iterparse(fh, events=("end",)):
            if elem.tag == "channel":
                channel_id = elem.get("id")
                if channel_id and channel_id not in secondary_ids:
                    secondary_ids.add(channel_id)
                    if channel_id not in primary_ids:
                        write_element(out, elem)
                        channel_count += 1
                    else:
                        skipped_channels += 1
                else:
                    skipped_channels += 1
                elem.clear()
            elif elem.tag == "programme":
                channel_id = elem.get("channel")
                if channel_id in secondary_ids and (
                    channel_id not in primary_ids
                    or channel_id not in primary_programme_ids
                ):
                    write_element(out, elem)
                    programme_count += 1
                else:
                    skipped_programmes += 1
                elem.clear()
    return channel_count, programme_count, skipped_channels, skipped_programmes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("primary")
    ap.add_argument("secondary")
    ap.add_argument("output", help="Output XMLTV file; .gz is supported")
    args = ap.parse_args()

    attrs = root_attributes(args.primary)
    attr_text = "".join(f" {key}={quoteattr(value)}" for key, value in attrs.items())
    output_opener = gzip.open if args.output.endswith(".gz") else open
    with output_opener(args.output, "wt", encoding="utf-8", newline="\n") as out:
        out.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        out.write(f"<tv{attr_text}>\n")
        primary_ids, p_channels, p_programmes, primary_programme_ids = scan_primary(
            args.primary, out
        )
        s_channels, s_programmes, skipped_channels, skipped_programmes = append_secondary(
            args.secondary, out, primary_ids, primary_programme_ids
        )
        out.write("</tv>\n")

    print(f"Primary channels: {p_channels}")
    print(f"Primary programmes: {p_programmes}")
    print(f"Secondary channels added: {s_channels}")
    print(f"Secondary programmes added: {s_programmes}")
    print(f"Secondary duplicate/unused channels skipped: {skipped_channels}")
    print(f"Secondary programmes skipped (primary already has data or no secondary channel): {skipped_programmes}")
    print(f"Merged channel IDs: {len(primary_ids) + s_channels}")


if __name__ == "__main__":
    main()
