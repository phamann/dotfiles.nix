#!/usr/bin/env python3
"""Make a copy of a display's ICC profile that renders shadows lighter.

The theme is calibrated on the MacBook's nano-texture XDR panel, whose matte
coating diffuses ambient light and so raises the apparent luminance of
near-black pixels. On a glossy external panel the identical signal reads
darker -- most visibly in the background, which lives deep in the shadows.

Nothing is misconfigured when that happens: macOS sends both displays the same
colour-managed signal. The fix belongs in the display profile because macOS
assigns profiles per display and remembers the assignment, so docking "just
works", every app is covered, and the laptop is untouched.

The mechanism is counterintuitive. A display profile *describes* the display:
device value v -> luminance f(v). To show luminance L, macOS sends f-inverse(L).
So to make the picture LIGHTER you must claim the display is DARKER than it
is -- steepen the curve, and macOS compensates by driving the panel harder.
Applying L**k for k > 1 does exactly that, and because 0**k == 0 and 1**k == 1,
black and white stay pinned; only the middle and shadows move.

Usage:
    lift-display-profile.py <source.icc> [--gamma 2.3 2.4 2.5] [--out DIR]
    lift-display-profile.py --list

Source profiles live in /Library/ColorSync/Profiles/Displays/. Output defaults
to ~/Library/ColorSync/Profiles/, where macOS picks them up for selection under
System Settings > Displays > Colour Profile. Nothing is overwritten; revert by
re-selecting the original profile.

Pair with swatch.py: view the strip on the laptop, note swatch A, then on the
external display try profiles until A looks the same.
"""

from __future__ import annotations

import argparse
import glob
import os
import struct
import sys
from pathlib import Path

DISPLAYS = Path("/Library/ColorSync/Profiles/Displays")
DEFAULT_OUT = Path.home() / "Library" / "ColorSync" / "Profiles"
# The curve these profiles ship with is essentially sRGB, ~2.2.
ASSUMED_BASE_GAMMA = 2.2


def read_tags(data: bytes) -> list[list]:
    count = struct.unpack(">I", data[128:132])[0]
    out = []
    for i in range(count):
        sig, off, size = struct.unpack(">4sII", data[132 + i * 12 : 144 + i * 12])
        out.append([sig.decode("latin1"), off, size])
    return out


def curv(values: list[int]) -> bytes:
    return b"curv" + b"\0" * 4 + struct.pack(">I", len(values)) + struct.pack(f">{len(values)}H", *values)


def desc_tag(name: str) -> bytes:
    ascii_name = name.encode("ascii", "replace") + b"\0"
    return (
        b"desc" + b"\0" * 4 + struct.pack(">I", len(ascii_name)) + ascii_name
        + b"\0" * 4 + b"\0" * 4 + b"\0" * 2 + b"\0" + b"\0" * 67
    )


def mluc_tag(name: str) -> bytes:
    text = name.encode("utf-16-be")
    return (
        b"mluc" + b"\0" * 4 + struct.pack(">II", 1, 12)
        + b"en" + b"US" + struct.pack(">II", len(text), 28) + text
    )


def lift(data: bytes, k: float, label: str) -> tuple[bytes, tuple[int, ...]]:
    """Rebuild the profile with its TRC steepened by L**k and renamed to `label`."""
    entries = read_tags(data)
    by_sig = {s: (o, z) for s, o, z in entries}
    trc_off, _ = by_sig["rTRC"]
    original = struct.unpack(">1024H", data[trc_off + 12 : trc_off + 12 + 2048])
    lifted = tuple(min(65535, max(0, round(65535 * (v / 65535.0) ** k))) for v in original)

    replacements = {"rTRC": curv(list(lifted)), "desc": desc_tag(label), "dscm": mluc_tag(label)}

    def identity(sig: str, off: int, size: int):
        # rTRC/gTRC/bTRC share one curve in these profiles, as do aarg/aabg/aagg.
        if sig.endswith("TRC"):
            return "TRC"
        return sig if sig in replacements else (off, size)

    body, offsets, sizes = bytearray(), {}, {}
    base = 128 + 4 + len(entries) * 12
    base += (-base) % 4
    for sig, off, size in entries:
        ident = identity(sig, off, size)
        if ident in offsets:
            continue
        blob = replacements.get(sig) or data[off : off + size]
        body += b"\0" * ((-len(body)) % 4)
        offsets[ident] = base + len(body)
        sizes[ident] = len(blob)
        body += blob

    table = bytearray(struct.pack(">I", len(entries)))
    for sig, off, size in entries:
        ident = identity(sig, off, size)
        table += struct.pack(">4sII", sig.encode("latin1"), offsets[ident], sizes[ident])

    out = bytearray(data[:128]) + table + b"\0" * ((-(128 + len(table))) % 4) + body
    struct.pack_into(">I", out, 0, len(out))
    for field in (84, 88, 92, 96):  # zero the profile ID; macOS accepts this
        struct.pack_into(">I", out, field, 0)
    return bytes(out), lifted


def device_value(encoded: float, table: tuple[int, ...]) -> float:
    """What macOS ends up driving the panel with, for an sRGB-encoded channel."""
    linear = encoded / 12.92 if encoded <= 0.04045 else ((encoded + 0.055) / 1.055) ** 2.4
    low, high = 0.0, 1.0
    for _ in range(40):
        mid = (low + high) / 2
        i = mid * (len(table) - 1)
        a, b = int(i), min(int(i) + 1, len(table) - 1)
        value = (table[a] + (table[b] - table[a]) * (i - a)) / 65535.0
        low, high = (mid, high) if value < linear else (low, mid)
    return (low + high) / 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", nargs="?", type=Path, help="display .icc to base the copies on")
    parser.add_argument("--gamma", nargs="+", type=float, default=[2.3, 2.4, 2.5],
                        help="target effective gammas (default: 2.3 2.4 2.5)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sample", default="#20242b",
                        help="colour to report, normally the theme background")
    parser.add_argument("--list", action="store_true", help="list available display profiles")
    args = parser.parse_args()

    if args.list or args.source is None:
        print("Display profiles on this machine:\n")
        for path in sorted(glob.glob(str(DISPLAYS / "*.icc"))):
            print(f"  {path}")
        print("\nProfiles for the same display are usually colour-identical; verify with")
        print("review.py-style hashing before assuming which one is live.")
        return 0 if args.list else 1

    if not args.source.exists():
        raise SystemExit(f"no such profile: {args.source}")
    data = args.source.read_bytes()
    args.out.mkdir(parents=True, exist_ok=True)

    stem = args.source.stem.split("-")[0].strip()
    sample = tuple(int(args.source and args.sample.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4))

    entries = {s: (o, z) for s, o, z in read_tags(data)}
    trc_off, _ = entries["rTRC"]
    original = struct.unpack(">1024H", data[trc_off + 12 : trc_off + 12 + 2048])

    print(f"\n  source: {args.source.name}")
    print(f"  {args.sample} is currently driven as "
          "#%02x%02x%02x\n" % tuple(round(device_value(c, original) * 255) for c in sample))
    print(f"  {'profile':<30}{'gamma':>7}   sample driven as")
    for gamma in args.gamma:
        k = gamma / ASSUMED_BASE_GAMMA
        label = f"{stem} lifted {gamma:g}"
        blob, table = lift(data, k, label)
        dest = args.out / (label.replace(" ", "-") + ".icc")
        dest.write_bytes(blob)
        driven = "#%02x%02x%02x" % tuple(round(device_value(c, table) * 255) for c in sample)
        print(f"  {label:<30}{gamma:>7.2f}   {driven}   -> {dest.name}")
    print("\n  White stays #ffffff in all of them; only the dark end moves.")
    print("  Select under System Settings > Displays > Colour Profile.")
    print(f"  Remove with: rm {args.out}/*-lifted-*.icc\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
