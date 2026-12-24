"""The opening story in letters 6 dots wide, so that the NES's 27 letters fit the Game Boy's 160 dots.

Every line in sight is drawn into 20 tiles of its own when it scrolls in, from the text the game wrote and from its own
font, narrowed by the builder. $CB00-$CB3F four letters, $CB40 seven places: row and sum of the text, $CB50 which are
in sight, $CB58-$CB62 scratch, $CB70-$CB9F three finished tiles."""
FIRST, LETTERS = 3, 27


def glyph(tile):
    """One letter made two dots narrower. Its body (colour 1) loses the two columns most like their neighbours; its
    shadow (colour 2: every dot right of, below or diagonally below the body) is then put back as the game has it."""
    body = [[tile[y] >> 7 - x & 1 for x in range(8)] for y in range(8)]; columns = [[body[y][x] for y in range(8)] for x in range(8)]
    for _ in range(2):
        cost = lambda x: min(sum(a != b for a, b in zip(columns[x], columns[n])) for n in (x - 1, x + 1) if 0 <= n < len(columns) - 1)
        columns.pop(min(range(1, len(columns) - 2), key=lambda x: (cost(x), abs(x - 3))))
    at = lambda x, y: x >= 0 and y >= 0 and columns[x][y]
    row = lambda y, dot: sum(dot(x, y) << 7 - x for x in range(6))
    shade = lambda x, y: int(not at(x, y) and bool(at(x - 1, y) or at(x, y - 1) or at(x - 1, y - 1)))
    return b"".join(bytes((row(y, at), row(y, shade))) for y in range(8))


def font(chr_, bank):
    """All 256 tiles of a 4 KB graphics bank."""
    return b"".join(glyph(chr_[bank * 4096 + t * 16:][:16]) for t in range(256))


CODE = """
cold_low: ldh a,($4F)
 push af
 ld a,1
 ldh ($4F),a
 ld hl,$8000
 ld de,$9000
cl1: ei
 nop
 di
 ldh a,($41)
 and 2
 jr nz,cl1
 ld a,(hl+)
 ei
 ld b,a
cl2: ei
 nop
 di
 ldh a,($41)
 and 2
 jr nz,cl2
 ld a,b
 ld (de),a
 ei
 inc de
 ld a,h
 cp $88
 jr nz,cl1
 ld hl,$CB40
 ld b,14
 ld a,$FF
cl3: ld (hl+),a
 dec b
 jr nz,cl3
 pop af
 ldh ($4F),a
 ret
cold_narrow: ldh a,($4F)
 push af
 ld hl,$CB50
 ld b,7
 xor a
na1: ld (hl+),a
 dec b
 jr nz,na1
 ldh a,($AC)
 add a,6
 cp 60
 jr c,na2
 sub 60
na2: ld ($CB58),a
 ld a,14
 ld ($CB59),a
na3: call narrow_row
 jr c,na_out
 ld a,($CB58)
 inc a
 cp 60
 jr c,na4
 xor a
na4: ld ($CB58),a
 ld a,($CB59)
 dec a
 ld ($CB59),a
 jr nz,na3
 ld hl,$CB50
 ld de,$CB40
 ld b,7
na5: ld a,(hl+)
 and a
 jr nz,na6
 dec a
 ld (de),a
na6: inc e
 inc e
 dec b
 jr nz,na5
na_out: pop af
 ldh ($4F),a
 ret
narrow_row: ld a,($CB58)
 ld c,a
 ld d,$D0
 sub 30
 jr c,nr1
 ld c,a
 ld d,$D4
nr1: ld a,c
 rrca
 rrca
 rrca
 ld e,a
 and 3
 or d
 ld d,a
 ld a,e
 and $E0
 add a,FIRST
 ld e,a
 ld ($CB5F),a
 ld a,d
 ld ($CB60),a
 ld hl,0
 ld b,LETTERS
nr2: ld a,(de)
 ld c,a
 add a,l
 rlca
 ld l,a
 ld a,c
 cp $DA
 jr c,nr3
 cp $F4
 jr nc,nr3
 inc h
nr3: inc e
 dec b
 jr nz,nr2
 ld a,l
 ld ($CB5A),a
 ld a,h
 cp 4
 jr nc,nr_text
 and a
 ret
nr_text: ld a,($CB58)
 ld d,a
 ld hl,$CB40
 ld b,0
nr4: ld a,(hl)
 cp d
 jr z,nr_have
 inc l
 inc l
 inc b
 ld a,b
 cp 7
 jr nz,nr4
 ld hl,$CB40
 ld b,0
nr5: ld a,(hl)
 inc a
 jr z,nr_draw
 inc l
 inc l
 inc b
 ld a,b
 cp 7
 jr nz,nr5
 and a
 ret
nr_have: inc l
 ld a,($CB5A)
 cp (hl)
 jr z,nr_kept
 dec l
 jr nr_draw
nr_kept: ld a,b
 add a,$50
 ld l,a
 ld (hl),1
 and a
 ret
nr_draw: ld (hl),d
 inc l
 ld a,($CB5A)
 ld (hl),a
 ld a,b
 add a,$50
 ld l,a
 ld (hl),1
 ld a,b
 cp 6
 jr z,nr_last
 add a,a
 add a,a
 ld c,a
 add a,a
 add a,a
 add a,c
 ld c,0
 jr nr6
nr_last: ld a,86
 ld c,1
nr6: ld ($CB5B),a
 ld l,a
 ld a,c
 ld ($CB5C),a
 ldh ($4F),a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 add a,$90
 ld h,a
 ld a,l
 ld ($CB5D),a
 ld a,h
 ld ($CB5E),a
 ld a,7
 ld ($CB61),a
nr_group: ld a,($CB5F)
 ld c,a
 ld a,($CB60)
 ld b,a
 ld de,$CB00
nr7: ld a,(bc)
 inc c
 push bc
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 add a,FONT_HI
 ld h,a
 ld b,16
nr8: ld a,(hl+)
 ld (de),a
 inc e
 dec b
 jr nz,nr8
 pop bc
 ld a,e
 cp $40
 jr nz,nr7
 ld a,c
 ld ($CB5F),a
 ld hl,$CB00
nr9: ld d,(hl)
 ld a,l
 add a,16
 ld l,a
 ld b,(hl)
 add a,16
 ld l,a
 ld c,(hl)
 add a,16
 ld l,a
 ld e,(hl)
 push hl
 add a,$40
 ld l,a
 ld a,b
 rlca
 rlca
 and 3
 or d
 ld (hl),a
 ld a,l
 add a,16
 ld l,a
 ld a,c
 swap a
 and 15
 ld d,a
 ld a,b
 add a,a
 add a,a
 or d
 ld (hl),a
 ld a,l
 add a,16
 ld l,a
 ld a,c
 swap a
 and $F0
 ld d,a
 ld a,e
 srl a
 srl a
 or d
 ld (hl),a
 pop hl
 ld a,l
 sub 47
 ld l,a
 cp 16
 jr nz,nr9
 ld a,($CB5D)
 ld l,a
 ld a,($CB5E)
 ld h,a
 ld de,$CB70
 ld a,($CB61)
 cp 1
 ld b,48
 jr nz,nr10
 ld b,32
nr10: ld a,(de)
 ld c,a
nr11: ei
 nop
 di
 ldh a,($41)
 and 2
 jr nz,nr11
 ld a,c
 ld (hl+),a
 ei
 inc e
 dec b
 jr nz,nr10
 ld a,l
 ld ($CB5D),a
 ld a,h
 ld ($CB5E),a
 ld a,($CB61)
 dec a
 ld ($CB61),a
 jr nz,nr_group
 ld a,($CB58)
 call rowaddr
 jr c,nr_end
 ld a,1
 ldh ($4F),a
 ld a,l
 or 16
 ld l,a
nr12: ei
 nop
 di
 ldh a,($41)
 and 2
 jr nz,nr12
 ld a,(hl)
 ei
 and 7
 ld e,a
 ld a,($CB5C)
 add a,a
 add a,a
 add a,a
 or e
 ld e,a
 ld a,l
 and $E0
 or 6
 ld l,a
 ld b,20
nr13: ei
 nop
 di
 ldh a,($41)
 and 2
 jr nz,nr13
 ld (hl),e
 ei
 inc l
 dec b
 jr nz,nr13
 xor a
 ldh ($4F),a
 ld a,($CB5B)
 ld e,a
 ld a,l
 sub 20
 ld l,a
 ld b,20
nr14: ei
 nop
 di
 ldh a,($41)
 and 2
 jr nz,nr14
 ld (hl),e
 ei
 inc e
 inc l
 dec b
 jr nz,nr14
nr_end: scf
 ret
""".replace("FIRST", str(FIRST)).replace("LETTERS", str(LETTERS))
