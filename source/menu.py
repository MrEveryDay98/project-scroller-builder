"""The screen with the game's options, opened from the screen that chooses a game (pause.py), and the choice of banks that follows from them.

It has a bank of its own: opt_start at $4000 reads the settings when the game starts, opt_menu at $4003 is the screen.
Settings live in the battery memory at $B780 (the NES's $7780, which the game never uses): two signs, a byte for each
option, their sum. Builds up to test 15 had them at $B680, which belongs to the third saved game: they are moved. Build 16 had
another second sign, and the colours in another order; builds up to 31 had a third, and no DEATH FLASH. $CBA0 the settings in use, $CBC0 and on the banks chosen, $CBE1 option at the cursor, $CBE2 first
option in sight, $CBE3 buttons held, $CBE4 frames until a held button repeats."""
import re
from options import OPTIONS, CHOSEN, RAWSEL

SHOWN = 12
TEXT = {                                                       # two lines of up to 19 letters for each option
    "AUTO FAIRY": ("CASTS FAIRY WHEN", "YOU FALL IN A PIT"), "FAST RUN": ("HOLD A OR B TO RUN", "IN SIDE VIEW"),
    "SWORD REACH": ("HITS A BIT FARTHER", ""), "ELEVATORS": ("SPEED OF ELEVATORS", ""),
    "KEY DOORS": ("DOES THE FAIRY PASS", "OR IS A KEY NEEDED"), "GAME OVER": ("WHERE YOU START", "AGAIN"),
    "EXP AT END": ("POINTS AFTER A", "GAME OVER"), "EXP SYSTEM": ("NEW: SAVE UP, THEN", "LEVEL: UP + START"),
    "CRYSTAL EXP": ("POINTS FOR PLACING", "A CRYSTAL"), "EXP NEEDED": ("POINTS FOR EACH", "LEVEL"),
    "SPELL COST": ("MAGIC EACH SPELL", "USES"), "ENEMIES": ("THEIR STRENGTH AND", "POINTS"),
    "ENEMY DROPS": ("OLD: AN ITEM EVERY", "SIXTH ENEMY"), "SPAWNS": ("ENEMIES THAT KEEP", "COMING"),
    "LINK DOLLS": ("HOW DOLLS GIVE", "LIVES"), "RED TUNIC": ("LIFE LEVEL FOR THE", "RED TUNIC"),
    "KINGS TOMB": ("HOW THE TOMB LOOKS", ""), "SECRET": ("FIND OUT", "FOR YOURSELF"),
    "BATTLE SONG": ("MUSIC IN FIGHTS ON", "THE ROAD"), "TEXT SOUND": ("SOUND OF TALKING", ""),
    "ITEM SOUND": ("SOUND OF SMALL", "ITEMS"), "LOW LIFE": ("ALARM WHEN LIFE", "IS LOW"),
    "TITLE": ("THE TITLE SCREEN", ""), "GRAPHICS": ("STYLE OF THE", "PICTURES"),
    "COLORS": ("ORACLE, DX: AS ON", "THE GAME BOY COLOR"), "DEATH FLASH": ("ON: RAPID FLASHING", "WHEN LINK DIES"),
}
SIGNS = {"+": "........ ...#.... ...#.... .#####.. ...#.... ...#.... ........ ........", ":": "........ ..##.... ..##.... ........ ..##.... ..##.... ........ ........",
         ",": "........ ........ ........ ........ ..##.... ..##.... .##..... ........", ">": ".#...... .##..... .###.... .####... .###.... .##..... .#...... ........"}

CODE = """
 jp opt_start
 jp opt_menu
opt_start: ld hl,CHOSEN
 ld b,COUNT
 xor a
os_clear: ld (hl+),a
 dec b
 jr nz,os_clear
 ld hl,$B780
 ld c,COUNT
 ld d,81
 call os_load
 jr z,os_valid
 ld hl,$B780
 ld c,25
 ld d,80
 call os_load
 jr z,os_newer
 ld hl,$B780
 ld c,25
 ld d,79
 call os_load
 jr nz,os_older
 ld a,(CHOSEN+24)
 cp 2
 jr nz,os_newer
 xor a
 ld (CHOSEN+24),a
os_newer: call os_store
 jr os_valid
os_older: ld hl,$B680
 ld c,24
 ld d,79
 call os_load
 jr nz,os_none
 ld hl,$B680
 ld b,27
 ld a,$FF
os_give: ld (hl+),a
 dec b
 jr nz,os_give
 call os_store
os_valid: ld hl,settings
 ld de,CHOSEN
 ld b,COUNT
os_check: ld a,(de)
 cp (hl)
 jr c,os_good
 xor a
 ld (de),a
os_good: inc hl
 inc e
 dec b
 jr nz,os_check
 jr os_banks
os_none: ld hl,CHOSEN
 ld b,COUNT
 xor a
os_zero: ld (hl+),a
 dec b
 jr nz,os_zero
os_banks: ld hl,records
 ld de,RAWSEL
os_next: ld a,(hl+)
 cp $FF
 jr z,os_done
 push de
 ld c,a
 ld b,0
 inc c
os_group: dec c
 jr z,os_found
 ld a,(hl+)
 ld e,a
 ld d,CHOSEN_HI
 ld a,(de)
 ld d,a
 ld a,(hl+)
 ld e,a
 xor a
os_times: add a,b
 dec e
 jr nz,os_times
 add a,d
 ld b,a
 jr os_group
os_found: ld a,(hl+)
 ld c,a
 push hl
 ld a,l
 add a,b
 ld l,a
 jr nc,os_near
 inc h
os_near: ld b,(hl)
 pop hl
 ld a,l
 add a,c
 ld l,a
 jr nc,os_after
 inc h
os_after: pop de
 ld a,b
 ld (de),a
 inc e
 jr os_next
os_done: ld a,(RAWSEL+14)
 ldh ($BC),a
 ldh ($BD),a
 ld a,(RAWSEL+15)
 ldh ($BB),a
 ldh ($BE),a
 ret

os_load: ld a,(hl+)
 cp 83
 ret nz
 ld a,(hl+)
 cp d
 ret nz
 ld de,CHOSEN
 ld b,0
os_read: ld a,(hl+)
 ld (de),a
 add a,b
 ld b,a
 inc e
 dec c
 jr nz,os_read
 ld a,(hl)
 cp b
 ret
os_store: ld hl,$B780
 ld a,83
 ld (hl+),a
 ld a,81
 ld (hl+),a
 ld de,CHOSEN
 ld bc,COUNT
os_save: ld a,(de)
 ld (hl+),a
 add a,b
 ld b,a
 inc e
 dec c
 jr nz,os_save
 ld (hl),b
 ret

opt_menu: di
 ld a,1
 ldh ($4F),a
 ld e,4
 call om_fill
 xor a
 ldh ($4F),a
 ld e,a
 call om_fill
 ld hl,letters
 ld de,$9000
 ld bc,$0400
om_font: ldh a,($41)
 and 2
 jr nz,om_font
 ld a,(hl+)
 ld (de),a
 inc de
 dec bc
 ld a,b
 or c
 jr nz,om_font
 xor a
 ld ($CBE1),a
 ld ($CBE2),a
 dec a
 ld ($CBE3),a
 ld hl,heading
 ld de,$9800
 call om_line
 call om_draw
om_ly: ldh a,($44)
 cp 145
 jr nz,om_ly
 ld a,$81
 ldh ($40),a
 xor a
 ldh ($42),a
 ldh ($43),a
 ld hl,shades
 call om_shades
om_frame: ldh a,($44)
 cp 144
 jr z,om_frame
om_wait: ldh a,($44)
 cp 144
 jr nz,om_wait
 call om_keys
 ld a,b
 and a
 jr z,om_frame
 bit 7,b
 jr nz,om_leave
 bit 5,b
 jr nz,om_leave
 ld a,($CBE1)
 bit 2,b
 jr z,om_1
 and a
 jr nz,om_up
 ld a,COUNT
om_up: dec a
 jr om_move
om_1: bit 3,b
 jr z,om_2
 inc a
 cp COUNT
 jr nz,om_move
 xor a
om_move: ld ($CBE1),a
 ld c,a
 ld a,($CBE2)
 cp c
 jr c,om_below
 ld a,c
 ld ($CBE2),a
 jr om_changed
om_below: add a,SHOWN-1
 cp c
 jr nc,om_changed
 ld a,c
 sub SHOWN-1
 ld ($CBE2),a
 jr om_changed
om_2: ld e,a
 ld d,0
 ld hl,settings
 add hl,de
 ld c,(hl)
 ld hl,CHOSEN
 add hl,de
 ld a,b
 and $11
 ld a,(hl)
 jr z,om_3
 inc a
 cp c
 jr c,om_set
 xor a
 jr om_set
om_3: bit 1,b
 jr z,om_frame
 and a
 jr nz,om_less
 ld a,c
om_less: dec a
om_set: ld (hl),a
om_changed: call om_draw
 jp om_frame
om_leave: call os_store
om_held: call om_pad
 and a
 jr nz,om_held
 ld hl,shades+32
 call om_shades
 call os_banks
 ldh a,($85)
 call swapbank
 xor a
 ld ($CBEC),a
 ldh a,($A0)
 add a,a
 ld b,a
 ld a,$FF
 ldh ($A0),a
 ld a,b
 call swapchr
 ei
 ret
om_shades: ld a,$A0
 ldh ($68),a
 ld b,16
om_shade: ldh a,($41)
 and 2
 jr nz,om_shade
 ld a,(hl+)
 ldh ($69),a
 dec b
 jr nz,om_shade
 ret

om_keys: call om_pad
 ld b,a
 ld a,($CBE3)
 ld c,a
 ld a,b
 ld ($CBE3),a
 cp c
 jr z,om_same
 ld a,24
 ld ($CBE4),a
 ld a,c
 cpl
 and b
 ld b,a
 ret
om_same: ld a,($CBE4)
 dec a
 ld ($CBE4),a
 jr z,om_again
 ld b,0
 ret
om_again: ld a,6
 ld ($CBE4),a
 ld a,b
 and $0F
 ld b,a
 ret
om_pad: ld a,$20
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
 or h
 ld h,a
 ld a,$30
 ldh ($00),a
 ld a,h
 bit 6,a
 ret z
 set 5,a
 ret

om_fill: ld hl,$9800
 ld bc,$0400
om_fill1: ldh a,($41)
 and 2
 jr nz,om_fill1
 ld a,e
 ld (hl+),a
 dec bc
 ld a,b
 or c
 jr nz,om_fill1
 ret
om_line: ld b,20
om_char: ldh a,($40)
 bit 7,a
 jr z,om_put
om_char2: ldh a,($41)
 and 2
 jr nz,om_char2
om_put: ld a,(hl+)
 ld (de),a
 inc de
 dec b
 jr nz,om_char
 ret
om_text: ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 ld d,h
 ld e,l
 add hl,hl
 add hl,hl
 add hl,de
 ret
om_draw: ld c,0
om_row: ld a,($CBE2)
 add a,c
 push bc
 ld c,a
 push bc
 call om_text
 ld de,names
 add hl,de
 ld de,$CB00
 ld b,20
om_copy: ld a,(hl+)
 ld (de),a
 inc e
 dec b
 jr nz,om_copy
 pop bc
 ld b,0
 ld hl,starts
 add hl,bc
 ld a,(hl)
 ld hl,CHOSEN
 add hl,bc
 add a,(hl)
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 ld de,values
 add hl,de
 ld de,$CB0C
 ld b,8
om_value: ld a,(hl+)
 ld (de),a
 inc e
 dec b
 jr nz,om_value
 ld a,($CBE1)
 cp c
 ld a,0
 jr nz,om_plain
 ld a,30
 ld ($CB00),a
 ld a,1
om_plain: add a,4
 pop bc
 push bc
 push af
 ld a,c
 add a,2
 call om_place
 pop af
 push de
 push af
 ld hl,$CB00
 call om_line
 pop af
 pop de
 ld c,a
 ld a,1
 ldh ($4F),a
 ld b,20
om_attr: ldh a,($40)
 bit 7,a
 jr z,om_attr3
om_attr2: ldh a,($41)
 and 2
 jr nz,om_attr2
om_attr3: ld a,c
 ld (de),a
 inc de
 dec b
 jr nz,om_attr
 xor a
 ldh ($4F),a
 pop bc
 inc c
 ld a,c
 cp SHOWN
 jr nz,om_row
 ld a,($CBE1)
 add a,a
 push af
 call om_text
 ld de,help
 add hl,de
 ld de,$99E0
 call om_line
 pop af
 inc a
 call om_text
 ld de,help
 add hl,de
 ld de,$9A00
 jp om_line
om_place: ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld de,$9800
 add hl,de
 ld d,h
 ld e,l
 ret
shades: dw 0,$7FFF,$4631,$7FFF,0,$03FF,$01AD,$03FF,0,0,0,0,0,0,0,0
 dw 0,0,0,0,0,0,0,0
"""


def text(s, n):
    """Letters as tile numbers: ASCII from the blank on."""
    if len(s) > n: raise ValueError(f"too long for the menu: {s}")
    return bytes(ord(c) - 32 for c in s.ljust(n))


def letters(chr_):
    """64 tiles for ASCII 32 to 95: the game's own letters and digits, and four signs."""
    out = bytearray(1024); font = chr_[0x1000:0x2000]
    for c in range(64):
        t = c - 16 + 0xD0 if 16 <= c < 26 else c - 33 + 0xDA if 33 <= c < 59 else None
        if t is not None: tile = b"".join(bytes((font[t * 16 + y], font[t * 16 + 8 + y])) for y in range(8))
        elif chr(c + 32) in SIGNS: tile = b"".join(bytes((int(r.replace("#", "1").replace(".", "0"), 2), 0)) for r in SIGNS[chr(c + 32)].split())
        else: continue
        out[c * 16:c * 16 + 16] = tile
    return bytes(out)


def source(options, records, chr_):
    """records: [(options that matter, [value for each combination of settings])], for the bytes from RAWSEL on."""
    counts = [len(v) for _, v in options.names]; data = {}
    data["settings"] = bytes(counts) or b"\0"; starts, values = [], b""
    for _, vs in options.names: starts.append(len(values) // 8); values += b"".join(text(v.rjust(8), 8) for v in vs)
    data["starts"], data["values"] = bytes(starts), values
    data["names"] = b"".join(text(" " + n if len(n) < 12 else n, 20) for n, _ in options.names)
    data["help"] = b"".join(text(" " + t, 20) for n, _ in options.names for t in TEXT[n])
    data["heading"] = text("OPTIONS      B: DONE".center(20), 20); data["letters"] = letters(chr_); r = b""
    for gs, table in records: r += bytes([len(gs)]) + b"".join(bytes([CHOSEN + g & 255, counts[g]]) for g in gs) + bytes([len(table)]) + bytes(table)
    data["records"] = r + b"\xFF"
    code = re.sub(r"\bjr\b", "jp", CODE).replace("CHOSEN_HI", str(CHOSEN >> 8)).replace("CHOSEN", str(CHOSEN)).replace("RAWSEL", str(RAWSEL)).replace("COUNT", str(max(1, len(counts)))).replace("SHOWN", str(SHOWN))
    return code + "\n" + "\n".join(f"{n}:\n" + "\n".join("db " + ",".join(map(str, d[i:i + 16])) for i in range(0, len(d), 16)) for n, d in data.items())
