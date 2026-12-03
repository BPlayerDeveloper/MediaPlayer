# BOOB Player - Release Notes (v1.0.0)

Last checked: 3 December 2026, on one Windows 11 machine.

**Verified** means an automated test passed or the behaviour was observed in the running player. A passing test often covers the logic only, not what appears on screen or comes out of the speakers. Anything not listed as verified should be treated as unverified.

---

## 1. Changes

### Playback and picture
* Fixed the purple frame on Dolby Vision Profile 20.
* Vulkan is now the default renderer. This addresses the white flash and wrong-colour frames seen on Direct3D 11.
* On Direct3D 11, the picture stays blank until it is correct.
* Fixed a freeze when switching content.
* Shorter gap between DCP reels.
* Fixed the thin white line at the screen edge in fullscreen.

### Streaming
* On-demand DASH (`.mpd`) streams are read by the player itself: seeking no longer freezes, and tracks have readable names. Live and DRM manifests are handled as before.
* The source badge shows codec and resolution for web streams.

### Live TV / IPTV
* Fixed the blank channel list.
* New provider login (Xtream Codes), live channels only.
* The URL button accepts `.mpd` links.
* The list shows 300 channels at a time; search covers all of them.

### Playlists and history
* Fixed the play queue; added previous/next and drag to reorder.
* New: open a folder as a playlist, playlists kept for 3 days, Recently Watched, resume.

### Interface
* Side drawers open over the video instead of pushing it aside.
* `[` and `]` adjust subtitle delay.
* Tone mapping values can be typed.
* New track and information icons; source and colour badges on their own row.
* Consistent "Rec.709" labels.

### Build
* Updated cx_Freeze scripts and removed the command-line executable.
* Removed debug points that crashed the frozen build.

---

## 2. Verified

### Observed in the running player
| What | Limits of the check |
| :--- | :--- |
| DASH playback, seeking, resume, quality and audio switching | One public on-demand stream |
| Codec badge on web streams | The same stream |
| Provider login, large channel list, channel playback | A stand-in server on the same PC, not a real provider |
| Overlay drawers and channel list layout | |
| Fullscreen without the white line | Confirmed by the user |
| Vulkan renderer picture | 46 of 46 launches correct; Direct3D 11 was wrong in 8 of 36 |

### Automated tests
212 tests: 194 passed, 7 skipped, 11 failed (see below).

| Area | Covered by passing tests |
| :--- | :--- |
| Play queue and history | Ordering, no duplicates, 3-day expiry, resume points |
| DASH and provider login | Manifest parsing, login, error messages without the password |
| Basic playback | ProRes, VP9, external audio and subtitles, a DCP package |
| DCP | Parsing, hash verification, subtitles, a multi-reel transition |
| Controls | Space and Escape, speed, A-B repeat, chapters, track selection, subtitles staying off |
| Go To and Pan & Scan | Input parsing, geometry, number pad routing |
| Snapshots | PNG / TIFF output, black bar cropping, channel order |
| Tone mapping | Preset selection and the settings sent to mpv |
| Stereoscopic 3D | Detection, filter generation, menu and dialog logic |
| Other | Shader miscompile detection, seek buffer safety, GPU name detection, themes, M3U parsing |

---

## 3. Not verified

* **Provider login against a real provider.**
* **Live streams**, IPTV or otherwise, including long sessions and poor networks. The built-in channel addresses have not been checked.
* **HDR output** to an HDR display, including pass-through on Vulkan.
* **Colour accuracy** of any tone mapping or Dolby Vision conversion.
* **Stereoscopic 3D** on 3D hardware.
* **3D LUTs** with real LUT files.
* **nvJPEG2000 GPU playback** and decode speed: the tests need samples that are not on this machine, or were skipped.
* **OpenCL (Grok) fallback** performance, and anything on AMD or Intel GPUs.
* **IAB / Atmos parsing** against real files, and multi-channel cinema audio hardware.
* **DVis DCP conversion.**
* **AV2 decoding.**
* **Clip export** and **seek bar thumbnails.**
* **Automatic restart after a solid white or red picture.**
* **Moving the window between SDR and HDR monitors.**
* **The packaged `.exe`**: the build check passes, but it has not been rebuilt with these changes.

### Tests that failed
These need sample media that is not on this machine, so they say nothing either way about the feature.

| Module | Failed |
| :--- | :--- |
| `test_nvjpeg2k_playback` | 5 |
| `test_dvis_dcp_conversion` | 2 |
| `test_iab` | 2 |
| `test_user_dcp` | 2 |

---

## 4. Known issues

### Not working
* **`Ctrl+0`** does nothing. It is assigned to both "Reset Speed" and "Fit to Video".
* **`Page Up`** enlarges the picture (Pan & Scan) instead of going to the previous chapter.
* **`Ctrl+Alt+3`** (stereoscopic 3D settings) is not active at startup; use Video → Stereoscopic 3D.

### Limitations
* Very small videos shrink the window to match, which squashes the side drawers. Maximizing avoids it.
* DASH playback does not adapt quality to connection speed. Live, DRM and other unsupported manifests may freeze on seek.
* Provider logins are sent unencrypted when the server address is `http`, and are stored inside channel addresses in history and saved playlists.
* Encrypted (KDM) DCPs are not supported.
* Windows only.

### Renderer
The bundled libmpv can miscompile shader constants on Direct3D 11, giving a solid or tinted purple, red, green or white picture. Vulkan avoids that step and is the default. If Vulkan cannot start, the player uses Direct3D 11, checks the compiled shaders and switches to OpenGL when they are wrong; HDR pass-through is unavailable after that switch. Replacing the libmpv DLLs with a build without the defect would be the permanent fix.

### Dolby Vision
* Near-black transitions in some Profile 20 files can show a brief blue or cyan tint in highlights.
* Seeking immediately after opening a file can fail; wait for playback to start.

---

## 5. Requirements

* Windows 10 or 11, 64-bit.
* `binaries.zip` extracted into the project root when running from source (`lib/` holds files too large for git).
* An NVIDIA GPU with nvJPEG2000 support for hardware DCP decoding. Other hardware uses the fallbacks listed above.
