"""ColPic codec tests.

The encoder must produce exactly what OrcaSlicer's own C++ encoder (ColPic_EncodeStr in
src/libslic3r/GCode/Thumbnails.cpp, v2.5.0) produces for the same pixels. The expected values below
are SHA-256 hashes of that encoder's output, recorded with a harness compiled from the OrcaSlicer
source. Pass the path of such a harness as the second argument to compare against it directly:

    python tests/test_codec.py [plugin.py] [path/to/colpic_ref]
"""
import hashlib
import os
import random
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import orca_stub

PLUGIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "elegoo_neptune_thumbnail_overlay_any.py")
REF = sys.argv[2] if len(sys.argv) > 2 else None
P = orca_stub.load_plugin(PLUGIN)

GOLDEN = {
    "flat 160": "b7facec071ba7dac763dec8dafdb0e8fdc6acd14399782fbb5922672046aafc9",
    "4x4 one colour": "24ba675469a36b61a08c08e2e84ad36189690132d27011c7c4b735a6a6c9b7d7",
    "2 colours stripes": "6db67fd2e65f46aa83867c8f2f809ebf26a70bbaeda631c0dba662007f108a18",
    "long runs >255": "efb1285c373b81d8017f4ec9053c3c3631ceba0f3f0381e67fd813de1d79d380",
    "run exactly 255/256/510": "d13663085c9d575f97c28ee6b0ba7340bbe3b2ef55647be36cddfc2b9d5892b8",
    "runs 1..9": "0d5a05e73f530f6f0555b61dc7ffff6d5dcfb668c0ceb47898293f2283ecf2f0",
    "random 2 colours 200x200": "b95ca9ab8260881f44c2146ceb8fd7c928af1d444b63af0803244de7eb0e0e8e",
    "random 31 colours 200x200": "f7a56d0b7da2fd2fef8146ebae77cde60d2f9f12faa0c4f8fb87770bfd8ff66b",
    "random 32 colours 200x200": "349773017022478d29d5991ec0f5f7f4f6843083c5712b9c63856428b2c56fe5",
    "random 33 colours 200x200": "4fc6251e00e483749adb7b218828a97f19f22b8ff5b478b50d8e1df0c463c258",
    "random 64 colours 200x200": "6b89f3ba35f5411a130b2ef632d98f5ba38176eed54c138b8333883db5bd5746",
    "random 65 colours 200x200": "a69744b0da3b822d3ee6915209ebbc4b88cd9d78e812c6cd00b3ab322e4ba59e",
    "random 500 colours 200x200": "6c891684e3b3c21424121e8682d6115f1277d10d2747ba83ad3b8e163b4df796",
    "random 1023 colours 200x200": "982e2326f996a0986df410a4f1241fb6920fdaa8ec54ffaafa68b64f2f020732",
    "random 1024 colours 200x200": "f5c05c677acb3f6aeceb716e5de5c2a3726563731a66167fb09b076bc1636730",
    "random runs 320x320": "eb2ee6f908c5589619c819e7e6ea64085bf82e88069320b97ab7e9cfdf1bbb45",
    "1025 colours": "9bf62f423b7f4dbf67233fc7a6e0ca9ac54b22572205f0635feec903b5000cd5",
    "1025 colours (quantized)": "e857fc62b1966224e3bc24c73e49c589d55a7c093cb58347f77249bfa18bf856",
    "noise 65k colours": "508a5f9b8b7aacd641d105cdf63fbe309a474c1c2a4667cc9c74a79f0522cc86",
    "noise 65k colours (quantized)": "a4f36bfdd2924d56d6567a4aac94551e514a974ea540bdb03ec3b22ef178ef65",
    "gradient 3000 colours": "eda40df7f8a7fabe2ab77ef2e68b9ff5837f50978d09fe84375082b199d2d3f8",
    "gradient 3000 colours (quantized)": "6785e82b4c3020943692dc223661223f58bc3ca866953eaf541a5cd85c21e80f",
    "non-square 37x53": "bd12252b06c831cc27bfca64f171e858083619f95afebb9602dce85600d127f0",
    "tie counts": "4d45aa09f2e50bdb430fb857109042ef2cd96438c2c784480bd9309291f535cf",
}


def ref_encode(pix, w, h):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "in.raw")
        with open(path, "wb") as f:
            f.write(struct.pack("<%dH" % len(pix), *pix))
        return subprocess.run([REF, str(w), str(h), path], capture_output=True, check=True).stdout


def images():
    rnd = random.Random(1234)
    yield "flat 160", 160, 160, [0x3193] * (160 * 160)
    yield "4x4 one colour", 4, 4, [0xFFFF] * 16
    yield "2 colours stripes", 64, 48, [(0x0000 if (i // 7) % 2 else 0xF800) for i in range(64 * 48)]
    yield "long runs >255", 320, 320, [0x1234 if i < 70000 else 0x4321 for i in range(320 * 320)]
    yield "run exactly 255/256/510", 511 + 256, 1, [1] * 255 + [2] * 256 + [3] * 256
    yield "runs 1..9", 45, 1, sum(([k] * k for k in range(1, 10)), [])
    for ncol in (2, 31, 32, 33, 64, 65, 500, 1023, 1024):
        pal = rnd.sample(range(65536), ncol)
        yield "random %d colours 200x200" % ncol, 200, 200, [rnd.choice(pal) for _ in range(40000)]
    pal = rnd.sample(range(65536), 300)
    px = []
    while len(px) < 320 * 320:
        px += [rnd.choice(pal)] * rnd.choice((1, 1, 2, 3, 6, 7, 8, 30, 254, 255, 256, 400))
    yield "random runs 320x320", 320, 320, px[:320 * 320]
    # more than 1024 colours: the reference maps colours past its list to palette entry 0
    yield "1025 colours", 41, 25, list(range(1025))
    yield "noise 65k colours", 160, 160, [rnd.randrange(65536) for _ in range(25600)]
    yield "gradient 3000 colours", 320, 320, [((x * 31 // 319) << 11) | ((y * 63 // 319) << 5) | ((x + y) * 31 // 638)
                                              for y in range(320) for x in range(320)]
    yield "non-square 37x53", 37, 53, [rnd.randrange(40) for _ in range(37 * 53)]
    yield "tie counts", 8, 1, [5, 6, 7, 8, 8, 7, 6, 5]


def expected(name, pix, w, h):
    if REF:
        return hashlib.sha256(ref_encode(pix, w, h)).hexdigest()
    return GOLDEN[name]


def main(record=False):
    ok = True
    recorded = {}
    for name, w, h, pix in images():
        mine = P.colpic_encode(pix, w, h)
        digest = hashlib.sha256(mine).hexdigest()
        if record:
            recorded[name] = hashlib.sha256(ref_encode(pix, w, h)).hexdigest()
        same = digest == (recorded[name] if record else expected(name, pix, w, h))
        dw, dh, back = P.colpic_decode(mine)
        distinct = len(set(pix))
        if distinct <= 1024:
            dec_ok = (dw, dh) == (w, h) and back == pix
        else:
            q = P.quantize_565(pix)
            enc_q = P.colpic_encode(q, w, h)
            qname = name + " (quantized)"
            if record:
                recorded[qname] = hashlib.sha256(ref_encode(q, w, h)).hexdigest()
            q_same = hashlib.sha256(enc_q).hexdigest() == (recorded[qname] if record else expected(qname, q, w, h))
            dec_ok = (dw, dh) == (w, h) and len(back) == w * h and len(set(q)) <= 1024 and P.colpic_decode(enc_q)[2] == q and q_same
        ok &= same and dec_ok
        print("%-28s %4dx%-4d colours=%-6d matches OrcaSlicer: %-5s decode: %-5s len=%d" % (name, w, h, distinct, same, dec_ok, len(mine)))

    for bad in (b"", b"abc", b"0000", b"!!!!", b"0" * 44, P.colpic_encode([1, 2, 3, 4], 2, 2)[:-4], b"\xff\xfe\x00\x01"):
        try:
            P.colpic_decode(bad)
            print("accepted malformed input", bad[:20])
            ok = False
        except ValueError:
            pass
    if record:
        for k, v in recorded.items():
            print('    "%s": "%s",' % (k, v))
    print("ALL CODEC TESTS PASSED" if ok else "CODEC TEST FAILURE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(record=os.environ.get("RECORD_GOLDEN") == "1"))
