"""Put translated code, tables, graphics and the runtime together as a Game Boy Color ROM."""
import json
import os
import re
from collections import defaultdict
from asm import assemble, shorten
from discover import find
from compiler import liveness, stack, groups, order, Emitter, label
import flair
import schemes
import runtime
import layouts
import sound
import narrow
import menu
import pause
import samples
import worldmap
from options import CHOSEN, OPTIONS, Options, repair
from translate import HELPERS

NAME = re.compile(r"\b(L\d_[0-9A-F]{4,5}|P_[0-9A-F]{4})\b")
CALLS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "calls.json"))); CALLS = CALLS["calls"] + CALLS["loading"]


class Bank:
    def __init__(self, number, start, limit): self.number, self.start, self.limit = number, start, limit; self.blocks, self.wanted, self.size = [], set(), 0


# the console compares this part of every cartridge's header with its own copy before it starts the game
LOGO = bytes.fromhex("CEED6666CC0D000B03730083000C000D0008111F8889000EDCCC6EE6DDDDD999BBBB67636E0EECCCDDDC999FBBB9333E")


def window(code, k):
    """The table at a fixed address. All 256 bytes an index can reach: some tables run on into code."""
    b, a = k
    return b, a, min(a + 256, 0x10000 if b == 7 else 0xC000)


def merge(ranges):
    out = []
    for b, s, e in sorted(ranges):
        if out and out[-1][0] == b and s <= out[-1][2]: out[-1][2] = max(out[-1][2], e)
        else: out.append([b, s, e])
    return out


def place(parts, tables, room, limit=0x3500):
    """Choose a bank for every group of blocks. A call into bank 0 is always near, and so is one inside a bank; the
    others cost time, so what calls.json says is called most is kept together. Returns the banks and bank 0."""
    whose = {k: n for n, p in enumerate(parts) for k in p[0]}; size = [p[1] for p in parts]; near = [defaultdict(float) for _ in parts]; into = [defaultdict(float) for _ in parts]
    for a, x, b, y, w in CALLS:
        p, q = whose.get((a, x)), whose.get((b, y))
        if p is None or q is None or p == q: continue
        into[q][p] += w; near[p][q] += w; near[q][p] += w
    homes, at = [set()], {}                                       # homes[0] is bank 0
    fits = lambda n, g: sum(size[k] for k in g) + tables(set().union(*[parts[k][2] for k in g])) <= (room if n == 0 else limit) if g else True

    def cost(k, n):
        """Far calls each update from and to group k when it lives in bank n."""
        c = 0 if n == 0 else sum(w for p, w in into[k].items() if at.get(p, -1) != n)
        return c + sum(into[q][k] for q in near[k] if k in into[q] and at.get(q, -1) not in (0, n))
    busy = sorted((k for k in range(len(parts)) if near[k]), key=lambda k: -sum(into[k].values()) / (size[k] + 20))
    for k in busy:                                                # most calls for its size first
        if fits(0, homes[0] | {k}): homes[0].add(k); at[k] = 0
    for k in sorted((k for k in busy if k not in at), key=lambda k: -sum(near[k].values())):
        options = sorted((cost(k, n), n) for n in range(1, len(homes)) if fits(n, homes[n] | {k}))
        if not options or options[0][0] > cost(k, -2) - .01 and len(homes) < 6: homes.append({k}); at[k] = len(homes) - 1
        else: homes[options[0][1]].add(k); at[k] = options[0][1]
    for _ in range(6):                                            # then move or exchange single groups while that helps
        better = False
        for k in busy:
            here = at[k]; now = cost(k, here)
            for n in range(len(homes)):
                if n == here: continue
                gain = now - cost(k, n)
                if gain <= .01: continue
                if fits(n, homes[n] | {k}): homes[here].discard(k); homes[n].add(k); at[k] = n; better = True; break
                for q in sorted(homes[n], key=lambda q: cost(q, here) - cost(q, n))[:12]:
                    loss = cost(q, here) - cost(q, n)
                    if loss + .01 + 2 * near[k].get(q, 0) < gain and fits(n, homes[n] - {q} | {k}) and fits(here, homes[here] - {k} | {q}):
                        homes[n].discard(q); homes[n].add(k); homes[here].discard(k); homes[here].add(q); at[k], at[q] = n, here; better = True; break
                else: continue
                break
        if not better: break
    place.far = sum(w for q in range(len(parts)) for p, w in into[q].items() if at[q] and at[q] != at[p])
    for k in sorted((k for k in range(len(parts)) if k not in at), key=lambda k: parts[k][0][0]):      # the rest where there is room
        for n in range(1, len(homes) + 1):
            if n == len(homes): homes.append(set())
            if n >= len(homes) - 1 or size[k] < 600:
                if fits(n, homes[n] | {k}): homes[n].add(k); at[k] = n; break
    out = []
    for n, h in enumerate(homes):
        b = Bank(n, 0x4000, 0); b.blocks = [x for k in h for x in parts[k][0]]; b.wanted = set().union(*[parts[k][2] for k in h]); out.append(b)
    return out[1:], out[0]


def build(nes, folder=None, tell=None):
    tell = tell or (lambda done, what: None); tell(0, "Reading the game's program")
    nes = repair(nes); prg, chr_ = nes[16:0x20010], nes[0x20010:0x40010]
    options = Options(nes, folder); code, B = options.program(tell); _, drops, tied = stack(B); into, returns, ends = liveness(B, drops)
    em = Emitter(code, B, into, returns, ends, options); em.drops, em.by_bank = drops, defaultdict(set)

    def text(keys):
        em.wanted, em.dispatch = set(), []; lines = []
        for n, k in enumerate(keys): lines += em.block(k, keys[n + 1] if n + 1 < len(keys) else None)
        return "\n".join(lines), em.wanted, em.dispatch

    def dummy(t, extra=()):
        own = set(re.findall(r"^(\w+):", t, re.M))
        return {w: 0x4000 for w in re.findall(r"[A-Za-z_]\w*", t) if w not in own}

    stub_size = {}

    def tables(wanted):
        """Room for the tables a bank needs, and for the code that chooses between versions of them."""
        for k in wanted:
            if k not in stub_size:
                t = em.fixes.get(f"T{k[0]}_{k[1]:04X}"); t = "\n".join(t) if t else ""; stub_size[k] = len(assemble(t, 0x4000, dummy(t))[0]) if t else 0
        return sum(e - s for _, s, e in merge(window(code, k) for k in wanted)) + sum(stub_size[k] for k in wanted)

    # what is called from other NES banks comes first in bank 0, which is always in sight
    callers = defaultdict(set)
    for k, x in B.items():
        for j in x.calls: callers[j].add(k)
    parts = []; all_ = groups(B, tied)
    for n_, g in enumerate(all_):
        if n_ % 64 == 0: tell(.7 + .12 * n_ / len(all_), "Translating it for the Game Boy")
        t, wanted, disp = text(g)
        size = len(assemble(t, 0x4000, dummy(t))[0]) + sum(3 * len(d[2]) for d in disp)
        parts.append((g, size, frozenset(wanted)))
    rt = re.sub(r"\bjr\b", "jp", runtime.SOURCE + HELPERS)       # shorten() makes the near ones short again
    hud = "hud_table: " + "\n".join(f"db {x},{n}" for x, n in runtime.hud_table())
    recorded, sample_table = samples.build(code.prg); cold_data = "\ntile_looks: db " + ",".join(f"{t},{p}" for t, p in schemes.squares(code.prg)) + ",0,0\n" + sample_table + "\ndigits: " + "\n".join("db " + ",".join(map(str, runtime.digits()[i:i + 8])) for i in range(0, 136, 8))
    rt_size = len(assemble(rt + hud, 0x150, dummy(rt + hud))[0])
    room = 0x4000 - 0x150 - rt_size + 0x20                                 # short jumps make up for the stubs
    banks, zero = place(parts, tables, room); zero.start, zero.limit = 0x150, room
    for b in banks + [zero]: b.blocks.sort(key=order)
    where = {k: b.number for b in banks + [zero] for k in b.blocks}
    # data read through pointers: for each NES bank, a bank for each different version of its halves
    raw = len(banks) + 1; halves, records = [[], []], []
    for b, (gs, number, versions) in enumerate(options.raw()):
        for half in (0, 1):
            row = []
            for n in number.values():
                x = versions[n][half * 0x2000:(half + 1) * 0x2000]
                if x not in halves[half]: halves[half].append(x)
                row.append(raw + halves[half].index(x))
            records.append((gs, row))
    vec = raw + max(map(len, halves)); cold = vec + 8; patch, opt, smp, pau, plan, pics, gfx = cold + 1, cold + 2, cold + 3, cold + 4, cold + 5, cold + 6, cold + 7
    gs, number, sets = options.graphics(); pages = []
    for x in sets:
        for n in range(16):
            if x[n * 8192:(n + 1) * 8192] not in pages: pages.append(x[n * 8192:(n + 1) * 8192])
    for n in range(16): records.append((gs, [pages.index(sets[s][n * 8192:(n + 1) * 8192]) for s in number.values()]))
    records.append((gs, [0x28 + s for s in number.values()]))
    entry = {"ENTRY_NMI": (7, prg[0x1FFFA] | prg[0x1FFFB] << 8), "ENTRY_RESET": (7, prg[0x1FFFC] | prg[0x1FFFD] << 8)}
    names = {"CHRBANK": gfx, "VECBANK": vec, "PATCHBANK": patch, "COLDBANK": cold, "OPTBANK": opt, "SAMPLEBANK": smp, "PAUSEBANK": pau, "MAPBANK": plan, "PICBANK": pics, "LAYOUT_HI": 0x60, "FONT_HI": 0x70, "FARRET_LO": 0, "FARRET_HI": 0}

    def compose(bank):
        t, wanted, disp = text(bank.blocks); has = set(bank.blocks); by = {label(k): k for k in B}
        if bank.number == 0:
            r = rt
            for n, k in entry.items(): r = r.replace(n, label(k))
            t = r + "\n" + hud + "\n" + t
        if "crash" in t: pass
        for _, a, targets, far in disp:
            b = _[0]; lines = [f"D{label(_)[1:]}:"]
            for x in targets:
                if x is None: lines.append("db 0\ndw crash"); continue
                k = (7, x) if x >= 0xC000 else (b, x)
                if x < 0xC000 and b == 7:
                    em.by_bank[x] |= set(far); lines.append(f"db $FF\ndw Q_{x:04X}"); needq.add((bank.number, x))
                else: lines.append(f"db B_{label(k)}\ndw A_{label(k)}" if k in B else "db 0\ndw crash")
            t += "\n" + "\n".join(lines)
        for k in sorted(wanted): t += "\n" + "\n".join(em.fixes.get(f"T{k[0]}_{k[1]:04X}") or [])
        stubs = []

        def swap(m):
            n = m[1]
            if n[0] == "P": stubs.append(n); return n
            k = by[n]
            if k in has or where[k] == 0: return n
            stubs.append(n); return "S_" + n
        out = []
        for line in t.split("\n"):
            if line.startswith("dw") or line.startswith("db") or NAME.match(line) and line.rstrip().endswith(":"): out.append(line)
            else: out.append(NAME.sub(swap, line))
        for n in sorted(set(stubs)):
            if n[0] == "L": out.append(f"S_{n}: call farcall\ndb B_{n}\ndw A_{n}")
            else:
                x = int(n[2:], 16); banks_ = [b for b in em.by_bank[x] if (b, x) in B]
                if banks_ and all(where[b, x] == 0 for b in banks_):                    # every copy is in the bank always in sight
                    out.append(f"{n}: call prgzero"); out += [f"dw A_{label((b, x))}" if b in banks_ else "dw crash" for b in range(8)]
                else: out.append(f"{n}: call farprg"); out += prgrow(x)
        for num, x in sorted(needq):
            if num == bank.number: out.append(f"Q_{x:04X}:"); out += prgrow(x)
        return "\n".join(out), merge(window(code, k) for k in wanted), wanted

    def prgrow(x):
        out = []
        for b in range(8):
            k = (b, x); ok = b in em.by_bank[x] and k in B
            out.append(f"db B_{label(k)}\ndw A_{label(k)}" if ok else "db 0\ndw crash")
        return out
    needq = set(); final = {}
    tell(.82, "Putting the pieces together")
    for b in [zero] + banks: compose(b)                                    # learns which banks each address needs
    made = {b.number: compose(b) for b in [zero] + banks}
    for b in B: names["B_" + label(b)] = where[b]
    for n_, b in enumerate([zero] + banks):
        tell(.84 + .1 * n_ / len(banks), "Putting the pieces together"); t, win, wanted = made[b.number]; own = set(re.findall(r"^(\w+):", t, re.M))
        made[b.number] = shorten(t, b.start, {n: 0x4000 for n in re.findall(r"[A-Za-z_]\w*", t) if n not in own}), win, wanted
    # sizes do not depend on addresses, so one round finds every address and the next writes the code
    text_cold = re.sub(r"\bjr\b", "jp", runtime.COLD + layouts.CODE + sound.CODE + narrow.CODE) + cold_data
    names.update({k: v for k, v in assemble(text_cold, 0x4000, dummy(text_cold))[1].items() if k.startswith("cold_")})
    sizes = {}
    for round_ in (0, 1):
        for b in [zero] + banks:
            t, win, wanted = made[b.number]; own = set(re.findall(r"^(\w+):", t, re.M))
            known = {k: v for k, v in names.items() if k not in own}
            for n in re.findall(r"[A-Za-z_]\w*", t) if not round_ else (): known.setdefault(n, 0x4000) if n not in own else None
            at = {}; pos = b.start + sizes.get(b.number, 0)
            for nb, s, e in win:
                for k in wanted:
                    if k[0] == nb and s <= k[1] < e: at[f"T{nb}_{k[1]:04X}"] = pos + k[1] - s
                pos += e - s
            known.update(at)
            raw_code, labels = assemble(t, b.start, known); sizes[b.number] = len(raw_code)
            tables = b"".join(prg[nb * 0x4000 + (s & 0x3FFF):nb * 0x4000 + (s & 0x3FFF) + e - s] for nb, s, e in win)
            top = 0x4000 if b.number == 0 else 0x8000
            if b.start + len(raw_code) + len(tables) > top: raise ValueError(f"bank {b.number} is {b.start + len(raw_code) + len(tables) - top} bytes too long")
            final[b.number] = raw_code + tables
            for n in own:
                if n[0] == "L" and n[1].isdigit(): names["A_" + n] = labels[n]
                if b.number == 0: names[n] = labels[n]
            if b.number == 0: names["FARRET_LO"], names["FARRET_HI"] = labels["farret"] & 255, labels["farret"] >> 8
    own = set(re.findall(r"^(\w+):", text_cold, re.M))
    frozen, _ = assemble(text_cold, 0x4000, {k: v for k, v in names.items() if k not in own})
    if gfx + (len(pages) + 1) // 2 > 128: raise ValueError(f"{gfx + (len(pages) + 1) // 2} banks do not fit in 2 MB")
    rom = bytearray(b"\xFF" * 0x4000 * 128)

    def put(bank, at, data): rom[bank * 0x4000 + at:bank * 0x4000 + at + len(data)] = data
    put(0, 0x150, final[0])
    for b in banks: put(b.number, 0, final[b.number])
    if len(frozen) > 0x2000: raise ValueError("the start-up bank is too full")
    put(cold, 0, frozen); put(cold, 0x2000, layouts.tables()); put(cold, 0x3000, narrow.font(chr_, 1))
    for half in (0, 1):
        for n, x in enumerate(halves[half]): put(raw + n, half * 0x2000, x)
    tiles = [bytes(x[i + y // 2 + (y & 1) * 8] for i in range(0, 8192, 16) for y in range(16)) for x in pages]
    for n, x in enumerate(tiles): put(gfx + n // 2, n % 2 * 0x2000, x)
    t = menu.source(options, records, chr_); frozen, _ = assemble(t, 0x4000, {n: names[n] for n in ("swapbank", "swapchr")})
    if len(frozen) > 0x4000: raise ValueError("the bank of the options is too full")
    put(opt, 0, frozen); put(smp, 0, recorded)
    t, tiles_ = pause.source(chr_, pause.costs(code.prg), pause.slots(code.prg), schemes.squares(code.prg)); frozen, _ = assemble(t, 0x4000, {n: names[n] for n in ("blackout", "convert", "to_options", "rdraw", "bar_again", "start", "to_mdraw", "to_mshades", "to_mtick", "to_mclose", "to_mkeep", "to_mload", "to_mclear")})
    if len(frozen) > 0x2000: raise ValueError("the bank of the pause menu is too full")
    put(pau, 0, frozen); put(pau, 0x2000, tiles_)
    t, tiles_ = worldmap.source(prg, chr_, CHOSEN + [o[0] for o in OPTIONS].index("COLORS")); frozen, _ = assemble(t, 0x4000, {"map_dma": names["map_dma"]})
    if len(frozen) > 0x4000: raise ValueError("the bank of the maps is too full")
    put(plan, 0, frozen); put(pics, 0, tiles_)
    # one bank for each NES bank: at the place of a jump target, the bank and address of its translation
    # targets less than three bytes apart: the first is marked $FE and found in a list at the start of the bank
    targets = sorted(k for k in code.vectors if k in B); close = defaultdict(bytearray)
    for n, k in enumerate(targets):
        entry3 = bytes([where[k]]) + names["A_" + label(k)].to_bytes(2, "little"); at = k[1] & 0x3FFF
        if n + 1 < len(targets) and targets[n + 1][0] == k[0] and targets[n + 1][1] - k[1] < 3:
            put(vec + k[0], at, b"\xFE"); close[k[0]] += k[1].to_bytes(2, "little") + entry3
        else: put(vec + k[0], at, entry3)
    for nes_bank, data in close.items():
        if any(k[0] == nes_bank and (k[1] & 0x3FFF) < len(data) for k in targets): raise ValueError("no room for the list of close jump targets")
        put(vec + nes_bank, 0, data)
    # graphics banks that are nearly alike: which tiles to change to get from one to the other
    few, index, known, moving = bytearray(), bytearray(), {}, flair.moving(schemes.squares(code.prg))
    for s in sets:
        own = [pages.index(s[n * 8192:(n + 1) * 8192]) for n in range(16)]
        for i, a in enumerate(own):
            for j, b in enumerate(own):
                if (a, b) not in known:
                    d = [t for t in range(512) if tiles[a][t * 16:][:16] != tiles[b][t * 16:][:16]]
                    known[a, b] = 0x5000 + 512 * len(sets) + len(few) if 0 < len(d) <= 40 else 0
                    if known[a, b]:
                        if a != b and {i, j} <= flair.ON_MAP: d = [t for t in d if t not in moving] + moving; few += bytes([len(d) | 128])      # flair.py
                        else: few += bytes([len(d)])
                        few += b"".join((t * 16).to_bytes(2, "little") for t in d)
                index += known[a, b].to_bytes(2, "little")
    if len(index + few) > 0x3000: raise ValueError("the lists of tiles to change are too long")
    put(patch, 0x1000, index + few)
    jp = lambda n: b"\xC3" + names[n].to_bytes(2, "little")
    rom[0x38:0x3B] = jp("crash"); rom[0x40:0x43] = jp("vblank"); rom[0x48:0x4B] = jp("stat"); rom[0x50:0x53] = jp("timer")
    rom[0x100:0x104] = b"\x00" + jp("start"); rom[0x104:0x150] = LOGO + bytes(0x4C - 48)
    rom[0x134:0x13C] = b"SCROLLER"; rom[0x143], rom[0x147], rom[0x148], rom[0x149] = 0xC0, 0x1B, 6, 2
    x = 0
    for v in rom[0x134:0x14D]: x = (x - v - 1) & 255
    rom[0x14D] = x; rom[0x14E:0x150] = (sum(rom) & 0xFFFF).to_bytes(2, "big")
    info = {"far calls": round(place.far, 1), "banks": gfx + (len(pages) + 1) // 2, "not code": len({k for k, _ in em.junk}), "code banks": len(banks), "sizes": {n: len(d) for n, d in final.items()}, "raw": raw}
    return bytes(rom), names, info


if __name__ == "__main__":
    import sys, json
    rom, names, info = build(open(sys.argv[1], "rb").read(), sys.argv[3] if len(sys.argv) > 3 else None); open(sys.argv[2], "wb").write(rom); print(info)
    json.dump({"names": names}, open(sys.argv[2] + ".json", "w"))
