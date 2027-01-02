"""Cut the boats' own horn, Assets/Minnow/Resources/DeckAudio/Horn.wav, out of TugHorn.wav. Run: python Tools/Sound/horn.py (needs NumPy and SciPy).
The cut is a loop without a seam, so the horn sounds for as long as the key is held. Run it again after recordings.py, which drops its entry in recordings.json.
"""
import hashlib, json
from pathlib import Path
import numpy as np
from scipy.io import wavfile
R = 24000                                                    # samples a second
HERE = Path(__file__).resolve().parent                       # this folder
RES = HERE.parents[1] / 'Assets/Minnow/Resources'
FADE = round(.12 * R)                                        # samples over which the end of the loop blends into what came before its start
START = round(.46 * R)                                       # first sample of the loop: the horn has reached its full strength

x = wavfile.read(RES / 'FieldAudio/TugHorn.wav')[1] / 32768.  # the whole blast
loud = np.sqrt(np.convolve(x * x, np.ones(FADE) / FADE, 'same'))  # its loudness around each sample
x = x / np.maximum(loud, loud.max() / 20)                    # as loud at the end as at the start
head = x[START - FADE:START]                                 # what comes before the loop
# Loop length, samples, for which the sound at the end is most like that before the start, so the blend does not cancel out.
N = max(range(round(.7 * R), round(1.05 * R)), key=lambda n: np.corrcoef(head, x[START - FADE + n:START + n])[0, 1])
mix = x[START:START + N].copy()
up = np.linspace(0, 1, FADE)                                 # share of what comes before the start
mix[-FADE:] = mix[-FADE:] * (1 - up) + head * up
mix -= mix.mean()
mix *= min(.8 / abs(mix).max(), .17 / mix.std())
out = RES / 'DeckAudio/Horn.wav'
wavfile.write(out, R, np.rint(mix * 32767).astype('<i2'))
book = HERE / 'recordings.json'
rows = json.loads(book.read_text(encoding='utf-8'))
rows['cues']['Horn'] = dict(inputs=rows['cues']['TugHorn']['inputs'], loop=True, samples=N, sha256=hashlib.sha256(out.read_bytes()).hexdigest())
book.write_text(json.dumps(rows, indent=2, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
fit = np.corrcoef(head, x[START - FADE + N:START + N])[0, 1]  # 1 is the same sound on both sides of the blend
print(f'loop {N / R:.3f} s, fit {fit:.2f}, rms {mix.std():.3f}, peak {abs(mix).max():.2f}, seam {abs(mix[0] - mix[-1]):.4f}')
