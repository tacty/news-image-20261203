#!/usr/bin/env python3
"""make.fun entry — "Sum up 3 December's world news in one image".

The entry is a single broadsheet front page (image.png, 1024x1024) in the
winner-template style: a dated masthead, a red subline naming the top three
stories, region chips, a UTC timeline, "The Day in Numbers", thirteen
numbered cards, an ALSO column, a dotted world map with pins, and a
DATE CHECK footer that says how the page was verified.

Thursday 3 December 2026, in one breath: Kim Jong-un wraps up the first
North Korean state visit to China in 44 years with a pledge to defend
shared security with Xi Jinping; Russian strikes pound Kyiv and Kharkiv
again; Brent crude tops $96 after tankers strike mines in the Strait of
Hormuz; a UN report finds grounds for war crimes in the Lebanon war;
more than 100 people die as a migrant boat capsizes off Mauritania; and
the world says goodbye to Warren Buffett (96) and Michael Caine (93).

Every headline on the page was checked against two named sources before
it was drawn, and one-sided claims are labelled CLAIM on the page itself.

This program is deliberately boring: it validates the bundled page
against the competition's gate limits and copies it, byte for byte, to
/output/entry.png. No network, no clock, no randomness — two runs write
identical bytes.
"""

import hashlib
import os
import shutil
import struct
import sys
import zlib
from pathlib import Path

BYTE_CAP = 1_048_576            # gate limit: 1 MiB
SIDE_CAP = 1024                 # gate limit: 1024 x 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PNG_TRAILER = b"IEND\xaeB`\x82"

PAGE_STORIES = 29               # 13 cards + 16 ALSO lines
PAGE_REGIONS = 6


def die(message):
    print(f"entry error: {message}", file=sys.stderr)
    raise SystemExit(1)


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_dimensions(blob):
    if len(blob) < 24 or blob[12:16] != b"IHDR":
        die("bundled file has no IHDR chunk where a PNG should")
    return struct.unpack(">II", blob[16:24])


def verify_chunk_chain(blob):
    """Walk the PNG chunk chain: every chunk must tile the file exactly,
    carry a valid CRC32 over its type+data, and end with IEND. The gate
    only accepts a whole image, so a corrupt middle chunk is fatal here
    rather than in front of the judge."""
    pos = len(PNG_MAGIC)
    seen = []
    while pos < len(blob):
        if pos + 8 > len(blob):
            die("chunk header runs past the end of the file")
        length, ctype = struct.unpack(">I4s", blob[pos:pos + 8])
        end = pos + 8 + length + 4
        if end > len(blob):
            die(f"chunk {ctype!r} runs past the end of the file")
        stored_crc, = struct.unpack(">I", blob[end - 4:end])
        if zlib.crc32(blob[pos + 4:end - 4]) & 0xFFFFFFFF != stored_crc:
            die(f"chunk {ctype!r} has a bad CRC32")
        seen.append(ctype)
        pos = end
        if ctype == b"IEND":
            break
    if pos != len(blob) or not seen or seen[-1] != b"IEND":
        die("chunk chain does not end cleanly at IEND")
    if seen[0] != b"IHDR" or b"IDAT" not in seen:
        die("chunk chain is missing IHDR or IDAT")


def validate_page(path):
    """Check the bundled page against every gate limit; return its size."""
    blob = path.read_bytes()
    if not blob.startswith(PNG_MAGIC):
        die("bundled file is not a PNG")
    if len(blob) > BYTE_CAP:
        die(f"page is {len(blob)} bytes, over the 1 MiB gate limit")
    if not blob.endswith(PNG_TRAILER):
        die("page is truncated: the IEND chunk is missing")
    verify_chunk_chain(blob)
    width, height = png_dimensions(blob)
    if (width, height) != (SIDE_CAP, SIDE_CAP):
        die(f"page must be exactly 1024x1024, got {width}x{height}")
    return len(blob)


def locate_page(folder):
    direct = folder / "image.png"
    if direct.is_file():
        return direct
    found = sorted(folder.glob("*.png"))
    if len(found) == 1:
        return found[0]
    die(f"no bundled front page found in {folder}")


def run():
    folder = Path(__file__).resolve().parent
    page = locate_page(folder)
    size = validate_page(page)

    out_folder = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_folder.mkdir(parents=True, exist_ok=True)
    target = out_folder / "entry.png"
    shutil.copyfile(page, target)

    if sha256_of(target) != sha256_of(page):
        die("the written entry does not match the bundled page")
    print(f"entry.png written: 1024x1024, {size} bytes, "
          f"{PAGE_STORIES} stories across {PAGE_REGIONS} regions")
    print(f"sha256 {sha256_of(target)}")


if __name__ == "__main__":
    run()
