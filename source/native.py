"""Game Boy versions, written by hand, of the few routines that take the most time in a busy fight (tools/costs.py).

Each does to the work memory, the registers and the carry what the 6502 routine does; tools/check_native.py compares
them. A routine is only replaced when the game has exactly the instructions listed here for its first block.
SLOW stands for the ordinary translation of the first block, for the cases left out."""

NATIVE = {}


def native(address, shape, code, bank=7): NATIVE[bank, address] = shape, code


# the square of the map at a point next to a monster or Link: x + (table), y + (table) -> $02, $03, $0E, $0F
native(0xEAE8, "STY:zpg LDA:zpx CLC ADC:aby STA:zpg LDA:zpx ADC:imm CMP:imm BCS:rel", """
 ld hl,T7_EAA0
 add hl,de
 ld b,(hl)
 ld hl,T7_EAC0
 add hl,de
 ld d,(hl)
 ld h,$C0
 ld l,$0C
 ld (hl),e
 ld a,c
 add a,$29
 ld l,a
 ld a,(hl)
 add a,d
 and $F0
 ld d,a
 ld a,c
 add a,$3B
 ld l,a
 ld e,(hl)
 ld a,c
 add a,$4D
 ld l,a
 ld a,(hl)
 add a,b
 ld b,a
 ld a,e
 adc a,0
 cp 4
 jp nc,M_out
 add a,T7_EAE0
 ld l,a
 ld a,^T7_EAE0
 adc a,0
 ld h,a
 ld a,b
 swap a
 and $0F
 add a,(hl)
 ld b,a
 inc hl
 inc hl
 inc hl
 inc hl
 ld a,(hl)
 ld h,$C0
 ld l,$0F
 ld (hl),a
 dec l
 ld (hl),b
 ld l,$02
 ld (hl),d
 ld e,d
 add a,$40
 ld h,a
 ld a,e
 cp $D0
 jp nc,M_low
 add a,b
 ld l,a
 jp nc,M_page
 inc h
M_page: ld a,(hl)
 ld b,0
 ld d,b
 ld ($C003),a
 ldh ($FF81),a
 ret
M_out: ld a,b
 ld ($C00E),a
 ld a,($C00C)
 ld e,a
M_low: ld b,0
 ld d,b
 jp L7_EB1D
""")

# up to three such points one after the other, until one is solid: the two routines above and $850C of the bank in sight.
# What counts as solid, four numbers of the bank, is kept in work memory (solid in runtime.py)
native(0xE1BE, "LDY:zpg JSR:abs", """
 ldh a,($FF85)
 and a
 jp z,M_slow
 inc a
 ld hl,$CBEC
 cp (hl)
 call nz,solid
M_loop: ld a,($C000)
 ld e,a
 ld hl,T7_EAA0
 add hl,de
 ld b,(hl)
 ld hl,T7_EAC0
 add hl,de
 ld d,(hl)
 ld h,$C0
 ld l,$0C
 ld (hl),e
 ld a,c
 add a,$29
 ld l,a
 ld a,(hl)
 add a,d
 and $F0
 ld d,a
 ld a,c
 add a,$3B
 ld l,a
 ld e,(hl)
 ld a,c
 add a,$4D
 ld l,a
 ld a,(hl)
 add a,b
 ld b,a
 ld a,e
 adc a,0
 cp 4
 jp nc,M_out
 add a,T7_EAE0
 ld l,a
 ld a,^T7_EAE0
 adc a,0
 ld h,a
 ld a,b
 swap a
 and $0F
 add a,(hl)
 ld b,a
 inc hl
 inc hl
 inc hl
 inc hl
 ld a,(hl)
 ld h,$C0
 ld l,$0F
 ld (hl),a
 dec l
 ld (hl),b
 ld l,$02
 ld (hl),d
 ld e,a
 ld a,d
 cp $D0
 jp nc,M_low
 add a,b
 ld l,a
 ld a,e
 adc a,$40
 ld h,a
 ld b,(hl)
M_tile: ld a,b
 ld ($C003),a
 rlca
 rlca
 and 3
 add a,$E8
 ld l,a
 ld h,$CB
 ld a,b
 cp (hl)
 ld d,0
 jp nc,M_solid
 ld hl,$C000
 dec (hl)
 inc l
 dec (hl)
 bit 7,(hl)
 jp z,M_loop
 ld a,(hl)
 ldh ($FF81),a
 ldh ($FF82),a
 ld a,b
 rlca
 rlca
 and 3
 dec a
 ld e,a
 xor a
 ldh ($FF80),a
 ld a,b
 ld b,d
 ret
M_out: ld a,b
 ld ($C00E),a
M_low: ld b,$40
 jp M_tile
M_solid: ld a,($C000)
 ld e,a
 ld hl,T7_E04E
 add hl,de
 ld b,(hl)
 ld h,$C0
 ld a,c
 add a,$A7
 ld l,a
 ld a,(hl)
 or b
 ld (hl),a
 ldh ($FF81),a
 ldh ($FF82),a
 ld b,1
 ld h,a
 ld a,b
 ldh ($FF80),a
 ld a,h
 ld b,d
 ret
M_slow:
SLOW""")

# which quarters of a monster are in sight, and its place on the screen: $C8+Y, $CC+Y
native(0xF27D, "STY:zpg LDY:zpx LDA:zpx CLC ADC:imm BCC:rel", """
 ld h,$C0
 ld l,b
 ld (hl),e
 ld a,c
 add a,$3B
 ld l,a
 ld d,(hl)
 ld a,c
 add a,$4D
 ld l,a
 ld a,(hl)
 add a,$18
 jp nc,M_near
 inc d
M_near: ld hl,$C72C
 sub (hl)
 ld ($C00E),a
 ld b,a
 ld a,d
 ld l,$2A
 sbc a,(hl)
 jp c,M_off
 cp 2
 jp nc,M_off
 rra
 ld a,b
 jp c,M_right
 cp $18
 jp c,M_left
 ld a,$18
M_left: rrca
 rrca
 rrca
 and $1F
 add a,$83
 jp M_look
M_right: cp $18
 jp nc,M_off
 rrca
 rrca
 rrca
 and $1F
 add a,$87
M_look: ld l,a
 ld h,$AC
 ld a,(hl)
 jp M_set
M_off: ld a,$0F
M_set: ld b,a
 ld a,e
 add a,$C8
 ld l,a
 ld h,$C0
 ld (hl),b
 ld d,l
 ld a,c
 add a,$29
 ld l,a
 ld a,(hl)
 add a,$10
 sbc a,a
 inc a
 ld b,a
 ld a,c
 add a,$19
 ld l,a
 ld a,(hl)
 cp b
 jp z,M_high
 ld l,d
 ld a,(hl)
 or $F0
 ld (hl),a
M_high: ld a,c
 add a,$4D
 ld l,a
 ld a,(hl)
 ld hl,$C72C
 sub (hl)
 ld b,a
 sbc a,a
 inc a
 ldh ($FF80),a
 ld a,e
 add a,$CC
 ld l,a
 ld h,$C0
 ld (hl),b
 ld a,b
 ld b,0
 ld d,b
 ret
""")

# move a monster by its speed: sixteenths of a dot are added up at one place, dots at another, pages at a third
MOVE = """
SPEED
 ld a,(hl)
 swap a
 ld d,a
 and $F0
 ld ($C001),a
 ld b,a
 ld a,d
 and $0F
 cp 8
 jp c,M_ahead
 or $F0
M_ahead: ld ($C000),a
 ld d,a
 add a,a
 sbc a,a
 ld ($C002),a
 ld e,a
 ld a,c
 add a,PART
 ld l,a
 ld h,$C3
 ld a,(hl)
 add a,b
 ld (hl),a
 ld a,0
 adc a,d
 ld b,a
 sbc a,a
 ldh ($FF80),a
 ld a,c
 add a,PLACE
 ld l,a
 ld h,$C0
 ld a,(hl)
 add a,b
 ld (hl),a
 ld a,0
 adc a,e
 ld d,a
 ld a,c
 add a,PAGE
 ld l,a
 ldh a,($FF80)
 cpl
 inc a
 add a,d
 add a,(hl)
 ld (hl),a
 ld a,b
 ld b,0
 ld d,b
 ret
"""
native(0xD1CE, "LDA:zpx ASL ASL ASL ASL STA:zpg LDA:zpx LSR LSR LSR LSR CMP:imm BCC:rel",
       MOVE.replace("SPEED", " ld a,c\n add a,$70\n ld l,a\n ld h,$C0").replace("PART", "$D6").replace("PLACE", "$4D").replace("PAGE", "$3B"))
native(0xD20A, "LDA:abx ASL ASL ASL ASL STA:zpg LDA:abx LSR LSR LSR LSR CMP:imm BCC:rel",
       MOVE.replace("SPEED", " ld hl,$C57D\n add hl,bc").replace("PART", "$E6").replace("PLACE", "$29").replace("PAGE", "$19"))

# look for an entry of the enemy list: its square in $01 and its page in $00
native(0xD633, "TYA LDY:imm CMP:iny BCS:rel", """
 ld a,($C0D7)
 ld h,a
 sub $60
 cp $20
 jp nc,M_slow
 ld a,h
 add a,$40
 ld h,a
 ld a,($C0D6)
 ld l,a
 ld d,(hl)
 add a,e
 ld l,a
 jp nc,M_first
 inc h
M_first: ld a,($C000)
 ld b,a
M_next: ld a,e
 cp d
 jp nc,M_end
 inc hl
 ld a,(hl)
 rlca
 rlca
 and 3
 cp b
 jp z,M_page
M_other: inc hl
 inc e
 inc e
 jp M_next
M_page: dec hl
 ld a,(hl)
 push hl
 ld hl,$C001
 and $0F
 cp (hl)
 pop hl
 inc hl
 jp nz,M_other
 ld b,0
 ld d,b
 jp L7_D658
M_end: sub d
 ldh ($FF81),a
 ldh ($FF82),a
 ld a,1
 ldh ($FF80),a
 ld a,e
 ld b,0
 ld d,b
 ld e,b
 ret
M_slow:
SLOW""")

# 63 sprites out of sight, four bytes apart
native(0xD254, "STA:aby INY INY INY INY BNE:rel", """
 ld h,a
 ld a,e
 cp 4
 ld a,h
 jp nz,M_slow
 ld hl,$C204
 ld d,b
 ld b,9
M_seven: ld (hl),a
 add hl,de
 ld (hl),a
 add hl,de
 ld (hl),a
 add hl,de
 ld (hl),a
 add hl,de
 ld (hl),a
 add hl,de
 ld (hl),a
 add hl,de
 ld (hl),a
 add hl,de
 dec b
 jp nz,M_seven
 ld e,b
 jp L7_D25D
M_slow:
SLOW""")

# a run of bytes for the screen, while the picture is black: they only go to the copy of the NES's screens (finish in
# runtime.py draws them later). Left out: colours, data from the cartridge, runs from one screen into the next
native(0xD330, "LDA:iny STA:abs DEX BNE:rel", """
 ldh a,($FFA1)
 and a
 jp z,M_slow
 ld a,($C001)
 cp 7
 jp nc,M_slow
 ldh a,($FF93)
 and $3F
 sub $20
 cp $10
 jp nc,M_slow
 ld a,c
 dec a
 cp 64
 jp nc,M_slow
 ld b,a
 ldh a,($FF8F)
 bit 2,a
 jp z,M_flat
 ldh a,($FF94)
 and $E0
 ld h,a
 ldh a,($FF93)
 and 3
 or h
 rlca
 rlca
 rlca
 add a,b
 cp 32
 jp c,M_go
 ld b,0
 jp M_slow
M_flat: ldh a,($FF94)
 add a,b
 jp nc,M_go
 ldh a,($FF93)
 and 3
 cp 3
 ld b,0
 jp z,M_slow
M_go: ld a,($C000)
 add a,e
 ld l,a
 ld a,($C001)
 adc a,$C0
 ld h,a
 push hl
 call ntplace
 ldh a,($FF94)
 ld l,a
 ld a,h
 ldh ($FF88),a
 ldh a,($FF80)
 and a
 jp nz,M_same
 ld a,e
 add a,c
 dec a
 ldh ($FF89),a
 pop de
 ldh a,($FF8F)
 bit 2,a
 jp z,M_across
M_down: ld a,(de)
 inc de
 ld (hl),a
 ld a,l
 add a,32
 ld l,a
 jp nc,M_down2
 inc h
M_down2: dec c
 jp nz,M_down
 jp M_end
M_across: ld a,(de)
 inc de
 ld (hl+),a
 dec c
 jp nz,M_across
 jp M_end
M_same: ld a,e
 ldh ($FF89),a
 pop de
 ld a,(de)
 ld b,a
 ldh a,($FF8F)
 bit 2,a
 ld a,b
 jp z,M_across2
M_down3: ld (hl),b
 ld a,l
 add a,32
 ld l,a
 jp nc,M_down4
 inc h
M_down4: dec c
 jp nz,M_down3
 jp M_end
M_across2: ld (hl+),a
 dec c
 jp nz,M_across2
M_end: ld a,l
 ldh ($FF94),a
 ldh a,($FF88)
 ld b,a
 ld a,h
 sub b
 ld b,a
 ldh a,($FF93)
 add a,b
 ldh ($FF93),a
 ldh a,($FF89)
 ld e,a
 ld b,0
 ld d,b
 jp L7_D338
M_slow:
SLOW""")

# the same for a screen filled with one tile
native(0xD2D2, "STA:abs INY BNE:rel", """
 ld h,a
 ldh a,($FFA1)
 and a
 jp z,M_slow
 ldh a,($FF8F)
 bit 2,a
 jp nz,M_slow
 ldh a,($FF94)
 or e
 jp nz,M_slow
 ldh a,($FF93)
 and $3F
 sub $20
 cp $10
 jp nc,M_slow
 push hl
 call ntplace
 ld d,h
 pop af
 ld h,d
 ld l,e
 ld d,e
M_fill: ld (hl+),a
 ld (hl+),a
 ld (hl+),a
 ld (hl+),a
 inc e
 bit 6,e
 jp z,M_fill
 ld e,d
 ld h,a
 ldh a,($FF93)
 inc a
 ldh ($FF93),a
 ld a,h
 jp L7_D2D8
M_slow: ld a,h
SLOW""")

# the game's sound program: it runs once for every screen shown, also when loading goes through its updates
# faster, and whenever the game asks for a sound: it forgets the orders afterwards, and so does the game
native(0xC1C1, "LDA:imm JSR:abs", """
 ldh a,($FFC2)
 and a
 jp z,M_play
 ld hl,$C0E9
 ld a,(hl+)
 inc l
 or (hl)
 inc l
 or (hl)
 inc l
 or (hl)
 inc l
 or (hl)
 inc l
 or (hl)
 jp z,swapzero
M_play:
SLOW""")

# a block of bytes from the cartridge to the game's memory
native(0xCEA0, "LDA:iny STA:iny LDA:zpg CLC ADC:imm STA:zpg LDA:zpg ADC:imm STA:zpg LDA:zpg CLC ADC:imm STA:zpg LDA:zpg ADC:imm STA:zpg LDA:zpg SEC SBC:imm STA:zpg LDA:zpg SBC:imm STA:zpg ORA:zpg BNE:rel", """
 ld a,e
 and a
 jp nz,M_slow
 ld a,($C005)
 cp 4
 jp nc,M_slow
 ld b,a
 ld a,($C003)
 sub $60
 cp $1C
 ld a,b
 ld b,0
 jp nc,M_slow
 ld h,a
 ld a,($C001)
 cp $80
 jp c,M_slow
 cp $C0
 jp nc,M_slow
 and $1F
 add a,h
 cp $1F
 jp nc,M_slow
 push bc
 ld a,($C004)
 ld c,a
 ld b,h
 ld hl,$C000
 ld a,(hl)
 ld e,a
 add a,c
 ld (hl+),a
 ld a,(hl)
 ld d,a
 adc a,b
 ld (hl+),a
 push de
 ld a,(hl)
 ld e,a
 add a,c
 ld (hl+),a
 ld a,(hl)
 push af
 adc a,b
 ld (hl+),a
 xor a
 ld (hl+),a
 ld (hl),a
 pop af
 add a,$40
 ld d,a
 pop hl
 ld a,h
 sub $40
 ld h,a
 call rawcopy
 pop bc
 ld de,0
 jp L7_CECF
M_slow:
SLOW""")

# one shape of the scene's list drawn into the map, four squares down
native(0xC84C, "STY:zpg LDX:abs LDA:aby AND:abs CPX:imm BEQ:rel", """
 ld a,($C00F)
 sub $60
 cp $1F
 jp nc,M_slow
 ld a,e
 ld ($C008),a
M_loop: ld a,($C10F)
 cp 8
 jp nc,M_slow
 ld c,a
 ld hl,T7_C735
 add hl,de
 ld a,($C10E)
 and (hl)
 inc c
 jp M_shift2
M_shift: srl a
M_shift2: dec c
 jp nz,M_shift
 ld e,a
 ld a,($C00C)
 ld l,a
 ld a,($C00D)
 call rdinya
 ld ($C00B),a
 ld b,a
 ld a,($C00A)
 ld e,a
 ld a,($C00E)
 add a,e
 ld l,a
 ld a,($C00F)
 adc a,$40
 ld h,a
 ld a,b
 cp $40
 jp z,M_skip
 cp $42
 jp nz,M_store
 ld a,(hl)
 cp $40
 jp nz,M_skip
M_store: ld (hl),b
M_skip: ld a,e
 add a,16
 ld ($C00A),a
 ld b,0
 ld a,($C008)
 ld e,a
 ld hl,$C10E
 srl (hl)
 inc l
 dec (hl)
 bit 7,(hl)
 jp z,M_loop
 jp L7_C888
M_slow:
SLOW""")

# a column of the scene, thirteen squares, turned into tiles and colours (column in runtime.py)
native(0xFED3, "STX:zpg LDA:abx AND:imm STA:zpg ASL ROL ROL ASL TAY LDA:aby STA:zpg LDA:aby STA:zpg LDA:abx AND:imm ASL ASL STA:zpg LDA:abs AND:imm EOR:imm ASL ADC:zpg TAY LDX:zpg LDA:iny STA:abx INY LDA:iny STA:abx LDY:zpg LDA:zpg BNE:rel", """
 jp column
""")

# the map of the world is packed: so many squares of one kind
native(0x8C39, "STA:abx INX CPX:zpg BNE:rel", """
 push de
 ld b,a
 ld a,($C003)
 ld d,a
 ld a,c
 add a,$80
 ld l,a
 ld a,$C4
 adc a,0
 ld h,a
M_loop: ld (hl),b
 inc hl
 inc c
 ld a,c
 cp d
 jp nz,M_loop
 ld a,b
 pop de
 ld b,0
 jp L0_8C41
""", 0)
native(0x8C02, "STA:abx DEX BPL:rel", """
 ld hl,$C48B
 add hl,bc
M_loop: ld (hl-),a
 dec c
 bit 7,c
 jp z,M_loop
 jp L0_8C08
""", 0)
native(0x8A4D, "LDA:aby STA:aby DEY BPL:rel", """
 push bc
 ld a,e
 ld b,a
 add a,$10
 ld e,a
 ld d,$C4
 ld a,b
 add a,$70
 ld l,a
 ld h,$C4
M_loop: ld a,(hl-)
 ld (de),a
 dec e
 dec b
 bit 7,b
 jp z,M_loop
 ld e,b
 ld d,0
 pop bc
 jp L0_8A56
""", 0)

# timers count down to 0
native(0xC177, "LDA:abx BEQ:rel", """
 ld hl,$C501
 add hl,bc
 inc c
M_timer: ld a,(hl)
 and a
 jp z,M_done
 dec (hl)
M_done: dec hl
 dec c
 jp nz,M_timer
 dec c
 jp L7_C182
""")

# the random numbers: nine bytes shifted as one
native(0xC19B, "ROR:abx INX DEY BNE:rel", """
 ld b,a
 ldh a,($FF80)
 ld l,c
 ld h,0
 push de
 ld de,$C51A
 add hl,de
 pop de
 rra
M_byte: rr (hl)
 inc hl
 inc c
 dec e
 jp nz,M_byte
 sbc a,a
 ldh ($FF80),a
 ld a,b
 ld b,0
 jp L7_C1A2
""")


def replace(key, x, ordinary, table):
    """The lines for a block, or None; table(address) asks for a copy of a table in this bank."""
    if key not in NATIVE or x.choice: return None
    shape, code = NATIVE[key]
    if key[1] == 0xE1BE:                                       # the routine it calls in the banks must be the one it stands for
        prg = x.code.prg; same = [("PHA", "imp", None), ("AND", "imm", 0xC0), ("CLC", "imp", None)] + [("ROL", "acc", None)] * 3 + [("TAY", "imp", None), ("DEY", "imp", None), ("PLA", "imp", None), ("CMP", "aby", None), ("RTS", "imp", None)]
        for b in range(1, 6):
            a = 0x850C
            for want in same:
                i = prg.ins(b, a)
                if not i or i[:2] != want[:2] or want[2] is not None and i[2] != want[2]: return None
                a += i[3]
            if not 0x8000 <= prg.word(b, 0x8517) < 0x9F00: return None
    if " ".join(i[0] + ("" if i[1] in ("imp", "acc") else ":" + i[1]) for _, i in x.ins) != shape: return None
    lines = []
    for line in code.strip().split("\n"):
        line = line.strip()
        if line == "SLOW": lines += ordinary[1:]; continue
        for w in line.replace(",", " ").replace("^", " ").split():
            if w[:3] == "T7_": table(int(w[3:], 16))
        name, colon, rest = line.partition(": ") if ":" in line else ("", "", line)
        if line.endswith(":"): lines.append(line.replace("M_", f"M{key[1]:X}_")); continue
        if colon: lines.append(name.replace("M_", f"M{key[1]:X}_") + ":")
        lines.append(rest.replace("M_", f"M{key[1]:X}_"))
    return ordinary[:1] + lines

# the square of the map in one column: the rows are lists of runs, a byte each, with the length and the kind of square
native(0x892D, "JSR:abs", """
 ld a,($C00F)
 sub $60
 cp $20
 jp nc,M_slow
 add a,$A0
 ld h,a
 ld a,($C00E)
 ld l,a
 add hl,de
 push bc
 ld a,($C076)
 ld c,a
 ld a,($C003)
 ld b,a
M_loop: ld a,(hl+)
 ld d,a
 swap a
 and $0F
 scf
 adc a,b
 ld b,a
 inc e
 cp c
 jp c,M_loop
 ld ($C003),a
 ld a,d
 and $0F
 ld ($C002),a
 ld d,0
 pop bc
 jp L0_8935
M_slow:
SLOW""", bank=0)
