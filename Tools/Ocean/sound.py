"""Stereo audition for the continuous offline shot. Uses the C# track timing."""

import numpy as np
from scipy import signal
from scipy.io import wavfile
import struct, subprocess

rng = np.random.default_rng(904)
rate = 48000
t = np.arange(rate * 20) / rate
inputs = []
with open("runs/launch0.bin", "rb") as f:
    while block := f.read(80):
        row = struct.unpack("<18f2i", block)
        f.seek(row[-2] * 44 + row[-1] * 20, 1)
        inputs.append((row[15] / 14, row[17], row[4]))
speed, drive, heave = [
    np.interp(t, np.arange(len(inputs)) / 25, u) for u in np.array(inputs).T
]


def noise(a, b):
    y = signal.sosfilt(
        signal.butter(2, (a, b), btype="band", fs=rate, output="sos"),
        rng.normal(size=len(t)),
    )
    return y / y.std()


def channel():
    sea = noise(95, 610) * (0.016 + 0.011 * np.sin(2.72 * t) + 0.024 * np.abs(heave))
    wind = noise(300, 3500) * (0.007 + 0.003 * np.sin(3.5 * t))
    hiss = noise(600, 5700) * (0.046 + 0.012 * np.sin(t * 5.2)) * speed
    wash = (
        (noise(54, 175) * 0.045 + noise(190, 680) * 0.031)
        * drive
        * (1 + 0.23 * np.sin(t * 89))
    )
    return sea + wind + hiss + wash


stereo = np.array([channel(), channel()]).T
stereo += (
    (noise(44, 150) * 0.053 + noise(180, 460) * 0.022)
    * (1 + 0.17 * np.cos(t * 24))
    * drive
)[:, None]
edge = np.clip(np.minimum(t, 20 - t) * 3, 0, 1)
wavfile.write(
    "runs/mix.wav",
    rate,
    (np.tanh(stereo * 1.67) * edge[:, None] * 32000).astype("int16"),
)
subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        "runs/continuous.mp4",
        "-i",
        "runs/mix.wav",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "Minnow-Underway.mp4",
    ],
    check=True,
)
