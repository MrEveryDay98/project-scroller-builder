"""The pause menu: the scene fades to black, a screen of its own fades in, and back. The NES's own window opens and closes
behind it, unseen, so the game's pause works as ever; while the menu is up the game gets no buttons but the ones sent here.

It has a bank of its own: pause_tick at $4000 runs at the end of every update while $CBF0 is not 0, pause_keys at $4003
when the controller is read, pause_row at $4006 adds OPTIONS to the screen that chooses a game, pause_options at $4009
opens it, pause_colours at $400C turns the NES's colours into those at
$CA20 and, for the map, $CE00 (schemes.py; lists at $6800, the map's at $6D00). Tiles at $6000.
$CBF0 1 the scene fades out, 2 draw, 3 the menu fades in, 4 it is open, 5 it fades out, 6 the scene fades in. $CBF1 updates in this state, $CBF2 darkness of the picture 0 to 4, $CBF3 the cursor is on SAVE (1), QUIT (2), YES (3), NO (4) or MAP (5),
$CBF4 buttons before, $CBF5 buttons for the game, $CBF6 the cursor is on OPTIONS, $CBF7 buttons that the game does not
see until they are let go, $CBF8 buttons now, $CBF9 QUIT was chosen, $CBFA OPTIONS was chosen, $CBFC the map's four more palettes are ready,
$CBFD the map (worldmap.py) is up in place of the menu, $CBFE updates
until the menu closes by itself after saving; until then SAVED flashes and a tune plays: update, volume and fade, pitch.

A saved game goes on in the town or palace it was saved in, or else in the last town. place at $400F runs when the
game's mode changes: it remembers the places entered from the map, and when a saved game has begun it hands the place to
the game as if the player had just walked onto it. $CE20 a saved game was chosen, $CE21 where the player is: 1 town,
2 palace, 0 elsewhere; five bytes each (region, place, y, x, direction): $CE22 entered last, $CE28 last town ($CE27 there
is one), $CE2D last palace;
$CE33 the player is on the way to the saved place, which is put on the map again if it is a hidden one. In the battery memory from $B740, 20 bytes a saved game: a sign, the sum of the saved game's
bytes, 1 if a place follows, the place, 1 if a town follows, the town, experience, lives, the sum of all this. The sum of
the saved game tells whether the two belong together, also after the game has copied one to another number."""
import re
import flair
import schemes
from nescolors import rgb555
from options import CHOSEN, OPTIONS

NAMES = "SHIELD JUMP HEAL FAIRY FIRE REFLECT ENIGMA THUNDER".split()     # places of the names; the letters come from the game
LETTERS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/"
ARROWS = {"down": "...##... ...##... ...##... ...##... .######. ..####.. ...##... ........", "up": "........ ...##... ..####.. .######. ...##... ...##... ...##... ...##..."}
SAVE_ROW, SPELL_ROW, ITEM_ROW = 16, 5, 14

CODE = """
 jp pause_tick
 jp pause_keys
 jp pause_row
 jp pause_options
 jp pause_colours
 jp place
 jp ending
 jp flair
pause_tick: ld a,($CBF1)
 inc a
 ld ($CBF1),a
 ld c,a
 ld a,($CBF0)
 dec a
 jr z,pt_out
 dec a
 jr z,pt_draw
 dec a
 jr z,pt_in
 dec a
 jr z,pt_open
 dec a
 jr z,pt_away
 jr pt_back
pt_end: xor a
 ld ($CBF0),a
 ld ($CBF2),a
 ld ($CBF5),a
 ld a,($CBF8)
 and $F0
 ld ($CBF7),a
 ret
pt_out: call third
 cp 5
 jr nc,pt_dark
 jr darken
pt_dark: ld a,2
 jr pt_state
pt_draw: ld a,($CBFD)
 dec a
 cp 2
 jr nc,pt_menu
 ld a,8
 ldh ($B1),a
 call to_mdraw
 jr pt_drawn
pt_menu: ld a,7
 ldh ($B1),a
 call draw
 ld a,($CBFD)
 and a
 jr z,pt_drawn
 xor a
 ld ($CBFD),a
 ld a,5
 ld ($CBF3),a
 call cursor
pt_drawn: ld a,4
 call shades
 ld a,($CBF8)
 ld ($CBF4),a
 xor a
 ld ($CBF9),a
 ld a,3
pt_state: ld ($CBF0),a
 xor a
 ld ($CBF1),a
 ret
pt_in: call third
 ld b,a
 ld a,4
 sub b
 push af
 call shades
 pop af
 and a
 ret nz
 ld a,4
 jr pt_state
pt_away: call third
 cp 5
 jr nc,pt_gone
 jr shades
pt_gone: ld a,($CBFD)
 and a
 call nz,to_mclose
 xor a
 ld ($CBFD),a
 ldh ($B1),a
 call bar_again
 ld a,($CBF9)
 and a
 jp nz,start
 ld a,6
 jr pt_state
pt_back: ld a,($C736)
 cp 5
 ld b,1
 jr nz,pt_side
 ld b,10
pt_side: ld a,c
 and 31
 sub b
 cp 2
 ld a,0
 jr nc,pt_quiet
 ld a,$10
pt_quiet: ld ($CBF5),a
 call third
 cp 5
 jr c,pt_light
 ld a,4
pt_light: ld b,a
 ld a,4
 sub b
 call darken
 ld a,($CBF2)
 and a
 ret nz
 ld a,($C524)
 and a
 ret nz
 jr pt_end
pt_map: call to_mtick
 ld a,($CBF4)
 cpl
 ld b,a
 ld a,($CBF8)
 ld ($CBF4),a
 and b
 and $F0
 ret z
 ld a,$10
 ld ($C0EF),a
 ld a,($CBFD)
 cp 2
 ld a,5
 jr z,pt_state
 ld a,4
 call shades
 call to_mclose
 ld a,3
 ld ($CBFD),a
 ld a,2
 jr pt_state
pt_saved: dec a
 ld ($CBFE),a
 jr z,pt_close
 ld b,a
 ld hl,jingle
pt_tune: ld a,(hl+)
 cp b
 jr z,pt_note
 inc hl
 inc hl
 and a
 jr nz,pt_tune
 jr pt_flash
pt_note: xor a
 ldh ($10),a
 ld a,$80
 ldh ($11),a
 ld a,(hl+)
 ldh ($12),a
 ld a,(hl)
 ldh ($13),a
 ld a,$87
 ldh ($14),a
pt_flash: ld a,b
 and 7
 ret nz
 bit 3,b
 ld d,5
 jr z,pt_gold
 dec d
pt_gold: ldh a,($4F)
 push af
 ld a,1
 ldh ($4F),a
 ld hl,SAVED_AT-1
 ld b,6
pt_word_on: ld a,d
 call put
 dec b
 jr nz,pt_word_on
 pop af
 ldh ($4F),a
 ret
pt_open: ld a,($CBFE)
 and a
 jr nz,pt_saved
 ld a,($CBFD)
 and a
 jr nz,pt_map
 ld a,($CBF4)
 cpl
 ld b,a
 ld a,($CBF8)
 ld ($CBF4),a
 and b
 ret z
 ld b,a
 ld a,($CBF3)
 cp 3
 jr c,pt_plain
 cp 5
 jr z,pt_plain
 ld a,b
 and $50
 jr nz,unask
 ld a,b
 and $2F
 jr z,pt_plain
 ld a,($CBF3)
 xor 7
 jr pt_word
pt_plain: ld a,b
 and $50
 jr nz,pt_close
 ld a,($CBF3)
 and a
 jr z,pt_spell
 bit 7,b
 jr z,pt_side_by
 cp 5
 jr z,pt_to_map
 dec a
 jr z,save
 dec a
 jr z,ask
 dec a
 jr nz,unask
 ld a,2
 ld ($CBF9),a
pt_close: ld a,5
 jr pt_state
pt_to_map: ld a,$10
 ld ($C0EF),a
 ld a,4
 call shades
 ld a,1
 ld ($CBFD),a
 ld a,2
 jr pt_state
pt_side_by: ld a,b
 and 3
 jr z,pt_spell
 ld c,2
 rrca
 ld a,($CBF3)
 jr c,pt_right
 cp 1
 jr z,pt_which_word
 ld c,1
 cp 5
 jr z,pt_which_word
 ld c,5
 jr pt_which_word
pt_right: cp 5
 jr z,pt_which_word
 ld c,1
 cp 2
 jr z,pt_which_word
 ld c,5
pt_which_word: ld a,c
 jr pt_word
pt_spell: ld a,b
 and $2C
 ret z
 ld a,($CBF3)
 and a
 jr z,pt_moved
 ld c,1
 bit 3,b
 jr z,pt_lower
 cp 1
 jr z,pt_moved
 cp 5
 jr z,pt_which_word
 ld c,5
 jr pt_which_word
pt_lower: ld c,5
 cp 1
 jr z,pt_which_word
 ld c,2
 cp 5
 jr z,pt_which_word
 jr pt_moved
pt_word: ld ($CBF3),a
 ld a,$10
 ld ($C0EF),a
 jr cursor
pt_moved: ld a,$10
 ld ($C0EF),a
 ld a,($C749)
 ld c,a
 ld a,($CBF3)
 and a
 jr z,pt_from
 ld c,$FF
 bit 3,b
 jr z,pt_from
 ld c,8
pt_from: xor a
 ld ($CBF3),a
 ld hl,$C77B
 ld a,b
 ld b,0
 bit 3,a
 jr nz,pt_up
pt_down: inc c
 ld a,c
 cp 8
 jr z,pt_save
 push hl
 add hl,bc
 ld a,(hl)
 pop hl
 and a
 jr z,pt_down
 jr pt_found
pt_up: dec c
 bit 7,c
 jr nz,pt_save
 push hl
 add hl,bc
 ld a,(hl)
 pop hl
 and a
 jr z,pt_up
pt_found: ld a,c
 ld ($C749),a
 jr cursor
pt_save: ld b,1
 bit 7,c
 jr z,pt_which
 inc b
pt_which: ld a,b
 ld ($CBF3),a
 jr cursor

ask: ldh a,($4F)
 push af
 xor a
 ldh ($4F),a
 ld hl,ITEM_AT1
 call ask_blank
 ld hl,ITEM_AT2
 call ask_blank
 ld hl,SAVE_AT1
 call ask_blank
 ld hl,ITEM_AT3
 ld de,ask_text
 ld b,13
 call ask_words
 ld hl,SAVE_AT2
 ld b,3
 call ask_words
 ld hl,SAVE_AT3
 ld b,2
 call ask_words
 ld a,1
 ldh ($4F),a
 ld hl,ITEM_AT1
 ld b,18
ask_white: ld a,4
 call put
 dec b
 jr nz,ask_white
 pop af
 ldh ($4F),a
 ld a,4
 jr pt_word
ask_blank: ld b,18
ask_1: xor a
 call put
 dec b
 jr nz,ask_1
 ret
ask_words: ld a,(de)
 inc de
 call put
 dec b
 jr nz,ask_words
 ret
unask: ld a,$10
 ld ($C0EF),a
 call draw
 ld a,2
 ld ($CBF3),a
 jr cursor

save: ld a,($C772)
 ld b,a
 add a,a
 ld c,a
 ld a,b
 cp 3
 ret nc
 ld b,0
 ld hl,slots
 add hl,bc
 add hl,bc
 add hl,bc
 ld a,(hl+)
 ld e,a
 ld a,(hl+)
 ld d,a
 ld a,$5A
 ld (de),a
 push de
 ld a,(hl+)
 ld e,a
 ld a,(hl+)
 ld d,a
 push hl
 ld hl,$C777
 ld b,50
 call sv_copy
 pop hl
 ld a,(hl+)
 ld e,a
 ld d,(hl)
 ld hl,$C600
 ld b,224
 call sv_copy
 pop de
 ld a,$A5
 ld (de),a
 call keep
 ld a,65
 ld ($CBFE),a
 ldh a,($4F)
 push af
 xor a
 ldh ($4F),a
 ld hl,SAVED_AT
 ld de,saved_text
 ld b,5
sv_text: ld a,(de)
 inc de
 call put
 dec b
 jr nz,sv_text
 pop af
 ldh ($4F),a
 ret
sv_copy: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,sv_copy
 ret
jingle: db 64,$C2,$83,59,$C2,$9D,54,$C2,$AC,49,$C4,$C1,0,0,0
slots: dw MARK0,MAIN0,MORE0,MARK1,MAIN1,MORE1,MARK2,MAIN2,MORE2

third: ld a,c
 ld b,$FF
th_1: inc b
 sub 3
 jr nc,th_1
 ld a,b
 ret
darken: ld b,a
 ld a,($CBF2)
 cp b
 ret z
 ld a,b
 ld ($CBF2),a
 ld a,1
 ldh ($96),a
 ret
shades: ld b,a
 ld a,($CBFD)
 dec a
 cp 2
 ld a,b
 jp c,to_mshades
 ld h,0
 add a,a
 add a,a
 add a,a
 add a,a
 add a,a
 ld l,a
 ld de,menu_colours
 add hl,de
 ld a,$A0
 ldh ($68),a
 ld b,32
sh_1: ld a,(hl+)
 ld c,a
 di
sh_2: ldh a,($41)
 and 2
 jr nz,sh_2
 ld a,c
 ldh ($69),a
 ei
 dec b
 jr nz,sh_1
 ret

put: ld c,a
 di
pu_1: ldh a,($41)
 and 2
 jr nz,pu_1
 ld a,c
 ld (hl+),a
 ei
 ret
draw: ldh a,($4F)
 push af
 xor a
 ldh ($4F),a
 call tiles_up
 ld de,menu_tiles
 call sheet
 ld a,1
 ldh ($4F),a
 ld de,menu_attrs
 call sheet
 jr dr_values
tiles_up: ldh a,($FF)
 push af
 ld a,2
 ldh ($FF),a
 ld a,$60
 ldh ($51),a
 xor a
 ldh ($52),a
 ldh ($54),a
 ld a,$10
 ldh ($53),a
 ld a,$FF
 ldh ($55),a
dr_wait: ldh a,($55)
 inc a
 jr nz,dr_wait
 pop af
 ldh ($FF),a
 ret
dr_values: xor a
 ldh ($4F),a
 ld a,($C774)
 ld d,a
 ld a,($C784)
 ld e,a
 ld hl,$9C28
 ld a,HEART
 call bar
 ld a,($C773)
 ld d,a
 ld a,($C783)
 ld e,a
 ld hl,$9C48
 ld a,MAGIC
 call bar
 ld a,($C775)
 ld d,a
 ld a,($C776)
 ld e,a
 ld hl,$9C68
 call number
 ld a,($C770)
 ld d,a
 ld a,($C771)
 ld e,a
 ld hl,$9C6D
 call number
 ld a,($C777)
 ld hl,$9CB1
 call digit
 ld a,($C778)
 ld hl,$9CD1
 call digit
 ld a,($C779)
 ld hl,$9CF1
 call digit
 ld a,($C793)
 ld hl,$9D31
 call digit
 ld a,($C794)
 ld hl,$9D51
 call digit
 ld a,($C700)
 and a
 jr z,dr_lives
 dec a
dr_lives: ld hl,$9D71
 call digit
 ld a,($C796)
 bit 4,a
 ld hl,$9D8F
 call z,wipe
 ld a,($C796)
 bit 2,a
 ld hl,$9D91
 call z,wipe
 ld b,0
dr_spell: push bc
 ld a,b
 call row_at
 ld b,0
 push hl
 ld hl,$C77B
 add hl,bc
 ld a,(hl)
 pop hl
 and a
 jr nz,dr_cost
 inc hl
 inc hl
 ld b,11
dr_blank: xor a
 push bc
 call put
 pop bc
 dec b
 jr nz,dr_blank
 jr dr_next
dr_cost: ld a,l
 add a,10
 ld l,a
 push hl
 ld a,c
 add a,a
 add a,a
 add a,a
 ld c,a
 ld a,($C778)
 dec a
 and 7
 add a,c
 ld c,a
 ld hl,COSTS
 add hl,bc
 ld a,(RAWLOW)
 call rdraw
 ld a,l
 srl a
 ld e,a
 ld d,0
 pop hl
 call number3
dr_next: pop bc
 inc b
 ld a,b
 cp 8
 jr nz,dr_spell
 ld b,0
dr_item: push bc
 ld a,b
 add a,$85
 ld l,a
 ld h,$C7
 ld a,(hl)
 and a
 jr nz,dr_owned
 ld a,b
 add a,a
 add a,ITEMS
 ld l,a
 ld h,$9D
 push hl
 call wipe
 pop hl
 ld a,l
 add a,32
 ld l,a
 call wipe
dr_owned: pop bc
 inc b
 ld a,b
 cp 8
 jr nz,dr_item
 pop af
 ldh ($4F),a
 xor a
 ld ($CBF3),a
 ld hl,$C77B
 ld b,8
dr_any: or (hl)
 inc hl
 dec b
 jr nz,dr_any
 and a
 jr nz,cursor
 ld a,1
 ld ($CBF3),a
cursor: ldh a,($4F)
 push af
 ld b,0
cu_row: push bc
 ld a,b
 cp 9
 jr c,cu_line
 ld a,8
cu_line: call row_at
 inc hl
 ld a,b
 cp 8
 jr c,cu_spell
 jr z,cu_word
 ld c,12
 cp 9
 jr z,cu_far
 ld c,6
cu_far: ld a,l
 add a,c
 ld l,a
cu_word: ld a,b
 sub 7
 ld c,a
 ld a,($CBF3)
 cp 3
 jr c,cu_asked
 sub 2
cu_asked: cp c
 ld a,0
 jr nz,cu_mark
 inc a
 jr cu_mark
cu_spell: ld a,($CBF3)
 and a
 ld a,0
 jr nz,cu_mark
 ld a,($C749)
 cp b
 ld a,0
 jr nz,cu_mark
 inc a
cu_mark: ld d,a
 xor a
 ldh ($4F),a
 ld a,d
 and a
 jr z,cu_put
 ld a,ARROW
cu_put: push hl
 call put
 pop hl
 ld a,1
 ldh ($4F),a
 pop bc
 push bc
 ld a,b
 ld b,12
 cp 8
 jr c,cu_colour
 ld b,5
cu_colour: ld a,d
 add a,4
 call put
 dec b
 jr nz,cu_colour
 pop bc
 inc b
 ld a,b
 cp 11
 jr nz,cu_row
 pop af
 ldh ($4F),a
 ret
row_at: ld c,a
 cp 8
 jr nz,ra_spell
 ld a,SAVE_ROW-SPELL_ROW
ra_spell: add a,SPELL_ROW
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld a,h
 add a,$9C
 ld h,a
 ret
sheet: ld hl,$9C00
 ld b,18
st_row: push bc
 ld b,20
st_cell: ld a,(de)
 inc de
 call put
 dec b
 jr nz,st_cell
 ld a,l
 add a,12
 ld l,a
 jr nc,st_same
 inc h
st_same: pop bc
 dec b
 jr nz,st_row
 ret
wipe: xor a
 jr put
digit: cp 10
 jr c,di_1
 ld a,9
di_1: add a,DIGIT
 jr put
bar: ld b,8
 push af
ba_1: ld a,e
 and a
 jr nz,ba_2
 xor a
 call put
 jr ba_next
ba_2: dec e
 ld a,d
 cp 32
 jr nc,ba_full
 add a,7
 srl a
 srl a
 srl a
 ld d,0
 jr ba_3
ba_full: sub 32
 ld d,a
 ld a,4
ba_3: ld c,a
 pop af
 push af
 add a,c
 call put
ba_next: dec b
 jr nz,ba_1
 pop af
 ret
number: ld bc,1000
 call tens
number3: ld bc,100
 call tens
 ld bc,10
 call tens
 ld a,e
 jr digit
tens: ld a,$FF
pl_1: inc a
 push af
 ld a,e
 sub c
 ld e,a
 ld a,d
 sbc a,b
 ld d,a
 jr c,pl_2
 pop af
 jr pl_1
pl_2: ld a,e
 add a,c
 ld e,a
 ld a,d
 adc a,b
 ld d,a
 pop af
 jr digit

pause_keys: push bc
 ld a,($CBF0)
 and a
 jr z,pk_play
 ldh a,($9E)
 ld ($CBF8),a
 ld a,($CBF5)
 ldh ($9E),a
 pop bc
 ret
pk_play: ldh a,($9E)
 ld b,a
 ld a,($CBF4)
 cpl
 and b
 ld c,a
 ld a,b
 ld ($CBF4),a
 bit 4,c
 jr z,pk_select
 xor a
 ld ($CBFD),a
pk_select: bit 5,b
 jr z,pk_begin
 ld a,($CE34)
 cp 5
 jr nz,pk_begin
 res 5,b
 set 4,b
 bit 5,c
 jr z,pk_begin
 ld a,2
 ld ($CBFD),a
pk_begin: ld a,($C736)
 and a
 jr nz,pk_no_file
 ldh a,($B1)
 cp 1
 jr nz,pk_no_file
 ldh a,($A1)
 and a
 jr nz,pk_no_file
 inc a
 ld ($CE20),a
 ld a,($CBF6)
 and a
 jr nz,pk_here
 ld a,($C019)
 cp 4
 jr nz,pk_first
 ld a,c
 and $24
 jr nz,pk_enter
 jr pk_mask
pk_first: and a
 jr nz,pk_mask
 bit 3,c
 jr z,pk_mask
 ld a,4
 ld ($C019),a
pk_enter: ld a,1
 ld ($CBF6),a
 ld a,2
 ld ($C0EB),a
 jr pk_eat
pk_here: ld a,c
 and $90
 jr z,pk_leave
 ld a,1
 ld ($CBFA),a
 jr pk_eat
pk_leave: ld a,c
 and $2C
 jr z,pk_eat
 ld a,2
 ld ($C0EB),a
 xor a
 ld ($CBF6),a
 bit 3,c
 jr nz,pk_last
 ld ($C019),a
 jr pk_eat
pk_last: ld a,4
 ld ($C019),a
pk_eat: ld a,b
 ld ($CBF7),a
 jr pk_mask
pk_no_file: xor a
 ld ($CBF6),a
pk_mask: ld a,($CBF7)
 and b
 ld ($CBF7),a
 cpl
 and b
 ldh ($9E),a
 pop bc
 ret

place: ld a,($C76C)
 cp 2
 ld a,($C736)
 jr nz,pl_plays
 cp $0B
 ret nz
 jr keep
pl_plays: cp 5
 jr z,pl_map
 cp 6
 jr z,pl_enter
 cp $0B
 jr z,pl_inside
 cp $14
 ret nz
 ld hl,$CE20
 ld a,(hl)
 ld (hl),0
 and a
 ret z
 jr load
pl_map: xor a
 ld ($CE21),a
 ret
pl_enter: ld a,($CE33)
 and a
 jr z,pl_walked
 xor a
 ld ($CE33),a
 ld a,($C748)
 ld l,a
 ld h,$AA
 ld a,($C073)
 or $80
 ld (hl),a
pl_walked: ld hl,$CE22
 ld a,($C706)
 ld (hl+),a
 ld a,($C748)
 ld (hl+),a
 ld a,($C073)
 ld (hl+),a
 ld a,($C074)
 ld (hl+),a
 ld a,($C562)
 ld (hl),a
 ret
pl_inside: ld a,($C707)
 and a
 jr z,pl_map
 cp 3
 jr nc,pl_palace
 ld a,1
 ld ($CE21),a
 ld ($CE27),a
 ld de,$CE28
 jr pl_copy
pl_palace: ld a,2
 ld ($CE21),a
 ld de,$CE2D
pl_copy: ld hl,$CE22
pl_five: ld b,5
 jr sv_copy

keep: ld a,($C772)
 cp 3
 ret nc
 call to_mkeep
 ld a,($C772)
 call extra_at
 push hl
 call slot_sum
 pop hl
 push hl
 ld a,76
 ld (hl+),a
 ld a,e
 ld (hl+),a
 ld a,d
 ld (hl+),a
 ld a,($CE21)
 ld bc,$CE2D
 cp 2
 ld a,1
 jr z,ke_place
 ld bc,$CE28
 ld a,($CE27)
ke_place: ld (hl+),a
 call ke_five
 ld bc,$CE28
 ld a,($CE27)
 ld (hl+),a
 call ke_five
 ld a,($C775)
 ld (hl+),a
 ld a,($C776)
 ld (hl+),a
 ld a,($C700)
 ld (hl+),a
 ld d,h
 ld e,l
 pop hl
 call extra_sum
 ld (de),a
 ret
ke_five: ld d,5
ke_1: ld a,(bc)
 inc bc
 ld (hl+),a
 dec d
 jr nz,ke_1
 ret
extra_at: ld c,a
 add a,a
 add a,a
 add a,c
 add a,a
 add a,a
 add a,$40
 ld l,a
 ld h,$B7
 ret
extra_sum: ld b,18
 xor a
es_1: add a,(hl)
 inc hl
 dec b
 jr nz,es_1
 ret
slot_sum: ld a,($C772)
 ld c,a
 add a,a
 add a,c
 add a,a
 ld c,a
 ld b,0
 ld hl,slots+2
 add hl,bc
 push hl
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ld de,0
 ld b,50
 call ss_1
 pop hl
 inc hl
 inc hl
 ld a,(hl+)
 ld h,(hl)
 ld l,a
 ld b,224
ss_1: ld a,(hl+)
 add a,e
 ld e,a
 ld a,d
 adc a,0
 ld d,a
 dec b
 jr nz,ss_1
 ret

load: ld a,($C772)
 cp 3
 ret nc
 call to_mclear
 call slot_sum
 ld a,($C772)
 ld b,3
lo_try: push bc
 push af
 call extra_at
 ld a,(hl)
 cp 76
 jr nz,lo_other
 push hl
 inc hl
 ld a,(hl+)
 cp e
 jr nz,lo_not
 ld a,(hl)
 cp d
 jr nz,lo_not
 pop hl
 push hl
 call extra_sum
 cp (hl)
 jr nz,lo_not
 pop hl
 pop af
 pop bc
 push hl
 call to_mload
 pop hl
 inc hl
 inc hl
 inc hl
 push hl
 ld bc,6
 add hl,bc
 ld de,$CE27
 ld b,6
 call sv_copy
 ld a,(hl+)
 ld ($C775),a
 ld a,(hl+)
 ld ($C776),a
 ld a,($C700)
 cp (hl)
 jr nc,lo_lives
 ld a,(hl)
 ld ($C700),a
lo_lives: pop hl
 ld a,(hl+)
 and a
 ret z
 ld a,(hl+)
 ld ($C706),a
 ld ($C70A),a
 ld a,(hl+)
 ld ($C748),a
 ld a,(hl+)
 ld ($C073),a
 ld a,(hl+)
 ld ($C074),a
 ld a,(hl)
 ld ($C562),a
 xor a
 ld ($C703),a
 ld ($C704),a
 ld ($C705),a
 ld ($C707),a
 ld ($C709),a
 ld ($C736),a
 ld a,6
 ld ($C768),a
 ld ($CE33),a
 ret
lo_not: pop hl
lo_other: pop af
 pop bc
 inc a
 cp 3
 jr c,lo_next
 xor a
lo_next: dec b
 jr nz,lo_try
 ret

ending: ld hl,$CE3B
 ld a,(hl)
 cp 48
 jr nc,en_begun
 ld (hl),48
en_begun: ld a,(THE_END)
 cp $ED
 ld a,(hl)
 jr nz,en_back
 cp 96
 ret nc
 inc (hl)
 ret
en_back: cp 49
 ret c
 dec (hl)
 ret

pause_row: ld hl,$D2C0
 ld de,$D320
 ld b,32
pr_1: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,pr_1
 ld hl,$D3E8
 ld de,$D3F0
 ld b,8
pr_2: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,pr_2
 ld hl,options_text
 ld de,$D320+OPTION_AT
 ld b,7
pr_3: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,pr_3
 ret

pause_options: xor a
 ld ($CBFA),a
po_out: call third_of
 push af
 call darken
 call convert
 pop af
 cp 4
 jr nz,po_out
 call frame
 call frame
 call to_options
 ld a,1
 ldh ($A5),a
po_in: call third_of
 ld b,a
 ld a,4
 sub b
 push af
 call darken
 call convert
 pop af
 and a
 jr nz,po_in
 ld ($CBF1),a
 ret
third_of: call frame
 ld a,($CBF1)
 inc a
 ld ($CBF1),a
 ld c,a
 call third
 cp 4
 ret nz
 xor a
 ld ($CBF1),a
 ld a,4
 ret
pause_colours: ldh a,($A1)
 and a
 jr z,pc_lit
 ld hl,$CA20
 ld b,64
 xor a
 ld ($CBFC),a
pc_black: ld (hl+),a
 dec b
 jr nz,pc_black
 ld hl,$CED8
 ld b,32
pc_dark: ld (hl+),a
 dec b
 jr nz,pc_dark
 ret
pc_lit: ld a,(SCHEME)
 cp 5
 jr c,pc_known
 xor a
pc_known: add a,$68
 ld d,a
 ld hl,$CA00
 ld bc,$CA20
pc_one: ld a,l
 and 3
 ld a,(hl)
 jr nz,pc_own
 ld a,($CA00)
pc_own: and 63
 add a,a
 bit 4,l
 jr z,pc_ground
 or $80
pc_ground: ld e,a
 ld a,(de)
 ld (bc),a
 inc e
 inc c
 ld a,(de)
 ld (bc),a
 inc c
 inc l
 ld a,l
 cp 32
 jr nz,pc_one
 ld a,d
 sub $68
 cp 2
 jr nc,pc_outlined
 ld a,($CA00)
 cp $0F
 jr z,pc_outlined
 ld hl,$CA07
 ld bc,$CA2C
pc_tint: ld a,(hl)
 cp $0F
 jr nz,pc_not_black
 push hl
 ld a,(bc)
 inc c
 ld l,a
 ld a,(bc)
 inc c
 ld h,a
 srl h
 rr l
 srl h
 rr l
 ld a,l
 and $E7
 ld (bc),a
 inc c
 ld a,h
 and $1C
 ld (bc),a
 pop hl
 dec c
 dec c
 dec c
pc_not_black: ld a,c
 add a,8
 ld c,a
 ld a,l
 add a,4
 ld l,a
 cp $10
 jr c,pc_tint
pc_outlined: ld a,($CE34)
 cp 5
 jr nz,pc_figures
 ld a,d
 sub $68
 cp 2
 jr nc,pc_same
 ld hl,usual_map
 ld bc,$CA00
pc_usual: ld a,(bc)
 cp (hl)
 jr nz,pc_same
 inc hl
 inc c
 bit 4,c
 jr z,pc_usual
 ld a,d
 sub $68
 rrca
 rrca
 ld l,a
 ld h,$6D
 ld de,$CA20
 ld b,32
 call pc_copy
 ld de,$CE00
 ld b,32
 call pc_copy
 jr pc_ready
pc_same: ld de,$CE00
 ld hl,$CA20
 ld b,16
 call pc_copy
 ld hl,$CA38
 ld b,8
 call pc_copy
 ld hl,$CA28
 ld b,8
 call pc_copy
pc_ready: ld a,($CBF0)
 sub 2
 cp 4
 ld a,0
 jr c,pc_flag
 inc a
pc_flag: ld ($CBFC),a
pc_figures: call flair_colours
 call pause_dim
 call soften
 ld a,($CE34)
 cp 5
 ret z
 ld de,$CE00
 ld hl,$CA20
 ld b,32
 call pc_copy
 ld a,(SCHEME)
 cp 5
 jr c,pk_known
 xor a
pk_known: add a,$68
 ld h,a
 ld l,$1E
 ld a,(hl+)
 ld d,(hl)
 ld e,a
 ld hl,$CA00
 ld bc,$CE00
pk_one: ld a,l
 and 3
 jr z,pk_black
 ld a,(hl)
 and 63
 cp $0F
 jr nz,pk_next
pk_black: ld a,e
 ld (bc),a
 inc c
 ld a,d
 ld (bc),a
 dec c
pk_next: inc c
 inc c
 inc l
 ld a,l
 cp 16
 jr nz,pk_one
 ld a,($CBF0)
 sub 2
 cp 4
 ret c
 ld a,1
 ld ($CBFC),a
 ret
pause_dim: ld a,($CBF2)
 and a
 ret z
 ld e,a
 ld hl,$CA20
 ld b,32
 call pd_1
 ld hl,$CE00
 ld b,16
 call pd_1
 ld hl,$CED8
 ld b,16
 jr pd_1
pc_copy: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,pc_copy
 ret
pd_1: push bc
 ld a,(hl+)
 ld c,a
 ld a,(hl-)
 ld b,a
 ld a,e
 cp 4
 jr c,pd_part
 ld bc,0
 jr pd_put
pd_part: srl b
 rr c
 ld a,e
 cp 2
 jr z,pd_half
 srl b
 rr c
 ld a,c
 and $E7
 ld c,a
 ld a,b
 and $1C
 ld b,a
 ld a,e
 cp 3
 jr z,pd_put
 ld a,(hl+)
 sub c
 ld c,a
 ld a,(hl-)
 sbc a,b
 ld b,a
 jr pd_put
pd_half: ld a,c
 and $EF
 ld c,a
 ld a,b
 and $3D
 ld b,a
pd_put: ld a,c
 ld (hl+),a
 ld a,b
 ld (hl+),a
 pop bc
 dec b
 jr nz,pd_1
 ret
frame: ldh a,($44)
 cp 140
 jr nc,frame
fr_1: ldh a,($44)
 cp 140
 jr c,fr_1
 ret
"""


def costs(prg):
    """The table of what the spells cost, found by the code that reads it to write it into the window."""
    for a in range(0x8000, 0xBFF0):
        i = prg.ins(0, a); j = i and prg.ins(0, a + 3); k = j and prg.ins(0, a + 4)
        if i and j and k and i[:2] == ("LDA", "aby") and 0x8000 <= i[2] < 0xA000 and j[:2] == ("LSR", "acc") and k[0] == "JSR": return i[2]
    raise ValueError("the table of the spells' costs was not found")


def slots(prg):
    """The table of addresses of the saved games, found by the routine that reads it: LDA $772 ASL TAY LDA table,Y."""
    for a in range(0x8000, 0xBFE0):
        i = prg.ins(5, a)
        if i and i[:3] == ("LDA", "abs", 0x772) and prg.ins(5, a + 3)[0] == "ASL" and prg.ins(5, a + 4)[0] == "TAY" and (j := prg.ins(5, a + 5))[:2] == ("LDA", "aby"):
            t = [prg.word(5, j[2] + 2 * n) for n in range(15)]
            if t[1] - t[0] == t[2] - t[1] == 50 and t[4] - t[3] == t[5] - t[4] == 224 and all(0x7400 <= x < 0x7740 for x in t[:6] + t[12:]): return t
    raise ValueError("the table of the saved games was not found")


def source(chr_, nes_costs, slots, squares):
    """The code, 2 KB of tiles from the game's pictures, and the colour schemes."""
    page = 8 * 0x2000; bg = lambda t: chr_[page + 0x1000 + t * 16:][:16]; sprite = lambda t: chr_[page + t * 16:][:16]
    letter = lambda c: 0xF4 if c == " " else 0xCE if c == "/" else 0xD0 + int(c) if c.isdigit() else 0xDA + ord(c) - 65
    tiles, at = [bg(letter(c)) for c in LETTERS], {c: n for n, c in enumerate(LETTERS)}

    def add(name, *new): at[name] = len(tiles); tiles.extend(new)
    mix = lambda full, empty, n: bytes(a & 0xFF00 >> n & 0xFF | b & 0xFF >> n for a, b in zip(full, empty))
    add("corner", bg(0xCA)); add("across", bg(0xCB)); add("upright", bg(0xCC)); add("arrow", bg(0x9C))
    for name, full, empty in ("heart", 0xC7, 0xC8), ("magic", 0xC6, 0x97): add(name, bg(empty), *(mix(bg(full), bg(empty), n) for n in (2, 4, 6)), bg(full))
    for name, t in ("sword", 0xC9), ("spell", 0xFA), ("shield", 0xF8), ("key", 0xB9), ("crystal", 0xCD), ("doll", 0x96): add(name, bg(t))
    for name, rows in ARROWS.items(): add(name, bytes(int(r.replace("#", "1").replace(".", "0"), 2) for r in rows.split()) + bytes(8))
    add("?", bytes(int(r.replace("#", "1").replace(".", "0"), 2) for r in ".####... ##..##.. ....##.. ...##... ...##... ........ ...##... ........".split()) + bytes(8))
    add("items", *(sprite(0x8C + n) for n in range(16)))
    if len(tiles) > 128: raise ValueError("too many tiles for the pause menu")
    grid = [[0] * 20 for _ in range(18)]; colour = [[4] * 20 for _ in range(18)]

    def write(y, x, s):
        for c in s: grid[y][x] = at[c]; x += 1
    for y in range(18): grid[y][0] = grid[y][19] = at["upright"]
    for y in (0, 4, 13, 17): grid[y] = [at["corner"]] + [at["across"]] * 18 + [at["corner"]]
    for y in range(5, 13): grid[y][13] = at["upright"]
    grid[4][13] = grid[13][13] = at["corner"]
    write(1, 2, "LIFE"); write(2, 2, "MAGIC"); write(3, 2, "EXP"); grid[3][12] = at["/"]
    for n, s in enumerate(NAMES): write(SPELL_ROW + n, 2, s)
    for y, name in (5, "sword"), (6, "spell"), (7, "shield"), (9, "key"), (10, "crystal"), (11, "doll"): grid[y][15] = at[name]
    grid[12][15], grid[12][17] = at["down"], at["up"]
    for n in range(8):
        for h in (0, 1): grid[ITEM_ROW + h][2 + 2 * n] = at["items"] + 2 * n + h; colour[ITEM_ROW + h][2 + 2 * n] = 6
    write(SAVE_ROW, 2, "SAVE"); write(SAVE_ROW, 8, "MAP"); write(SAVE_ROW, 14, "QUIT")
    sets = [(0x0F, 0x30, 0x12, 0x16), (0x0F, 0x38, 0x17, 0x38), (0x0F, 0x16, 0x27, 0x30), (0x0F, 0x30, 0x12, 0x16)]; shades = b""
    for dark in range(5):
        for s in sets:
            for c in s: shades += sum((v * (4 - dark) // 4) << 5 * k for k, v in enumerate(rgb555(c))).to_bytes(2, "little")
    data = {"menu_tiles": bytes(sum(grid, [])), "menu_attrs": bytes(sum(colour, [])), "menu_colours": shades, "options_text": bytes(letter(c) for c in "OPTIONS"), "saved_text": bytes(at[c] for c in "SAVED"), "ask_text": bytes(at[c] for c in "ARE YOU SURE?YESNO"), "usual_map": schemes.USUAL}
    more, places = flair.data(chr_, squares); data.update(more)
    # the three saved games: a mark, 50 bytes from $0777, 224 bytes from $0600; the addresses are in the game's own routine
    code = re.sub(r"\bjr\b", "jp", CODE + flair.CODE)
    for name, table in ("MAIN", 0), ("MORE", 6), ("MARK", 24):
        for n in range(3): code = code.replace(f"{name}{n}", str(slots[table // 2 + n] + 0x4000))
    for a, b in {"SAVED_AT-1": 0x9C01 + SAVE_ROW * 32, "SAVED_AT": 0x9C02 + SAVE_ROW * 32, "ITEM_AT1": 0x9C01 + ITEM_ROW * 32, "ITEM_AT2": 0x9C21 + ITEM_ROW * 32, "ITEM_AT3": 0x9C03 + ITEM_ROW * 32, "SAVE_AT1": 0x9C01 + SAVE_ROW * 32, "SAVE_AT2": 0x9C02 + SAVE_ROW * 32, "SAVE_AT3": 0x9C0E + SAVE_ROW * 32, "SAVE_ROW": SAVE_ROW, "SPELL_ROW": SPELL_ROW, "HEART": at["heart"], "MAGIC": at["magic"], "DIGIT": at["0"], "ARROW": at["arrow"], "THE_END": 0xD000 + 24 * 32 + 24, "ITEMS": ITEM_ROW * 32 + 2 - 256, "COSTS": nes_costs - 0x4000, "RAWLOW": 0xCBC0, "SCHEME": CHOSEN + [o[0] for o in OPTIONS].index("COLORS"), "OPTION_AT": 5, **places}.items():
        code = re.sub(rf"\b{a}\b", str(b), code)
    return code + "\n" + "\n".join(f"{n}:\n" + "\n".join("db " + ",".join(map(str, d[i:i + 16])) for i in range(0, len(d), 16)) for n, d in data.items()), b"".join(bytes(t[y // 2 + (y & 1) * 8] for y in range(16)) for t in tiles).ljust(2048, b"\0") + b"".join(schemes.tables())
