"""Find the code in the NES program by following every path from its entry points."""
from collections import defaultdict
from py65.devices.mpu6502 import MPU

LEN = {"imp": 1, "acc": 1, "imm": 2, "zpg": 2, "zpx": 2, "zpy": 2, "inx": 2, "iny": 2, "rel": 2, "abs": 3, "abx": 3,
       "aby": 3, "ind": 3}
OPS = {i: MPU.disassemble[i] for i in range(256) if MPU.disassemble[i][0] != "???"}
DISPATCH = {0xD382, 0xD385}            # JSR here, then a table of addresses follows
SWAP, SWAP_SAVED, SWAP_ZERO = 0xFFCC, 0xFFC9, 0xFFC5
HOPS = {(5, 0xB599): 6, (6, 0xB7E3): 5}  # jump to the address in X and Y, plus one, in another bank
STOP = {"RTS", "RTI", "BRK", "JMP"}
KNOWN = {0xA610: 5}                    # the interrupt while the game starts: always in this bank


class Prg:
    def __init__(self, data): self.data = data

    def byte(self, bank, a):
        if a >= 0xC000: bank, a = 7, a - 0x4000
        return self.data[bank * 0x4000 + a - 0x8000]

    def word(self, bank, a): return self.byte(bank, a) | self.byte(bank, a + 1) << 8

    def ins(self, bank, a):
        op = self.byte(bank, a)
        if op not in OPS: return None
        name, mode = OPS[op]; n = LEN[mode]
        end = a + n - 1
        if end > 0xFFFF or (a < 0xC000 <= end): return None
        arg = None
        if n == 2: arg = self.byte(bank, a + 1)
        if n == 3: arg = self.word(bank, a + 1)
        if mode == "rel": arg = a + 2 + (arg - 256 if arg > 127 else arg)
        return name, mode, arg, n


RAM_AT, RAM_FROM, RAM_LEN = 0x6C60, (5, 0xA5A1), 0xC8      # a routine that is copied to work memory and run there


class Code:
    """Results: ins[(bank, address)] = (name, mode, arg, length); leaders; sure = reached without a guess;
    tables[(bank, address of the JSR)] = targets; far[(bank, address)] = banks a jump out of bank 7 can meet;
    vectors = {(bank, address)} reached through JMP (pointer)."""
    def __init__(self, prg):
        self.prg, self.ins, self.leaders, self.tables = prg, {}, set(), {}
        self.hops, self.moves = {}, {}                                       # bank changes in the middle of banked code
        self.far, self.sure, self.bad, self.why, self.vectors = defaultdict(set), set(), [], {}, set()

    def get(self, bank, a):
        if RAM_AT <= a < RAM_AT + RAM_LEN:                    # listed under bank 7, as it is always in sight
            b, src = RAM_FROM; i = self.prg.ins(b, a - RAM_AT + src)
            if i and i[1] == "rel": i = (i[0], i[1], i[2] - src + RAM_AT, i[3])
            return i
        return self.prg.ins(bank, a)

    def table(self, bank, at):
        out, low, wrong = [], 0x10000, 0
        while at + 2 * len(out) + 1 < low and len(out) < 64:
            t = self.prg.word(bank, at + 2 * len(out))
            if t < 0x8000 or t >= 0xFFE0:
                wrong += 1
                if wrong > 3: break
                out.append(None); continue
            out.append(t)
            if t > at and (t >= 0xC000) == (at >= 0xC000): low = min(low, t)
        while out and out[-1] is None: out.pop()
        return out

    def valid(self, bank, a, limit=300):
        """Does code from here decode without meeting an impossible byte?"""
        todo, seen = [a], set()
        while todo and len(seen) < limit:
            a = todo.pop()
            if a in seen or a >= 0xC000: continue
            if a < 0x8000: return False
            i = self.prg.ins(bank, a)
            if i is None or i[0] in ("BRK", "SED", "RTI", "TXS", "TSX", "CLV", "CLI", "SEI"): return False
            if i[0] in ("BVC", "BVS"):                             # real code tests this flag right after BIT
                before = [self.prg.ins(bank, a - n) for n in (2, 3) if a - n >= 0x8000]
                if not any(j and j[0] == "BIT" and j[3] == n for n, j in zip((2, 3), before)): return False
            if i[1] in ("abs", "abx", "aby") and 0x0800 <= i[2] < 0x2000: return False
            seen.add(a)
            if i[1] == "rel" or i[0] == "JMP" and i[1] == "abs": todo.append(i[2])
            if i[0] == "JSR":
                if i[2] in DISPATCH: continue
                todo.append(i[2])
            if i[0] not in STOP: todo.append(a + i[3])
        return True

    def begins(self, bank, a, count=7):
        """A looser test, for places a table of the game names: do the first instructions make sense?"""
        for n in range(count):
            i = self.prg.ins(bank, a)
            if i is None or i[0] in ("BRK", "SED", "RTI", "TXS", "TSX", "CLV", "CLI", "SEI"): return False
            if i[0] in ("RTS", "JMP"): return True
            a += i[3]
        return True

    def follow(self, entries):
        """entries: (bank, address, mapped bank or None when it is the area's own, sure)"""
        todo = [(*e, None, "entry") for e in entries]; seen = set()
        while todo:
            b, a, p, sure, acc, why = todo.pop()
            self.leaders.add((b, a))
            while (b, a, p, sure) not in seen:
                seen.add((b, a, p, sure)); i = self.get(b, a)
                if i is None: self.bad.append((b, hex(a), why)); break
                self.ins[b, a] = i; self.why.setdefault((b, a), why)
                if sure: self.sure.add((b, a))
                name, mode, arg, n = i; nxt = a + n
                me = f"{b}:{a:04X}"

                def go(t, acc=None):
                    if t is None: return
                    if RAM_AT <= t < RAM_AT + RAM_LEN: todo.append((7, t, p if b == 7 else b, sure, acc, me)); return
                    if t < 0x8000: self.bad.append((b, hex(a), f"goes to {t:04X}")); return
                    if t >= 0xC000: todo.append((7, t, p if b == 7 else b, sure, acc, me)); return
                    if b != 7: todo.append((b, t, b, sure, acc, me)); return
                    for k in ([KNOWN[t]] if t in KNOWN else [p] if p is not None else [k for k in range(6) if self.valid(k, t)]):
                        self.far[7, a].add(k); todo.append((k, t, k, sure and (p is not None or t in KNOWN), acc, me))
                if name == "LDA": acc = arg if mode == "imm" else None
                elif name in ("PLA", "TXA", "TYA", "ADC", "SBC", "AND", "ORA", "EOR") or mode == "acc": acc = None
                if mode == "rel": go(arg, acc); self.leaders.add((b, nxt))
                if name in ("JMP", "JSR") and (b, arg) in HOPS:
                    x, y = self.prg.ins(b, a - 4), self.prg.ins(b, a - 2)
                    if x[:2] != ("LDX", "imm") or y[:2] != ("LDY", "imm"): raise ValueError(f"hop at {me} without fixed target")
                    t = (x[2] << 8 | y[2]) + 1; to = HOPS[b, arg]; self.hops[b, a] = (to, t)
                    todo.append((to, t, to, sure, None, me))
                    if name == "JMP": break
                    self.leaders.add((b, nxt)); acc = None; a = nxt; continue
                if name == "JMP":
                    if mode == "abs":
                        if b == 7 and arg in (SWAP, SWAP_SAVED, SWAP_ZERO): self.leaders.add((7, arg))
                        go(arg, acc)
                    break
                if name == "JSR":
                    if arg in DISPATCH:
                        self.tables[b, a] = t = self.table(b, nxt)
                        for x in t: go(x)
                        break
                    go(arg, acc); self.leaders.add((b, nxt))
                    if b != 7 and arg == SWAP and acc is not None and acc < 8:
                        self.moves[b, a] = acc; todo.append((acc, nxt, acc, sure, None, me)); break
                    if b == 7 and arg == SWAP: p, acc = (acc if acc is not None and acc < 8 else None), None
                    elif b == 7 and arg == SWAP_SAVED: p = None
                    elif b == 7 and arg == SWAP_ZERO: p = 0
                    acc = None
                if name in STOP: break
                a = nxt


def words(prg, bank, at, n): return [prg.word(bank, at + 2 * i) for i in range(n)]


TABLES = [(b, 0x9100) for b in range(1, 6)] + [(4, 0xA600)]     # blocks that hold the enemies' jump tables


def pointer_targets(prg):
    """Targets of the enemies' jump tables, which the game copies to $6D00, $6D45, $6D8D, $6E65 and $6EC0."""
    out, c = set(), Code(prg)
    for b, src in TABLES:
        for x in words(prg, b, src + 0x300, 12) + words(prg, b, src + 0x4C0, 10) + words(prg, b, src + 0x345, 36) + words(prg, b, src + 0x38D, 36) + words(prg, b, src + 0x465, 36):
            if 0xC000 <= x < 0xFFC0 and prg.ins(7, x) or 0x8100 <= x < 0xC000 and (c.valid(b, x) or c.begins(b, x)):
                out.add((7 if x >= 0xC000 else b, x))
    return out


def find(data):
    """Everything there is to translate in a 128 KB program."""
    prg = Prg(data); code = Code(prg)
    entries = [(7, prg.word(7, 0xFFFA), None, True), (7, prg.word(7, 0xFFFC), 7, True), (7, 0xC000, 5, True), (5, 0xA610, 5, True)]
    code.vectors |= pointer_targets(prg)
    # the dialogue routines' table: JMP ($0002) in bank 3
    at = 0xB4A0
    if prg.ins(3, at)[:2] == ("JMP", "ind"):
        a = at
        for back in range(4, 24):
            i = prg.ins(3, at - back)
            if i and i[:2] == ("LDA", "aby") and prg.byte(3, at - back + 3) == 0x85: a = i[2]
        while a < at and 0x8000 <= (x := prg.word(3, a)) < 0xC000 and code.valid(3, x): code.vectors.add((3, x)); a += 2      # one for each kind of person
    code.vectors |= {(7, x) for x in words(prg, 7, 0xD5F1, 9) if x >= 0xC000 and prg.ins(7, x)}
    done = set()
    while True:
        new = [(b, a, b if b != 7 else None, False) for b, a in sorted(code.vectors - done)]
        if not new and done: break
        done |= code.vectors; code.follow(entries + new); entries = []
        code.leaders |= code.vectors
        for (b, a), i in list(code.ins.items()):              # LDA #low: STA $0E: LDA #high: STA $0F, in either order
            if i[:3] != ("STA", "zpg", 0x0E): continue
            lo = hi = None
            for d in range(-6, 8):
                j, k = code.ins.get((b, a + d)), code.ins.get((b, a + d + 2))
                if j and k and j[:2] == ("LDA", "imm") and k[:2] == ("STA", "zpg"):
                    if k[2] == 0x0E: lo = j[2]
                    if k[2] == 0x0F: hi = j[2]
            if lo is not None and hi is not None and hi >= 0x80:
                t = hi << 8 | lo; code.vectors.add((7 if t >= 0xC000 else b, t)) if t >= 0xC000 or b != 7 else None
    return code
