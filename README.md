# AEC Client

> Real-time speech enhancement for Windows: acoustic echo cancellation + noise suppression → clean virtual mic for Discord, Zoom, Teams, and other voice apps.

| ![Desktop app](screenshots/main.png) | ![Web UI](screenshots/web-ui.png) |
|---|---|
| *Desktop `aec_gui.exe`* — full features, unsigned | *Web UI* — frozen 16 kHz, zero AV detections |

**Desktop app is the quality path.** The web UI is the 16 kHz zero-detection fallback — use it if the unsigned exe is blocked by your antivirus.

---

> ⚠️ **The desktop `aec_gui.exe` is unsigned.** SmartScreen/SecureAge may flag it. See [SECURITY.md](SECURITY.md). If you can't click past warnings, use the **web UI** instead.

---

## Table of Contents

- [What It Does](#what-it-does)
- [Quick Start — Desktop](#quick-start--desktop)
- [Quick Start — Web UI](#quick-start--web-ui)
- [Profiles](#profiles)
- [Features](#features)
- [Weak Hardware](#weak-hardware)
- [Runtime Dependencies](#runtime-dependencies)
- [Building from Source](#building-from-source)
- [Known Limitations](#known-limitations)
- [License](#license)
- [Credits](#credits)
- [Support](#support)
- [Why? (design decisions)](#why-design-decisions)

---

## What It Does

### The Problem

When you use a microphone near your speakers (or headphones), your mic picks up the sound coming out of them — your voice app hears an echo of everything the other person says. This is the classic **acoustic echo** problem. It also happens with **earphone crosstalk** (electrical leakage between headphone channels) and **wiring issues** that let speaker audio bleed into the mic signal.

### The Solution

AEC Client routes your microphone through an **acoustic echo canceller (AEC)** that subtracts the speaker sound from the mic signal, plus a **noise suppressor (NS)** that removes background noise. The cleaned audio goes to a virtual audio cable (VB-CABLE), which any voice app can use as its microphone.

```
Microphone ──┐
             ├─→ Engine → NS → VB-CABLE → Discord / Zoom / Teams
Speakers ────┘   (AEC3 / NKF / DTLN)
```

The result: your mic only captures your voice, not the echo, not the background noise.

---

## Quick Start — Desktop

1. Install [VB-CABLE](https://vb-audio.com/Cable/) (free). Reboot.
2. Download the latest release from [Releases](https://github.com/samudinzul/aec-client/releases/latest). Right-click the ZIP → Properties → **Unblock** → extract.
3. Run `aec_gui.exe` (More info → Run anyway if SmartScreen blocks it).
4. Select devices: **Mic** = your physical mic, **Speakers** = your physical speakers, **Send cleaned sound to** = `CABLE Input` (auto-picked).
5. Pick an engine at the top of the Audio tab (default **DTLN-AEC 128**). Click **Start**.
6. In Discord → Voice & Video: **Input Device** = `CABLE Output`; **Input Profile** = **Studio**. Keep speaker volume moderate.

Done. Talk normally with speakers on.

---

## Quick Start — Web UI

Double-click `web\start.bat` — it sets up Python, installs packages (first run ~1 min), and opens a native window. Requirements: Windows 10/11, Python 3.10+, VB-CABLE, ~500 MB free.

Leaner: run `python -m web.server` and open `http://localhost:8000/` in an existing browser.

Full docs: [web/README.md](web/README.md).

---

## Profiles

One combo selects the engine. The label always shows what runs.

| Label | Chain | Rate | Best for |
|-------|-------|------|----------|
| **DTLN-AEC 128** *(default)* | DTLN-128 → NS | 16 kHz | Best echo + noise handling |
| **WebRTC AEC3** | WebRTC AEC3 → NS | 16/48 kHz | Strongest canceller (loud speakers, echoey room) |
| **NKF-AEC** | NKF → NS | 16 kHz | Weak CPUs |

Noise suppression (Off / DTLN-NS / Hush / GTCRN) is a radio for every engine and never resets when switching engines. AEC3, NKF-AEC, DTLN-NS and GTCRN are hidden by default — tick **Show other AEC engines** for the AEC ones and **Show other NS backends** for the NS ones.

---

## Features

- **Noise suppression** — Off / DTLN-NS / Hush (default) / GTCRN (DTLN-NS and GTCRN hidden by default). Fail-open: a broken stage passes audio through, never mutes.
- **High-band splice** — captures mic at 48 kHz, runs the 16 kHz engine on the low band, splices real 8–24 kHz highs back. Default on.
- **Voice never cut** — soft limiter replaces hard clipping; fail paths fade, never mute.
- **Low latency** — 30–40 ms round-trip
- **Selectable sample rate** (16 / 48 kHz)
- **System tray** — runs in background
- **Device filtering** — virtual cables hidden from Mic/Reference dropdowns by default; tick **Show virtual devices** to include them (e.g. VoiceMeeter channels).
- **Live level meters** (post-stage signal)
- **Clock-drift correction** — stable over long calls
- **Wallpaper customization**, **Soundboard**, **Auto-save settings**, **Single-instance protection**, **Start with Windows**, **Auto-start filtering**
- **Stealth output** — exclusive-mode output invisible to screen-share audio capture (KOOK/Oopz/Discord)

---

## Weak Hardware

Models are tiny (NKF 45 KB, DTLN pairs a few MB); RAM is rarely the bottleneck. If your machine is very low-end:

1. Pick **NKF-AEC** (tick Show other AEC engines).
2. Set Noise suppression to **Off**.
3. Web UI: skip the native window (`python -m web.server` + browser).
4. Desktop: minimize to tray (render loop throttles when hidden).
5. Stay at 16 kHz (default).

---

## Runtime Dependencies

The release ZIP bundles all required DLLs and models. External: [VB-CABLE](https://vb-audio.com/Cable/).

---

## Building from Source

**Desktop:**
```bash
scripts/make-desktop-build.sh --fresh   # configure + build
scripts/make-release-desktop.sh         # package release
```

**Web:**
```bash
scripts/make-web-build.sh --fresh
scripts/make-release-web.sh
```

Requires MSYS2 UCRT64 (Windows) with CMake, Ninja, and the onnxruntime package.

---

## Known Limitations

- **Unsigned exe** — may be flagged by SmartScreen/SecureAge. Use the web build if blocked.
- **Windows-only** — miniaudio + VB-CABLE + WebRTC AEC3.
- **No GPU acceleration** — CPU-only inference.
- **No mastering chain** — no EQ/compressor/auto-gain by design.
- **High-band splice leaks some echo** — mitigated by VAD gating; residual echo remains during continuous remote speech.
- **DTLN-AEC residual-echo floor** — switch to WebRTC AEC3 or reduce speaker volume.
- **Model files required** — DTLN needs `.tflite` pair + TFLite runtime; Hush needs `weya_nc.dll` + bundle.
- **Hush backend is fragile** — fail-closed; stock install behaves as if Hush doesn't exist.
- **Web build frozen at 16 kHz** — no new audio features.
- **Steep for casual users** — multiple engines, NS backends, sample rates, device routing.

---

## License

MIT. See [LICENSE](LICENSE).

## Credits

- WebRTC AEC3 (Google), DTLN (Nils L. Westhausen), NKF-AEC (Ziteng Wang et al.), GTCRN, Hush (pulp-vision), VB-CABLE (Vincent Burel), miniaudio, ImGui, ONNX Runtime, TFLite.

## Contributing

PRs welcome. Please keep the zero-false-positive posture (see [SECURITY.md](SECURITY.md)).

## Support

- Issues: https://github.com/samudinzul/aec-client/issues
- Discussions welcome.


---

## Why? (design decisions)

Short answers to "why is it built this way."

- **Why desktop has 48 kHz, web only 16 kHz**  
  WebRTC AEC3 supports 48 kHz natively; DTLN/NKF are 16 kHz models. (Latency is similar either way.) Web build is frozen at 16 kHz for zero AV detections.
- **Why the chain is AEC → NS → HPF → Expander → Presence → Suppressor → AGC → Limiter**  
  echo first, then noise, then tonal cleanup; AGC last so it doesn't chase itself.
- **Why high-band splice uses time-domain VAD**  
  spectral VAD misses transients; time-domain catches clicks.
- **Why AGC defaults to off**  
  automatic gain can pump; manual gain is predictable.
- **Why GTCRN is desktop-only**  
  needs the desktop runtime; web stays 16 kHz zero-flag.
- **Why de-esser defaults to off**  
  can thin voices; opt-in.
- **Why no mastering chain**  
  naturalness over "produced radio voice"; Discord handles the rest.
- **Why Hush is default NS**  
  better at keyboards/mice/background talkers.
- **Why WebRTC AEC3 and NKF-AEC hidden by default**  
  advanced options; DTLN-128 is the safe default.
- **Why no code signing**  
  cost; web build is the zero-flag alternative.
- **Why Windows-only**  
  miniaudio + VB-CABLE + WebRTC AEC3.
- **Why no GPU acceleration**  
  CPU-only inference; cost scales with chain.
- **Why expander uses fixed thresholds**  
  predictable, no auto-tuning surprises.
- **Why presence shelf +4 dB at 5 kHz**  
  adds air without harshness.
- **Why SoftLimit knee -6 dBFS**  
  gentle limiting, no hard clipping.
- **Why residual suppressor is time-domain**  
  simpler, lower latency than spectral.
- **Why config uses positional slots**  
  backward compat with older config files.
- **Why start-with-Windows uses registry**  
  reliable auto-launch.
- **Why auto-start filtering is opt-in**  
  don't surprise users on first run.
- **Why latency is 30-40 ms**  
  frame-based 10 ms blocks + AEC/NS processing; lower would risk audio glitches; higher adds noticeable delay.
