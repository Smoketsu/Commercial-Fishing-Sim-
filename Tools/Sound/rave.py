"""Write the rave's music, Assets/Minnow/Resources/DeckAudio/Rave.wav, note by note. Run: python Tools/Sound/rave.py (needs NumPy and SciPy).
Nothing in it is sampled except the ship's horn, the game's own CC0 recording TugHorn.wav, so it is free to ship.
Eight bars at exactly 120 beats a minute, like Disco.wav, because dancers are judged against the beat. Run it again after recordings.py, which drops its entry in recordings.json.
"""
import hashlib, json
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
R = 24000                                                    # samples a second
BEAT = R // 2                                                # samples in a beat
N = 32 * BEAT                                                # samples in the loop
HERE = Path(__file__).resolve().parent                       # this folder
RES = HERE.parents[1] / 'Assets/Minnow/Resources'
rng = np.random.default_rng(7)                               # the same noise every time


def put(track, beat, sound, gain=1.0):
    """Add sound to track at this beat, from 0. What runs past the end comes round to the start, so the loop has no seam."""
    np.add.at(track, (round(beat * BEAT) + np.arange(len(sound))) % N, sound * gain)


def times(seconds):
    return np.arange(round(seconds * R)) / R


def hertz(note):
    """note: MIDI number, 69 is the A of 440 Hz."""
    return 440 * 2 ** ((note - 69) / 12)


def ends(x, a=.003, b=.01):
    """Soft start and end. a, b: their seconds."""
    i = np.arange(len(x)) / R
    return x * np.minimum(1, i / a) * np.minimum(1, i[::-1] / b)


def saws(note, seconds, spread=.012, voices=7):
    """Several saw waves a little out of tune with each other. spread: how far, as a share of the pitch."""
    t, x = times(seconds), 0
    for k in np.linspace(-1, 1, voices):
        x = x + signal.sawtooth(2 * np.pi * (hertz(note) * (1 + spread * k) * t + rng.random()))
    return x / voices


def band(x, low, high):
    """Keep low to high Hz."""
    return signal.sosfilt(signal.butter(2, [low, high], fs=R, btype='band', output='sos'), x)


t = times(.34)                                               # kick drum: a tone that falls from 190 to 47 Hz
kick = ends(np.tanh(2.6 * np.sin(2 * np.pi * (47 * t + 143 * .028 * (1 - np.exp(-t / .028)))) * np.exp(-t / .13)), .001, .05)
clap = sum(np.pad(band(rng.normal(size=round(.2 * R)), 900, 5200) * np.exp(-times(.2) / (.012 if k < 2 else .07)), (round(.011 * k * R), round(.011 * (2 - k) * R)))
           for k in range(3))
hat = {long: ends(band(rng.normal(size=round(long * R)), 6500, 11500) * np.exp(-times(long) / (long / 3)), .001) for long in (.05, .2)}

drums, tune, horns = np.zeros(N), np.zeros(N), np.zeros(N)
ROOTS = [45, 45, 41, 43, 45, 45, 41, 40]                     # bass note of each bar: A, A, F, G, A, A, F, E
CHORDS = [(57, 60, 64), (57, 60, 64), (57, 60, 65), (55, 59, 62), (57, 60, 64), (57, 60, 64), (57, 60, 65), (56, 59, 64)]
STABS = (0, .75, 1.5, 2.25, 3, 3.5)                          # beats of each bar with a chord
RIFF = (12, 0, 7, 12, 15, 12, 7, 0, 12, 0, 7, 12, 14, 12, 10, 7)       # sixteenths over the bass note, for the second half
for beat in range(32):
    bar = beat // 4
    put(drums, beat, kick, 1.0)
    put(drums, beat + .5, hat[.2], .5)
    for k in range(4):
        put(drums, beat + k / 4, hat[.05], .28)
    if beat % 2:
        put(drums, beat, clap, .55)
    for k in (1, 2, 3):                                      # rolling bass between the kicks
        put(tune, beat + k / 4, ends(band(saws(ROOTS[bar] - 12, .115, .004, 3), 35, 900), .004, .02), 1.0)
for bar in range(8):
    for at in STABS:
        for note in CHORDS[bar]:
            x = saws(note + 12, .2)
            put(tune, bar * 4 + at, ends(band(x, 260, 6800) * np.exp(-times(.2) / .11), .003, .03), .75)
    if bar >= 4:
        for k, step in enumerate(RIFF):
            x = signal.square(2 * np.pi * hertz(ROOTS[bar] + 24 + step) * times(.1), .3)
            put(tune, bar * 4 + k / 4, ends(band(x, 500, 5200), .003, .03), .45)
for bar in (3, 7):                                           # a siren rises through the last bar of each half
    s = times(2)
    pitch = 420 * 2 ** (1.6 * s / 2) * (1 + .06 * np.sin(2 * np.pi * 4 * s))
    put(tune, bar * 4, ends(np.sin(2 * np.pi * np.cumsum(pitch) / R) * (s / 2) ** 1.5, .05, .02), .42)
for i in range(8):                                           # snare roll into the horn
    put(drums, 30 + i / 4, clap, .16 + .05 * i)

blast = wavfile.read(RES / 'FieldAudio/TugHorn.wav')[1] / 32768.
blast = blast / abs(blast).max()
power = abs(np.fft.rfft(blast * np.hanning(len(blast)), 1 << 18))
scale = np.fft.rfftfreq(1 << 18, 1 / R)
own = scale[np.argmax(np.where((scale > 80) & (scale < 1000), power, 0))]        # strongest tone of the horn, Hz
want = min((hertz(n) for n in range(33, 94, 12)), key=lambda f: abs(np.log(f / own)))                    # the nearest A
blast = signal.resample(blast, round(len(blast) * own / want))


LATE = .24                                                  # seconds until the recording has reached its full strength


def toot(seconds):
    """The ship's horn, cut short."""
    return ends(blast[round(LATE * R):round((LATE + seconds) * R)], .01, .12)


for beat, seconds in ((0, 1.35), (16, 1.35), (14, .3), (15, .3)):
    put(horns, beat, toot(seconds), 1.0)

phase = (np.arange(N) % BEAT) / BEAT                         # through the beat, 0 to 1
duck = .25 + .75 * np.clip(phase / .45, 0, 1) ** 1.3         # everything else gives way to the kick
mix = .7 * drums + 1.15 * tune * duck + 1.7 * horns * (.55 + .45 * duck)
whole = np.fft.rfft(mix)                                     # cut at 32 Hz and 10.6 kHz in one circle, so that the ends still meet
f = np.fft.rfftfreq(N, 1 / R)
mix = np.fft.irfft(whole * np.clip((f - 22) / 16, 0, 1) * np.clip((11200 - f) / 1000, 0, 1), N)
mix = np.tanh(.42 * mix / mix.std())
mix -= mix.mean()
mix *= min(.82 / abs(mix).max(), .17 / mix.std())
out = RES / 'DeckAudio/Rave.wav'
wavfile.write(out, R, np.rint(mix * 32767).astype('<i2'))
book = HERE / 'recordings.json'
rows = json.loads(book.read_text(encoding='utf-8'))
rows['cues']['Rave'] = dict(inputs=rows['cues']['TugHorn']['inputs'], loop=True, samples=N, sha256=hashlib.sha256(out.read_bytes()).hexdigest())
book.write_text(json.dumps(rows, indent=2, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
print(f'horn {own:.0f} to {want:.0f} Hz, rms {mix.std():.3f}, peak {abs(mix).max():.2f}, seam {abs(mix[0] - mix[-1]):.4f}')
