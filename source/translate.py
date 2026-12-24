"""Translate single 6502 instructions to Game Boy code.

Registers: A=a, X=c (b is 0), Y=e (d is 0); hl is scratch. The 6502 flags live in high memory:
fC 0, or 1 or $FF when set, fZ zero when Z is set, fN bit 7, fV bit 7. A flag is written only when `live` names it.
Memory: $0000-$07FF at $C000, $6000-$7FFF at $A000, $8000-$BFFF at $4000, $C000-$FFFF at $0000.
"""
import re

FC, FZ, FN, FV, TA = 0xFF80, 0xFF81, 0xFF82, 0xFF83, 0xFF84
HELPERS = """
maph: cp $20
 jr c,maph_ram
 cp $80
 jr c,maph_sram
 cp $C0
 jr c,maph_prg
 sub $C0
 ld h,a
 ret
maph_ram: and $07
 or $C0
 ld h,a
 ret
maph_sram: add a,$40
 ld h,a
 ret
maph_prg: sub $40
 ld h,a
 ret
"""


def place(a):
    if a < 0x2000: return 0xC000 + (a & 0x7FF)
    if 0x5F00 <= a < 0x8000: return a + 0x4000             # just below: a table counted from 1
    if 0x8000 <= a < 0xC000: return a - 0x4000
    if a >= 0xC000: return a - 0xC000
    raise ValueError(f"${a:04X} is a hardware register and needs its own handler")


def h(v): return f"${v:04X}"


def address(mode, arg):
    """Code that puts the operand's place in hl; keeps a, c and e."""
    if mode in ("zpg", "abs"): return [f"ld hl,{h(place(arg))}"]
    if mode in ("zpx", "zpy"):
        r = "c" if mode == "zpx" else "e"
        return [f"@zp {arg:02X} {r}"]                          # wraps in page 0; written out by expand()
    if mode in ("abx", "aby"): return [f"ld hl,{h(place(arg))}", f"add hl,{'bc' if mode == 'abx' else 'de'}"]
    if mode == "iny":
        return [f"ldh ({h(TA)}),a", f"ld a,({h(0xC000 + arg)})", "ld l,a", f"ld a,({h(0xC000 + (arg + 1 & 255))})",
                "call maph", "add hl,de", f"ldh a,({h(TA)})"]
    if mode == "inx":
        return [f"ldh ({h(TA)}),a", f"ld a,${arg:02X}", "add a,c", "ld l,a", "ld h,$C0", "ld a,(hl)", "push af",
                "inc l", "ld a,(hl)", "call maph", "pop af", "ld l,a", f"ldh a,({h(TA)})"]
    raise ValueError(mode)


def expand(lines):
    """Write out the places in page 0 with an index. hl may still hold the place, or h the page."""
    n = 0
    while n + 4 <= len(lines):                                 # four shifts to the right
        if lines[n:n + 4] == ["srl a"] * 4 and lines[n + 4:n + 5] != ["ld h,a"] and not (lines[n + 4:n + 5] or [""])[0].startswith(("jp", "rl", "rr", "adc", "sbc", "ldh")):
            lines = lines[:n] + ["swap a", "and $0F"] + lines[n + 4:]
        n += 1
    out, held, page = [], None, False
    for line in lines:
        if line.startswith("@zp"):
            _, arg, r, *free = line.split(); k = ("zp", arg, r)
            if held != k:
                if free: out += ([] if page else ["ld h,$C0"]) + [f"ld a,{r}"] + ([f"add a,${arg}"] if arg != "00" else []) + ["ld l,a"]
                else: out += [f"ld hl,$C0{arg}", f"add hl,{'bc' if r == 'c' else 'de'}", "ld h,$C0"]
            held, page = k, True; continue
        if line.startswith("ld hl,"): held, page = None, line.startswith("ld hl,$C0")
        elif not HARMLESS.match(line):
            reg = re.match(r"(?:inc|dec) ([ce])$|ld ([ce]),", line)
            if reg:
                if held and held[2] == (reg[1] or reg[2]): held = None
            else: held, page = None, page and line in ("inc l", "dec l", "ld l,a", "ld l,(hl)")
        out.append(line)
    return out


HARMLESS = re.compile(r"(ld (a|\(hl\)),(a|b|c|d|e|\(hl\)|\$[0-9A-F]{2})|ld (b|d),\S+|ldh? a,\(\$[0-9A-F]{4}\)|ldh? \(\$[0-9A-F]{4}\),a|"
                      r"(inc|dec) (\(hl\)|a)|(and|or|xor|cp|sub|add a,|adc a,|sbc a,|bit \d,)\s?(a|\(hl\)|\$[0-9A-F]{2})|srl a|add a,a|rla|rra|ccf|scf)$")


def nz(live, r="a"):
    out = []
    for f, at in (("Z", FZ), ("N", FN)):
        if f in live: out += [f"ldh ({h(at)}),a"] if r == "a" else [f"ld hl,{h(at)}", f"ld (hl),{r}"]
    return out


def carry(live, invert=False):
    """Store the processor's carry; destroys a."""
    if "C" not in live: return []
    return (["ccf"] if invert else []) + ["ld a,0", "rla", f"ldh ({h(FC)}),a"]


def quick(live, invert=False):
    """Store the processor's carry, which stays as it is; keeps a, destroys h. fC is then 0, 1 or $FF."""
    return ["ld h,a", "sbc a,a"] + (["inc a"] if invert else []) + [f"ldh ({h(FC)}),a", "ld a,h"] if "C" in live else []


def operand(mode, arg):
    return [f"ld l,${arg:02X}"] if mode == "imm" else address(mode, arg) + ["ld l,(hl)"]


BRANCH = {"BCC": (FC, "and a", "z"), "BCS": (FC, "and a", "nz"), "BNE": (FZ, "and a", "nz"), "BEQ": (FZ, "and a", "z"),
          "BPL": (FN, "bit 7,a", "z"), "BMI": (FN, "bit 7,a", "nz"), "BVC": (FV, "bit 7,a", "z"), "BVS": (FV, "bit 7,a", "nz")}


def translate(name, mode, arg=None, live="NZCV", target=None):
    reg = {"X": "c", "Y": "e", "A": "a"}
    keep, back = [f"ldh ({h(TA)}),a"], [f"ldh a,({h(TA)})"]
    if name in ("LDA", "LDX", "LDY"):
        r = reg[name[2]]
        return ([f"ld {r},${arg:02X}"] if mode == "imm" else address(mode, arg) + [f"ld {r},(hl)"]) + nz(live, r)
    if name in ("STA", "STX", "STY"): return address(mode, arg) + [f"ld (hl),{reg[name[2]]}"]
    if name in ("TAX", "TAY", "TXA", "TYA"):
        return [f"ld {reg[name[2]]},{reg[name[1]]}"] + nz(live)
    if name in ("INX", "INY", "DEX", "DEY"):
        r = reg[name[2]]
        return [f"{'inc' if name[0] == 'I' else 'dec'} {r}"] + nz(live, r)
    if name in ("AND", "ORA", "EOR"):
        return operand(mode, arg) + [{"AND": "and l", "ORA": "or l", "EOR": "xor l"}[name]] + nz(live)
    if name in ("CMP", "CPX", "CPY"):
        r = reg[{"M": "A", "P": "XY"["XY".find(name[2])] if name[2] in "XY" else "A"}[name[1]]]
        return operand(mode, arg) + keep + ([f"ld a,{r}"] if r != "a" else []) + ["sub l"] + nz(live) + carry(live, True) + back
    if name in ("ADC", "SBC"):
        out = operand(mode, arg)
        out += ["ld h,a"] + (["ld a,l", "cpl", "ld l,a"] if name == "SBC" else [])
        out += [f"ldh a,({h(FC)})", "rra", "ld a,h", "adc a,l"] + keep + carry(live)
        if "V" in live:
            out += [f"ldh a,({h(TA)})", "xor h", "ld h,a", f"ldh a,({h(TA)})", "xor l", "and h", f"ldh ({h(FV)}),a"]
        return out + back + nz(live)
    if name in ("ASL", "LSR", "ROL", "ROR"):
        op = {"ASL": "sla", "LSR": "srl", "ROL": "rl", "ROR": "rr"}[name]
        if mode == "acc" and name[0] != "R":
            return ["add a,a" if name == "ASL" else "srl a"] + nz(live) + quick(live)
        out = [] if mode == "acc" else address(mode, arg)
        out += keep
        if name[0] == "R": out += [f"ldh a,({h(FC)})", "rra"]
        if mode == "acc": return out + back + [f"{op} a"] + nz(live) + quick(live)
        return out + ["ld a,(hl)", f"{op} a", "ld (hl),a"] + nz(live) + carry(live) + back
    if name in ("INC", "DEC"):
        out = address(mode, arg) + [f"{name.lower()} (hl)"]
        return out + (keep + ["ld a,(hl)"] + nz(live) + back if set(live) & set("NZ") else [])
    if name == "BIT":
        out = address(mode, arg) + keep + ["ld a,(hl)"]
        if "N" in live: out += [f"ldh ({h(FN)}),a"]
        if "V" in live: out += ["add a,a", f"ldh ({h(FV)}),a"]
        if "Z" in live: out += back + ["and (hl)", f"ldh ({h(FZ)}),a"]
        return out + back
    if name in ("CLC", "SEC"): return keep + [f"ld a,{int(name == 'SEC')}", f"ldh ({h(FC)}),a"] + back
    if name == "CLV": return keep + ["ld a,0", f"ldh ({h(FV)}),a"] + back
    if name in ("NOP", "SEI", "CLI", "CLD", "SED"): return []
    if name == "PHA": return ["push af"]
    if name == "PLA": return ["pop af"] + nz(live)
    if name in BRANCH:
        flag, test, cc = BRANCH[name]
        return [f"ld l,a", f"ldh a,({h(flag)})", test, "ld a,l", f"jp {cc},{target}"]
    raise ValueError(f"no translation yet for {name} {mode}")
