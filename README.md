# BOOB Player

A dark-themed media player for Windows built on **libmpv** and **PyQt6**, with tools for Digital Cinema Packages (DCPs), HDR tone mapping and live TV.

What has and has not been checked is listed in [RELEASE_NOTES.md](RELEASE_NOTES.md). A feature appearing below means it is in the code, not that it has been verified.
# BOOB Player 🎬

A high-fidelity media workstation combining the rendering precision of **mpv** (`gpu-next`), the format versatility of **VLC**, the deep geometric controls of **MPC-HC**, and direct **NVIDIA nvJPEG2000 hardware acceleration** for theatrical Digital Cinema Packages (DCPs).

Engineered with a refined Minimalist Studio Dark aesthetic (`#0d0e12`), **BOOB Player** is designed for cinema professionals, colorists, projectionists, and power users seeking reference-grade, distraction-free playback.

---

## Images

<img width="1279" height="800" alt="image" src="https://github.com/user-attachments/assets/79c57dee-ce6d-48a3-a234-6213b3d1776f" />
<img width="1279" height="802" alt="image" src="https://github.com/user-attachments/assets/d4bec1d5-4b3d-4b54-8ab3-ca6f9ac3e98e" />
<img width="1555" height="959" alt="image" src="https://github.com/user-attachments/assets/740cd764-5fab-41ee-8f63-5e78fd0344df" />

## ✨ Comprehensive Feature Matrix

### 1. 🎞️ Theatrical Digital Cinema Package (DCP) Hardware Engine
* **NVIDIA nvJPEG2000 CUDA Hardware Acceleration (`core/nvjpeg2k_engine.py`)**:
  * Direct hardware decoding on NVIDIA GeForce / RTX GPUs via `nvjpeg2k_0.dll` and the CUDA driver runtime (`nvcuda.dll`).
  * Decodes 12-bit DCI-XYZ essence frames at Native 4K Master (`4096×2160`) at 24.0 and 48.0 fps (HFR) with zero UI-thread stutter (hardware ceiling ~56–58 FPS on RTX 5050; 150+ FPS in 2K mode).
  * **Dedicated Prefetch Worker Thread** (`NVJPEG2K-PrefetchWorker`): Proactively indexes MXF footers, parses KLV essence containers, and lookahead-prefetches frames.
  * **High-Precision 4ms Presentation Timer**: Synchronized with continuous display clock and audio PLL.
* **DCP Cryptographic Integrity & Hash Verification (`core/dcp_verifier.py`, `ui/dcp_dialog.py`)**:
  * Multi-threaded block-level SHA-1 and SHA-256 validation against the Packing List (`PKL.xml`).
  * Detects missing, corrupted, truncated, or tampered picture/sound/subtitle MXF containers.
  * Real-time throughput reporting (MB/s), per-asset verification status (`PASSED`, `FAILED`, `MISSING`, `SIZE_MISMATCH`), and one-click package QC verdict.
* **DCP Decoding Quality Selection**:
  * `Level 0`: Native 4K Master hardware decoding (`4096×2160`).
  * `Level 1`: Pixel-Perfect 2K Sub-Band Match (`2048×1080`).
  * `Level 2`: 1K Wavelet Proxy (`1024×540`) for ultra-low resource environments.
* **Universal DCP Parser (`core/dcp_parser.py`)**:
  * Traverses SMPTE and Interop packages: `ASSETMAP` / `ASSETMAP.xml`, `VOLINDEX`, and `PKL` (Packing List XML).
  * Resolves multi-reel Composition Playlists (`CPL`), extracting Content Title, Kind, Edit Rate/FPS, Entry Point, Duration, and Screen Aspect Ratio.
  * Maps UUIDs to physical 12-bit JPEG 2000 picture MXFs, 24-bit PCM audio MXFs, and Dolby Atmos/IAB bitstreams.
* **Seamless Multi-Reel Transitions**:
  * Background pre-warming and lookahead caching across multi-reel feature films, eliminating reel boundary playback freezes.
* **IMAX Theatrical GT 1.43:1 Support**:
  * Automatically detects laser-squeezed IMAX GT packages and performs real-time anamorphic unsqueezing on the GPU canvas (`4096×2864` / `2048×1432`).
* **Interactive DCP Inspector (`ui/dcp_dialog.py`)**:
  * Two-tab suite: 1) Composition Reels & Spatial Audio breakdown, 2) QC Integrity & Cryptographic Hash Verification.

---

## Running from source

1. Extract `binaries.zip` into the project root so that `lib/` contains `mpv-2.dll` / `libmpv-2.dll`. Without it the player will not start.
2. Install the dependencies and launch:

```powershell
pip install -r requirements.txt
```

```powershell
python boob_player.py
```

Command-line options: a file, URL or DCP folder to open, plus `--dcp`, `--iptv`, `--sub`, `--audio`, `--tonemap` and `--fullscreen`.

---

## Features

### Playback
* Local files and network streams, rendered with mpv `gpu-next` on Vulkan (Direct3D 11 if Vulkan cannot start).
* On-demand DASH (`.mpd`) streams with selectable video quality and audio tracks.
* Speed control with pitch correction, frame stepping, A-B repeat, chapters, Go To (timecode or frame).
* External audio and subtitle files, track selector, audio and subtitle delay.
* Source and colour badges on the controls bar.

### Playlists and history
* Play queue with previous/next, drag to reorder, drop files from Explorer, repeat and shuffle.
* Open a folder as a playlist, in natural episode order.
* Playlists kept for 3 days, Recently Watched, and resume from where you stopped.

### Live TV / IPTV
* M3U / M3U8 playlists from a file or URL, with categories and search.
* Provider login (Xtream Codes: server, user name, password). Live channels only. The login is not saved, but channel addresses in history and saved playlists contain it.
* Custom channels, and `.mpd` links through the URL button.
* A built-in list of public channels. Their addresses may stop working.

### Digital Cinema Packages
* SMPTE and Interop packages (ASSETMAP, PKL, CPL), multi-reel playback, timed-text subtitles.
* Decoding on NVIDIA nvJPEG2000, with OpenCL (Grok) and CPU fallbacks. Decode levels: 4K, 2K, 1K.
* Inspector with SHA-1 / SHA-256 verification against the packing list.
* IMAX 1.43:1 unsqueeze. Encrypted (KDM) packages are not supported.

### Picture
* Tone mapping for HDR10, HDR10+, HLG and Dolby Vision (Profiles 5 and 20), DCI-XYZ conversion.
* Adjustable curves, target peak, brightness, contrast, gamma, saturation and hue.
* HDR pass-through, 3D LUTs (`.cube` / `.3dl`), A/B comparison wipe.
* Pan & Scan, stereoscopic 3D modes.

### Other tools
* Lossless clip trimmer (stream copy), snapshots with black bar cropping.
* Seek bar thumbnails, codec information, statistics overlay.
* IAB / Atmos parsing and a 3D object visualizer.
* AV2 file recognition, with decoding through the bundled tools.

---

## Keyboard shortcuts

| Area | Key | Action |
| :--- | :--- | :--- |
| **Open** | `Ctrl+O` | Open file |
| | `Ctrl+Shift+O` | Open folder as playlist |
| | `Ctrl+D` | Open DCP folder |
| | `Ctrl+N` | Open network stream / URL |
| | `Ctrl+R` | Resume last playback |
| | `Ctrl+Q` | Exit |
| **Playback** | `Space` | Play / pause |
| | `S` | Stop |
| | `Left` / `Right` | Jump 10 seconds |
| | `,` / `.` | Previous / next frame |
| | `Ctrl+G` | Go To |
| | `Page Down` | Next chapter or reel |
| | `Shift+PageUp` / `Shift+PageDown` | Previous / next item in queue |
| | `Ctrl+Up` / `Ctrl+Down` | Speed up / slow down |
| | `Shift+[` / `Shift+]` / `\` | Set A / set B / clear A-B repeat |
| **Audio** | `M` | Mute |
| | `#` | Next audio track |
| | `Ctrl+A` | Add external audio |
| | `Ctrl+[` / `Ctrl+]` | Audio delay -50 / +50 ms |
| | `Ctrl+Alt+A` | IAB / Atmos visualizer |
| **Subtitles** | `V` | Subtitles on / off |
| | `J` / `Shift+J` | Next / previous subtitle track |
| | `Ctrl+U` | Add external subtitle |
| | `[` or `Z` | Subtitle delay -100 ms |
| | `]` or `X` | Subtitle delay +100 ms |
| **Picture** | `T` | Tone mapping drawer |
| | `Ctrl+L` | 3D LUT |
| | `Ctrl+Shift+H` | HDR pass-through |
| | `Ctrl+W` | A/B comparison wipe |
| | `_` | Next video track |
| | `Ctrl+1` / `Ctrl+2` / `Ctrl+3` | Window at 100% / 50% / 200% |
| | `Ctrl+Alt+Left` / `Ctrl+Alt+Right` | 3D convergence |
| **Pan & Scan** | `Num 9` / `Num 1` | Larger / smaller |
| | `Num 6` / `Num 4` | Wider / narrower |
| | `Num 8` / `Num 2` | Taller / shorter |
| | `Ctrl+Num 4/6/8/2` | Move |
| | `Ctrl+Num 5` | Centre |
| | `Alt+Num 3` / `Alt+Num 1` | Rotate |
| | `Alt+Num 2` / `Alt+Num 6` | Flip / mirror |
| | `Num 5` | Reset |
| **Tools** | `Ctrl+S` | Snapshot |
| | `Ctrl+Shift+E` | Lossless clip export |
| | `Ctrl+T` | Track selector |
| | `Ctrl+I` | Media information |
| | `Shift+I` | Statistics overlay |
| **View** | `F` or `F11` | Fullscreen |
| | `Escape` | Close the open drawer, then leave fullscreen |
| | Mouse wheel | Volume |

Shortcuts that currently misbehave are listed under Known issues in the release notes.

---

## Building

```powershell
python build_exe.py --check
```

```powershell
python build_exe.py --build
```

Add `--archive` to compress `dist/BOOBPlayer`. Packaging uses cx_Freeze ([setup.py](setup.py)).

## Tests

Run one module at a time; running the whole folder in a single process aborts partway.

```powershell
python -m unittest tests.test_playlist
```

Some modules need DCP or audio samples that are not in the repository.

---

## Project layout

```
boob_player.py            Entry point and command-line options
build_exe.py, setup.py    Packaging
core/
  mpv_engine.py           libmpv backend and renderer selection
  shader_integrity.py     Detects miscompiled shaders on Direct3D 11
  dash_manifest.py        Reads on-demand DASH manifests
  iptv_manager.py         M3U parsing and channel list
  xtream.py               IPTV provider login
  playlist_manager.py     Play queue
  session_store.py        Saved playlists, history, resume
  tonemap_engine.py       Colour pipeline
  dcp_parser.py, dcp_verifier.py, dcp_subtitle_engine.py
  nvjpeg2k_engine.py, grok_engine.py
  iab_engine.py, stereo3d_engine.py, pns_controller.py
  clip_trimmer.py, thumbnail_generator.py, media_inspector.py
  dolby and codec helpers: dvis_converter.py, dav2d_engine.py
  frame_sampler.py, gpu_detector.py, app_paths.py
ui/
  main_window.py          Window, menus, shortcuts
  video_widget.py         Video surface
  osc_controls.py         Controls bar
  overlay_drawer.py       Side panels drawn over the video
  iptv_drawer.py, playlist_drawer.py, tonemap_dialog.py
  history_controller.py   Recently Watched, restore, resume
  theme.py, icons.py      Stylesheets and drawn icons
  *_dialog.py             Dialogs
shaders/                  GLSL shaders
tests/                    unittest modules
```


#### Note: Claude was, in fact, used to implement certain parts (like IPTV and certain windows specific matters alongside a shader precompilation issue. 
