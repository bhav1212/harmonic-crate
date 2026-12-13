import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import correlate

MAJOR = np.array(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
)
MINOR = np.array(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
)
WHEELS = (
    [8, 3, 10, 5, 12, 7, 2, 9, 4, 11, 6, 1],
    [5, 12, 7, 2, 9, 4, 11, 6, 1, 8, 3, 10],
)


@dataclass(frozen=True)
class Track:
    path: str
    bpm: float | None
    key: str | None
    energy: float
    seconds: float


def analyze(path, *, start=None, seconds=60):
    if start is not None and start < 0:
        raise ValueError("Excerpt start must be non-negative.")
    if seconds < 2:
        raise ValueError("Choose an excerpt of at least two seconds.")
    with sf.SoundFile(path) as f:
        sr = f.samplerate
        duration = len(f) / sr
        if duration < 2:
            raise ValueError(f"{path.name}: use audio of at least two seconds.")
        frames = min(len(f), sr * seconds)
        offset = (len(f) - frames) // 2 if start is None else start * sr
        if len(f) - offset < 2 * sr:
            raise ValueError(f"{path.name}: less than two seconds left at {start}s.")
        f.seek(offset)
        y = f.read(frames, dtype="float32", always_2d=True).mean(axis=1)
    if not np.isfinite(y).all():
        raise ValueError(f"{path.name}: non-finite audio.")
    if sr != 22050:
        y = librosa.resample(y, orig_sr=sr, target_sr=22050)
        sr = 22050
    rms = float(np.sqrt(np.mean(y * y)))
    energy = float(np.clip((20 * np.log10(max(rms, 1e-8)) + 52) / 46, 0, 1))
    bpm = key = None
    if rms > 1e-5:
        hop = 256
        spec = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
        flux = np.maximum(np.diff(np.log1p(spec), axis=1), 0).mean(axis=0)
        if len(flux) > 20 and float(np.std(flux)) > 0.0001:
            centered = flux - flux.mean()
            ac = correlate(centered, centered, mode="full", method="fft")[
                len(flux) - 1 :
            ]
            lo = int(np.ceil(60 * sr / (180 * hop)))
            hi = min(len(ac) - 1, int(np.floor(60 * sr / (70 * hop))))
            if hi >= lo:
                lag = int(np.argmax(ac[lo : hi + 1])) + lo
                if ac[0] > 0 and ac[lag] / ac[0] > 0.12:
                    bpm = round(60 * sr / (hop * lag), 1)
        # A longer tonal window separates neighboring pitch classes; omit kick-dominated bass bins.
        tonal = np.abs(librosa.stft(y, n_fft=4096, hop_length=512))
        tonal[: int(135 * 4096 / sr)] = 0
        chroma = librosa.feature.chroma_stft(
            S=tonal**2, sr=sr, n_fft=4096, hop_length=512, tuning=0.0, octwidth=None
        ).mean(axis=1)
        if np.std(chroma) > 0.025:
            matches = [
                (
                    float(np.corrcoef(chroma, np.roll(profile, root))[0, 1]),
                    f"{WHEELS[m][root]}{('B', 'A')[m]}",
                )
                for m, profile in enumerate((MAJOR, MINOR))
                for root in range(12)
            ]
            score, code = max(matches)
            if score > 0.45:
                key = code
    return Track(str(path.resolve()), bpm, key, round(energy, 3), round(duration, 2))


def scan(folder, cache, *, start=None, seconds=60):
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise ValueError("Choose a local music directory.")
    cache.parent.mkdir(parents=True, exist_ok=True)
    tracks = []
    hits = 0
    with closing(sqlite3.connect(cache)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS tracks(path TEXT PRIMARY KEY,stamp TEXT NOT NULL,data TEXT NOT NULL)"
        )
        for path in sorted(folder.rglob("*")):
            if (
                path.suffix.casefold()
                not in {".wav", ".flac", ".ogg", ".aif", ".aiff", ".mp3"}
                or not path.is_file()
                or path.is_symlink()
            ):
                continue
            if "\n" in str(path) or "\r" in str(path):
                raise ValueError("Filenames with newlines cannot be exported safely.")
            stat = path.stat()
            stamp = f"v1:{stat.st_size}:{stat.st_mtime_ns}"
            if start is not None or seconds != 60:
                stamp += f":{start}:{seconds}"
            row = db.execute(
                "SELECT data FROM tracks WHERE path=? AND stamp=?", (str(path), stamp)
            ).fetchone()
            if row:
                tracks.append(Track(**json.loads(row[0])))
                hits += 1
            else:
                t = analyze(path, start=start, seconds=seconds)
                tracks.append(t)
                db.execute(
                    "INSERT OR REPLACE INTO tracks VALUES(?,?,?)",
                    (str(path), stamp, json.dumps(asdict(t))),
                )
    if not tracks:
        raise ValueError("No supported local audio files found.")
    return tracks, hits


def synth(path, bpm, notes, volume):
    sr = 22050
    t = np.arange(sr * 12) / sr
    wave = (
        sum(np.sin(2 * np.pi * (440 * 2 ** ((n - 69) / 12)) * t) for n in notes)
        * volume
        / len(notes)
    )
    phase = t % (60 / bpm)
    wave += volume * 1.6 * np.exp(-phase * 75) * np.sin(2 * np.pi * 90 * t)
    sf.write(path, np.clip(wave, -0.97, 0.97), sr)
