"""The NES's sound registers played on the Game Boy: the game's own sound program writes them, wapu keeps them at
$CA88-$CA9F, and once in every update cold_sound sets the Game Boy's channels to match.

Two pulse channels, the triangle (as a wave) and noise are translated here, the recorded sounds in samples.py.

The game fades its notes by writing a lower volume every few updates. On the Game Boy a new volume is only heard when the
tone starts again, which clicks. So a note starts with the Game Boy's own fade at the speed the notes before it had
(snd_note), and snd_follow only starts it again when the two are more than a step apart. $CE40, $CE48 and $CE50, for the
pulses and noise: +0 volume by now, +1 the fade's speed, +2 time in 16ths of its clock, +3 updates since the game's
volume changed, +4 that volume, +5 speed for the next note. Volumes are those of the NES's mixer beside its triangle.
Silence is volume 0 with the channel left on, and for the wave a pitch far too high to hear: both without a pop."""
import samples
LENGTH = [10, 254, 20, 2, 40, 4, 80, 6, 160, 8, 60, 10, 14, 12, 26, 14, 12, 16, 24, 18, 48, 20, 96, 22, 192, 24, 72, 26, 16, 28, 32, 30]
NOISE = [4, 8, 16, 32, 64, 96, 128, 160, 202, 254, 380, 508, 762, 1016, 2034, 4068]
CLOCK = 1789773


def polynomial(period):
    """The Game Boy's noise setting whose speed is nearest."""
    want = CLOCK / period; best = None
    for s in range(14):
        for r in range(8):
            d = abs(524288 / (r or 0.5) / 2 ** (s + 1) / want - 1)
            if best is None or d < best[0]: best = d, s << 4 | r
    return best[1]


def mixed(level):
    """Volumes 0 to 15 of the NES as the Game Boy's, where 15 is as loud as the wave; the NES's triangle spans 0.246."""
    return [0] + [max(1, round(level(v) / 0.246 * 15)) for v in range(1, 16)]


def tables():
    decay = [0x90 | min(7, max(1, round((v + 1) * 64 / 240 * 15 / 9))) for v in range(16)]
    row = lambda name, v: f"{name}: db " + ",".join(map(str, v)) + "\n"
    wave = [n for n in range(16)] + [15 - n for n in range(16)]
    return (row("snd_lengths", [max(1, v // 2) for v in LENGTH]) + row("snd_decay", decay) + row("snd_noise", [polynomial(p) for p in NOISE])
            + row("snd_pulses", mixed(lambda v: 95.88 / (8128 / v + 100))) + row("snd_noises", mixed(lambda v: 159.79 / (12241 / v + 100)))
            + row("snd_wave", [wave[i] << 4 | wave[i + 1] for i in range(0, 32, 2)]))


def pulse(n):
    """Channel 1 or 2. State: +0 frames left, +1 volume last set, +2/+3 pitch last set, +4/+5 period, +6 slide, +7 volume
    register last seen; $CAC1-$CAC4 the periods last seen."""
    r, t, bit = 0x84 + 4 * n, 0xA0 + 8 * (n - 1), n - 1; nr = {1: 0x11, 2: 0x16}[n]; p = f"p{n}_"; base, base1 = f"$CE{0x38 + 8 * n:02X}", f"$CE{0x39 + 8 * n:02X}"
    a = lambda k: f"($CA{r + k:02X})"
    st = lambda k: f"($CA{t + k:02X})"
    return f"""
 ld a,($CA9D)
 bit {bit},a
 jr z,{p}mute
 ld a,($CAC0)
 bit {bit},a
 jr z,{p}old
 ld a,{a(2)}
 ld {st(4)},a
 ld a,{a(3)}
 and 7
 ld {st(5)},a
 xor a
 ld {st(6)},a
 ld a,{a(3)}
 call snd_length
 ld {st(0)},a
 jr {p}timer
{p}old: ld a,{a(1)}
 bit 7,a
 jr nz,{p}timer
 ld a,{a(2)}
 ld {st(4)},a
{p}timer: ld a,{a(0)}
 bit 5,a
 jr nz,{p}slide
 ld a,{st(0)}
 and a
 jr z,{p}mute
 dec a
 ld {st(0)},a
{p}slide: ld a,{a(1)}
 bit 7,a
 jr z,{p}even
 and 7
 jr z,{p}even
 ld a,{a(1)}
 swap a
 and 7
 ld b,a
 ld a,{st(6)}
 add a,2
{p}step: cp b
 jr z,{p}kept
 jr c,{p}kept
 sub b
 dec a
 push af
 push bc
 ld a,{st(4)}
 ld l,a
 ld a,{st(5)}
 ld h,a
 ld d,h
 ld e,l
 ld a,{a(1)}
 and 7
{p}shift: srl d
 rr e
 dec a
 jr nz,{p}shift
 ld a,{a(1)}
 bit 3,a
 jr z,{p}down
 ld a,l
 sub e
 ld l,a
 ld a,h
 sbc a,d
 ld h,a
 jr {p}moved
{p}down: add hl,de
{p}moved: ld a,l
 ld {st(4)},a
 ld a,h
 ld {st(5)},a
 pop bc
 pop af
 jr {p}step
{p}kept: ld {st(6)},a
{p}even: ld hl,{base}
 call snd_step
 ld a,{st(5)}
 cp 8
 jr nc,{p}mute
 ld h,a
 and a
 ld a,{st(4)}
 ld l,a
 jr nz,{p}heard
 cp 8
 jr c,{p}mute
{p}heard: ld a,($CA{0xC1 + 2 * bit:02X})
 cp l
 jr nz,{p}tune
 ld a,($CA{0xC2 + 2 * bit:02X})
 cp h
 jr z,{p}tuned
{p}tune: ld a,l
 ld ($CA{0xC1 + 2 * bit:02X}),a
 ld a,h
 ld ($CA{0xC2 + 2 * bit:02X}),a
 call snd_pitch
 ld a,e
 ld {st(2)},a
 ldh ($FF{nr + 2:02X}),a
 ld a,d
 ld {st(3)},a
 ldh ($FF{nr + 3:02X}),a
{p}tuned: ld a,{a(0)}
 and $C0
 ldh ($FF{nr:02X}),a
 ld a,{a(0)}
 bit 4,a
 jr z,{p}fades
 and 15
 ld hl,snd_pulses
 call snd_look
 jr z,{p}mute
 ld c,a
 ld a,($CAC0)
 bit {bit},a
 ld a,c
 ld hl,{base}
 jr nz,{p}note
 call snd_follow
 jr nc,{p}done
 jr {p}start
{p}note: call snd_note
 jr {p}start
{p}fades: ld c,a
 ld a,($CAC0)
 bit {bit},a
 jr nz,{p}fresh
 ld a,{st(7)}
 cp c
 jr z,{p}done
{p}fresh: ld a,c
 call snd_volume
 ld b,a
{p}start: ld a,1
 ld {st(1)},a
 ld a,b
 ldh ($FF{nr + 1:02X}),a
 ld a,{st(3)}
 or $80
 ldh ($FF{nr + 3:02X}),a
 jr {p}done
{p}mute: ld a,{st(1)}
 and a
 jr z,{p}done
 xor a
 ld {st(1)},a
 ld ({base}),a
 ld ({base1}),a
 ld a,$08
 ldh ($FF{nr + 1:02X}),a
 ld a,{st(3)}
 or $80
 ldh ($FF{nr + 3:02X}),a
{p}done: ld a,{a(0)}
 ld {st(7)},a
"""


CODE = "cold_sound:" + pulse(1) + pulse(2) + """
 ldh a,($C6)
 and a
 jr nz,tri_done
 ld a,($CA9D)
 bit 2,a
 jr z,tri_mute
 ld a,($CAC0)
 bit 2,a
 jr z,tri_old
 ld a,($CA90)
 and $7F
 srl a
 srl a
 inc a
 ld b,a
 ld a,($CA93)
 call snd_length
 cp b
 jr c,tri_short
 ld a,b
tri_short: ld ($CAB0),a
tri_old: ld a,($CA90)
 and $7F
 jr z,tri_mute
 ld a,($CA90)
 bit 7,a
 jr nz,tri_on
 ld a,($CAB0)
 and a
 jr z,tri_mute
 dec a
 ld ($CAB0),a
tri_on: ld a,($CA92)
 ld l,a
 ld a,($CA93)
 and 7
 ld h,a
 or l
 jr z,tri_mute
 call snd_pitch
 ld a,($CAB1)
 and a
 jr z,tri_start
 ld a,($CAB2)
 cp e
 jr nz,tri_tune
 ld a,($CAB3)
 cp d
 jr z,tri_done
tri_tune: ld a,e
 ld ($CAB2),a
 ldh ($FF1D),a
 ld a,d
 ld ($CAB3),a
 ldh ($FF1E),a
 jr tri_done
tri_start: call tri_begin
 jr tri_done
tri_begin: ld a,1
 ld ($CAB1),a
 ld a,($CAC6)
 and a
 call nz,snd_triangle
 ld a,$80
 ldh ($FF1A),a
 ld a,$20
 ldh ($FF1C),a
 ld a,e
 ld ($CAB2),a
 ldh ($FF1D),a
 ld a,d
 ld ($CAB3),a
 or $80
 ldh ($FF1E),a
 ret
tri_mute: ld de,$07FF
 ld a,($CAB1)
 and a
 jr z,tri_start
 ld a,($CAB3)
 cp d
 jr nz,tri_tune
 ld a,($CAB2)
 cp e
 jr nz,tri_tune
tri_done:
 ld a,($CA9D)
 bit 3,a
 jr z,noi_mute
 ld a,($CAC0)
 bit 3,a
 jr z,noi_old
 ld a,($CA97)
 call snd_length
 ld ($CAB8),a
noi_old: ld a,($CA94)
 bit 5,a
 jr nz,noi_on
 ld a,($CAB8)
 and a
 jr z,noi_mute
 dec a
 ld ($CAB8),a
noi_on: ld hl,$CE50
 call snd_step
 ld a,($CA96)
 and 15
 ld hl,snd_noise
 call snd_look
 ld c,a
 ld a,($CA96)
 bit 7,a
 jr z,noi_long
 set 3,c
noi_long: ld a,c
 ldh ($FF22),a
 ld a,($CA94)
 bit 4,a
 jr z,noi_fades
 and 15
 ld hl,snd_noises
 call snd_look
 jr z,noi_mute
 ld c,a
 ld a,($CAC0)
 bit 3,a
 ld a,c
 ld hl,$CE50
 jr nz,noi_note
 call snd_follow
 jr nc,noi_done
 jr noi_start
noi_note: call snd_note
 jr noi_start
noi_fades: ld c,a
 ld a,($CAC0)
 bit 3,a
 jr nz,noi_fresh
 ld a,($CABA)
 cp c
 jr z,noi_done
noi_fresh: ld a,c
 call snd_volume
 ld b,a
noi_start: ld a,1
 ld ($CAB9),a
 ld a,b
 ldh ($FF21),a
 ld a,$80
 ldh ($FF23),a
 jr noi_done
noi_mute: ld a,($CAB9)
 and a
 jr z,noi_done
 xor a
 ld ($CAB9),a
 ld ($CE50),a
 ld ($CE51),a
 ld a,$08
 ldh ($FF21),a
 ld a,$80
 ldh ($FF23),a
noi_done: ld a,($CA94)
 ld ($CABA),a
 xor a
 ld ($CAC0),a
""" + samples.CONTROL + """
snd_length: rrca
 rrca
 rrca
 and 31
 ld hl,snd_lengths
 add a,l
 ld l,a
 jr nc,sl1
 inc h
sl1: ld a,(hl)
 ret
snd_look: add a,l
 ld l,a
 jr nc,lk_1
 inc h
lk_1: ld a,(hl)
 and a
 ret
snd_step: inc hl
 ld a,(hl+)
 and a
 jr z,sp_still
 swap a
 ld b,a
 ld a,(hl)
 add a,17
 ld (hl),a
 sub b
 jr c,sp_still
 ld (hl),a
 dec hl
 dec hl
 ld a,(hl)
 and a
 jr z,sp_zero
 dec (hl)
sp_zero: inc hl
 inc hl
sp_still: inc hl
 inc (hl)
 ret nz
 dec (hl)
 ret
snd_note: ld (hl+),a
 swap a
 ld b,a
 swap a
 push af
 push hl
 ld de,4
 add hl,de
 ld a,(hl)
 pop hl
 ld (hl+),a
 or b
 ld b,a
 xor a
 ld (hl+),a
 ld (hl+),a
 pop af
 ld (hl),a
 ret
snd_follow: ld c,a
 ld d,h
 ld e,l
 inc hl
 inc hl
 inc hl
 ld b,(hl)
 inc hl
 cp (hl)
 jr z,sf_same
 ld a,(hl)
 ld (hl),c
 dec hl
 ld (hl),0
 inc hl
 inc hl
 sub c
 dec a
 jr nz,sf_judge
 ld a,b
 cp 10
 jr c,sf_quick
 xor a
sf_quick: cp 8
 jr c,sf_speed
 ld a,7
sf_speed: ld (hl),a
sf_judge: ld h,d
 ld l,e
 ld a,(hl+)
 sub c
 jr z,sf_fine
 ld b,a
 ld a,(hl-)
 and a
 jr z,sf_again
 ld a,b
 inc a
 cp 3
 jr c,sf_fine
sf_again: ld a,c
 call snd_note
 scf
 ret
sf_same: ld h,d
 ld l,e
 ld a,(hl+)
 sub c
 jr z,sf_fine
 inc a
 cp 3
 jr nc,sf_hold
sf_fine: and a
 ret
sf_hold: ld h,d
 ld l,e
 push hl
 ld de,5
 add hl,de
 ld (hl),0
 pop hl
 ld a,c
 call snd_note
 scf
 ret
snd_volume: and 15
 ld hl,snd_decay
 add a,l
 ld l,a
 jr nc,sv1
 inc h
sv1: ld a,(hl)
 ret
snd_pitch: inc hl
 ld d,h
 ld e,l
 srl d
 rr e
 srl d
 rr e
 srl d
 rr e
 push de
 add hl,de
 srl d
 rr e
 srl d
 rr e
 add hl,de
 srl d
 rr e
 add hl,de
 pop de
 ld a,h
 cp 8
 jr c,sp_low
 ld hl,$0800
sp_low: xor a
 sub l
 ld e,a
 ld a,8
 sbc a,h
 and 7
 ld d,a
 ret
snd_start: ld a,$80
 ldh ($FF26),a
 ld a,$77
 ldh ($FF24),a
 ld a,$FF
 ldh ($FF25),a
 xor a
 ldh ($FF10),a
 ld a,$08
 ldh ($FF12),a
 ldh ($FF17),a
 ldh ($FF21),a
 ldh ($FF1A),a
snd_triangle: xor a
 ldh ($FF1A),a
 ld ($CAC6),a
 ld hl,snd_wave
 ld c,$30
ss1: ld a,(hl+)
 ldh (c),a
 inc c
 ld a,c
 cp $40
 jr nz,ss1
 ret
""" + tables()
