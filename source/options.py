"""Redux's optional patches as options in the game.

The builder applies every patch to the program on its own and finds the code of each result. A block that differs is
translated in every version, and a choice made while the game runs comes before it. Tables, data read through pointers
and graphics are chosen in the same way. The patches come from the user's copy of Redux; this file only names them. A change
made here is (place in the file, what is there, what to put there) in place of a patch's name."""
import os
from collections import defaultdict
from itertools import product
from compiler import Block, blocks, label
from discover import find, Prg

# (name in the menu, first setting, [(setting, patch files)], tables): tables = its data is only read as fixed tables.
# Where two options change the same code, the one that comes first here wins.
OPTIONS = [
    ("AUTO FAIRY", "OFF", [("ON", ["Auto Fairy"])], 0),
    ("FAST RUN", "OFF", [("ON", ["Run"])], 1),
    ("SWORD REACH", "NORMAL", [("LONG", ["Longer Sword Reach"])], 1),
    ("ELEVATORS", "NORMAL", [("FAST", ["Faster Elevators"])], 1),
    ("KEY DOORS", "FAIRY", [("KEY", ["Fairy Doesnt Go Through Doors"])], 0),
    ("GAME OVER", "PALACE", [("SCREEN", ["Restart Same Screen At Game Over"]), ("LAND", ["Same Continent Restart"]),
                             ("OLD", ["Original Restart At Game Over (No restart at palace)"])], 1),
    ("EXP AT END", "LOST", [("KEPT", ["Keep Exp At Game Over"])], 0),
    ("EXP SYSTEM", "REDUX", [("NEW", ["New Exp"])], 0),
    ("CRYSTAL EXP", "NORMAL", [("STATIC", ["Static Exp At Palace Crystal"])], 0),
    ("EXP NEEDED", "REDUX", [("FDS", ["FDS Exp Requirements"])], 1),
    ("SPELL COST", "REDUX", [("OLD", ["Original Spell Magic Consumption"])], 1),
    ("ENEMIES", "REDUX", [("OLD", ["Original Enemy Attributes"])], 0),
    ("ENEMY DROPS", "REDUX", [("OLD", ["Original Enemy Drops"])], 0),
    ("SPAWNS", "NORMAL", [("FEWER", ["Reduce Lag"])], 0),
    ("LINK DOLLS", "REDUX", [("OLD", ["Original Link Dolls"])], 0),
    ("RED TUNIC", "LEVEL 5", [("LEVEL 7", ["Tunic Change at Lvl 7"])], 0),
    ("KINGS TOMB", "REDUX", [("FDS", ["FDS King's Tomb"])], 0),
    ("SECRET", "OFF", [("ON", ["Secret"])], 0),
    ("BATTLE SONG", "REDUX", [("FDS", ["Only FDS Battle Theme"]), ("NES", ["Only NES Battle Theme"]), ("RANDOM", ["Random Battle Theme"])], 0),
    ("TEXT SOUND", "REDUX", [("OTHER", ["Change Text Sound"]), ("OFF", ["Remove Text Sound"])], 0),
    ("ITEM SOUND", "REDUX", [("OTHER", ["Change Minor Item SFX"])], 0),
    ("LOW LIFE", "BEEP", [("SILENT", ["Remove Low Health Beep"])], 0),
    ("TITLE", "REDUX", [("OLD", ["Original Title Screen (Sword + Palette)"]), ("SWORD", ["Original Title Screen Sword"]),
                        ("COLORS", ["Original Title Screen Palette"]), ("REWORK", ["Reworked Title Screen"])], 0),
    ("GRAPHICS", "REDUX", [("NEW", ["New GFX"]), ("NES", ["Original NES GFX"]), ("REVILITY", ["Revility Edition Sprites"])], 0),
    ("COLORS", "ORACLE", [("DX", []), ("NES", []), ("GREEN", []), ("GRAY", [])], 0),                              # schemes.py
    ("DEATH FLASH", "OFF", [("ON", [(0x1C9FA, "07260726", "12162A16")])], 1),      # the colours that go by when Link dies: Redux made them milder, for people whom flashing light harms
]
# These patches put a routine where today's Redux has one of its own: the first stops the game at a pause on the map, the
# second breaks finding a Link doll. (NES bank, first and last address, empty place to put it)
MOVED = {"Auto Fairy": (0, 0xAC10, 0xAC4C, 0xB200), "New Exp": (0, 0xA8D0, 0xA8E4, 0xB280)}
CHOSEN, RAWSEL, CHRSEL = 0xCBA0, 0xCBC0, 0xCBD0                # work memory: the settings; banks to read data and graphics from
PRG, CHR = 0x20000, 0x20000


def ips(data, patch):
    if patch[:5] != b"PATCH": raise ValueError("not an IPS patch")
    out, i = bytearray(data), 5
    while patch[i:i + 3] != b"EOF":
        at, n = int.from_bytes(patch[i:i + 3], "big"), int.from_bytes(patch[i + 3:i + 5], "big"); i += 5
        if n: d = patch[i:i + n]; i += n
        else: d = patch[i + 2:i + 3] * int.from_bytes(patch[i:i + 2], "big"); i += 3
        if at < 16 or at + len(d) > len(out): raise ValueError("the patch writes outside the program and graphics")
        out[at:at + len(d)] = d
    return bytes(out)


def move(nes, rom, bank, start, end, to):
    """Move the routine that a patch put at start, with the jumps to it and inside it, and put back what was there."""
    old, out, at = Prg(rom[16:16 + PRG]), bytearray(rom), lambda b, a: 16 + (7 if a >= 0xC000 else b) * 0x4000 + (a & 0x3FFF)
    if any(v != 0xFF for v in rom[at(bank, to):at(bank, to) + end - start + 1]): raise ValueError("the place for a moved routine is not empty")
    out[at(bank, start):at(bank, end) + 1] = nes[at(bank, start):at(bank, end) + 1]
    out[at(bank, to):at(bank, to) + end - start + 1] = rom[at(bank, start):at(bank, end) + 1]
    a = start
    while a <= end:
        i = old.ins(bank, a)
        if not i: break
        if i[1] == "abs" and start <= i[2] <= end: out[at(bank, a - start + to) + 1:at(bank, a - start + to) + 3] = (i[2] - start + to).to_bytes(2, "little")
        a += i[3]
    calls = [n for n in range(16, 16 + PRG - 2) if out[n] == 0x20 and out[n + 1] | out[n + 2] << 8 == start and rom[n:n + 3] != nes[n:n + 3]]
    if not calls: raise ValueError("nothing calls the moved routine")
    for n in calls: out[n + 1:n + 3] = to.to_bytes(2, "little")
    return bytes(out)


def repair(nes):
    """The boss before the last one leaves the key to its room when it is beaten, but not when Thunder strikes the last blow: Thunder has
    a routine of its own, which lacks the end of the boss's. The player is then shut in for good. This gives Thunder the same end."""
    call, place = 16 + 0x122A, 16 + 0x2F00; end = [0x20, 0x26, 0xE7]                             # what Thunder did: the damage
    checks = ([0xB5, 0xB6, 0xC9, 2], 0xD0), ([0xAD, 0x28, 7], 0xF0), ([0xB4, 0xA1, 0xC0, 0x22], 0xD0)    # beaten, a locked room, this boss
    same = [0xA9, 1, 0x95, 0xB6, 0xA9, 0xFF, 0x99, 0x1D, 0x6E, 0x9D, 4, 5, 0x4A, 0x9D, 0x0E, 4, 0x60]
    left = sum(len(c) + 2 for c, _ in checks) + len(same) - 1
    for c, branch in checks: left -= len(c) + 2; end += c + [branch, left]
    end += same
    if list(nes[call:call + 3]) != [0x20, 0x26, 0xE7] or any(v != 0xFF for v in nes[place:place + len(end)]): raise ValueError("this is not the program that the repair is for")
    out = bytearray(nes); out[call + 1:call + 3] = (0xAF00).to_bytes(2, "little"); out[place:place + len(end)] = bytes(end)
    # those who teach a spell rise four dots while they wave their wand, which looks as if they were not drawn in the right place
    rise = 16 + 3 * 0x4000 + 0x1AD5
    if out[rise:rise + 8] != b"\xC6\x00" * 4: raise ValueError("this is not the program that the repair is for")
    out[rise:rise + 8] = b"\xEA" * 8; return bytes(out)


class Options:
    """images: {(option, setting): the whole patched ROM}; data: {(option, setting): {place in the program: byte}} for
    what is not code; chosen: the values each option can have here."""
    def __init__(self, nes, folder=None):
        self.nes, self.images, self.data, self.names = nes, {}, {}, []
        for g, (name, first, others, _) in enumerate(OPTIONS):
            if not folder: others = [o for o in others if not any(isinstance(f, str) for f in o[1])]
            self.names.append((name, [first] + [n for n, _ in others]))
            for v, (_, files) in enumerate(others, 1):
                rom = nes
                for f in files:
                    if not isinstance(f, str):
                        at, old, new = f[0], bytes.fromhex(f[1]), bytes.fromhex(f[2])
                        if rom[at:at + len(old)] != old: raise ValueError(f"{name}: this is not the program that the change is for")
                        rom = rom[:at] + new + rom[at + len(new):]; continue
                    rom = ips(rom, open(os.path.join(folder, f + ".ips"), "rb").read())
                    if f in MOVED: rom = move(nes, rom, *MOVED[f])
                self.images[g, v] = rom

    def program(self, tell=lambda done, what: None):
        """Blocks of all versions together, and what the linker needs of the code."""
        base = find(self.nes[16:16 + PRG]); codes = {None: base}
        for n, (k, rom) in enumerate(self.images.items()):
            tell(.02 + .5 * n / len(self.images), "Reading the game's program")
            if rom[16:16 + PRG] != self.nes[16:16 + PRG]: codes[k] = find(rom[16:16 + PRG])
        self.codes = codes; covered = {}
        for k, c in codes.items():
            covered[k] = {(7 if a + x >= 0xC000 else b) * 0x4000 + (a + x & 0x3FFF) for (b, a), i in c.ins.items() if a >= 0x8000 for x in range(i[3])}
        leaders, vectors, far = set(base.leaders), set(base.vectors), defaultdict(set)
        for k, c in codes.items():
            leaders |= c.leaders; vectors |= c.vectors
            for site, banks in c.far.items(): far[site] |= banks
            if k is None: continue
            for p in set(c.ins) | set(base.ins):
                i, j = c.ins.get(p), base.ins.get(p)
                if i == j: continue
                leaders.add(p)
                for x in (i, j):
                    if x: leaders.add((p[0], p[1] + x[3]))
            rom = self.images[k]
            d = {i: rom[16 + i] for i in range(PRG) if rom[16 + i] != self.nes[16 + i] and i not in covered[k] and i not in covered[None]}
            if d: self.data[k] = d
        made = {}
        for n, (k, c) in enumerate(codes.items()):
            tell(.52 + .18 * n / len(codes), "Reading the game's program"); c.leaders, c.vectors, c.far = leaders, vectors, far; made[k] = blocks(c, False)
        out = {}

        def same(k, x, y):
            at = [(k[0], a) for a, _ in x.ins]; c, d = x.code, y.code
            return x.ins == y.ins and all(m.get(p) == n.get(p) for p in at for m, n in ((c.tables, d.tables), (c.hops, d.hops), (c.moves, d.moves)))
        self.split = []
        for k in sorted(set().union(*made.values())):
            first = made[None].get(k); versions, tests = [first] if first else [], []
            for o in sorted(c for c in made if c):
                x = made[o].get(k)
                if not x or first and same(k, x, first): continue
                n = next((n for n, y in enumerate(versions) if same(k, x, y)), None)
                if n is None: n = len(versions); versions.append(x)
                tests.append((o, n))
            if len(versions) == 1: out[k] = versions[0]; continue
            if not first: tests[-1] = (None, tests[-1][1])                        # without the option nobody comes here
            keys = [(k[0], k[1] + 0x10000 * (n + 1)) for n in range(len(versions))]
            for key, x in zip(keys, versions): x.key = key; out[key] = x
            c = out[k] = Block(k); c.code = base; c.choice = [(o, keys[n]) for o, n in tests if o] + [(None, keys[0] if first else keys[tests[-1][1]])]
            c.ins = [(k[1], ("OPTION", "imp", None, 0))]; c.jumps = [t for _, t in c.choice]; self.split.append(k)
        for x in out.values(): x.jumps = [j for j in x.jumps if j in out]; x.calls = [j for j in x.calls if j in out]
        return base, out

    # tables

    def intervals(self, start, end):
        """Parts of a table that options change: [(option, setting, offset, bytes)]"""
        out = []
        for (g, v), d in sorted(self.data.items()):
            run = []
            for i in sorted(i for i in d if start <= i < end):
                if run and i - run[-1] > 6 or run and i - run[0] > 250: out.append((g, v, run[0], run[-1] + 1)); run = []
                run.append(i)
            if run: out.append((g, v, run[0], run[-1] + 1))
        return [(g, v, s - start, self.images[g, v][16 + s:16 + e]) for g, v, s, e in out]

    def stub(self, bank, address):
        """Code that moves hl, somewhere in a table, to the version of the table that was chosen; None when there is one."""
        at = bank * 0x4000 + (address & 0x3FFF); parts = self.intervals(at, min(at + 256, (bank + 1) * 0x4000)); n = f"{bank}_{address:04X}"
        if not parts: return None
        out, last, tail = [f"F{n}: push af", "push de"], None, []
        for k, (g, v, off, data) in enumerate(parts):
            if (g, v) != last:
                if last: out.append(f"E{n}_{k - 1}:")
                end = next((m for m in range(k, len(parts) + 1) if m == len(parts) or parts[m][:2] != (g, v)), None) - 1
                out += [f"ld a,(${CHOSEN + g:04X})", f"cp {v}", f"jp nz,E{n}_{end}"]; last = (g, v)
            out += ["push hl", f"ld de,0-T{n}-{off}", "add hl,de", "ld a,h", "and a", f"jp nz,N{n}_{k}", "ld a,l", f"cp {len(data)}", f"jp nc,N{n}_{k}",
                    f"ld de,U{n}_{k}", "add hl,de", "pop de", f"jp X{n}", f"N{n}_{k}: pop hl"]
            tail += [f"U{n}_{k}:"] + ["db " + ",".join(map(str, data[i:i + 16])) for i in range(0, len(data), 16)]
        return out + [f"E{n}_{len(parts) - 1}:", f"X{n}: pop de", "pop af", "ret"] + tail

    # data read through pointers, and graphics: whole banks

    def raw(self):
        """For each NES bank: (options that matter, {settings: number of the version}, [versions])"""
        out = []
        for b in range(8):
            gs = sorted({g for (g, v), d in self.data.items() if not OPTIONS[g][3] and any(i >> 14 == b for i in d)}); number, versions = {}, []
            for vs in product(*[range(len(self.names[g][1])) for g in gs]):
                x = bytearray(self.nes[16 + b * 0x4000:16 + (b + 1) * 0x4000])
                for g, v in reversed(list(zip(gs, vs))):
                    for i, w in self.data.get((g, v), {}).items():
                        if i >> 14 == b: x[i & 0x3FFF] = w
                x = bytes(x)
                if x not in versions: versions.append(x)
                number[vs] = versions.index(x)
            out.append((gs, number, versions))
        return out

    def graphics(self):
        """(options that matter, {settings: number of the set}, [sets of 128 KB])"""
        base = self.nes[16 + PRG:16 + PRG + CHR]; diff = {}
        for k, rom in self.images.items():
            d = {i: rom[16 + PRG + i] for i in range(CHR) if rom[16 + PRG + i] != base[i]}
            if d: diff[k] = d
        gs = sorted({g for g, _ in diff}); number, sets = {}, []
        for vs in product(*[range(len(self.names[g][1])) for g in gs]):
            x = bytearray(base)
            for g, v in reversed(list(zip(gs, vs))):
                for i, w in diff.get((g, v), {}).items(): x[i] = w
            x = bytes(x)
            if x not in sets: sets.append(x)
            number[vs] = sets.index(x)
        return gs, number, sets
