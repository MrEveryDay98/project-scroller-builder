"""The NES's recorded sounds. The game keeps them as steps of one bit, up or down; the builder turns the ones it uses
into the Game Boy's 4-bit waves. While one plays, a timer refills the wave channel with 32 steps at a time, so the
triangle is silent for that moment.

$CAC5 the sound the game asks for ($4012; it then plays to its end, however fast the updates come), 0 for none, $CAC6 the wave channel holds something else than the triangle; high memory
$C4/$C5 where the next 16 bytes are, $C6 how many times 16 are left, 0 when nothing plays."""
RATE = 32 * 32768 / 96                                         # 10,923 steps a second: 32 for every 96 ticks of the timer
NES = 1789773 / 54                                            # bits a second at the game's setting, the fastest
FREQUENCY = 2048 - 2097152 * 32 // 32 // int(RATE)


HOLD = 3, 7, 4, 4, 4, 4, 4                                    # screens the game lets each one play before it cuts it off


def names(prg):
    """The sounds in the game's table: [(first byte for $4012, for $4013)]. Found by the code that reads it."""
    b = 6; out = []
    for a in range(0x9000, 0x9400):
        i = prg.ins(b, a); j = prg.ins(b, a + 3) if i else None
        if i and j and i[:2] == ("LDA", "aby") and j == ("STA", "abs", 0x4012, 3): at = i[2]; break
    else: raise ValueError("the table of recorded sounds was not found")
    return [(prg.byte(b, at + 2 * n), prg.byte(b, at + 2 * n + 1)) for n in range(1, 8)]


def steps(prg, sounds):
    """The level after every bit, as the NES's counter goes on from one sound to the next."""
    level, out = 64, []
    for first, size in sounds:
        row = []
        for k in range(size * 16 + 1):
            v = prg.byte(7, 0xC000 + first * 64 + k)
            for n in range(8):
                up = v >> n & 1
                if up and level <= 125: level += 2
                elif not up and level >= 2: level -= 2
                row.append(level)
        out.append(row)
    return out


def held(row, screens):
    """What is heard: the recording starts again when it is over too early, and is cut off after its time."""
    n = int(NES * screens / 60.0988); return (row * (n // len(row) + 1))[:n]


def convert(row):
    """Levels at the Game Boy's speed, without the slow drift, 0 to 15; as loud against the triangle as on the NES."""
    ratio = NES / RATE; n = int(len(row) / ratio) // 32 * 32 or 32; mean = lambda a, b: sum(row[max(0, int(a)):max(int(a) + 1, int(b))]) / max(1, len(row[max(0, int(a)):max(int(a) + 1, int(b))]))
    low = [mean(k * ratio, (k + 1) * ratio) for k in range(n)]; drift = [sum(low[max(0, k - 60):k + 61]) / len(low[max(0, k - 60):k + 61]) for k in range(n)]
    x = [a - b for a, b in zip(low, drift)]; peak = max(map(abs, x)) or 1; gain = min(0.36, 7.5 / peak); out = []; left = 0
    for v in x:                                               # what rounding loses is added to the next step
        want = 7.5 + v * gain + left * 0.5; q = max(0, min(15, round(want))); left = want - q if abs(want - q) < 1 else 0; out.append(q)
    return bytes(out[k] << 4 | out[k + 1] for k in range(0, n, 2))


def build(prg):
    """(bytes for a bank, table for the sound code)"""
    sounds = names(prg); data = bytearray(); table = "snd_samples:"
    for (first, _), row, screens in zip(sounds, steps(prg, sounds), HOLD):
        d = convert(held(row, screens)); table += f"\ndb {first},{len(d) // 16}\ndw {0x4000 + len(data)}"; data += d
    if len(data) > 0x4000: raise ValueError("the recorded sounds do not fit in a bank")
    return bytes(data), table + "\ndb 0\n"


TIMER = """
timer: push af
 push hl
 ldh a,($C6)
 and a
 jr z,timer_end
 dec a
 ldh ($C6),a
 jr z,timer_end
 ld a,SAMPLEBANK
 ld ($2000),a
 ldh a,($C4)
 ld l,a
 ldh a,($C5)
 ld h,a
 xor a
 ldh ($1A),a
""" + "".join(f" ld a,(hl+)\n ldh (${0x30 + n:02X}),a\n" for n in range(16)) + f"""
 ld a,$80
 ldh ($1A),a
 ld a,{FREQUENCY & 255}
 ldh ($1D),a
 ld a,{0x80 | FREQUENCY >> 8}
 ldh ($1E),a
 ld a,l
 ldh ($C4),a
 ld a,h
 ldh ($C5),a
 ldh a,($86)
 ld ($2000),a
 pop hl
 pop af
 reti
timer_end: xor a
 ldh ($07),a
 ldh ($1A),a
 pop hl
 pop af
 reti
"""

CONTROL = """
 ld a,($CA9D)
 bit 4,a
 jr nz,smp_on
 xor a
 ld ($CAC5),a
 ret
smp_on: ld a,($CA9A)
 ld b,a
 ld a,($CAC5)
 cp b
 ret z
smp_find: ld hl,snd_samples
smp_next: ld a,(hl+)
 and a
 ret z
 cp b
 jr z,smp_start
 inc hl
 inc hl
 inc hl
 jr smp_next
smp_start: ld ($CAC5),a
 xor a
 ldh ($07),a
 ld ($CAB1),a
 ld a,1
 ld ($CAC6),a
 ld a,(hl+)
 inc a
 ldh ($C6),a
 ld a,(hl+)
 ldh ($C4),a
 ld a,(hl)
 ldh ($C5),a
 ld a,$20
 ldh ($1C),a
 ld a,160
 ldh ($06),a
 ld a,$FF
 ldh ($05),a
 ld a,7
 ldh ($07),a
 ret
"""
