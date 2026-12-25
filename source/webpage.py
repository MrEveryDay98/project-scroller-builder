"""What the page (page/page.html) asks of the builder: is this the game, get it ready with the Redux patch, and make the ROM.

The page runs these files in the browser, see tools/make_page.py. The patch is not in this project: the page gets it from the
place where its authors publish it, or the player adds it. Everything that is said to the player comes from here in plain words."""
import hashlib, io, os, zipfile, zlib
from options import OPTIONS

GAME = "11333adb723a5975e0ecca3aee8f4747aa8d2d26"                       # SHA-1 of the US version, without the file header
HEADER = bytes.fromhex("4e45531a081012000000000000000000")
BPS = "Zelda2_Redux.bps"
EXTRA = sorted({f + ".ips" for _, _, others, _ in OPTIONS for _, files in others for f in files if isinstance(f, str)})
COMMIT = "18c3e21fb62fb7085adf045b266e9195edfe0bf1"
PLACES = (f"https://raw.githubusercontent.com/ShadowOne333/Zelda2-Redux/{COMMIT}/patches/",
          f"https://cdn.jsdelivr.net/gh/ShadowOne333/Zelda2-Redux@{COMMIT}/patches/")            # the same files, for when GitHub refuses
WHOLE = f"https://github.com/ShadowOne333/Zelda2-Redux/archive/{COMMIT}.zip"                    # for the player to add
DIGEST = "6b50e1b0b8a2ab3785f69324f74b3026521062f1d79067af079bffc83c221285"                                                     # SHA-256 of all the patch files, in the order of wanted()
FOLDER = "/patches"


def wanted():
    """[(name, addresses)] of the patch files."""
    from urllib.parse import quote
    return [(n, [p + quote(("" if n == BPS else "optional/") + n) for p in PLACES]) for n in [BPS] + EXTRA]


def crc(data, end): return int.from_bytes(data[len(data) + end:][:4], "little")


def bps(source, patch):
    """Apply a patch in the BPS format. Only the result is checked: Redux's patch was made from a copy with another file header."""
    if patch[:4] != b"BPS1" or zlib.crc32(patch[:-4]) != crc(patch, -4): raise ValueError("The Redux patch is damaged. Try again.")
    at = 4

    def number():
        nonlocal at
        v, shift = 0, 1
        while True:
            x = patch[at]; at += 1; v += (x & 0x7F) * shift
            if x & 0x80: return v
            shift <<= 7; v += shift
    number(); size = number(); skip = number(); at += skip; out = bytearray(); s = t = 0
    while at < len(patch) - 12:
        n = number(); kind, n = n & 3, (n >> 2) + 1
        if kind == 0: out += source[len(out):len(out) + n]
        elif kind == 1: out += patch[at:at + n]; at += n
        else:
            d = number(); d = -(d >> 1) if d & 1 else d >> 1
            if kind == 2: s += d; out += source[s:s + n]; s += n
            else:
                t += d
                for _ in range(n): out.append(out[t]); t += 1
    if len(out) != size or zlib.crc32(out) != crc(patch, -8): raise ValueError("The Redux patch is damaged. Try again.")
    return bytes(out)


def no(name, error): return dict(name=name, kind="", data=b"", note="", error=error)


def identify(data, name):
    """[{name, kind, data, note, error}] for a file: the ROM, a patch file, or a zip with them. kind: game or patch."""
    base = os.path.basename(name)
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                inside = [i for i in z.infolist() if i.file_size <= 1 << 20 and (i.filename.lower().endswith(".nes") or os.path.basename(i.filename) in (BPS, *EXTRA))]
                found = [one for i in inside for one in identify(z.read(i), i.filename)]
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError):      # broken, or has a password
            return [no(name, "This zip can't be opened. Unzip it yourself and add the ROM.")]
        return found or [no(name, "There is no NES ROM in this zip.")]
    if base == BPS or base in EXTRA: return [dict(name=base, kind="patch", data=data, note="", error="")]
    body = data[16:] if data[:4] == b"NES\x1a" else data
    if hashlib.sha1(body).hexdigest() == GAME: return [dict(name=base, kind="game", data=HEADER + body, note="US version", error="")]
    if data[:4] == b"NES\x1a": return [no(base, "This isn't an unmodified US copy of Zelda II. Don't apply any patch yourself: the page does that.")]
    if data[0x104:0x108] == b"\xCE\xED\x66\x66": return [no(base, "This is a Game Boy ROM. Add your NES copy of Zelda II.")]
    return [no(base, "This isn't an NES ROM.")]


def patches():
    """Whether all the patch files are here, and are the ones this was made for."""
    whole = hashlib.sha256()
    for n in [BPS] + EXTRA:
        p = os.path.join(FOLDER, n)
        if not os.path.exists(p): return False
        whole.update(hashlib.sha256(open(p, "rb").read()).digest())
    return whole.hexdigest() == DIGEST


def make(game, tell=None):
    """The Game Boy Color ROM. tell(how far, from 0 to 1; what is being done)"""
    from link import build
    if not patches(): raise ValueError("The Redux patch isn't the version this page was made for. Reload the page and try again.")
    return build(bps(game, open(os.path.join(FOLDER, BPS), "rb").read()), FOLDER, tell)[0]
