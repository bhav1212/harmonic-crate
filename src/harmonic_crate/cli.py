import argparse
from pathlib import Path

import soundfile as sf

from .audio import scan, synth
from .setlist import CURVES, build, export


def main():
    p = argparse.ArgumentParser()
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--example", action="store_true")
    src.add_argument("--folder", type=Path)
    p.add_argument("--out", type=Path, default=Path(".work"))
    p.add_argument("--curve", choices=CURVES, default="arc")
    p.add_argument("--start", type=int, help="Start second (default: center the excerpt)")
    p.add_argument("--seconds", type=int, default=60, help="Excerpt length (default: 60)")
    args = p.parse_args()
    try:
        folder = args.folder
        if args.example:
            folder = args.out / "synthetic"
            folder.mkdir(exist_ok=True, parents=True)
            for label, bpm, notes, vol in [
                ("First light", 110, [60, 64, 67], 0.12),
                ("High water", 126, [67, 71, 74], 0.36),
                ("Afterglow", 118, [57, 60, 64], 0.20),
            ]:
                path = folder / (label + ".wav")
                if not path.exists():
                    synth(path, bpm, notes, vol)
        tracks, hits = scan(
            folder, args.out / "analysis.sqlite3", start=args.start, seconds=args.seconds
        )
        seq = build(tracks, args.curve)
        export(seq, args.out)
        print(
            f"{len(tracks)} tracks / {hits} cache hits / curve: {args.curve}\n\nSlot  Track                     BPM    Key    Energy   Transition"
        )
        for i, (t, score) in enumerate(seq, 1):
            print(
                f"{i:>4}  {Path(t.path).stem[:22]:<22}  {str(t.bpm or '?'):>5}  {str(t.key or '?'):>5}    {t.energy:.2f}     {score if score is not None else '-'}"
            )
        print("\nExported set.m3u8 and rekordbox.xml; audio stayed on this device.")
    except (ValueError, OSError, sf.LibsndfileError) as exc:
        p.exit(2, f"harmonic-crate: {exc}\n")
