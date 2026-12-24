"""Colour schemes: what each of the NES's 64 colours becomes on the Game Boy Color. NES is the plain translation; DX and
ORACLE are made by eye after the look of the handheld games of around 2000, GREEN and GRAY after the first Game Boy.

Under an open sky, black in the ground and in walls becomes a dark tone of their own colour in DX and ORACLE
(pause_colours). On the map of the world every kind of square can have colours of its own, because there are eight palettes and not four."""
import colorsys
from nescolors import rgb555, words

NAMES = ["ORACLE", "DX", "NES", "GREEN", "GRAY"]                                 # as in options.py; the first two have a map of their own
W, K = (31, 31, 31), (0, 0, 0)
BRIGHT = {0x00: (13, 13, 16), 0x10: (22, 22, 24), 0x30: W, 0x20: W, 0x0F: K, 0x01: (3, 4, 20), 0x11: (3, 12, 28), 0x21: (12, 22, 31), 0x31: (22, 28, 31),
          0x02: (5, 4, 22), 0x12: (7, 13, 29), 0x22: (15, 24, 31), 0x32: (24, 28, 31), 0x03: (8, 4, 18), 0x23: (20, 13, 27), 0x13: (15, 7, 26), 0x06: (14, 4, 3), 0x16: (25, 7, 5), 0x26: (30, 18, 12),
          0x36: (31, 23, 16), 0x07: (10, 4, 1), 0x17: (22, 11, 3), 0x27: (31, 19, 5), 0x37: (31, 25, 17), 0x08: (10, 7, 0), 0x18: (18, 13, 4), 0x28: (31, 27, 13), 0x38: (31, 30, 19),
          0x09: (2, 11, 3), 0x19: (4, 19, 4), 0x29: (18, 28, 6), 0x39: (26, 31, 16), 0x0A: (1, 11, 2), 0x1A: (4, 20, 6), 0x2A: (5, 23, 4), 0x3A: (20, 31, 18), 0x0B: (0, 11, 4), 0x1B: (2, 19, 9), 0x2B: (9, 28, 14),
          0x0C: (1, 8, 14), 0x1C: (2, 16, 21), 0x2C: (9, 24, 30), 0x3C: (22, 30, 31)}
FIGURES = {0x07: (3, 1, 1), 0x37: (31, 23, 15), 0x2A: (4, 22, 3), 0x27: (31, 20, 7), 0x16: (30, 4, 3), 0x06: (13, 1, 1), 0x02: (2, 2, 15), 0x0C: (1, 5, 13)}      # sprites: darker outlines
# squares of the map: 0 grass, 1 road and bridge, 2 places, 3 desert; of their own: 4 woods and swamp, 5 mountains, 6 water
MAP = {"DX": [((8, 21, 4), W, (21, 30, 9), (13, 26, 5)), ((9, 5, 1), W, (31, 28, 16), (23, 12, 4)), (K, W, (31, 28, 16), (16, 16, 18)), ((24, 15, 6), (31, 31, 24), (31, 26, 15), (12, 22, 31)),
              ((1, 9, 3), W, (15, 27, 7), (4, 19, 5)), ((9, 4, 1), W, (29, 21, 11), (21, 12, 5)), ((4, 12, 29), (27, 31, 31), (31, 26, 15), (11, 21, 31))],
       "ORACLE": [((4, 15, 4), W, (13, 25, 5), (8, 20, 4)), ((8, 3, 2), W, (30, 23, 12), (20, 9, 4)), (K, W, (30, 23, 12), (13, 13, 16)), ((22, 12, 5), (31, 30, 20), (31, 23, 11), (6, 15, 30)),
                  ((0, 6, 5), W, (10, 22, 5), (2, 14, 6)), ((7, 2, 3), (31, 29, 23), (26, 16, 9), (17, 8, 5)), ((2, 7, 23), (21, 29, 31), (31, 23, 11), (6, 15, 30))]}
KINDS = {6: 4, 7: 4, 11: 5, 14: 5, 12: 6, 13: 6, 1: 2}                       # kind of square on the map: its palette
USUAL = bytes.fromhex("0F3029190F3028170F3028000F303621")                      # the map's palettes, when nothing flashes


def deep(c):
    """DX to ORACLE: stronger, darker colours with cooler shadows."""
    h, l, s = colorsys.rgb_to_hls(*(v / 31 for v in c)); l = l ** 1.22 if l < 0.98 else l
    r, g, b = colorsys.hls_to_rgb(h, l, min(0.92, s * 1.08)); return tuple(max(0, min(31, round(v * 31 + e))) for v, e in zip((r, g, b), (0, 0, 1 if 0.05 < l < 0.4 else 0)))


def shade(c, stops):
    r, g, b = rgb555(c); y = (0.3 * r + 0.59 * g + 0.11 * b) / 31 * (len(stops) - 1); n = min(int(y), len(stops) - 2); f = y - n
    return tuple(round(p + (q - p) * f) for p, q in zip(stops[n], stops[n + 1]))


def colour(scheme, c, figure):
    if scheme == "NES": return rgb555(c)
    if scheme == "GREEN": return shade(c, [(1, 5, 2), (5, 11, 5), (15, 20, 3), (23, 28, 9)])
    if scheme == "GRAY": return shade(c, [K, W])
    v = figure and FIGURES.get(c) or BRIGHT.get(c) or rgb555(c)
    return deep(v) if scheme == "ORACLE" and v not in (K, W) else v


pack = lambda cs: b"".join((r | g << 5 | b << 10).to_bytes(2, "little") for r, g, b in cs)


def tables():
    """256 bytes a scheme: backgrounds, then sprites; and 64 bytes a scheme for the map, zeros where it has none."""
    lists = b"".join(pack(colour(s, c, f) for c in range(64)) for s in NAMES for f in (False, True))
    return lists, b"".join(pack(sum(map(list, MAP[s]), [])).ljust(64, b"\0") if s in MAP else bytes(64) for s in NAMES)


def squares(prg):
    """[(tile, attribute)] for the tiles of the map with a palette of their own; found by the code that draws a square."""
    for a in range(0x8000, 0xBFF0):
        i, j = prg.ins(0, a), prg.ins(0, a + 3)
        if i and j and i[:2] == ("LDA", "abx") and j[:3] == ("STA", "aby", 0x305) and [prg.ins(0, a + n)[0] for n in (6, 7, 8, 9)] == ["INY", "INX", "INX", "DEC"]:
            t = {}
            for kind, pal in KINDS.items():
                for n in range(4): t[prg.byte(0, i[2] + kind * 4 + n)] = pal | 8
            return sorted(t.items())
    raise ValueError("the tiles of the map were not found")
