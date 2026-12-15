"""Build the uploadable single-file plugin.

    python tools/build_plugin.py [output.py]

Reads src/plugin_src.py and src/atlas.b64, writes elegoo_neptune_thumbnail_overlay_any.py in the
repository root. The output is pure ASCII with LF line ends, so the same sources always give the
same bytes.
"""
import os
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    src = open(os.path.join(ROOT, "src", "plugin_src.py"), encoding="ascii", newline="").read().replace("\r\n", "\n")
    b64 = open(os.path.join(ROOT, "src", "atlas.b64"), encoding="ascii").read().strip()
    block = "\n".join('    "%s"' % line for line in textwrap.wrap(b64, 96))
    if src.count('    "__ATLAS__"') != 1:
        raise SystemExit("src/plugin_src.py must contain the __ATLAS__ placeholder exactly once")
    out = src.replace('    "__ATLAS__"', block)
    out.encode("ascii")
    dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "elegoo_neptune_thumbnail_overlay_any.py")
    with open(dst, "w", encoding="ascii", newline="\n") as f:
        f.write(out)
    print("wrote %s (%d bytes)" % (dst, len(out)))


if __name__ == "__main__":
    main()
