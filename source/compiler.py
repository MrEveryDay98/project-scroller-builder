"""Turn the code that discover.py found into banks of Game Boy code."""
import re
from collections import defaultdict
import native
from asm import assemble
from discover import DISPATCH, SWAP, SWAP_SAVED, SWAP_ZERO, RAM_AT, RAM_LEN, HOPS
from translate import translate, operand, address, nz, quick, expand, HARMLESS, h, place, FC, FZ, FN, FV, TA

SETCHR, SETCTRL = 0xFFB1, 0xFF9D
PADS = 0xD367
NATIVE = {PADS: "readpads", SWAP: "swapprg", SWAP_SAVED: "swapsaved", SWAP_ZERO: "swapzero", SETCHR: "swapchr", SETCTRL: "setctrl"}
CC = {"BCC": ("C", 0), "BCS": ("C", 1), "BNE": ("Z", 0), "BEQ": ("Z", 1), "BPL": ("N", 0), "BMI": ("N", 1), "BVC": ("V", 0), "BVS": ("V", 1)}
DEF = {**{n: "NZ" for n in "LDA LDX LDY TAX TAY TXA TYA INX INY DEX DEY AND ORA EOR INC DEC PLA".split()},
       **{n: "NZC" for n in "CMP CPX CPY ASL LSR ROL ROR PLP".split()}, "ADC": "NZCV", "SBC": "NZCV", "BIT": "NZV",
       "CLC": "C", "SEC": "C", "CLV": "V"}
USE = {**{n: f for n, (f, _) in CC.items()}, "ADC": "C", "SBC": "C", "ROL": "C", "ROR": "C", "PHP": "CZN"}
CAPACITY = 0x3F80


def label(k): return f"L{k[0]}_{k[1]:04X}"


def reuse(lines):
    """Leave out the working out of an address that hl still holds."""
    out, held, n = [], None, 0
    while n < len(lines):
        line = lines[n]
        if line.startswith("@zp"): held = None; out.append(line); n += 1; continue
        if line.startswith("ld hl,"):
            k = n + 1
            while k < len(lines) and k < n + 3 and (lines[k].startswith("add hl,") or lines[k] == "ld h,$C0"): k += 1
            place_ = tuple(lines[n:k])
            if place_ != held: out += place_
            held = place_; n = k; continue
        if not HARMLESS.match(line):
            reg = {"c": "bc", "e": "de"}.get(line[-1]) if re.match(r"(inc|dec) [ce]$", line) else {"c": "bc", "e": "de"}.get(line[3:4]) if re.match(r"ld [ce],", line) else None
            if reg is None or held and any(reg in p for p in held): held = None
        out.append(line); n += 1
    return out


class Block:
    """code = what the finder knows of its version of the program; choice = [(option and setting, or None, block)]"""
    def __init__(self, key): self.key, self.ins, self.jumps, self.calls, self.ret, self.code, self.choice = key, [], [], [], False, None, None


def order(k):
    """A block after the choice that leads to it; versions for other settings out of the way at the end."""
    return k[0], k[1] >= 0x20000, k[1] & 0xFFFF, k[1]


def blocks(code, whole=True):
    """Straight runs of instructions; jumps = where control goes next, calls = JSR targets."""
    out = {}; every = tuple(sorted(code.vectors))
    for key in sorted(k for k in code.leaders if k in code.ins):
        b, a = key; B = out[key] = Block(key); B.code = code

        def to(t, site):
            if t is None: return []
            if t >= 0xC000 or t < 0x8000: return [(7, t)]
            return [(b, t)] if b != 7 else [(k, t) for k in sorted(code.far[7, site])]
        while True:
            name, mode, arg, n = i = code.ins[b, a]; B.ins.append((a, i)); nxt = (b, a + n)
            if (b, a) in code.hops:
                t = code.hops[b, a]
                if name == "JMP": B.jumps = [t]; break
                B.calls = [t]; B.jumps = [nxt]; break
            if name == "JSR":
                if arg in DISPATCH: B.jumps = [t for x in code.tables[b, a] for t in to(x, a)]; break
                if (b, a) in code.moves: B.jumps = [(code.moves[b, a], a + n)]; break
                B.calls = [] if arg in NATIVE else to(arg, a); B.jumps = [nxt]; break
            if name == "JMP":
                if mode == "ind": B.jumps = list(every)
                elif arg in NATIVE: B.ret = True
                else: B.jumps = to(arg, a)
                break
            if name in ("RTS", "RTI", "BRK"): B.ret = name != "BRK"; break
            if mode == "rel": B.jumps = [nxt] + to(arg, a); break
            if nxt not in code.ins: break
            if nxt in code.leaders: B.jumps = [nxt]; break
            a += n
    for B in out.values() if whole else ():
        B.jumps = [j for j in B.jumps if j in out]; B.calls = [j for j in B.calls if j in out]
    return out


def step(name, live, arg=None):
    if name == "JSR" and arg in DISPATCH: return set()             # the table jump sets every flag itself
    return (live - set(DEF.get(name, ""))) | set(USE.get(name, ""))


def liveness(B, drops):
    """Which 6502 flags are wanted at the start of each block, and after each block that returns."""
    everything = frozenset("NZC")
    back = defaultdict(set)
    for k, x in B.items():
        for j in x.jumps + x.calls: back[j].add(k)

    def reach(start):
        seen, todo = set(start), list(start)
        while todo:
            for j in B[todo.pop()].jumps:
                if j not in seen: seen.add(j); todo.append(j)
        return seen
    # a routine that throws its return address away returns to someone else, who may want any flag
    loose = {k for k in reach([k for k, x in B.items() if any((k[0], a) in drops for a, _ in x.ins)]) if B[k].ret}
    after, owner = defaultdict(set), defaultdict(set)          # routine: blocks its callers go on with; returning block: routines
    for x in B.values():
        for c in x.calls: after[c] |= set(x.jumps)
    for r in list(after):
        for k in reach([r]):
            if B[k].ret: owner[k].add(r)
    waits = defaultdict(set)                                   # block after a call: blocks that return to it
    for k, rs in owner.items():
        for r in rs:
            for j in after[r]: waits[j].add(k)
    # flags that can come through a routine untouched, from the start of each block to its return
    through = {k: frozenset() for k in B}; again = True
    while again:
        again = False
        for k, x in B.items():
            t = set("NZCV") if x.ret else set()
            for j in x.jumps: t |= through[j]
            if x.calls:
                t2 = set()
                for j in x.calls: t2 |= through[j]
                t &= t2
            for _, i in x.ins: t -= set(DEF.get(i[0], ""))
            if any((k[0], a) in drops for a, _ in x.ins): t = set("NZCV")
            if frozenset(t) != through[k]: through[k] = frozenset(t); again = True

    def flow(x):
        """Flags wanted where the block ends."""
        out = set()
        for j in x.calls: out |= into[j]
        keep = set("NZCV") if not x.calls else {f for j in x.calls for f in through[j]}
        for j in x.jumps: out |= into[j] & keep
        return out
    into = {k: frozenset() for k in B}; returns = {}

    def ret_live(k):
        if k in loose or not owner[k]: return everything
        return frozenset(f for r in owner[k] for j in after[r] for f in into[j])
    work = set(B)
    while work:
        k = work.pop(); x = B[k]; live = set()
        if x.ret: live |= returns.setdefault(k, frozenset()) | ret_live(k); returns[k] = frozenset(live)
        live |= flow(x)
        for _, i in reversed(x.ins): live = step(i[0], live, i[2])
        if frozenset(live) != into[k]: into[k] = frozenset(live); work |= back[k] | waits[k]
    return into, returns, {k: frozenset(flow(x)) for k, x in B.items()}


HW_R = {0x2002: "r2002", 0x2007: "r2007", 0x4015: "r4015", 0x4016: "r4016", 0x4017: "r4017"}
HW_W = {0x2000: "w2000", 0x2001: "w2001", 0x2005: "w2005", 0x2006: "w2006", 0x2007: "w2007", 0x4014: "w4014", 0x4016: "w4016"}


def hardware(a): return a is not None and (0x2000 <= a < 0x4020)


class Emitter:
    """Writes the code of one block; wanted = tables copied into the bank, {(NES bank, first address)}."""
    def __init__(self, code, B, into, returns, ends, options=None):
        self.options, self.fixes, self.natives = options, {}, True
        self.code, self.B, self.into, self.returns, self.ends = code, B, into, returns, ends
        self.junk = []                                        # guessed paths that turned out not to be code

    def out_live(self, x):
        live = set(self.returns.get(x.key, ()))
        return live | self.ends[x.key]

    def block(self, key, following):
        x = self.B[key]; self.code = x.code; self.b = key[0]
        try:
            lines = self.whole(key, following); return (self.natives and native.replace(key, x, lines, self.table)) or lines
        except ValueError as e:
            if any((key[0], a) in self.code.sure for a, _ in self.B[key].ins): raise
            self.junk.append((key, str(e))); return [label(key) + ":", "jp crash"]

    def whole(self, key, following):
        x = self.B[key]; b = key[0]
        if x.choice:
            out = [label(key) + ":", "ld h,a"]
            for o, t in x.choice:
                if o is None: return out + ([f"jp {label(t)}"] if t != following else [])
                out += [f"ld a,(${0xCBA0 + o[0]:04X})", f"cp {o[1]}", "ld a,h", f"jp z,{label(t)}"]
        after = [None] * len(x.ins); live = self.out_live(x)
        for n in range(len(x.ins) - 1, -1, -1): after[n] = set(live); live = step(x.ins[n][1][0], live, x.ins[n][1][2])
        self.direct = {}; self.b = b
        SETS = {"LDA": "a", "TXA": "a", "TYA": "a", "AND": "a", "ORA": "a", "EOR": "a", "LDX": "c", "LDY": "e", "TAX": "c", "TAY": "e",
                "INX": "c", "DEX": "c", "INY": "e", "DEY": "e", "PLA": "a"}
        for n, (_, i) in enumerate(x.ins):
            if i[0] in ("BNE", "BEQ", "BPL", "BMI") and not after[n] & set("NZ"):
                d = n - 1
                while d >= 0 and x.ins[d][1][0] in ("STA", "STX", "STY", "CLC", "SEC") and self.reach(x.ins[d][1]) is not None: d -= 1
                if 0 <= d < n - 1 and x.ins[d][1][0] in SETS and not (x.ins[d][1][0] == "PLA" and (b, x.ins[d][0]) in self.drops):
                    self.direct[n] = SETS[x.ins[d][1][0]]
                    for k in range(d, n): after[k] = after[k] - set("NZ")
        out, n = [label(key) + ":"], 0
        shape = [i[0] for _, i in x.ins]                      # the loop that puts every sprite out of sight
        if shape == ["STA", "INY", "INY", "INY", "INY", "BNE"] and x.ins[0][1][1:3] == ("aby", 0x200) and x.ins[-1][1][2] == key[1] and not after[-1] & set("NZ"):
            nxt = (b, x.ins[-1][0] + 2)
            return [label(key) + ":", "ld h,$C2", "ld l,e", f"H{b}_{key[1]:04X}: ld (hl),a", *["inc l"] * 4, f"jp nz,H{b}_{key[1]:04X}", "ld e,l"] + ([f"jp {label(nxt)}"] if nxt != following else [])
        kept = self.chains(x, after)
        while n < len(x.ins):
            a, i = x.ins[n]
            if n in kept:
                lines, n = self.chain(x, n, kept[n], after); out += lines; continue
            if n in self.direct:
                r = self.direct[n]; f = CC[i[0]][0]
                test = ([f"bit 7,{r}"], "nz") if f == "N" else (["and a"] if r == "a" else [f"inc {r}", f"dec {r}"], "z")
                out += self.jump(self.branch(i[0], {f: test}), i, x); n += 1; continue
            used = self.pair(x, n, after) if n + 1 < len(x.ins) else None
            if used:
                out += used[0]; n += used[1]; continue
            out += self.one(x, a, i, after[n]); n += 1
        save, load = f"ldh ({h(TA)}),a", f"ldh a,({h(TA)})"
        out = [o for n, o in enumerate(out) if not (n and o == load and out[n - 1] == save)]
        out = expand(reuse(out))
        last = x.ins[-1][1]
        if last[0] in ("RTS", "RTI", "JMP", "BRK") or last[0] == "JSR" and (last[2] in DISPATCH or (b, x.ins[-1][0]) in self.code.moves): return out
        nxt = (b, x.ins[-1][0] + last[3])
        if nxt != following: out.append(f"jp {label(nxt)}" if nxt in self.B else "jp crash")
        return out

    def fix(self, name):
        """The call that finds the chosen version of a table, when options change it."""
        if name not in self.fixes: self.fixes[name] = self.options.stub(int(name[1]), int(name[3:], 16)) if self.options else None
        return [f"call F{name[1:]}"] if self.fixes[name] else []

    # places in memory

    def table(self, arg):
        """A fixed address in the program: the name of its copy in this bank."""
        k = (7 if arg >= 0xC000 else self.b, arg); self.wanted.add(k); return f"T{k[0]}_{arg:04X}"

    def fetch(self, mode, arg):
        """Operand into l; keeps a."""
        if mode == "imm": return [f"ld l,${arg:02X}"]
        if mode in ("abs", "abx", "aby"):
            reg = {"abx": "bc", "aby": "de"}.get(mode)
            if hardware(arg):
                if arg not in HW_R: return ["ld l,0"]
                return [f"call {HW_R[arg]}"]
            if arg >= 0x8000:
                add = [f"add hl,{reg}"] if reg else []
                if self.b == 7 and arg < 0xC000: return [f"ld hl,{h(arg - 0x4000)}"] + add + ["call rdprg"]
                name = self.table(arg); return [f"ld hl,{name}"] + add + self.fix(name) + ["ld l,(hl)"]
        if mode == "iny":
            return [f"ldh ({h(TA)}),a", f"ld a,({h(0xC000 + arg)})", "ld l,a", f"ld a,({h(0xC000 + (arg + 1 & 255))})", "call rdiny"]
        return operand(mode, arg)

    def load(self, r, mode, arg):
        if mode == "imm": return [f"ld {r},${arg:02X}"]
        if mode in ("zpg", "abs") and r == "a" and arg < 0x8000 and not hardware(arg): return [f"ld a,({h(place(arg))})"]
        if mode == "iny" and r == "a":
            return [f"ld a,({h(0xC000 + arg)})", "ld l,a", f"ld a,({h(0xC000 + (arg + 1 & 255))})", "call rdinya"]
        f = self.fetch(mode, arg)
        if r == "a" and f[0].startswith("@zp"): f[0] += " free"   # a is about to be loaded, so it can help
        return f[:-1] + [f"ld {r},(hl)"] if f[-1] == "ld l,(hl)" else f + [f"ld {r},l"]

    def alu(self, op, mode, arg):
        if mode == "imm": return [f"{op} ${arg:02X}"]
        f = self.fetch(mode, arg)
        return f[:-1] + [f"{op} (hl)"] if f[-1] == "ld l,(hl)" else f + [f"{op} l"]

    def store(self, r, mode, arg):
        if arg >= 0x8000 and mode != "iny":                    # the cartridge chip
            w = [f"ld h,${arg >> 8:02X}", "call wmapper"]
            return w if r == "a" else [f"ldh ({h(TA)}),a", f"ld a,{r}", *w, f"ldh a,({h(TA)})"]
        if mode in ("abs", "abx", "aby") and hardware(arg):
            w = [f"call {HW_W[arg]}"] if arg in HW_W else [] if arg < 0x4000 else \
                [f"ld hl,{h(arg)}"] + ([f"add hl,{'bc' if mode == 'abx' else 'de'}"] if mode != "abs" else []) + ["call wapu"]
            return w if r == "a" or not w else [f"ldh ({h(TA)}),a", f"ld a,{r}", *w, f"ldh a,({h(TA)})"]
        if mode in ("zpg", "abs") and r == "a": return [f"ld ({h(place(arg))}),a"]
        return address(mode, arg) + [f"ld (hl),{r}"]

    # instructions

    def reach(self, i):
        """How an instruction gets at its operand: "" without touching the carry, "b" or "d" when it needs that
        register to be 0 and destroys the carry, None when it cannot be part of a chain."""
        name, mode, arg, _ = i
        if mode in ("imp", "imm", "acc"): return ""
        if mode in ("zpg", "abs"): return "" if arg < 0x8000 and not hardware(arg) else None
        if mode in ("zpx", "zpy", "abx", "aby") and not hardware(arg) and not (self.b == 7 and 0x8000 <= arg < 0xC000):
            if arg >= 0x8000 and name[:2] == "ST": return None
            return "b" if mode[-1] == "x" else "d"
        return None

    def chains(self, x, after):
        """{first: last}: instructions between which the carry need not be stored in memory."""
        out = {}; ins = [i for _, i in x.ins]; shifts = ("ASL", "LSR", "ROL", "ROR"); self.parked = {}
        for n, i in enumerate(ins):
            name = i[0]
            if name not in ("CLC", "SEC", "ADC", "SBC", "CMP", "CPX", "CPY", *shifts) or "C" not in after[n]: continue
            if name in ("ADC", "SBC") and "V" in after[n] or name in ("CMP", "CPX", "CPY") and after[n] & set("NZ"): continue
            if name in shifts and i[1] != "acc" and (after[n] & set("NZ") or self.reach(i) is None): continue
            need = set(); m = n + 1
            while m < len(ins):
                j = ins[m]; r = self.reach(j) if j[1] != "rel" else ""
                if j[0] in ("BCC", "BCS"):
                    if "C" not in after[m] and len(need) < 2: out[n] = m; self.parked[n] = need
                    break
                if r is None: break
                if r: need.add(r)
                if j[0] in ("ADC", "SBC", "ROL", "ROR"):
                    if len(need) < 2 and not (j[0] in ("ADC", "SBC") and "V" in after[m]) and not (j[0] in shifts and j[1] != "acc" and after[m] & set("NZ")):
                        out[n] = m; self.parked[n] = need
                    break
                if j[0] not in ("LDA", "LDX", "LDY", "STA", "STX", "STY", "TAX", "TAY", "TXA", "TYA", "INX", "INY", "DEX", "DEY"): break
                m += 1
        return out

    def chain(self, x, n, m, after):
        """From the instruction that makes the carry to the one that uses it, and on while that makes one in turn."""
        kept = self.chains(x, after); parked = dict(self.parked); out = []; have = back = None
        while True:
            a, i = x.ins[n]; name, mode, arg, _ = i; last = n not in kept
            keep = after[n] if last else after[n] - {"C"}
            if name in ("CLC", "SEC"): have = name
            elif name in ("BCC", "BCS"):
                flags = {"CLC": None, "SEC": None}.get(have, have)
                out += ([back] if back else []) + (["scf"] if have == "SEC" else ["and a"] if have == "CLC" else [])
                return out + self.jump(self.branch(name, {"C": ([], flags or "c")}), i, x), n + 1
            else:
                body, have = self.arith(name, mode, arg, have, back); out += body
                if name not in ("CMP", "CPX", "CPY") and not (name in ("ASL", "LSR", "ROL", "ROR") and mode != "acc"): out += nz(keep)
                if last: return out + self.carry(keep, have == "nc"), n + 1
            back = None
            if parked[n] and have in ("c", "nc"):                  # an address is worked out on the way: carry waits in b or d
                r = "d" if "b" in parked[n] else "b"; out.append(f"rl {r}"); back = f"srl {r}"
            for k in range(n + 1, kept[n]): out += self.one(x, *x.ins[k], after[k] - {"C"})
            n = kept[n]

    def arith(self, name, mode, arg, have, back=None):
        """An instruction that makes a carry, given how the one before it was left (and what brings a parked one back);
        returns code and where the new carry is."""
        back = [back] if back else []
        if name in ("ASL", "LSR", "ROL", "ROR"):
            pre = []
            if name[0] == "R":
                if have is None: pre = ["ld h,a", f"ldh a,({h(FC)})", "rra", "ld a,h"]
                else: pre = back + {"CLC": ["and a"], "SEC": ["scf"], "nc": ["ccf"], "c": []}[have]
            if mode == "acc": return pre + [{"ASL": "add a,a", "LSR": "srl a", "ROL": "rla", "ROR": "rra"}[name]], "c"
            op = {"ASL": "sla", "LSR": "srl", "ROL": "rl", "ROR": "rr"}[name] + " (hl)"
            if have is None and name[0] == "R":
                pre = [f"ldh ({h(TA)}),a", f"ldh a,({h(FC)})", "rra", f"ldh a,({h(TA)})"]
            return address(mode, arg) + pre + [op], "c"
        if name in ("CMP", "CPX", "CPY"):
            r = {"CMP": "a", "CPX": "c", "CPY": "e"}[name]
            if r == "a": return self.alu("cp", mode, arg), "nc"
            if mode == "imm": return ["ld h,a", f"ld a,{r}", f"cp ${arg:02X}", "ld a,h"], "nc"
            return self.fetch(mode, arg) + ["ld h,a", f"ld a,{r}", "cp l", "ld a,h"], "nc"
        add = name == "ADC"; want = "c" if add else "nc"
        if have == "CLC" and add or have == "SEC" and not add:
            return [o.replace("add a, ", "add a,") for o in self.alu("add a," if add else "sub", mode, arg)], want
        if have is None: return self.withcarry(name, mode, arg), want
        pre = back + {"CLC": ["and a"] if add else ["scf"], "SEC": ["scf"] if add else ["and a"]}.get(have, [] if have == want else ["ccf"])
        op = "adc a," if add else "sbc a,"
        if mode == "imm": return pre + [op + f"${arg:02X}"], want
        f = self.fetch(mode, arg)
        if f[-1] != "ld l,(hl)": raise ValueError(f"operand {mode} in a chain")
        return f[:-1] + pre + [op + "(hl)"], want

    def branch(self, name, flags):
        """flags says how the wanted flag can be read from the processor: {flag: (test code, condition when set)}"""
        f, want = CC[name]; test, cc = flags[f]
        no = {"z": "nz", "nz": "z", "c": "nc", "nc": "c"}
        return test + [f"jp {cc if want else no[cc]},"]

    def pair(self, x, n, after):
        (a, i), (a2, j) = x.ins[n], x.ins[n + 1]
        name, mode, arg, _ = i; nm2, mode2, arg2, _ = j; live = after[n + 1]
        if name in ("CLC", "SEC") and nm2 == {"CLC": "ADC", "SEC": "SBC"}[name] and "V" not in live:
            add = name == "CLC"; out = self.alu("add a," if add else "sub", mode2, arg2)
            out = [o.replace("add a, ", "add a,") for o in out]
            if n + 2 < len(x.ins) and x.ins[n + 2][1][0] in ("BCC", "BCS") and "C" not in after[n + 2]:
                br = x.ins[n + 2][1]
                return out + nz(after[n + 2]) + self.jump(self.branch(br[0], {"C": ([], "c" if add else "nc")}), br, x), 3
            return out + nz(live) + self.carry(live, not add), 2
        if nm2 not in CC: return None
        if name in ("ADC", "SBC") and CC[nm2][0] == "C" and not live & set("CV"):
            return self.withcarry(name, mode, arg) + nz(live) + self.jump(self.branch(nm2, {"C": ([], "c" if name == "ADC" else "nc")}), j, x), 2
        f = CC[nm2][0]; r = {"X": "c", "Y": "e"}.get(name[2:3], "a")
        done = lambda out, flags: (out + self.jump(self.branch(nm2, flags), j, x), 2)
        if name in ("CMP", "CPX", "CPY") and f in "CZ" and live & set("NZ") and (mode == "imm" or f == "C"):
            # keep the difference for later, and branch on the flags the processor has right now
            r = {"CMP": "a", "CPX": "c", "CPY": "e"}[name]; take = [] if r == "a" else [f"ld a,{r}"]
            sub = [f"sub ${arg:02X}"] if mode == "imm" else ["sub l"]; pre = [] if mode == "imm" else self.fetch(mode, arg)
            out = pre + ["ld h,a"] + take + sub + nz(live) + (["sbc a,a", "inc a", f"ldh ({h(FC)}),a"] if "C" in live else [])
            again = take + [f"cp ${arg:02X}"] if f == "Z" else []
            out += (["ld a,h"] + again if r == "a" else again + ["ld a,h"])
            return done(out, {"C": ([], "nc"), "Z": ([], "z")})
        if name in ("CMP", "CPX", "CPY") and f == "C" and "C" in live and not live & set("NZ"):
            body, have = self.arith(name, mode, arg, None)
            return done(body + self.carry(live, True), {"C": ([], "nc")})
        if name in ("CMP", "CPX", "CPY") and f == "Z" and mode == "imm" and "C" in live and not live & set("NZ"):
            body, _ = self.arith(name, mode, arg, None)           # compare twice: once for the carry, once for the branch
            return done(body + self.carry(live, True) + body, {"Z": ([], "z")})
        if name in ("CMP", "CPX", "CPY") and f in "CZ" and not live & set("NZC"):
            r = {"CMP": "a", "CPX": "c", "CPY": "e"}[name]
            out = self.alu("cp", mode, arg)
            if r != "a":
                f2 = self.fetch(mode, arg) if mode != "imm" else []
                out = f2 + ["ld h,a", f"ld a,{r}", f"cp ${arg:02X}" if mode == "imm" else "cp l", "ld a,h"]
            return done(out, {"C": ([], "nc"), "Z": ([], "z")})
        if f in "NZ" and mode == "imm" and name in ("LDA", "LDX", "LDY"):
            true = (arg == 0 if f == "Z" else arg > 127) == bool(CC[nm2][1])
            return self.one(x, a, i, live) + ([f"jp {self.goal(j[2], x, a2)}"] if true else []), 2
        if f in "NZ" and name in ("ASL", "LSR") and mode == "acc":
            return done(self.arith(name, mode, arg, None)[0] + nz(live) + self.carry(live, False), {"Z": (["and a"], "z"), "N": (["bit 7,a"], "nz")})
        if f in "NZ" and name in ("LDA", "TXA", "TYA", "AND", "ORA", "EOR"):
            out = self.one(x, a, i, live & set("NZ"))
            return done(out, {"Z": (["and a"] if name in ("LDA", "TXA", "TYA") else [], "z"), "N": (["bit 7,a"], "nz")})
        if f in "NZ" and name in ("LDX", "LDY", "INX", "INY", "DEX", "DEY"):
            return done(self.one(x, a, i, live & set("NZ")), {"Z": ([f"inc {r}", f"dec {r}"] if name[0] == "L" else [], "z"), "N": ([f"bit 7,{r}"], "nz")})
        if f in "NZ" and name in ("TAX", "TAY"): return done(self.one(x, a, i, live & set("NZ")), {"Z": (["and a"], "z"), "N": (["bit 7,a"], "nz")})
        if f in "NZ" and name in ("INC", "DEC") and not live & set("NZ") and not hardware(arg):
            return done(address(mode, arg) + [f"{name.lower()} (hl)"], {"Z": ([], "z"), "N": (["bit 7,(hl)"], "nz")})
        if name == "BIT" and f in "NV" and not live & set("NZV"):
            f1 = ["call r2002split"] if arg == 0x2002 and f == "V" else self.fetch(mode, arg)
            return done(f1, {"N": (["bit 7,l"], "nz"), "V": (["bit 6,l"], "nz")})
        if name in ("ASL", "LSR") and mode == "acc" and f == "C" and "C" not in live:
            return done(["add a,a" if name == "ASL" else "srl a"] + nz(live), {"C": ([], "c")})
        return None

    def carry(self, live, invert): return quick(live, invert)

    def withcarry(self, name, mode, arg):
        """Add or subtract with the stored carry; leaves the processor's own carry (a borrow after SBC)."""
        f = [f"ld l,${arg:02X}"] if mode == "imm" else self.fetch(mode, arg)
        ready = ["ld h,a", f"ldh a,({h(FC)})"] + (["xor 1"] if name == "SBC" else []) + ["rra", "ld a,h"]
        op = "adc a," if name == "ADC" else "sbc a,"
        return ready + [f"{op}${arg:02X}"] if mode == "imm" else f + ready + [op + "l"]

    def goal(self, t, x, site):
        """Name to jump or call to for a 6502 address."""
        b = x.key[0]
        if t in NATIVE: return NATIVE[t]
        if t >= 0xC000 or t < 0x8000: k = (7, t)
        elif b != 7: k = (b, t)
        else:
            banks = sorted(self.code.far[7, site])
            if not banks: return "crash"
            self.by_bank[t] |= set(banks); return f"P_{t:04X}"
        return label(k) if k in self.B else "crash"

    def jump(self, lines, i, x):
        return lines[:-1] + [lines[-1] + self.goal(i[2], x, x.ins[-1][0])]

    def one(self, x, a, i, live):
        name, mode, arg, n = i; b = x.key[0]
        if (b, a) in self.code.hops:
            to, t = self.code.hops[b, a]
            return [f"ld a,{to}", "ld ($C769),a", "call swapbank", f"{'jp' if name == 'JMP' else 'call'} {label((to, t))}"]
        if name == "JSR":
            if arg in DISPATCH:
                t = self.code.tables[b, a]; self.dispatch.append((x.key, a, t, self.code.far[7, a]))
                return (["ld a,($C73D)"] if arg == 0xD382 else []) + [f"ld hl,D{label(x.key)[1:]}", "jp dispatch"]
            if (b, a) in self.code.moves: return ["call swapprg", f"jp {label((self.code.moves[b, a], a + n))}"]
            return [f"call {self.goal(arg, x, a)}"]
        if name == "JMP":
            if mode == "ind": return [f"ld hl,{h(place(arg))}", "jp jumpind"]
            return [f"jp {self.goal(arg, x, a)}"]
        if name in ("RTS", "RTI"): return ["ret"]
        if name == "BRK": return ["jp crash"]
        if name in ("TXS", "TSX"): return []
        if name in CC: return self.jump(translate(name, mode, target="")[:-1] + self.branch(name, {CC[name][0]: ([], "z" if CC[name][0] == "Z" else "nz")}), i, x)
        if name in ("LDA", "LDX", "LDY"): r = {"A": "a", "X": "c", "Y": "e"}[name[2]]; return self.load(r, mode, arg) + nz(live, r)
        if name in ("STA", "STX", "STY"): return self.store({"A": "a", "X": "c", "Y": "e"}[name[2]], mode, arg)
        if name in ("AND", "ORA", "EOR"): return self.alu({"AND": "and", "ORA": "or", "EOR": "xor"}[name], mode, arg) + nz(live)
        if name == "PLA" and (b, a) in self.drops:             # two in a row throw a return address away
            if self.code.ins.get((b, a + 1), "?")[0] == "PLA": return ["call dropframe"]
            if self.code.ins.get((b, a - 1), "?")[0] == "PLA": return []
        if name in ("ADC", "SBC") and "V" not in live: return self.withcarry(name, mode, arg) + nz(live) + self.carry(live, name == "SBC")
        if name in ("CMP", "CPX", "CPY") and not live & set("NZ") and "C" in live:
            return self.arith(name, mode, arg, None)[0] + self.carry(live, True)
        if name in ("ASL", "LSR", "ROL", "ROR") and mode != "acc" and not live & set("NZ") and self.reach(i) is not None:
            return self.arith(name, mode, arg, None)[0] + self.carry(live, False)
        if name == "PHP": return ["call flagsout", "push hl"]     # a real 6502 flags byte: the game changes bits in it
        if name == "PLP": return ["pop hl", "call flagsin"]
        plain = translate(name, mode, arg, live) if not (mode == "iny" or arg and arg >= 0x2000 and mode != "rel" and not 0x5F00 <= arg < 0x8000) else None
        if plain is not None: return plain
        # arithmetic with an operand that needs fetching: get it into l, then go on as for an immediate
        body = translate(name, "imm", 0, live)
        if body[0] != "ld l,$00": raise ValueError(f"cannot translate {name} {mode} ${arg:X} at {b}:{a:04X}")
        return self.fetch(mode, arg) + body[1:]


def stack(B):
    """Depth of the 6502's own pushes at each block, and the PLAs that throw a return address away."""
    depth, drops, tied = {}, {}, []
    called = {c for x in B.values() for c in x.calls}
    todo = [(k, 0) for k in called] + [(k, 0) for k in B if k not in called and not any(True for _ in ())]
    seen = set(); order = [(k, 0) for k in sorted(called)]
    pred = {j for x in B.values() for j in x.jumps}
    order += [(k, 0) for k in sorted(B) if k not in pred and k not in called]
    while order:
        k, d = order.pop()
        if (k, d) in seen or abs(d) > 8: continue
        seen.add((k, d)); depth.setdefault(k, d); low = d < 0
        for a, i in B[k].ins:
            if i[0] in ("PHA", "PHP"): d += 1
            if i[0] in ("PLA", "PLP"):
                if d <= 0:
                    if i[0] == "PLA": drops[k[0], a] = d % 2 == 0
                    d -= 1
                    if d == -2: d = 0
                else: d -= 1
        for j in B[k].jumps:
            if d: tied.append((k, j))
            order.append((j, d))
    return depth, drops, tied


def groups(B, tied):
    """Blocks that must share a bank: loops, and jumps made while something is on the stack."""
    index, low, on, st, comp, count = {}, {}, set(), [], {}, 0
    to = {k: [] if x.ins[-1][1][:2] == ("JMP", "ind") else x.jumps for k, x in B.items()}      # those find their bank by themselves
    for root in B:                                            # Tarjan, without recursion
        if root in index: continue
        work = [(root, iter(to[root]))]; index[root] = low[root] = len(index); st.append(root); on.add(root)
        while work:
            k, it = work[-1]
            for j in it:
                if j not in index:
                    index[j] = low[j] = len(index); st.append(j); on.add(j); work.append((j, iter(to[j]))); break
                if j in on: low[k] = min(low[k], index[j])
            else:
                work.pop()
                if work: low[work[-1][0]] = min(low[work[-1][0]], low[k])
                if low[k] == index[k]:
                    while True:
                        j = st.pop(); on.discard(j); comp[j] = count
                        if j == k: break
                    count += 1
    parent = list(range(count)); size = [0] * count
    for k, x in B.items(): size[comp[k]] += 4 * len(x.ins)

    def top(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def join(k, j):
        p, q = top(comp[k]), top(comp[j])
        if p != q: parent[p] = q; size[q] += size[p]
    for k, j in tied: join(k, j)
    for k, x in sorted(B.items()):                            # and, up to a limit, blocks that lead into each other
        if x.ins[-1][1][0] in ("JMP", "RTS", "RTI", "BRK") or x.ins[-1][1][0] == "JSR" and x.ins[-1][1][2] in DISPATCH: continue
        for j in x.jumps:
            if j[0] == k[0] and size[top(comp[k])] + size[top(comp[j])] < 0x1000: join(k, j)
    out = defaultdict(list)
    for k in B: out[top(comp[k])].append(k)
    return [sorted(v, key=order) for v in out.values()]
