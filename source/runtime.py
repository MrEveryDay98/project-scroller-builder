"""The part of the Game Boy ROM that stands in for the NES: video, controller, interrupts, calls between banks.

High memory: $80-$83 6502 flags, $84 scratch (TA), $85 NES bank, $86 bank in sight, $87-$8B scratch of the calls,
$8C NMI allowed, $8D NMI running, $8E $2001, $8F $2000, $90/$91 scroll, $92 write toggle, $93/$94 video address,
$95 read buffer, $96 palette changed, $97/$98 split asked for / in use, $99/$9A Game Boy scroll, $9B/$9C camera,
$9D first column on the map, $9E buttons, $9F poll toggle, $A0 graphics bank, $A1 blank, $A2 mirroring, $A3 column to
copy, $A4 place in the status bar, $A5 colours ready, $A6 scratch, $A7 end of the sprites in use, $A8 frames that
passed during an update, up to 3, so the next ones start at once,
$A9 height of the camera for sprites, $AA/$AB bits written to the cartridge chip.
With the NES screens one above the other: $AC first of 60 rows on the map, $AD the map's row for it, $AE rows whose
colours changed; $AF everything has to be copied again. $B0 pieces of the status bar still to copy.
$B1 layout of the menu on the screen (layouts.py), 0 for none; $B2 its next row to copy. $B3 the title's lower half is shown from the second
map, $B4 its next row, $B5 $2000 as it was when
the scroll was set, $B6/$B8 the address of that half, $B7 its
first row of 60, $B9 its second byte follows. $BA someone is talking: the text box is drawn into the scene (cold_panel in layouts.py; $CE3E its column
on the NES screen, $CE3F it is shown, $CEFC/$CEFD its place on the map, $CEFE columns to copy again). $BC/$BB banks that hold the data of the NES bank's first and
second half, $BD/$BE those of bank 7. $BF a window is open, being
opened or closed: the scene behind it stays as it is. $C0 updates until a new picture is shown; until then
nothing is drawn, updates follow each other at once ($C2 set: one without sound, which keeps to the screen's pace) and
cold_field draws all of it at the end. $C1 the
game's mode before. $C3 end of the
other sprite list, $C4-$C6 the recorded sound that plays (samples.py; its timer may interrupt everything except the
loading of graphics, so $86 is always set before the bank is changed for longer). A boss's life, sprites with tile $6E at x 16, goes to the left edge of the screen. $D0-$D7 what is on the screen, taken over at once when an update has ended (show): split, scroll,
menu, title, talking, camera, page of the sprites; $D8 page for the next. Work memory: $C800 and $C900 sprites, $CA00 NES palette, $CA20 its colours, bank 2 at $D000
the two NES screens."""

import samples
SOURCE = samples.TIMER + """
start: di
 ld a,COLDBANK
 ld ($2000),a
 jp cold_start
started: ld a,OPTBANK
 ld ($2000),a
 call $4000
 ld a,1
 ldh ($86),a
 ld ($2000),a
 ld sp,$D000
 ld bc,0
 ld de,0
 xor a
 ei
 call ENTRY_RESET
crash: di
 ld a,COLDBANK
 ld ($2000),a
 jp cold_crash

farcall: ldh ($87),a
 pop hl
far2: ld a,(hl+)
 ld d,a
 ld a,(hl+)
 ld h,(hl)
 ld l,a
farjump: ld a,d
 and a
 jr z,farsame
 ldh a,($86)
 cp d
 jr z,farsame
farpush: push af
 ld a,d
 ldh ($86),a
 ld ($2000),a
 ld d,0
 call callhl
farret: ldh ($87),a
 pop af
 ldh ($86),a
 ld ($2000),a
 ldh a,($87)
 ret
farsame: ld d,0
callhl: ldh a,($87)
 jp hl
farprg: ldh ($87),a
 pop hl
farprg2: ldh a,($85)
 ld d,a
 add a,a
 add a,d
 add a,l
 ld l,a
 jr nc,far2
 inc h
 jr far2
dispatch: ld e,a
 xor a
 ldh ($80),a
 ld a,e
 add a,a
 add a,e
 ld d,e
 ld e,a
 ld a,d
 ld d,0
 add hl,de
 add a,a
 add a,2
 ld e,a
 ldh ($87),a
 ld a,(hl)
 inc a
 jr nz,far2
 inc hl
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 jr farprg2
jumpind: ldh ($87),a
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ld a,h
 cp $C0
 jr nc,ji_top
 sub $40
 ld h,a
 ldh a,($85)
 jr ji_look
ji_top: sub $80
 ld h,a
 ld a,7
ji_look: add a,VECBANK
 di
 ld ($2000),a
 ld a,(hl+)
 ld d,a
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ldh a,($86)
 ld ($2000),a
 ei
 cp d
 jr z,farsame
 ld a,d
 and a
 jr z,farsame
 inc a
 jp z,crash
 inc a
 jr z,ji_close
 ldh a,($86)
 jr farpush
ji_close: push bc
 ld a,($C00E)
 ld b,a
 ld a,($C00F)
 ld c,a
 cp $C0
 ldh a,($85)
 jr c,jc_bank
 ld a,7
jc_bank: add a,VECBANK
 di
 ld ($2000),a
 ld hl,$4000
jc_next: ld a,(hl+)
 cp b
 jr nz,jc_skip
 ld a,(hl+)
 cp c
 jr z,jc_found
 dec hl
jc_skip: inc hl
 inc hl
 inc hl
 inc hl
 jr jc_next
jc_found: pop bc
 ld a,(hl+)
 ld d,a
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ldh a,($86)
 ld ($2000),a
 ei
 jp farjump
prgzero: ldh ($87),a
 pop hl
 ldh a,($85)
 add a,a
 add a,l
 ld l,a
 jr nc,pz1
 inc h
pz1: ld a,(hl+)
 ld h,(hl)
 ld l,a
 ldh a,($87)
 jp hl
dropframe: ldh ($87),a
 pop hl
 ld a,l
 ldh ($89),a
 ld a,h
 ldh ($8A),a
 xor a
 ldh ($8B),a
drop_next: pop hl
 ld a,l
 cp FARRET_LO
 jr nz,drop_done
 ld a,h
 cp FARRET_HI
 jr nz,drop_done
 pop af
 ldh ($8B),a
 jr drop_next
drop_done: ldh a,($8B)
 and a
 jr z,drop_plain
 push af
 ld hl,farret
 push hl
drop_plain: ldh a,($89)
 ld l,a
 ldh a,($8A)
 ld h,a
 ldh a,($87)
 jp hl

rdprg: ldh ($88),a
 bit 5,h
 jr nz,rdprg_high
 ldh a,($BC)
 jr rdraw
rdprg_high: ldh a,($BB)
rdraw: di
 ld ($2000),a
 ld l,(hl)
 ldh a,($86)
 ld ($2000),a
 ei
 ldh a,($88)
 ret
rawcopy: ldh a,($BC)
 bit 5,h
 jr z,rc_low
 ldh a,($BB)
rc_low: ldh ($88),a
 ldh a,($86)
 push af
 ldh a,($88)
 ldh ($86),a
 ld ($2000),a
rc_byte: ld a,(hl+)
 ld (de),a
 inc de
 dec bc
 ld a,b
 or c
 jr nz,rc_byte
 pop af
 ldh ($86),a
 ld ($2000),a
 ret
column: ldh a,($86)
 push af
co_one: ld a,c
 ld ($C001),a
 ld hl,$C464
 add hl,bc
 ld d,(hl)
 ldh a,($BC)
 ldh ($86),a
 ld ($2000),a
 ld a,d
 rlca
 rlca
 and 3
 add a,a
 ld l,a
 ld h,$45
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ld ($C00E),a
 ld a,h
 ld ($C00F),a
 ld a,d
 and $3F
 add a,a
 add a,a
 ld ($C002),a
 ld e,a
 ld a,($C740)
 cpl
 and 1
 add a,a
 add a,e
 add a,l
 ld l,a
 ld a,h
 adc a,$C0
 ld h,a
 bit 5,h
 jr z,co_low
 ldh a,($BB)
 ldh ($86),a
 ld ($2000),a
co_low: ld a,(hl+)
 ld b,a
 ld e,(hl)
 ld hl,$C3A7
 ld a,($C000)
 add a,l
 ld l,a
 jr nc,co_put
 inc h
co_put: ld (hl),b
 inc hl
 ld (hl),e
 ld b,0
 ld a,($C004)
 ld e,a
 ld a,d
 and $C0
 ld d,a
 ld a,($C005)
 and a
 ld a,d
 jr nz,co_below
 rrca
 rrca
 bit 0,c
 jr nz,co_next
 swap a
 jr co_colour
co_below: bit 0,c
 jr nz,co_next
 swap a
 jr co_colour
co_next: ld hl,$C004
 inc (hl)
co_colour: ld ($C003),a
 ld d,a
 ld a,e
 add a,$71
 ld l,a
 ld a,$C4
 adc a,b
 ld h,a
 ld a,(hl)
 or d
 ld (hl),a
 ld hl,$C000
 inc (hl)
 inc (hl)
 inc c
 ld a,c
 cp 13
 jp c,co_one
 pop af
 ldh ($86),a
 ld ($2000),a
 ld d,b
 jp swapzero
rdinya: cp 8
 jr nc,rda_far
 or $C0
 ld h,a
 add hl,de
 ld a,(hl)
 ret
rda_far: cp $80
 jr nc,rda_prg
 add a,$40
 ld h,a
 add hl,de
 ld a,(hl)
 ret
rda_prg: cp $C0
 jr nc,rda_top
 sub $40
 ld h,a
 add hl,de
 bit 5,h
 ldh a,($BC)
 jr z,rda_raw
 ldh a,($BB)
rda_raw: di
 ld ($2000),a
 ld l,(hl)
 ldh a,($86)
 ld ($2000),a
 ei
 ld a,l
 ret
rda_top: sub $80
 ld h,a
 add hl,de
 bit 5,h
 ldh a,($BD)
 jr z,rda_raw
 ldh a,($BE)
 jr rda_raw
rdiny: cp 8
 jr nc,rdiny_far
 or $C0
 ld h,a
 add hl,de
 ld l,(hl)
 ldh a,($84)
 ret
rdiny_far: cp $80
 jr nc,rdiny_prg
 add a,$40
 ld h,a
 add hl,de
 ld l,(hl)
 ldh a,($84)
 ret
rdiny_prg: cp $C0
 jr nc,rdiny_top
 sub $40
 ld h,a
 add hl,de
 ldh a,($84)
 jr rdprg
rdiny_top: sub $80
 ld h,a
 add hl,de
 ldh a,($84)
 ldh ($88),a
 bit 5,h
 ldh a,($BD)
 jr z,rdraw
 ldh a,($BE)
 jr rdraw

flagsout: ldh ($84),a
 ldh a,($80)
 and 1
 ld h,a
 ldh a,($81)
 and a
 jr nz,fo1
 set 1,h
fo1: ldh a,($82)
 and $80
 or $30
 or h
 ld h,a
 ldh a,($84)
 ret
flagsin: ldh ($84),a
 ld a,h
 and 1
 ldh ($80),a
 ld a,h
 cpl
 and 2
 ldh ($81),a
 ld a,h
 ldh ($82),a
 ldh a,($84)
 ret
swapzero: xor a
 jr swapprg
swapsaved: ld a,($C769)
swapprg: call swapbank
 xor a
 ldh ($81),a
 ldh ($82),a
 ldh ($80),a
 ret
swapbank: ldh ($85),a
 add a,a
 or $C0
 ld l,a
 ld h,$CB
 ld a,(hl+)
 ldh ($BC),a
 ld a,(hl)
 ldh ($BB),a
 ldh a,($85)
 ret
solid: ld (hl),a
 di
 ldh a,($BC)
 ld ($2000),a
 ld hl,$4517
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ld a,h
 sub $40
 ld h,a
 ld a,(hl+)
 ld ($CBE9),a
 ld a,(hl+)
 ld ($CBEA),a
 ld a,(hl)
 ld ($CBEB),a
 ld a,l
 add a,$FD
 ld l,a
 jr nc,solid1
 inc h
solid1: ld a,(hl)
 ld ($CBE8),a
 ldh a,($86)
 ld ($2000),a
 ei
 ret
setctrl: and 3
 ld h,a
 ldh a,($A2)
 cp h
 ld a,h
 ldh ($A2),a
 jr z,setctrl_same
 ld a,1
 ldh ($AF),a
setctrl_same:
 xor a
 ret
wmapper: push af
 bit 7,a
 jr z,wm_bit
 xor a
 ldh ($AA),a
 ldh ($AB),a
 pop af
 ret
wm_bit: rrca
 ldh a,($AB)
 rra
 ldh ($AB),a
 ldh a,($AA)
 inc a
 ldh ($AA),a
 cp 5
 jr nz,wm_out
 xor a
 ldh ($AA),a
 ldh a,($AB)
 rrca
 rrca
 rrca
 and 31
 bit 6,h
 jr nz,wm_high
 bit 5,h
 jr z,wm_ctrl
 call swapchr
 jr wm_out
wm_ctrl: call setctrl
 jr wm_out
wm_high: bit 5,h
 jr z,wm_out
 call swapbank
wm_out: pop af
 ret
swapchr: srl a
 and 15
 ld h,a
 ldh a,($A0)
 cp h
 ret z
 push bc
 push de
 ld b,a
 ld c,h
 ld a,h
 ldh ($A0),a
 ldh a,($FF)
 push af
 and 2
 ldh ($FF),a
 ldh a,($4F)
 push af
 ld a,b
 swap a
 or c
 ld l,a
 ld a,c
 or $D0
 ld e,a
 ld d,$CB
 ld a,(de)
 ld c,a
 bit 7,b
 jr nz,chr_all
 ld a,PATCHBANK
 ld ($2000),a
 ld a,($CBE0)
 ld h,a
 add hl,hl
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 or h
 jr z,chr_all
 call chr_few
 jr chr_end
chr_all: ld a,$FF
 ld ($CE38),a
 ld a,c
 srl a
 ld d,$40
 jr nc,chr_low
 ld d,$60
chr_low: add a,CHRBANK
 ld ($2000),a
 xor a
 ldh ($4F),a
 call chr_half
 ld a,1
 ldh ($4F),a
 call chr_half
chr_end: ldh a,($86)
 ld ($2000),a
 pop af
 ldh ($4F),a
 pop af
 ldh ($FF),a
 pop de
 pop bc
 xor a
 ret
chr_few: ld a,(hl+)
 ld b,a
 add a,a
 jr nc,cf1
 srl a
 push hl
 ld hl,$CE37
 sub (hl)
 pop hl
 ret z
 ld b,a
cf1: push bc
 ld a,PATCHBANK
 ld ($2000),a
 ld a,(hl+)
 ld e,a
 ld a,(hl+)
 ld d,a
 push hl
 ld a,c
 srl a
 ld h,$40
 jr nc,cf2
 ld h,$60
cf2: add a,CHRBANK
 ld ($2000),a
 ld a,d
 and $1F
 or h
 ld h,a
 ld l,e
 ld a,d
 and $10
 swap a
 ldh ($4F),a
 ld a,d
 and $0F
 or $80
 ld d,a
 ld b,8
cf3: ld c,(hl)
 inc hl
cf4: ldh a,($41)
 and 2
 jr nz,cf4
 ld a,c
 ld (de),a
 inc e
 ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,cf3
 pop hl
 pop bc
 dec b
 jr nz,cf1
 ret
chr_half: ld b,$80
 call chr_2k
 ld b,$88
chr_2k: ld a,d
 ldh ($51),a
 xor a
 ldh ($52),a
 ldh ($54),a
 ld a,b
 ldh ($53),a
 ld a,$FF
 ldh ($55),a
chr_wait: ldh a,($55)
 inc a
 jr nz,chr_wait
 ld a,d
 add a,8
 ld d,a
 ret

r2002split: push af
 ld a,1
 ldh ($97),a
 pop af
r2002: push af
 ldh a,($9F)
 xor $40
 ldh ($9F),a
 or $80
 ld l,a
 xor a
 ldh ($92),a
 pop af
 ret
r4015: ld l,0
 ret
r4017: ld l,$40
 ret
r4016: push af
 ldh a,($9E)
 rlca
 ldh ($9E),a
 and 1
 or $40
 ld l,a
 pop af
 ret
readpads: ld a,1
 call w4016
 call to_keys
 ld d,b
 ldh a,($9E)
 ld ($C0F5),a
 xor a
 ld ($C0F6),a
 ld c,a
 ret
w4016: push af
 and 1
 jr z,w4016_done
 ld a,$20
 ldh ($00),a
 ldh a,($00)
 ldh a,($00)
 cpl
 and 15
 ld h,a
 ld a,$10
 ldh ($00),a
 ldh a,($00)
 ldh a,($00)
 ldh a,($00)
 ldh a,($00)
 cpl
 and 15
 swap a
 ld l,a
 ld a,$30
 ldh ($00),a
 ld a,0
 bit 4,l
 jr z,k1
 or $80
k1: bit 5,l
 jr z,k2
 or $40
k2: bit 6,l
 jr z,k3
 or $20
k3: bit 7,l
 jr z,k4
 or $10
k4: bit 2,h
 jr z,k5
 or $08
k5: bit 3,h
 jr z,k6
 or $04
k6: bit 1,h
 jr z,k7
 or $02
k7: bit 0,h
 jr z,k8
 or $01
k8: ldh ($9E),a
w4016_done: pop af
 ret
w4014: ret
wapu: push af
 ld a,l
 add a,$88
 ld l,a
 ld h,$CA
 pop af
 ld (hl),a
 inc l
 bit 0,l
 ret nz
 bit 1,l
 ret nz
 push af
 ld a,l
 cp $8C
 ld h,1
 jr z,wapu_new
 inc h
 cp $90
 jr z,wapu_new
 ld h,4
 cp $94
 jr z,wapu_new
 ld h,8
 cp $98
 jr nz,wapu_done
wapu_new: ld a,($CAC0)
 or h
 ld ($CAC0),a
wapu_done: pop af
 ret
w2000: ldh ($8F),a
 ldh ($8C),a
 ret
w2001: ldh ($8E),a
 ret
w2005: push af
 ldh a,($92)
 xor 1
 ldh ($92),a
 jr z,w2005_y
 pop af
 ldh ($90),a
 ret
w2005_y: ldh a,($8F)
 ldh ($B5),a
 pop af
 ldh ($91),a
 ret
w2006: push af
 ldh a,($92)
 xor 1
 ldh ($92),a
 jr z,w2006_low
 ldh a,($97)
 and a
 jr z,w2006_high
 ldh a,($B6)
 and a
 jr nz,w2006_high
 ld a,1
 ldh ($B9),a
 pop af
 ldh ($B6),a
 push af
w2006_high: pop af
 ldh ($93),a
 ret
w2006_low: ldh a,($B9)
 and a
 jr z,w2006_plain
 xor a
 ldh ($B9),a
 pop af
 ldh ($B8),a
 push af
w2006_plain: pop af
 ldh ($94),a
 ret
ntplace: ldh a,($93)
 and $0F
 ld h,a
 ldh a,($A2)
 cp 3
 ld a,h
 jr z,nt_h
 and 7
 or $D0
 ld h,a
 ret
nt_h: and 3
 bit 3,h
 jr z,nt_h2
 or 4
nt_h2: or $D0
 ld h,a
 ret
advance: ldh a,($8F)
 bit 2,a
 ld a,1
 jr z,adv1
 ld a,32
adv1: ld h,a
 ldh a,($94)
 add a,h
 ldh ($94),a
 ret nc
 ldh a,($93)
 inc a
 ldh ($93),a
 ret
r2007: push af
 call ntplace
 ldh a,($94)
 ld l,a
 ld h,(hl)
 ldh a,($95)
 ld l,a
 ld a,h
 ldh ($95),a
 push hl
 call advance
 pop hl
 pop af
 ret
w2007: push af
 ldh a,($93)
 and $3F
 cp $3F
 jr z,w2007_pal
 cp $20
 jr c,w2007_done
 ld h,a
 ldh a,($A2)
 cp 3
 jr z,w2007_h
 ld a,h
 and 7
 or $D0
 ld h,a
w2007_to: ldh a,($94)
 ld l,a
 pop af
 push af
 ld (hl),a
 ldh a,($A1)
 and a
 jr nz,w2007_done
 ld a,(hl)
 push bc
 ld c,a
 ldh a,($A2)
 cp 3
 jr z,w2007_row
 ld a,h
 and 3
 cp 3
 jr nz,w2007_tile
 ld a,l
 cp $C0
 jr nc,w2007_attr
w2007_tile: ld a,h
 cp $D0
 jr nz,wt_bar
 ld a,l
 cp 128
 jr nc,wt_bar
 ld a,8
 ldh ($B0),a
wt_bar: ld a,($CE3F)
 and a
 call nz,panel_put
 ldh a,($BF)
 and a
 jr nz,w2007_out
 call hidden
 jr c,w2007_out
 ldh a,($9D)
 ld b,a
 ld a,l
 and 31
 bit 2,h
 jr z,wt1
 or 32
wt1: sub b
 and 63
 cp 32
 jr nc,w2007_out
 ld a,h
 and 3
 or $98
 ld h,a
 di
wt_wait: ldh a,($41)
 and 2
 jr nz,wt_wait
 ld (hl),c
 ei
w2007_out: pop bc
w2007_done: ldh a,($8F)
 bit 2,a
 jr nz,w2007_down
 ldh a,($94)
 inc a
 ldh ($94),a
 jr nz,w2007_end
 ldh a,($93)
 inc a
 ldh ($93),a
w2007_end: pop af
 ret
w2007_down: ldh a,($94)
 add a,32
 ldh ($94),a
 jr nc,w2007_end
 ldh a,($93)
 inc a
 ldh ($93),a
 pop af
 ret
hidden: ldh a,($BA)
 and a
 ret z
 ld a,h
 and 3
 jr z,hd_first
 dec a
 ret nz
 scf
 ret
hd_first: ld a,l
 cp $C0
 ccf
 ret
hidden_attr: ldh a,($BA)
 and a
 ret z
 ld a,l
 sub $C8
 cp $18
 ret
panel_put: ld a,($C524)
 cp 10
 ret nc
 push hl
 ld a,($CE3E)
 ld b,a
 ld a,l
 and 31
 bit 2,h
 jr z,pp_page
 or 32
pp_page: sub b
 dec a
 and 63
 cp 12
 jr nc,pp_out
 inc a
 ld b,a
 ld a,l
 rlca
 rlca
 rlca
 and 7
 ld l,a
 ld a,h
 and 3
 add a,a
 add a,a
 add a,a
 or l
 sub 8
 cp 6
 jr nc,pp_out
 inc a
 ld l,a
 ld a,($CEFD)
 add a,l
 and 31
 rrca
 rrca
 rrca
 ld l,a
 and 3
 or $98
 ld h,a
 ld a,($CEFC)
 add a,b
 and 31
 ld b,a
 ld a,l
 and $E0
 or b
 ld l,a
 di
pp_wait: ldh a,($41)
 and 2
 jr nz,pp_wait
 ld (hl),c
 ei
pp_out: pop hl
 ret
w2007_row: ld a,h
 and 3
 cp 3
 jr nz,wr_tile
 ld a,l
 cp $C0
 jr nc,wr_attr
wr_tile: push hl
 call rowof
 call rowaddr
 pop bc
 jr c,w2007_out
 ld a,c
 and 31
 or l
 ld l,a
 ld a,(bc)
 push bc
 ld c,a
 di
wr_wait: ldh a,($41)
 and 2
 jr nz,wr_wait
 ld (hl),c
 ei
 pop bc
 ld a,($CE34)
 cp 5
 call z,tile_look
 jr w2007_out
tile_look: push de
 ld a,(bc)
 ld e,a
 ld d,$CD
 ld a,(de)
 and a
 jr nz,tl_put
 ld a,b
 or 3
 ld d,a
 ld a,b
 and 3
 swap a
 ld e,a
 ld a,c
 and $80
 swap a
 or e
 ld e,a
 ld a,c
 and $1C
 rrca
 rrca
 or e
 or $C0
 ld e,a
 ld a,(de)
 bit 6,c
 jr z,tl_upper
 swap a
tl_upper: bit 1,c
 jr z,tl_left
 rrca
 rrca
tl_left: and 3
 or 8
tl_put: ld d,a
 di
 ld a,1
 ldh ($4F),a
tl_wait: ldh a,($41)
 and 2
 jr nz,tl_wait
 ld (hl),d
 xor a
 ldh ($4F),a
 ei
 pop de
 ret
wr_attr: ld a,($CE34)
 cp 5
 jr z,wr_block
 ld a,l
 and $38
 rrca
 bit 2,h
 jr z,wr_page
 add a,30
wr_page: ld b,a
 ldh a,($AE)
 cp b
 jr z,w2007_out
 cp $FF
 call nz,attr_rows
 ld a,b
 ldh ($AE),a
 jr w2007_out
wr_block: push de
 ld a,(hl)
 ldh ($8A),a
 ld a,l
 and 7
 add a,a
 add a,a
 ld c,a
 ld a,l
 and 8
 swap a
 or c
 ld c,a
 ld a,l
 and $30
 swap a
 ld b,a
 ld a,h
 and 4
 or b
 or $D0
 ld b,a
 ld e,4
wb_row: push bc
 ld h,b
 ld l,c
 call rowof
 call rowaddr
 pop bc
 push bc
 jr c,wb_next
 ld a,c
 and 31
 or l
 ld l,a
 ld a,e
 cp 3
 ldh a,($8A)
 jr nc,wb_top
 swap a
wb_top: push de
 ld e,a
 call wb_two
 ld a,e
 rrca
 rrca
 call wb_two
 pop de
wb_next: pop bc
 ld a,c
 add a,32
 ld c,a
 jr nc,wb_low
 inc b
wb_low: ld a,b
 and 3
 cp 3
 jr nz,wb_more
 ld a,c
 cp $C0
 jr nc,wb_done
wb_more: dec e
 jr nz,wb_row
wb_done: pop de
 jr w2007_out
wb_two: and 3
 or 8
 ld d,a
 call wb_cell
wb_cell: ld a,(bc)
 push hl
 ld l,a
 ld h,$CD
 ld a,(hl)
 pop hl
 and a
 jr nz,wb_own
 di
 ld a,1
 ldh ($4F),a
wb_wait: ldh a,($41)
 and 2
 jr nz,wb_wait
 ld (hl),d
 xor a
 ldh ($4F),a
 ei
wb_own: inc c
 inc l
 ret
rowof: ld a,l
 rlca
 rlca
 rlca
 and 7
 ld b,a
 ld a,h
 and 3
 add a,a
 add a,a
 add a,a
 or b
 bit 2,h
 ret z
 add a,30
 ret
rowaddr: ld b,a
 ldh a,($AC)
 ld h,a
 ld a,b
 sub h
 jr nc,ra1
 add a,60
ra1: cp 32
 ccf
 ret c
 ld h,a
 ldh a,($AD)
 add a,h
 and 31
 rrca
 rrca
 rrca
 ld h,a
 and $E0
 ld l,a
 ld a,h
 and 3
 or $98
 ld h,a
 ret
attr_rows: push bc
 push de
 push hl
 ld b,4
at1: push bc
 push af
 call copyrow
 pop af
 pop bc
 inc a
 cp 60
 jr c,at2
 xor a
at2: dec b
 jr nz,at1
 pop hl
 pop de
 pop bc
 ret
copyrow: ld c,a
 call rowaddr
 ret c
copyrow_at:
 ldh a,($FF)
 push af
 and 6
 ldh ($FF),a
 ld d,$D0
 ld a,c
 sub 30
 jr c,cr1
 ld c,a
 ld d,$D4
cr1: ld a,c
 rrca
 rrca
 rrca
 ld e,a
 and 3
 or d
 ld d,a
 ld a,e
 and $E0
 ld e,a
cr2: ld a,(de)
 ld b,a
cr3: ldh a,($41)
 and 2
 jr nz,cr3
 ld (hl),b
 inc e
 inc l
 ld a,l
 and 31
 jr nz,cr2
 ld a,($CE34)
 cp 5
 jr z,map_looks
 ld a,l
 sub 32
 ld l,a
 ld a,d
 or 3
 ld d,a
 ld a,c
 and $1C
 add a,a
 or $C0
 ld e,a
 ldh a,($4F)
 push af
 ld a,1
 ldh ($4F),a
cr4: ld a,(de)
 bit 1,c
 jr z,cr5
 swap a
cr5: push bc
 push de
 ld b,a
 and 3
 call attr_bits
 ld d,a
 call cr_two
 ld a,b
 rrca
 rrca
 and 3
 call attr_bits
 ld d,a
 call cr_two
 pop de
 pop bc
 inc e
 ld a,e
 and 7
 jr nz,cr4
 pop af
 ldh ($4F),a
 pop af
 ldh ($FF),a
 ret
map_looks: ld a,l
 sub 32
 ld l,a
 ld a,e
 sub 32
 ld e,a
 ld a,c
 ldh ($89),a
 and $1C
 add a,a
 or $C0
 ldh ($88),a
 ldh a,($4F)
 push af
 ld a,1
 ldh ($4F),a
 ld b,$CD
ml_four: push de
 ld a,d
 or 3
 ld d,a
 ldh a,($88)
 ld e,a
 inc a
 ldh ($88),a
 ld a,(de)
 pop de
 ld c,a
 ldh a,($89)
 and 2
 ld a,c
 jr z,ml_upper
 swap a
ml_upper: ldh ($8A),a
 call ml_two
 ldh a,($8A)
 rrca
 rrca
 ldh ($8A),a
 call ml_two
 ld a,e
 and 31
 jr nz,ml_four
 pop af
 ldh ($4F),a
 pop af
 ldh ($FF),a
 ret
ml_two: call ml_one
ml_one: ld a,(de)
 inc e
 ld c,a
 ld a,(bc)
 and a
 jr nz,ml_own
 ldh a,($8A)
 and 3
 or 8
ml_own: ld c,a
ml_wait: ldh a,($41)
 and 2
 jr nz,ml_wait
 ld (hl),c
 inc l
 ret
cr_two: call cr_one
cr_one: ldh a,($41)
 and 2
 jr nz,cr_one
 ld (hl),d
 inc l
 ret
w2007_h: call ntplace
 jr w2007_to
w2007_attr: call hidden_attr
 jr c,w2007_out
 ld a,8
 ldh ($B0),a
 ldh a,($BF)
 and a
 jr nz,w2007_out
 push de
 call attr_block
 pop de
 jr w2007_out
w2007_pal: ldh a,($94)
 and 31
 ld l,a
 and $13
 cp $10
 jr nz,wp1
 res 4,l
wp1: ld h,$CA
 pop af
 push af
 and 63
 cp (hl)
 jr z,w2007_done
 ld (hl),a
 ld a,1
 ldh ($96),a
 jr w2007_done

attr_block: ld a,l
 and 7
 add a,a
 add a,a
 ld e,a
 ld a,l
 and $38
 rrca
 rrca
 rrca
 ld d,a
 ld a,h
 and 4
 add a,a
 add a,a
 add a,a
 or e
 ld b,a
 ldh a,($9D)
 ld e,a
 ld a,b
 sub e
 and 63
 cp 32
 ret nc
 push bc
 ld a,d
 rrca
 ld h,a
 and $80
 ld l,a
 ld a,h
 and 3
 or $98
 ld h,a
 ld a,b
 and 31
 or l
 ld l,a
 ld a,c
 call attr_pair
 ld a,c
 swap a
 call attr_pair
 pop bc
 ret
attr_pair: ld b,a
 and 3
 call attr_bits
 ld d,a
 ld a,b
 rrca
 rrca
 and 3
 call attr_bits
 ld e,a
 call attr_row
attr_row: di
 ldh a,($4F)
 push af
 ld a,1
 ldh ($4F),a
ar1: ldh a,($41)
 and 2
 jr nz,ar1
 ld (hl),d
 inc l
 ld (hl),d
 inc l
ar2: ldh a,($41)
 and 2
 jr nz,ar2
 ld (hl),e
 inc l
 ld (hl),e
 pop af
 ldh ($4F),a
 ei
 push de
 ld de,29
 add hl,de
 pop de
 ret
attr_bits: push hl
 ld l,a
 ldh a,($B3)
 and a
 ldh a,($8F)
 jr z,ab1
 ldh a,($B5)
ab1:
 and $10
 rrca
 or l
 pop hl
 ret

copycol: ld b,a
 and 31
 ld c,a
 or $80
 ld l,a
 ld h,$98
 ld a,b
 and 32
 rrca
 rrca
 rrca
 or $D0
 ld d,a
cc1: ld e,l
 ld a,(de)
 ld b,a
cc2: ldh a,($41)
 and 2
 jr nz,cc2
 ld (hl),b
 ld a,l
 add a,32
 ld l,a
 jr nc,cc1
 inc h
 inc d
 ld a,h
 cp $9B
 jr nz,cc1
cc3: ld e,l
 ld a,(de)
 ld b,a
cc4: ldh a,($41)
 and 2
 jr nz,cc4
 ld (hl),b
 ld a,l
 add a,32
 ld l,a
 cp $C0
 jr c,cc3
 ld a,1
 ldh ($4F),a
 ld a,c
 or $80
 ld l,a
 ld h,$98
 ld a,c
 rrca
 rrca
 and 7
 or $C8
 ld e,a
 ld a,c
 and 2
 ldh ($A6),a
 ldh a,($8F)
 and $10
 rrca
 ld c,a
cc5: ldh a,($A6)
 and a
 ld a,(de)
 jr z,cc6
 rrca
 rrca
cc6: ld b,a
 push de
 and 3
 or c
 ld d,a
 call cc_two
 ld a,b
 swap a
 and 3
 or c
 ld d,a
 call cc_two
 pop de
 ld a,e
 add a,8
 ld e,a
 jr nc,cc5
 xor a
 ldh ($4F),a
 ret
cc_two: call cc_one
cc_one: ldh a,($41)
 and 2
 jr nz,cc_one
 ld (hl),d
 ld a,l
 add a,32
 ld l,a
 ret nc
 inc h
 ret

vblank: push af
 push bc
 push de
 push hl
 ldh a,($D7)
 call $FFE0
 ldh a,($D3)
 and a
 jr z,vb_usual
 cp 8
 jr z,vb_map
 cp 7
 ld a,$9F
 jr nz,vb_layout
 ld a,$8D
vb_layout: ldh ($40),a
 xor a
 ldh ($43),a
 ldh ($42),a
 dec a
 ldh ($45),a
 jr vb_scrolled
vb_map: ld a,$8F
 ldh ($40),a
 ld a,($CADC)
 ldh ($43),a
 ld a,($CADD)
 ldh ($42),a
 ld a,$FF
 ldh ($45),a
 jr vb_scrolled
vb_usual: ldh a,($D0)
 and a
 jr z,vb_plain
 ld a,$9F
 ldh ($40),a
 xor a
 ldh ($43),a
 ldh ($42),a
 ld a,15
 ldh ($45),a
 jr vb_scrolled
vb_plain: ldh a,($D4)
 and a
 jr z,vb_whole
 ld a,$87
 ldh ($40),a
 ldh a,($D1)
 ldh ($43),a
 ldh a,($D2)
 ldh ($42),a
 ld a,99
 ldh ($45),a
 jr vb_scrolled
vb_whole: ld a,$97
 ldh ($40),a
 ldh a,($D1)
 ldh ($43),a
 ldh a,($D2)
 ldh ($42),a
 ld b,a
 ldh a,($A2)
 cp 3
 ld a,$FF
 jr z,vb_jump
 ld a,239
 sub b
 cp 143
 jr c,vb_jump
 ld a,$FF
vb_jump: ldh ($45),a
vb_scrolled: ldh a,($A5)
 and a
 jr z,vb_nopal
 xor a
 ldh ($A5),a
 ld hl,$CA20
 ld c,$68
 call vb_palette
 ld c,$6A
 call vb_palette
 ld hl,$CED8
 ld c,$6A
 ld a,$A0
 call vb_palette4
 ld a,($CBFC)
 and a
 jr z,vb_nopal
 xor a
 ld ($CBFC),a
 ld hl,$CE00
 ld c,$68
 ld a,$A0
 call vb_palette4
vb_nopal: ldh a,($86)
 ld ($2000),a
 ld a,6
 ldh ($FF),a
 ei
 ldh a,($4F)
 push af
 xor a
 ldh ($4F),a
 ldh a,($A3)
 cp $FF
 jr z,vb_nocol
 call copycol
 ld a,$FF
 ldh ($A3),a
vb_nocol: ldh a,($A1)
 and a
 jr nz,vb_menu
 ldh a,($B1)
 and a
 jr z,vb_bar
 ldh a,($8D)
 and a
 jr nz,vb_menu
 ldh a,($87)
 push af
 call to_refresh
 call to_refresh
 pop af
 ldh ($87),a
 jr vb_menu
vb_bar: call hud_cells
vb_menu:
 pop af
 ldh ($4F),a
 ld a,($C736)
 cp 6
 call z,blanking
 ld a,($C736)
 cp 4
 jr nz,vb_not_over
 ld a,($CA00)
 cp $0F
 jr z,vb_not_over
 ldh a,($8E)
 and $18
 ld a,3
 call z,blackout
vb_not_over:
 ldh a,($8D)
 and a
 jr nz,vb_shown
 call blanking
 ldh a,($8C)
 bit 7,a
 call z,lift
vb_shown:
 ld a,($CE35)
 and a
 call nz,fade
 ldh a,($96)
 cp 1
 call z,convert
 ldh a,($8D)
 and a
 jr z,vb_update
 ldh a,($A8)
 cp 3
 jr nc,vb_end
 inc a
 ldh ($A8),a
 jr vb_end
vb_update: ldh a,($8C)
 bit 7,a
 jr z,vb_end
 ld a,1
 ldh ($8D),a
 ld hl,$FF80
 call push_state
vb_again: ld a,($CAF8)
 inc a
 ld ($CAF8),a
 di
 ld a,7
 ldh ($FF),a
 ld bc,0
 ld de,0
 xor a
 ei
 call ENTRY_NMI
 call frame_end
 call show
 call lift
 di
 ldh a,($A1)
 and a
 jr z,vb_paced
 ldh a,($8C)
 bit 7,a
 jr z,vb_paced
 ld a,($C100)
 bit 7,a
 jr z,vb_paced
 ld a,($C736)
 and $FD
 cp 4
 jr z,vb_paced
 ld a,($C736)
 cp 8
 jr z,vb_paced
 cp $14
 jr z,vb_paced
 ldh a,($A8)
 and a
 ld a,1
 jr z,vb_quiet
 ldh a,($A8)
 dec a
 ldh ($A8),a
 xor a
vb_quiet: ldh ($C2),a
 jr vb_again
vb_paced: xor a
 ldh ($C2),a
 ldh a,($A8)
 and a
 jr z,vb_done
 dec a
 ldh ($A8),a
 ldh a,($8C)
 bit 7,a
 jr nz,vb_again
 xor a
 ldh ($A8),a
vb_done: call pop_state
 xor a
 ldh ($8D),a
vb_end: di
 ld a,7
 ldh ($FF),a
 pop hl
 pop de
 pop bc
 pop af
 reti
push_state: ld de,$CAE0
 ld b,12
ps1: ld a,(hl+)
 ld (de),a
 inc e
 dec b
 jr nz,ps1
 ret
pop_state: ld hl,$CAE0
 ld c,$80
 ld b,12
pp1: ld a,(hl+)
 ldh (c),a
 inc c
pp2: dec b
 ret z
 ld a,c
 cp $85
 jr c,pp1
 cp $87
 jr nc,pp1
 inc hl
 inc c
 jr pp2
vb_palette: ld a,$80
vb_palette4:
 ldh (c),a
 inc c
 ld b,32
vp1: ldh a,($41)
 and 2
 jr nz,vp1
 ld a,(hl+)
 ldh (c),a
 dec b
 jr nz,vp1
 ret
stat: push af
st1: ldh a,($41)
 and 3
 jr nz,st1
 ldh a,($D4)
 and a
 jr z,st_untitled
 ld a,$9F
 ldh ($40),a
 ld a,156
 ldh ($42),a
 pop af
 reti
st_untitled:
 ldh a,($D0)
 and a
 jr nz,st_bar
 ldh a,($D2)
 add a,16
 ldh ($42),a
 pop af
 reti
st_bar:
st_field:
 ld a,$97
 ldh ($40),a
 ldh a,($D1)
 ldh ($43),a
 ldh a,($D2)
 ldh ($42),a
 pop af
 reti
convert: ld a,1
 ldh ($A5),a
 dec a
 ldh ($96),a
 ldh a,($87)
 push af
 call to_colours
 pop af
 ldh ($87),a
 ret

hud_cells: ldh a,($98)
 and a
 ret z
 ldh a,($B0)
 and a
 ret z
 dec a
 ldh ($B0),a
 ldh a,($A4)
 ld c,a
 ld b,0
 ld hl,hud_table
 add hl,bc
 add hl,bc
 ld b,5
hc1: push bc
 ld a,(hl+)
 ld e,a
 ld a,(hl+)
 push hl
 ld l,a
 ld h,$D0
 ld d,(hl)
 ld a,l
 and 31
 rrca
 rrca
 and 7
 or $C0
 ld l,a
 ld h,$D3
 ld b,(hl)
 pop hl
 push hl
 dec hl
 ld a,(hl)
 and 2
 jr z,hc2
 srl b
 srl b
hc2: ld a,(hl)
 and $40
 jr z,hc3
 swap b
hc3: ld a,b
 and 3
 call attr_bits
 or $84
 ld b,a
 ld l,e
 ld h,$9C
hc4: ldh a,($41)
 and 2
 jr nz,hc4
 ld (hl),d
 ld a,1
 ldh ($4F),a
hc5: ldh a,($41)
 and 2
 jr nz,hc5
 ld (hl),b
 xor a
 ldh ($4F),a
 pop hl
 pop bc
 dec b
 jr nz,hc1
 ldh a,($A4)
 add a,5
 cp 40
 jr c,hc6
 xor a
hc6: ldh ($A4),a
 ret

blanking: ld a,($C736)
 cp 4
 ret z
 cp 6
 jr z,blank_now
 ldh a,($8E)
 and $18
 ret nz
blank_now: ld a,3
blackout: ldh ($C0),a
 ldh a,($A1)
 and a
 ret nz
 inc a
 ldh ($A1),a
 push hl
 ld hl,$CA20
 ld c,64
 xor a
 ldh ($A5),a
bo1: ld (hl+),a
 dec c
 jr nz,bo1
 pop hl
 di
 ld c,$68
 call bo2
 ld c,$6A
 call bo2
 ei
 ret
bo2: ld a,$80
 ldh (c),a
 inc c
 ld b,64
bo3: ldh a,($41)
 and 2
 jr nz,bo3
 ldh (c),a
 dec b
 jr nz,bo3
 ret
show: di
 ldh a,($98)
 ldh ($D0),a
 ldh a,($99)
 ldh ($D1),a
 ldh a,($9A)
 ldh ($D2),a
 ldh a,($B1)
 ldh ($D3),a
 ldh a,($B3)
 ldh ($D4),a
 ldh a,($9B)
 ldh ($D6),a
 call still
 jr nz,sh_same
 ldh a,($D8)
 ldh ($D7),a
 xor 1
 ldh ($D8),a
 ldh a,($A7)
 ld b,a
 ldh a,($C3)
 ldh ($A7),a
 ld a,b
 ldh ($C3),a
sh_same: ei
 ret
still: ld a,($CBF0)
 and a
 ret z
 ld a,($C524)
 and a
 ret
lift: ldh a,($A1)
 and a
 ret z
 ldh a,($8E)
 and $18
 ret z
 ldh a,($C0)
 dec a
 ldh ($C0),a
 ret nz
 call finish
 xor a
 ldh ($A1),a
 inc a
 ldh ($96),a
 ld a,($CBF0)
 and a
 ret nz
 ld a,12
 ld ($CE35),a
 ld a,3
 ld ($CBF2),a
 ret
fade: dec a
 ld ($CE35),a
 and 3
 ret nz
 ld hl,$CBF2
 dec (hl)
 inc a
 ldh ($96),a
 ret
finish: ldh a,($B1)
 and a
 jr nz,to_all
 ldh a,($FF)
 push af
 ldh a,($98)
 and a
 jr nz,fi_bar
 ldh a,($A2)
 cp 3
 jr nz,fi_field
 call rows
fi_field: call to_field
 pop af
 ldh ($FF),a
 ret
fi_bar: call bar_draw
 jr fi_field
bar_again: ldh a,($98)
 and a
 ret z
 ldh a,($FF)
 push af
 call bar_draw
 pop af
 ldh ($FF),a
 ret
bar_draw: ld a,6
 ldh ($FF),a
 ldh a,($4F)
 push af
 xor a
 ldh ($4F),a
 ld b,8
lift1: push bc
 ld a,1
 ldh ($B0),a
 di
 call hud_cells
 ei
 pop bc
 dec b
 jr nz,lift1
 pop af
 ldh ($4F),a
 ret
to_all: call farcall
 db COLDBANK
 dw cold_all
to_options: call farcall
 db OPTBANK
 dw $4003
to_sound: call farcall
 db COLDBANK
 dw cold_sound
frame_end: ldh a,($C2)
 and a
 call z,to_sound
 call blanking
 ld a,($C736)
 ld b,a
 cp 5
 ld a,0
 jr nz,fe_no_map
 ld a,($C76C)
 cp 1
 ld a,0
 jr nz,fe_no_map
 ld a,5
fe_no_map: ld ($CE34),a
 ldh a,($C1)
 cp b
 call nz,to_place
 ld a,($CBF0)
 and a
 jr nz,fe_pause
 ld a,($CBFA)
 and a
 jr nz,fe_options
 ldh a,($A1)
 ld b,a
 ld a,($C74C)
 or b
 jr nz,fe_game
 ld a,($C524)
 and a
 jr z,fe_game
 ld a,($C567)
 and a
 jr nz,fe_game
 ld a,($CE34)
 and a
 jr nz,fe_paused
 ld a,($C736)
 cp $0B
 jr nz,fe_game
fe_paused: xor a
 ld ($CE35),a
 ld ($CBF1),a
 inc a
 ld ($CBF0),a
fe_pause: call to_tick
 ld a,($CBF0)
 sub 2
 cp 4
 ret c
 jr fe_game
fe_options: call to_file
fe_game: call to_flair
 call to_watch
 ld a,($C736)
 cp $0B
 ld a,0
 jr nz,fe_scene
 ld a,($C74C)
 cp 2
 ld a,0
 jr nc,fe_scene
 ld a,($C524)
fe_scene: ldh ($BF),a
 ldh a,($C1)
 ld b,a
 ld a,($C736)
 ldh ($C1),a
 cp b
 jr z,fe_mode
 cp 4
 jr nz,fe_mode
 ld a,($CA00)
 cp $0F
 ld a,3
 call nz,blackout
fe_mode: ld a,($C736)
 cp $12
 ld a,3
 call nc,blackout
 ldh a,($97)
 ld b,a
 ld a,($C736)
 sub 3
 cp 2
 jr c,fe_title
 ld b,0
fe_title: ld a,($C736)
 sub 3
 cp 2
 jr nc,fe_title2
fe_title2: ld a,b
 and a
 jr z,fe_untitled
 xor a
 ldh ($97),a
 call title_rows
 ld a,1
fe_untitled: ldh ($B3),a
 ldh a,($98)
 ld b,a
 ldh a,($97)
 cp b
 jr z,fe_steady
 ld a,8
 ldh ($B0),a
fe_steady: ldh a,($97)
 ldh ($98),a
 xor a
 ldh ($97),a
 ldh a,($B1)
 and a
 jr nz,fe_ask
 ld a,($C736)
 cp $0B
 jr z,fe_window_open
 cp 5
 jr nz,fe_ask
 jr fe_no_menu
fe_window_open: ldh a,($BF)
 cp 5
 jr nc,fe_ask
 ldh a,($B1)
 and a
 jr z,fe_no_menu
fe_ask: call to_choose
 ldh a,($B1)
 and a
 jr nz,to_sprites
fe_no_menu:
 ldh a,($98)
 and a
 jr nz,fe_side
 ld hl,framing
 ld a,($C736)
 cp 5
 jr nz,fe_not_end
 ld a,($CE34)
 and a
 jr nz,fe_not_end
 call to_ending
 ld a,($CE3B)
 ldh ($9B),a
 ld a,72
 ldh ($9C),a
 jr fe_framed
fe_not_end: ld a,($C736)
 cp $0B
 jr z,fe_dying
 dec a
 cp 3
 jr nc,fe_alive
fe_dying:
 ld a,($C76C)
 cp 2
 jp z,fe_stay
fe_alive: ld a,($C736)
 cp 3
 jr z,fe_menu
 cp $10
 ld a,6
 jr nc,fe_menu
 ld a,($C736)
 cp 6
 jr z,fe_over
 cp 4
 jr z,fe_over
 ld a,($C76C)
 cp 2
 ld a,4
 jr c,fe_menu
 ld a,($C736)
 cp 3
 ld a,4
 jr nc,fe_menu
 ld a,6
 jr fe_menu
fe_over:
 ld a,($CA00)
 cp $0F
 ld a,3
 jr z,fe_menu
 ld a,5
fe_menu: add a,a
 add a,l
 ld l,a
 jr nc,fe_menu2
 inc h
fe_menu2: ld a,(hl+)
 ldh ($9B),a
 ld a,(hl)
 ldh ($9C),a
fe_framed: ld b,a
 ldh a,($91)
 add a,b
 jr c,fe_wrap
 cp 240
 jr c,fe_inside
fe_wrap: sub 240
fe_inside: ldh ($9A),a
 ld a,b
 ldh ($A9),a
 ldh a,($A2)
 cp 3
 jr nz,fe_window
 ldh a,($9B)
 ld b,a
 ldh a,($90)
 add a,b
 ldh ($99),a
 call rows
 ldh a,($B3)
 and a
 call nz,to_narrow
 jr fe_sprites
 jr fe_window
framing: db 16,24,56,56,48,72,48,43,48,56,48,84,32,56
title_rows: ldh a,($B6)
 ld h,a
 xor a
 ldh ($B6),a
 ldh a,($B8)
 rlca
 rlca
 rlca
 and 7
 ld l,a
 ld a,h
 and 3
 add a,a
 add a,a
 add a,a
 or l
 bit 3,h
 jr z,tr_top
 add a,30
tr_top: ld b,a
 ldh a,($B7)
 cp b
 ld a,b
 ldh ($B7),a
 jr nz,tr_first
 ldh a,($B3)
 and a
 jr nz,tr_one
tr_first: ldh a,($B3)
 and a
 call z,to_low
 xor a
 ldh ($B4),a
tr_all: call tr_one
 ldh a,($B4)
 and a
 jr nz,tr_all
 ret
tr_one: ldh a,($B4)
 ld b,a
 inc a
 and 7
 ldh ($B4),a
 ldh a,($B7)
 add a,b
 cp 60
 jr c,tr_row
 sub 60
tr_row: ld c,a
 ld a,b
 rrca
 rrca
 rrca
 ld l,a
 ld h,$9C
 jp copyrow_at
to_field: call farcall
 db COLDBANK
 dw cold_field
to_keys: call farcall
 db PAUSEBANK
 dw $4003
to_colours: call farcall
 db PAUSEBANK
 dw $400C
to_tick: call farcall
 db PAUSEBANK
 dw $4000
to_file: call farcall
 db PAUSEBANK
 dw $4009
to_place: call farcall
 db PAUSEBANK
 dw $400F
to_flair: call farcall
 db PAUSEBANK
 dw $4015
to_ending: call farcall
 db PAUSEBANK
 dw $4012
to_row: call farcall
 db PAUSEBANK
 dw $4006
to_low: call farcall
 db COLDBANK
 dw cold_low
to_narrow: call farcall
 db COLDBANK
 dw cold_narrow
to_fresh: call farcall
 db COLDBANK
 dw cold_fresh
to_panel: call farcall
 db COLDBANK
 dw cold_panel
to_mdraw: call farcall
 db MAPBANK
 dw $4000
to_mshades: call farcall
 db MAPBANK
 dw $4003
to_mtick: call farcall
 db MAPBANK
 dw $4006
to_mclose: call farcall
 db MAPBANK
 dw $4009
to_watch: call farcall
 db MAPBANK
 dw $400C
to_mkeep: call farcall
 db MAPBANK
 dw $400F
to_mload: call farcall
 db MAPBANK
 dw $4012
to_mclear: call farcall
 db MAPBANK
 dw $4015
map_dma: ldh a,($FF)
 push af
 ld a,2
 ldh ($FF),a
 ld a,PICBANK
 ld ($2000),a
 ld a,b
 ldh ($51),a
 xor a
 ldh ($52),a
 ldh ($54),a
 ld a,$10
 ldh ($53),a
 ld a,$FF
 ldh ($55),a
map_wait: ldh a,($55)
 inc a
 jr nz,map_wait
 ldh a,($86)
 ld ($2000),a
 pop af
 ldh ($FF),a
 ret
to_choose: call farcall
 db COLDBANK
 dw cold_choose
to_sprites: call farcall
 db COLDBANK
 dw cold_sprites
to_refresh: call farcall
 db COLDBANK
 dw cold_refresh
fe_side: ld a,($C74C)
 cp 2
 ld a,0
 jr c,fe_quiet
 inc a
fe_quiet: ld b,a
 ld a,($CEFE)
 and a
 ld a,b
 push bc
 call nz,to_fresh
 pop bc
 ldh a,($BA)
 or b
 call nz,to_panel
 ldh a,($BA)
 ld b,a
 ldh a,($BF)
 or b
 call z,camera
fe_stay: ldh a,($9C)
 sub 16
 ldh ($9A),a
 ldh ($A9),a
fe_window: ldh a,($AF)
 and a
 jr z,fe_same
 xor a
 ldh ($AF),a
 ldh a,($9D)
 add a,32
 and 63
 ldh ($9D),a
fe_same: ldh a,($9B)
 ld b,a
 ldh a,($90)
 add a,b
 ldh ($99),a
 ld c,a
 ldh a,($8F)
 jr nc,fe1
 inc a
fe1: and 1
 rrca
 srl c
 or c
 srl a
 srl a
 sub 5
 and 63
 ld b,a
 ldh a,($9D)
 ld c,a
 ld a,b
 sub c
 and 63
 jr z,fe_sprites
 ld c,a
 ldh a,($A1)
 and a
 jr nz,fe_jump
 ld a,c
 cp 5
 jr c,fe_right
 cp 60
 jr nc,fe_left
fe_jump: ld a,b
 ldh ($9D),a
 ldh a,($A1)
 and a
 call z,refresh
 jr fe_sprites
rows: ldh a,($B3)
 and a
 ldh a,($8F)
 jr z,ro0
 ldh a,($B5)
ro0: bit 1,a
 ld a,0
 jr z,ro1
 ld a,30
ro1: ld c,a
 ldh a,($91)
 ld b,a
 ldh a,($9C)
 add a,b
 ld b,a
 jr c,ro2
 cp 240
 jr c,ro3
ro2: ld a,b
 sub 240
 ld b,a
 ld a,c
 xor 30
 ld c,a
ro3: ld a,b
 rrca
 rrca
 rrca
 and 31
 add a,c
 ld c,a
 sub 6
 jr nc,ro4
 add a,60
ro4: ld d,a
 ldh a,($A1)
 and a
 jr nz,ro_black
 ldh a,($AF)
 and a
 jr nz,ro_all
 ldh a,($AC)
 ld e,a
 ld a,d
 sub e
 jr nc,ro5
 add a,60
ro5: and a
 jr z,ro_done
 cp 9
 jr c,ro_down
 cp 52
 jr nc,ro_up
ro_all: xor a
 ldh ($AF),a
 ldh ($AD),a
 dec a
 ldh ($AE),a
 ld a,d
 ldh ($AC),a
 ld e,32
ro6: push bc
 push de
 call copyrow
 pop de
 pop bc
 inc d
 ld a,d
 cp 60
 jr c,ro7
 xor a
 ld d,a
ro7: dec e
 jr nz,ro6
 jr ro_done
ro_black: xor a
 ldh ($AF),a
 ldh ($AD),a
 dec a
 ldh ($AE),a
 ld a,d
 ldh ($AC),a
 jr ro13
ro_down: ld e,a
ro8: ldh a,($AC)
 inc a
 cp 60
 jr c,ro9
 xor a
ro9: ldh ($AC),a
 ldh a,($AD)
 inc a
 and 31
 ldh ($AD),a
 ldh a,($AC)
 add a,31
 cp 60
 jr c,ro10
 sub 60
ro10: push bc
 push de
 call copyrow
 pop de
 pop bc
 dec e
 jr nz,ro8
 jr ro_done
ro_up: ld e,a
ro11: ldh a,($AD)
 dec a
 and 31
 ldh ($AD),a
 ldh a,($AC)
 and a
 jr nz,ro12
 ld a,60
ro12: dec a
 ldh ($AC),a
 push bc
 push de
 call copyrow
 pop de
 pop bc
 inc e
 ld a,e
 cp 60
 jr nz,ro11
ro_done: ldh a,($AE)
 cp $FF
 jr z,ro13
 push bc
 call attr_rows
 pop bc
 ld a,$FF
 ldh ($AE),a
ro13: ldh a,($AC)
 ld e,a
 ld a,c
 sub e
 jr nc,ro14
 add a,60
ro14: ld e,a
 ldh a,($AD)
 add a,e
 add a,a
 add a,a
 add a,a
 ld e,a
 ld a,b
 and 7
 or e
 ldh ($9A),a
 ret
fe_right: ldh a,($A3)
 inc a
 jr nz,fe_sprites
 ldh a,($9D)
 inc a
 and 63
 ldh ($9D),a
 add a,31
 and 63
 ldh ($A3),a
 jr fe_sprites
fe_left: ldh a,($A3)
 inc a
 jr nz,fe_sprites
 ldh a,($9D)
 dec a
 and 63
 ldh ($9D),a
 ldh ($A3),a
fe_sprites: call still
 ret nz
 ldh a,($A1)
 and a
 jr z,fe_draw
 ldh a,($C0)
 cp 2
 ret nc
fe_draw: ld hl,$C200
 ldh a,($D8)
 ld d,a
 ld e,0
 ldh a,($8E)
 and $10
 jr z,sp_rest
sp1: ld a,(hl)
 cp $EF
 jr nc,sp_skip
 cp 32
 jr nc,sp2
 ld b,a
 ldh a,($98)
 and a
 ld a,b
 jr z,sp2
 cp 15
 jr c,sp_skip
 inc a
 ld (de),a
 inc l
 inc l
 inc l
 ld b,16
 ld a,l
 cp $FB
 jr nz,sp_bar
 ld b,8
sp_bar:
 ld a,(hl)
 cp 96
 jr nc,sp_off
 sub b
 jr c,sp_off
 jr sp_put
sp2: ld b,a
 inc l
 ld a,(hl)
 dec l
 cp $70
 jr z,sp_block
 cp $6E
sp_block: ld a,b
 jr nz,sp3
 inc l
 inc l
 inc l
 ld a,(hl)
 cp 16
 ld a,b
 jr nz,sp_not_life
 sub 24
 ld (de),a
 ld a,4
 jr sp_put
sp_not_life: dec l
 dec l
 dec l
sp3: add a,17
 ld b,a
 ldh a,($A9)
 ld c,a
 ld a,b
 sub c
 jr c,sp_skip
 cp 160
 jr nc,sp_skip
 ld (de),a
 inc l
 inc l
 inc l
 ldh a,($9B)
 ld b,a
 ld a,(hl)
 sub b
 jr nc,sp_right
 cp $F8
 jr c,sp_off
 jr sp_put
sp_right: cp 160
 jr nc,sp_off
sp_put: add a,8
 inc e
 ld (de),a
 inc e
 dec l
 dec l
 ld a,(hl+)
 ld b,a
 and $FE
 ld (de),a
 inc e
 ld a,b
 and 1
 add a,a
 add a,a
 or (hl)
 ld b,$CC
 ld c,a
 ld a,(bc)
 ld (de),a
 dec l
 ld a,(hl+)
 rrca
 jr c,sp_same
 add a,$58
 ld c,a
 ld b,$CE
 ld a,(bc)
 and a
 jr z,sp_same
 ld c,a
 ld a,(de)
 ld b,a
 bit 3,c
 jr nz,sp_any
 xor c
 and 3
 jr nz,sp_same
 ld a,c
 swap a
 and 7
 xor b
 ld (de),a
 jr sp_same
sp_any: xor c
 and $F8
 xor c
 ld (de),a
sp_same: inc e
 inc l
 inc l
 ld a,e
 cp 160
 jr z,sp_done
 ld a,l
 and a
 jr nz,sp1
 jr sp_rest
sp_off: dec l
 dec l
 dec l
sp_skip: ld a,l
 add a,4
 ld l,a
 jr nz,sp1
sp_rest: ldh a,($A7)
 ld b,a
 ld a,e
 ldh ($A7),a
 cp 160
 jr nc,sp_over
sp_clear:
 xor a
 ld (de),a
 inc e
 inc e
 inc e
 inc e
 ld a,e
 cp b
 jr c,sp_clear
 jr sp_over
sp_done: ld a,e
 ldh ($A7),a
sp_over: ret
sp_rest_of: inc e
 ld (de),a
 dec l
 dec l
 ld a,(hl+)
 ld b,a
 and $FE
 inc e
 ld (de),a
 ld a,(hl+)
 push hl
 ld h,a
 and 3
 bit 0,b
 jr z,sa1
 or 8
sa1: bit 5,h
 jr z,sa2
 or $80
sa2: bit 6,h
 jr z,sa3
 or $20
sa3: bit 7,h
 jr z,sa4
 or $40
sa4: pop hl
 inc e
 ld (de),a
 inc e
 inc l
 ret
refresh: ldh a,($4F)
 push af
 xor a
 ldh ($4F),a
 dec a
 ldh ($A3),a
 ld a,6
 ldh ($FF),a
 ld b,32
rf1: push bc
 ldh a,($9D)
 add a,b
 dec a
 and 63
 call copycol
 pop bc
 dec b
 jr nz,rf1
 ld a,7
 ldh ($FF),a
 pop af
 ldh ($4F),a
 ret
camera: ld a,($C09F)
 ld b,72
 cp 1
 jr nz,cam1
 ld b,56
cam1: cp 2
 jr nz,cam2
 ld b,88
cam2: ld a,($C0CC)
 sub b
 jr nc,cam3
 xor a
cam3: cp 97
 jr c,cam4
 ld a,96
cam4: ld c,$9B
 call approach
 ld a,($C029)
 sub 64
 jr nc,cam5
 xor a
cam5: cp 32
 jr nc,cam6
 ld a,32
cam6: cp 105
 jr c,cam7
 ld a,104
cam7: ld c,$9C
approach: ld b,a
 ldh a,($A1)
 and a
 ld a,b
 jr nz,ap_set
 ldh a,(c)
 cp b
 ret z
 jr c,ap_up
 dec a
 cp b
 jr z,ap_set
 dec a
 jr ap_set
ap_up: inc a
 cp b
 jr z,ap_set
 inc a
ap_set: ldh (c),a
 ret

"""

# start-up and the crash report, in a bank of their own
COLD = """
cold_start: ld sp,$FFFE
 xor a
 ldh ($26),a
 ldh a,($4D)
 bit 7,a
 jr z,wait_ly
 xor a
 ldh ($FF),a
 ldh ($0F),a
 ld c,$68
 call bo2
 ld c,$6A
 call bo2
 jr cold_fast
wait_ly: ldh a,($44)
 cp 145
 jr nz,wait_ly
 xor a
 ldh ($40),a
 ldh ($0F),a
 ldh ($FF),a
 ld a,1
 ldh ($4D),a
 ld a,$30
 ldh ($00),a
 stop
 nop
cold_fast:
 ld a,$0A
 ld ($0000),a
 xor a
 ld ($4000),a
 ld ($3000),a
 ld a,2
 ldh ($70),a
 ld hl,$C000
 ld bc,$1F00
 call clear
 ld hl,$DF00
 ld bc,$0100
 call clear
 ld hl,$FF80
 ld b,$7F
hclear: xor a
 ld (hl+),a
 dec b
 jr nz,hclear
 ld a,1
 ldh ($4F),a
 call vclear
 xor a
 ldh ($4F),a
 call vclear
 ld hl,dma_code
 ld de,$FFE0
 ld b,10
dma_copy: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,dma_copy
 ld hl,$CC00
cold_looks: ld a,l
 and 3
 bit 2,l
 jr z,looks1
 or 8
looks1: bit 5,l
 jr z,looks2
 or $80
looks2: bit 6,l
 jr z,looks3
 or $20
looks3: bit 7,l
 jr z,looks4
 or $40
looks4: ld (hl),a
 inc l
 jr nz,cold_looks
 inc h
 xor a
looks5: ld (hl+),a
 bit 0,h
 jr nz,looks5
 dec h
 ld de,tile_looks
looks6: ld a,(de)
 inc de
 ld l,a
 ld a,(de)
 inc de
 and a
 jr z,looks7
 ld (hl),a
 jr looks6
looks7:
 ld a,$FF
 ldh ($A0),a
 ldh ($A3),a
 ldh ($AE),a
 ldh ($45),a
 ld a,1
 ldh ($96),a
 ld a,7
 ldh ($85),a
 ld a,$C8
 ldh ($D7),a
 inc a
 ldh ($D8),a
 ld a,48
 ldh ($9B),a
 ld a,56
 ldh ($9C),a
 ld a,$40
 ldh ($41),a
 ld a,$97
 ldh ($40),a
 ld a,7
 ldh ($FF),a
 call snd_start
 ld a,1
 jp started
clear: xor a
 ld (hl+),a
 dec bc
 ld a,b
 or c
 jr nz,clear
 ret
vclear: ld hl,$8000
 ld bc,$2000
vc_wait: ldh a,($41)
 and 2
 jr nz,vc_wait
 ld (hl+),a
 dec bc
 ld a,b
 or c
 jr nz,vc_wait
 ret
dma_code: db $E0,$46,$3E,$50,$3D,$20,$FD,$C9,0,0

cold_crash: pop hl
 ld a,l
 ld ($CAF0),a
 ld a,h
 ld ($CAF1),a
 db $08,$F2,$CA
 ld a,$EE
 ld ($CAFF),a
crash_ly: ldh a,($44)
 cp 145
 jr nz,crash_ly
 xor a
 ldh ($40),a
 ldh ($4F),a
 ldh ($42),a
 ldh ($43),a
 ld hl,$9800
 ld bc,$0400
 ld d,16
crash_clear: ld a,d
 ld (hl+),a
 dec bc
 ld a,b
 or c
 jr nz,crash_clear
 ld a,1
 ldh ($4F),a
 ld hl,$9800
 ld bc,$0400
 call clear
 xor a
 ldh ($4F),a
 ld hl,digits
 ld de,$8000
 ld b,136
crash_font: ld a,(hl+)
 ld (de),a
 inc de
 ld (de),a
 inc de
 dec b
 jr nz,crash_font
 ld a,$80
 ldh ($68),a
 ld b,4
crash_pal: ld a,b
 cp 4
 ld a,0
 jr z,crash_dark
 ld a,$FF
crash_dark: ldh ($69),a
 ldh ($69),a
 dec b
 jr nz,crash_pal
 ld hl,$9821
 ldh a,($86)
 call hexbyte
 inc hl
 ldh a,($85)
 call hexbyte
 inc hl
 ld a,($C736)
 call hexbyte
 inc hl
 ld a,($C707)
 call hexbyte
 inc hl
 ld a,($C561)
 call hexbyte
 inc hl
 ld a,($CAF8)
 call hexbyte
 ld hl,$9861
 ld a,($CAF1)
 call hexbyte
 ld a,($CAF0)
 call hexbyte
 inc hl
 ld a,($CAF3)
 call hexbyte
 ld a,($CAF2)
 call hexbyte
 ld a,($CAF2)
 ld e,a
 ld a,($CAF3)
 ld d,a
 ld hl,$98A1
 ld b,11
crash_line: ld c,4
crash_word: ld a,d
 cp $D0
 jr nc,crash_show
 inc de
 ld a,(de)
 call hexbyte
 dec de
 ld a,(de)
 call hexbyte
 inc de
 inc de
 inc hl
 dec c
 jr nz,crash_word
 push bc
 ld bc,12
 add hl,bc
 pop bc
 dec b
 jr nz,crash_line
crash_show: ld a,$91
 ldh ($40),a
crash_wait: jr crash_wait
hexbyte: push af
 swap a
 call hexdigit
 pop af
hexdigit: and 15
 ld (hl+),a
 ret
"""

DIGITS = """
.###. ..#.. .###. .###. ...#. ##### .###. ##### .###. .###. .###. ####. .###. ####. ##### #####
#...# .##.. #...# #...# ..##. #.... #.... ....# #...# #...# #...# #...# #...# #...# #.... #....
#..## ..#.. ....# ....# .#.#. ####. #.... ...#. #...# #...# #...# #...# #.... #...# #.... #....
#.#.# ..#.. ..##. ..##. #..#. ....# ####. ..#.. .###. .#### ##### ####. #.... #...# ####. ####.
##..# ..#.. .#... ....# ##### ....# #...# ..#.. #...# ....# #...# #...# #.... #...# #.... #....
#...# ..#.. #.... #...# ...#. #...# #...# ..#.. #...# ....# #...# #...# #...# #...# #.... #....
.###. .###. ##### .###. ...#. .###. .###. ..#.. .###. .###. #...# ####. .###. ####. ##### #....
"""


def digits():
    """The signs 0-9 and A-F for the crash report, then a blank."""
    rows = [line.split() for line in DIGITS.split("\n") if line]
    out = [int("".join("1" if c == "#" else "0" for c in rows[y][n]) + "000", 2) if y < 7 else 0 for n in range(16) for y in range(8)]
    return out + [0] * 8


def hud_table():
    """(place on the Game Boy's bar, place on the NES screen) for the 40 squares of the status bar."""
    top, low = 2 * 32, 3 * 32
    row0 = [top + c for c in range(2, 10)] + [0] * 4 + [top + c for c in range(23, 31)]
    row1 = [low + c for c in range(1, 10)] + [0] * 2 + [top + c for c in range(12, 21)]
    return [(x, n) for x, n in enumerate(row0)] + [(32 + x, n) for x, n in enumerate(row1)]
