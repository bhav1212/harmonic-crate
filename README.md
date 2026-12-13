# Harmonic Crate

![Status: alpha](https://img.shields.io/badge/status-alpha-205782)

Analyze a local music folder and build a DJ set that balances harmonic transitions with an energy curve.

![A real CLI run on three locally synthesized practice tracks](docs/demo.png)

## The problem

Sorting by BPM alone ignores tonal clashes and energy changes. Harmonic Crate scores adjacent tracks and leaves the final musical decision to the DJ.

## Features

Librosa spectral analysis, onset-flux tempo estimation, chroma-template major/minor key estimates in Camelot notation, RMS-based energy and a local SQLite cache. A deterministic greedy set builder balances curve fit, key-wheel distance and tempo. Print the track table and transition scores; export UTF-8 M3U and rekordbox XML referencing original files.

## Quickstart

```sh
git clone https://github.com/bhav1212/harmonic-crate.git
cd harmonic-crate
uv run --locked harmonic-crate --example --curve arc
uv run --locked harmonic-crate --example --curve cool
```

With [uv](https://docs.astral.sh/uv/) installed, the first run synthesizes three short original test signals locally; no music download or account is required. The second run reuses cached analyses. First-time audio-library initialization can take a minute. Look in `.work/` for the two playlists.

## Configuration and privacy

Use `--folder /path/to/your/music --out /path/to/private/output --curve build` (or `arc`, `cool`). Analysis reads the centre 60 seconds by default. Use `--seconds 30` for the middle 30 seconds or `--start 10 --seconds 30` to begin 10 seconds into each track. Both options take whole seconds. Excerpts stop at the end of the track and must contain at least two seconds. Changing the selection invalidates the cached analysis but preserves the full track duration in exports. Supported local formats depend on libsndfile (WAV, FLAC, OGG, AIFF and supported MP3). A changed file size or modification time invalidates its cache entry. Unknown key/tempo is shown as `?`, not replaced with a confident guess.

**No upload, audio redistribution, fingerprint service, or external model.** Files, absolute paths and cached metadata remain on your device. Do not publish playlists exposing personal paths. Half/double-tempo estimates, modulations and percussion-only recordings need human review. Energy measures loudness, not audience response. XML structure is tested; compatibility with every rekordbox version is not guaranteed.

## Architecture

```mermaid
flowchart LR
  Folder --> Analysis[Audio features]
  Analysis --> Cache[(Local cache)]
  Cache --> Builder[Harmonic and energy scoring]
  Builder --> Playlist[M3U / rekordbox XML]
```

## Roadmap

Manual overrides, full-track analysis windows and cue-point annotations. No beatmatching or audio mixing.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Use generated tones, not commercial tracks, for tests.

## License

[MIT](LICENSE).
