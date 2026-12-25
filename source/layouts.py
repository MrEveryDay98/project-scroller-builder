"""How the menus and windows of the NES's 32-column screen are laid out on the Game Boy's 20 by 18 squares.

A layout is 18 rows, each a NES row and the list of the 20 NES columns to show in it. Only empty squares are left out.
Row BAR and BAR + 1 are the status bar; row or column None is black."""
BAR = 0xFD
none = [None]


def run(a, b): return list(range(a, b + 1))


FRAME = run(2, 20) + [29]                                              # both ends of the wide frame, and text at its left
DATA = run(2, 14) + [16, 18, 20, 22, 24, 26, 29]            # cursor, Link, name, three levels
HEAD = [2, 3, 6] + run(7, 12) + [14, 15] + run(18, 24) + [28, 29]     # the words above them
MIDDLE = run(6, 25)
KEYS = [4] + none * 3 + list(range(6, 28, 2)) + none * 4 + [28]        # letters without the gaps between them
KEYFRAME = [4] + [10] * 18 + [28]
BOX = none + [6] + run(8, 24) + [26]
PANE = none * 3 + run(14, 27) + none * 3
FULL = run(0, 19)

SELECT = [(3, MIDDLE), (4, FRAME), (6, HEAD), (7, FRAME)] + [(r, DATA) for r in run(8, 15)] + [(18, FRAME), (19, FRAME), (21, FRAME), (22, FRAME), (25, FRAME), (23, FRAME)]      # 25: OPTIONS, from pause.py
REGISTER = [(2, run(5, 24)), (3, MIDDLE), (5, HEAD)] + [(r, DATA) for r in (6, 7, 8, 9, 10, 11, 13, 14)] + [(15, MIDDLE), (16, KEYFRAME)] + [(r, KEYS) for r in (18, 20, 22, 24)] + [(26, KEYFRAME)]
COPY = [(2, MIDDLE), (3, MIDDLE), (5, HEAD)] + [(r, DATA) for r in run(6, 14)] + [(16, FRAME)] + [(r, BOX) for r in (19, 21, 23, 25, 27)]
GO_ON = [(None, FULL)] * 7 + [(6, MIDDLE), (None, FULL), (8, MIDDLE)] + [(None, FULL)] * 8
LEVEL = [(BAR, FULL), (BAR + 1, FULL), (None, FULL)] + [(r, PANE) for r in (6, 8, 10, 11, 12, 14, 15, 16, 17, 19, 20, 21, 22, 24, 25)]
ALL = [SELECT, REGISTER, COPY, GO_ON, LEVEL]


def tables():
    """Bytes for the bank of the start-up code: at 0, 256 bytes a layout; at $800, 64 bytes a list of columns."""
    lists, out = [], bytearray(b"\xFF" * 0x1000)
    for n, layout in enumerate(ALL):
        if len(layout) != 18: raise ValueError(f"layout {n} has {len(layout)} rows")
        for y, (row, cols) in enumerate(layout):
            if len(cols) != 20: raise ValueError(f"layout {n}, row {y} has {len(cols)} columns")
            if cols not in lists: lists.append(cols)
            out[n * 256 + y] = 0xFF if row is None else row; out[n * 256 + 32 + y] = lists.index(cols)
            if row is not None and row < 32: out[n * 256 + 64 + row] = y      # where a NES row went
        for row in range(31):                                  # a cursor begins half a square above its line
            if out[n * 256 + 64 + row] == 0xFF and 0 < out[n * 256 + 65 + row] < 18: out[n * 256 + 64 + row] = out[n * 256 + 65 + row] - 1
    if len(lists) > 32: raise ValueError("too many lists of columns")
    for n, cols in enumerate(lists):
        for x, c in enumerate(cols):
            out[0x800 + n * 64 + x] = 64 if c is None else c
            if c is not None and out[0x820 + n * 64 + c] == 0xFF: out[0x820 + n * 64 + c] = x      # where a column went
    return bytes(out)


CODE = """
cold_choose: ld b,0
 ld a,($C736)
 cp 3
 jr nc,ch1
 ld c,a
 ld a,($C76C)
 cp 2
 jr nc,ch_known
 ld b,c
 inc b
 jr ch_known
ch1: cp $0A
 jr nz,ch_not_saving
 ldh a,($A1)
 and a
 jr nz,ch_known
 ldh a,($B1)
 cp 4
 jr nz,ch_known
 ld b,a
 jr ch_known
ch_not_saving: cp 9
 jr nz,ch2
 ld b,4
 jr ch_known
ch2: cp $0B
 jr nz,ch_known
 ldh a,($BF)
 and a
 jr z,ch_known
 ldh a,($B1)
 and a
 ret nz
 ld hl,$CADA
 ldh a,($BF)
 cp 5
 jr nz,ch_early
 inc (hl)
 ld a,(hl)
 cp 7
 jr nc,ch_open
 ret
ch_early: ld (hl),0
 ret
ch_open: ld (hl),0
 ld a,($C74C)
 and a
 ret z
 ld b,5
ch3: ldh a,($90)
 add a,8
 ld c,a
 ldh a,($8F)
 jr nc,ch4
 inc a
ch4: rrca
 rr c
 ld a,c
 srl a
 srl a
 and 62
 ld ($CAD3),a
 add a,a
 add a,a
 add a,a
 ld c,a
 ldh a,($90)
 sub c
 ld ($CAD4),a
 jr ch_set
ch_known: xor a
 ld ($CAD3),a
 ld ($CAD4),a
ch_set: ldh a,($B1)
 cp b
 ret z
 dec a
 cp 4
 jr c,ch_black
 ld a,b
 dec a
 cp 4
 jr nc,ch_change
ch_black: push bc
 ld a,5
 call blackout
 pop bc
ch_change: ldh a,($A1)
 ld c,a
 ld a,b
 ld ($CADB),a
 and a
 jr z,ch_drawn
 bit 0,c
 jr nz,ch_drawn
 push af
 call cold_all
 pop af
ch_drawn:
 ldh ($B1),a
 ld a,8
 ldh ($B0),a
 ret
cold_all: ld a,($CADB)
 dec a
 call z,to_row
 ldh a,($4F)
 push af
 xor a
ch_rows: push af
ch_wait: ldh a,($44)
 sub 17
 cp 100
 jr nc,ch_wait
 ld a,6
 ldh ($FF),a
 pop af
 push af
 call cold_row
 ld a,7
 ldh ($FF),a
 pop af
 inc a
 cp 18
 jr nz,ch_rows
 pop af
 ldh ($4F),a
 ld a,7
 ldh ($FF),a
 ret
cold_field: ldh a,($FF)
 push af
 ld a,6
 ldh ($FF),a
 ldh a,($4F)
 push af
 call pal_bit
 ld ($CAC9),a
 ld b,0
 ldh a,($98)
 and a
 jr nz,cf_side
 ldh a,($A2)
 cp 3
 jr nz,cf_side
 xor a
 ld ($CAC7),a
 jr cf_row
cf_side: ldh a,($9D)
 and 31
 ld ($CAC7),a
cf_row: ld a,b
 ld c,a
 ldh a,($98)
 and a
 jr nz,cf_scene
 ldh a,($A2)
 cp 3
 jr nz,cf_scene
 ldh a,($AC)
 add a,b
 cp 60
 jr c,cf_in
 sub 60
cf_in: ld c,a
 ld d,0
 sub 30
 jr c,cf_at
 ld c,a
 ld d,4
 jr cf_at
cf_scene: ldh a,($9D)
 and 32
 rrca
 rrca
 rrca
 ld d,a
cf_at: ld a,c
 rrca
 rrca
 rrca
 ld l,a
 and 3
 or d
 or $D0
 ld h,a
 ld a,l
 and $E0
 ld l,a
 push hl
 push bc
 ld de,$C8A0
 ld b,32
 call cf_copy
 pop bc
 pop hl
 ld a,($CAC7)
 and a
 jr z,cf_tiles
 push hl
 push bc
 ld b,a
 ld a,h
 xor 4
 ld h,a
 ld de,$C8A0
 call cf_copy
 pop bc
 pop hl
cf_tiles: ld a,b
 and a
 jr z,cf_colours
 ld a,($CE34)
 cp 5
 jr z,cf_colours
 bit 0,c
 jr nz,cf_keep
cf_colours: ld de,$C8C0
 call cf_attrs
 ld a,($CE34)
 cp 5
 call z,cf_map
 ld a,($CAC7)
 and a
 jr z,cf_keep
 ld a,h
 xor 4
 ld h,a
 ld de,$C8E0
 call cf_attrs
 push bc
 ld a,($CAC7)
 ld b,a
 ld hl,$C8E0
 ld de,$C8C0
 call cf_copy
 pop bc
cf_keep: ld a,3
 ldh ($70),a
 ld a,b
 rrca
 rrca
 rrca
 ld e,a
 and 3
 or $D0
 ld d,a
 ld a,e
 and $E0
 ld e,a
 push bc
 push de
 ld hl,$C8A0
 ld b,32
 call cf_copy
 pop de
 set 2,d
 ld b,32
 call cf_copy
 pop bc
 ld a,2
 ldh ($70),a
 inc b
 ldh a,($98)
 and a
 ld a,b
 jr nz,cf_thirty
 ldh a,($A2)
 cp 3
 ld a,b
 jr nz,cf_thirty
 cp 32
 jp nz,cf_row
 jr cf_send
cf_thirty: cp 30
 jp nz,cf_row
cf_send: ld a,3
 ldh ($70),a
 xor a
 ldh ($4F),a
 ld a,$D0
 call cf_dma
 ld a,1
 ldh ($4F),a
 ld a,$D4
 call cf_dma
 ld a,2
 ldh ($70),a
 pop af
 ldh ($4F),a
 pop af
 ldh ($FF),a
 ret
cf_dma: ldh ($51),a
 xor a
 ldh ($52),a
 ldh ($54),a
 ld a,$18
 ldh ($53),a
 ld a,b
 add a,a
 dec a
 or $80
 ldh ($55),a
cf_wait: ldh a,($55)
 inc a
 jr nz,cf_wait
 ret
cf_copy: ld a,(hl+)
 ld (de),a
 inc e
 dec b
 jr nz,cf_copy
 ret
cf_map: push bc
 push hl
 ld hl,$C8A0
 ld de,$C8C0
 ld b,$CD
cm_cell: ld a,(hl+)
 ld c,a
 ld a,(bc)
 and a
 jr z,cm_usual
 ld (de),a
cm_usual: inc e
 ld a,l
 cp $C0
 jr nz,cm_cell
 pop hl
 pop bc
 ret
cf_attrs: push bc
 push hl
 ld a,c
 and 2
 ldh ($A6),a
 ld a,c
 and $1C
 add a,a
 or $C0
 ld l,a
 ld a,h
 or 3
 ld h,a
 ld a,($CAC9)
 ld c,a
 ld b,8
ca_byte: ldh a,($A6)
 and a
 ld a,(hl+)
 jr z,ca_upper
 swap a
ca_upper: push af
 and 3
 or c
 ld (de),a
 inc e
 ld (de),a
 inc e
 pop af
 rrca
 rrca
 and 3
 or c
 ld (de),a
 inc e
 ld (de),a
 inc e
 dec b
 jr nz,ca_byte
 pop hl
 pop bc
 ret
pal_bit: ldh a,($B3)
 and a
 ldh a,($8F)
 jr z,pb_now
 ldh a,($B5)
pb_now: and $10
 rrca
 ret
cold_refresh: ldh a,($B1)
 cp 7
 ret nc
 cp 6
 ld b,8
 jr nz,rf_open
 dec b
rf_open: ldh a,($BF)
 cp b
 ret nc
 ld a,6
 ldh ($FF),a
 ldh a,($B2)
 call cold_row
 ldh a,($B2)
 inc a
 cp 18
 jr c,rf_a
 xor a
rf_a: ldh ($B2),a
 ldh a,($B1)
 cp 4
 ret nz
 ld a,($C736)
 cp $0A
 ret nz
 ld a,1
 ldh ($4F),a
 ld hl,$9CE9
sv_colour: ldh a,($41)
 and 2
 jr nz,sv_colour
 ld a,(hl)
 ld c,a
 ld hl,$9DA5
 ld b,10
sv_attr: ldh a,($41)
 and 2
 jr nz,sv_attr
 ld (hl),c
 inc l
 dec b
 jr nz,sv_attr
 xor a
 ldh ($4F),a
 ld hl,$9DA5
 ld de,saved_text
sv_next: ld a,(de)
 and a
 ret z
 ld c,a
sv_tile: ldh a,($41)
 and 2
 jr nz,sv_tile
 ld (hl),c
 inc l
 inc de
 jr sv_next
saved_text: db $E0,$DA,$E6,$DE,$F4,$EC,$DA,$EF,$DE,$DD,0
cold_row: ld c,a
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 or $9C
 ld h,a
 push hl
 ld a,$60
 ld ($CAD6),a
 ld a,($CADB)
 dec a
 add a,LAYOUT_HI
 ld h,a
 ld l,c
 ld a,(hl)
 ld ($CAD1),a
 cp $FD
 jr z,row_bar
 cp $FE
 jr z,row_bar
 ld a,l
 add a,32
 ld l,a
 ld a,(hl)
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 add a,LAYOUT_HI+8
 ld h,a
row_cell: push hl
 ld a,($CAD1)
 inc a
 ld a,64
 jr z,row_black
 ld a,(hl)
row_black: call cold_cell
 call cold_keep
 pop hl
 inc hl
 cp $88
 jr nz,row_cell
 jr row_show
row_bar: sub $FD
 ld hl,hud_table+1
 jr z,bar_first
 ld de,40
 add hl,de
bar_first: ld a,($CAD3)
 push af
 xor a
 ld ($CAD3),a
bar_cell: push hl
 ld a,(hl)
 ld c,a
 rlca
 rlca
 rlca
 and 7
 ld ($CAD1),a
 ld a,c
 and 31
 call cold_cell
 call cold_keep
 pop hl
 inc hl
 inc hl
 cp $88
 jr nz,bar_cell
 pop af
 ld ($CAD3),a
row_show: pop hl
 xor a
 ldh ($4F),a
 ld de,$CA60
 call row_put
 ld a,l
 sub 20
 ld l,a
 ld a,1
 ldh ($4F),a
 ld de,$CA61
 call row_put
 xor a
 ldh ($4F),a
 ret
row_put: ld b,20
rp1: ld a,(de)
 ld c,a
rp2: ldh a,($41)
 and 2
 jr nz,rp2
 ld (hl),c
 inc l
 inc e
 inc e
 dec b
 jr nz,rp1
 ret
cold_keep: ld a,($CAD6)
 ld l,a
 ld h,$CA
 ld (hl),d
 inc l
 ld (hl),e
 inc l
 ld a,l
 ld ($CAD6),a
 ret
cold_cell: cp 64
 jr nc,cell_black
 ld hl,$CAD3
 add a,(hl)
 and 63
 ld b,a
 ld a,($CAD1)
 ld c,a
 rrca
 rrca
 rrca
 ld l,a
 and 3
 or $D0
 ld h,a
 bit 5,b
 jr z,cell1
 set 2,h
cell1: ld a,l
 and $E0
 ld l,a
 ld a,b
 and 31
 or l
 ld l,a
 ld d,(hl)
 ld a,h
 or 3
 ld h,a
 ld a,c
 and $1C
 add a,a
 or $C0
 ld l,a
 ld a,b
 rrca
 rrca
 and 7
 or l
 ld l,a
 ld a,(hl)
 bit 1,c
 jr z,cell2
 swap a
cell2: bit 1,b
 jr z,cell3
 rrca
 rrca
cell3: and 3
 call attr_bits
 ld e,a
 jr cell_dark
cell_black: ld d,$F4
 xor a
 call attr_bits
 ld e,a
 jr cell_dark
cell_dark: ld a,($CADB)
 cp 5
 ret nz
 set 2,e
 ret
cold_fresh: ldh a,($A1)
 and a
 jr z,fr_lit
 xor a
 ld ($CEFE),a
 ret
fr_lit: ldh a,($BF)
 and a
 ret nz
 ldh a,($A3)
 inc a
 ret nz
 ld a,($CEFE)
 dec a
 ld ($CEFE),a
 ld b,a
 ld a,($CEFC)
 add a,b
 ld c,a
 ldh a,($9D)
 ld b,a
 ld a,c
 sub b
 and 31
 add a,b
 and 63
 ldh ($A3),a
 ret
cold_panel: ldh a,($A1)
 and a
 jr nz,pn_forget
 ld a,($C74C)
 cp 2
 jr c,pn_close
 ld a,1
 ldh ($BA),a
 ld a,($C524)
 and a
 ret z
 cp 6
 jr nc,pn_open
 cp 2
 ret nz
 ld a,($C72C)
 add a,$78
 ld c,a
 ld a,($C72A)
 adc a,0
 and 1
 rrca
 srl c
 srl c
 srl c
 rrca
 rrca
 or c
 and $3E
 ld ($CE3E),a
 ldh a,($99)
 add a,28
 rrca
 rrca
 rrca
 and 31
 ld ($CEFC),a
 ldh a,($9A)
 add a,27
 rrca
 rrca
 rrca
 and 31
 ld ($CEFD),a
 call pn_shape
 xor a
 jr pn_all
pn_open: ld a,($CE3F)
 and a
 ret nz
 inc a
 ld ($CE3F),a
 ld b,12
 jr pn_blast
pn_close: ld a,($CE3F)
 and a
 jr z,pn_forget
 ld b,2
 call pn_blast
 ld a,14
 ld ($CEFE),a
pn_forget: xor a
 ld ($CE3F),a
 ldh ($BA),a
 ret
pn_blast: ldh a,($44)
 sub 90
 cp 14
 jr nc,pn_blast
 ld a,b
pn_all: ldh ($8B),a
 ldh a,($4F)
 push af
 ld c,0
pn_row: ld a,($CEFD)
 add a,c
 and 31
 rrca
 rrca
 rrca
 ld l,a
 and 3
 or $98
 ld h,a
 ld a,l
 and $E0
 ld l,a
 ld a,($CEFC)
 or l
 ld l,a
 ldh a,($8B)
 and a
 jr nz,pn_known
 ld a,2
pn_known: add a,c
 rrca
 rrca
 rrca
 ld e,a
 and 3
 or $9C
 ld d,a
 ld a,e
 and $E0
 ld e,a
 xor a
 ldh ($4F),a
 call pn_line
 ld a,1
 ldh ($4F),a
 call pn_line
 inc c
 ld a,c
 cp 8
 jr nz,pn_row
 pop af
 ldh ($4F),a
 ret
pn_line: push bc
 push de
 push hl
 ld c,14
 ldh a,($8B)
 and a
 jr z,pn_keep
pn_cell: di
pn_w1: ldh a,($41)
 and 2
 jr nz,pn_w1
 ld a,(de)
 ld (hl),a
 ei
 inc e
 ld a,l
 ld b,a
 inc a
 xor b
 and 31
 xor b
 ld l,a
 dec c
 jr nz,pn_cell
 jr pn_done
pn_keep: di
pn_w2: ldh a,($41)
 and 2
 jr nz,pn_w2
 ld a,(hl)
 ld (de),a
 ei
 inc e
 ld a,l
 ld b,a
 inc a
 xor b
 and 31
 xor b
 ld l,a
 dec c
 jr nz,pn_keep
pn_done: pop hl
 pop de
 pop bc
 ret
pn_shape: ldh a,($4F)
 push af
 xor a
 call attr_bits
 or $84
 ld e,a
 ld b,0
pn_side: ld a,b
 add a,12
 rrca
 rrca
 rrca
 ld l,a
 and 3
 or $9C
 ld h,a
 ld a,l
 and $E0
 ld l,a
 push bc
 ld a,b
 ld bc,$CAF4
 ld d,$CC
 and a
 jr z,pn_edge
 cp 7
 jr nz,pn_go
pn_edge: ld c,$CB
 ld d,$CA
pn_go: ld b,d
 call pn_set
 ld b,c
 ld a,12
pn_more: push af
 call pn_set
 pop af
 dec a
 jr nz,pn_more
 ld b,d
 call pn_set
 pop bc
 inc b
 ld a,b
 cp 8
 jr nz,pn_side
 pop af
 ldh ($4F),a
 ret
pn_set: di
 xor a
 ldh ($4F),a
pn_w3: ldh a,($41)
 and 2
 jr nz,pn_w3
 ld (hl),b
 ld a,1
 ldh ($4F),a
pn_w4: ldh a,($41)
 and 2
 jr nz,pn_w4
 ld (hl),e
 xor a
 ldh ($4F),a
 ei
 inc l
 ret
cold_sprites: ld hl,$C200
 ld a,($CBF6)
 and a
 jr z,ls_begin
 ld (hl),196
ls_begin:
 ldh a,($D8)
 ld d,a
 ld e,0
 ldh a,($8E)
 and $10
 jp z,ls_rest
ls_one: ld a,(hl)
 cp $EF
 jr nc,ls_skip
 cp 32
 jr nc,ls_field
 ldh a,($B1)
 cp 5
 ld a,(hl)
 jr c,ls_field
 cp 15
 jr c,ls_skip
 inc a
 ld (de),a
 ld b,16
 ld a,l
 cp $F8
 jr nz,ls_bar
 ld b,8
ls_bar: inc l
 inc l
 inc l
 ld a,(hl)
 cp 96
 jr nc,ls_out
 sub b
 jr c,ls_out
 add a,8
 jr ls_put
ls_field: inc a
 ld c,a
 push hl
 rrca
 rrca
 rrca
 and 31
 add a,64
 ld l,a
 ldh a,($B1)
 dec a
 add a,LAYOUT_HI
 ld h,a
 ld a,(hl)
 cp $FF
 jr z,ls_none
 ld b,a
 add a,32
 ld l,a
 ld a,(hl)
 ld ($CAD7),a
 ld a,b
 add a,a
 add a,a
 add a,a
 ld b,a
 ld a,c
 and 7
 add a,b
 add a,16
 ld (de),a
 pop hl
 inc l
 inc l
 inc l
 ld a,($CAD4)
 add a,(hl)
 ld c,a
 push hl
 ld a,($CAD7)
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 add a,LAYOUT_HI+8
 ld h,a
 ld a,c
 rrca
 rrca
 rrca
 and 31
 add a,32
 add a,l
 ld l,a
 ld a,(hl)
 pop hl
 cp $FF
 jr z,ls_out
 add a,a
 add a,a
 add a,a
 ld b,a
 ld a,c
 and 7
 add a,b
 add a,8
ls_put: call sp_rest_of
 ld a,e
 cp 160
 ret z
 ld a,l
 and a
 jr nz,ls_one
 jr ls_rest
ls_none: pop hl
 jr ls_skip
ls_out: ld a,l
 and $FC
 ld l,a
ls_skip: ld a,l
 add a,4
 ld l,a
 jr nz,ls_one
ls_rest: xor a
 ld (de),a
 inc e
 inc e
 inc e
 inc e
 ld a,e
 cp 160
 jr c,ls_rest
 ldh ($A7),a
 ret
"""
