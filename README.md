# AEC Client

> Speech enhancement wrapper for Windows: acoustic echo cancellation (AEC3, NKF-AEC, DTLN) + noise suppression (DTLN-NS, Hush, GTCRN) → virtual mic for Discord, Zoom, Teams, and other voice apps.

| ![Desktop app](screenshots/main.png) | ![Web UI](screenshots/web-ui.png) |
|---|---|
| *Desktop `aec_gui.exe`* — full features, unsigned | *Web UI in its native window (`web/start.bat`)* — frozen 16 kHz, zero detections |

**Desktop app is the quality path.** The pure-Python web UI is the frozen 16 kHz zero-flag fallback — use it if the unsigned desktop exe gets blocked by your antivirus.

**Built entirely with open-source tools.** No proprietary SDKs. No cloud dependencies. No telemetry.

---

> ⚠️ **Important: the desktop `aec_gui.exe` is unsigned.** Windows Defender SmartScreen, SecureAge APEX, or other antivirus may flag it on first launch. This is expected for an unsigned binary bundling ML runtimes — see **SECURITY.md** for the full record and process. If you can't or don't want to click past warnings, use the **web UI** instead (pure Python, scans clean, 0 detections).

---

## Table of Contents

- [What It Does](#what-it-does)
- [Desktop vs Web build](#desktop-vs-web-build)
- [Design limitations](#design-limitations)
- [Features](#features)
- [Quick Start — Desktop](#quick-start-desktop)
- [Quick Start — Web UI](#quick-start-web-ui)
- [Profiles](#profiles)
- [Profile Comparison](#profile-comparison)
- [Runtime Dependencies](#runtime-dependencies)
- [Architecture](#architecture)
- [Why desktop has 48 kHz, web only 16 kHz](#why-desktop-has-48-khz-web-only-16-khz)
- [Why the audio chain is ordered AEC → NS → HPF → Expander → Presence → Suppressor → AGC → Limiter](#why-the-audio-chain-is-ordered-aec-ns-hpf-expander-presence-suppressor-agc-limiter)
- [Why high-band splice uses time-domain VAD, not spectral](#why-high-band-splice-uses-time-domain-vad-not-spectral)
- [Why AGC defaults to off](#why-agc-defaults-to-off)
- [Why GTCRN is desktop-only, not on web](#why-gtcrn-is-desktop-only-not-on-web)
- [Why de-esser defaults to off](#why-de-esser-defaults-to-off)
- [Why no mastering chain (EQ, compressor, auto-gain) by default](#why-no-mastering-chain-eq-compressor-auto-gain-by-default)
- [Why Hush is the default NS backend (not GTCRN)](#why-hush-is-the-default-ns-backend-not-gtcrn)
- [Why WebRTC AEC3 and NKF-AEC are hidden by default](#why-webrtc-aec3-and-nkf-aec-are-hidden-by-default)
- [Why no code signing](#why-no-code-signing)
- [Why Windows-only](#why-windows-only)
- [Why no GPU acceleration](#why-no-gpu-acceleration)
- [Why the expander uses fixed thresholds (100/150 RMS)](#why-the-expander-uses-fixed-thresholds-100150-rms)
- [Why the presence shelf is +4 dB at 5 kHz](#why-the-presence-shelf-is-+4-db-at-5-khz)
- [Why SoftLimit knee is -6 dBFS](#why-softlimit-knee-is-6-dbfs)
- [Why residual suppressor is time-domain, not spectral](#why-residual-suppressor-is-time-domain-not-spectral)
- [Why config uses positional slots (not JSON)](#why-config-uses-positional-slots-not-json)
- [Why start-with-Windows uses the registry (not a startup folder shortcut)](#why-start-with-windows-uses-the-registry-not-a-startup-folder-shortcut)
- [Why auto-start filtering is opt-in (not default)](#why-auto-start-filtering-is-opt-in-not-default)
- [Technical Stack](#technical-stack)
- [About the Neural Engines](#about-the-neural-engines)
- [Building from Source](#building-from-source)
- [Project Structure](#project-structure)
- [Known limitations](#known-limitations)
- [License](#license)
- [Credits](#credits)
- [Contributing](#contributing)
- [Support](#support)

---

## What It Does

AEC Client routes your microphone through a **processing profile** (an echo canceller stacked with a noise-suppression post stage), subtracts the sound coming from your speakers, and outputs a clean, echo-free signal to a virtual audio cable. Any voice app can then use that clean signal as its microphone input.

```
Microphone ─────────────────┐
                              ├─→ Engine ─→ NS ─→ VB-CABLE  ─→  Discord / Zoom
Speakers (loopback) ────────┘   (AEC3 / NKF / DTLN)
```



---

## Desktop vs Web build

The project ships two builds. Pick by what your machine / antivirus allows.

| Feature | Desktop `aec_gui.exe` | Web UI (`web/start.bat`) |
|---|---|---|
| Audio engine (AEC) | DTLN-AEC 128 / WebRTC AEC3 / NKF-AEC / Off | DTLN-AEC 128 / WebRTC AEC3 / NKF-AEC / Off |
| Noise suppression | Off / DTLN-NS / **Hush (default)** / GTCRN | Off / DTLN-NS / Hush (no GTCRN) |
| Output sample rate | 16 kHz or 48 kHz | 16 kHz only (frozen) |
| High-band splice (real 8–24 kHz highs) | Yes (default on) | No |
| "Show other AEC engines" toggle | Yes (hides WebRTC AEC3 + NKF-AEC) | Yes (hides WebRTC AEC3 + NKF-AEC) |
| Listen to myself → auto-route output | Yes | Yes |
| Stealth output (exclusive mode, screen-share safe) | Yes | No |
| Device refresh on disconnect | Yes | Yes (friendly error) |
| Live level meters (Mic/Ref/Out) | Yes | Yes |
| Soundboard | Yes | Yes |
| System tray / minimize to tray | Yes | Native window only |
| Wallpaper customization | Yes | Limited (browser backdrop) |
| Code signing | None (unsigned exe) | None (pure Python, 0 detections) |
| Antivirus detections | May be flagged (unsigned + ML runtimes) | 0 detections |
| Requires VB-CABLE | Yes | Yes |
| Requires Python | No | Yes (3.10+) |

**Rule of thumb:** use the **desktop build** for full quality (GTCRN + 48 kHz high-band splice). Use the **web build** only if the unsigned exe is blocked by your antivirus or you prefer not to run unsigned binaries — it is frozen at 16 kHz and lacks GTCRN / high-band splice.

## Design limitations

These are accepted trade-offs, not bugs. Documented here so expectations are set correctly.

- **No code signing.** The desktop exe is unsigned; only a paid cert or SignPath Foundation would fix it. The web build exists as the zero-flag alternative.
- **Windows-only.** Built on miniaudio + VB-CABLE + WebRTC AEC3 libs; no macOS/Linux port.
- **No GPU acceleration.** Inference is CPU-only; cost scales with the chain (NS on ≈ similar across engines).
- **No mastering chain.** No EQ/compressor/auto-gain by design — naturalness over "produced radio voice." Discord's own processing (Studio/Voice Isolation) handles the rest.
- **High-band splice leaks some echo.** The 8–24 kHz band is raw mic (AEC doesn't run on it). Mitigated by VAD gating + hysteresis + echo-aware scaling (toggleable via the **High-band VAD gate** checkbox), but residual echo remains during continuous remote speech. Full removal would need echo-aware high-band NS.
- **DTLN-AEC residual-echo floor.** Minimal echo remains even on the 16 kHz path; DTLN is slightly less aggressive than WebRTC AEC3. Mitigation: switch to WebRTC AEC3 or reduce speaker volume.
- **Single-instance uses window title prefix.** Focus-steal works across versions but degrades if the title changes; the mutex still prevents duplicate instances.
- **Model files required.** DTLN needs its `.tflite` pair + TFLite runtime; Hush needs `weya_nc.dll` + bundle. More moving parts than a self-contained binary.
- **Hush backend is fragile.** Fail-closed; a stock install behaves as if Hush doesn't exist until files are present.
- **Steep for casual users.** Multiple engines, NS backends, sample rates, device routing, Discord settings — more knobs than a single-preset tool.
- **Web build is frozen.** No new audio features; only security/compatibility fixes.

## Features

- **4 engine profiles** — one menu shows the engine and its chain (the engine is not configurable on its own):
  - **DTLN-AEC 128** *(default)* — dual-LSTM echo canceller (ICASSP 2021; 128 LSTM units for lower CPU). DTLN-NS removes background noise on top.
  - **WebRTC AEC3** — the same canceller Chrome and Google Meet use: strongest canceller.
  - **NKF-AEC** — tiny neural Kalman core (ICASSP 2023, 45 KB model), for weak CPUs.
  - AEC3 and NKF-AEC are **other AEC engines** — hidden from the menu by default; tick **Show other AEC engines** on the Appearance tab to reveal them.
- **What you see is what runs** — the profile label always reads `engine`, `engine → NS`, `engine → Hush`, or `engine → GTCRN`, and the status line reports the running chain, e.g. `Running (16000 Hz, DTLN-AEC + NS)`.
- **Noise suppression** — Off / DTLN-NS / Hush / GTCRN radio after the engine on every path. **Hush** *(default)* kills keyboards, mice and background talkers better at slightly more CPU. **DTLN-NS** is a second DTLN pair (same DSP as the echo canceller, minus the loud-playback feed) that removes background noise from the mic. **GTCRN** is labelled "hiss + keyboard" — transparent on hiss and keyboard noise at low CPU. Fail-open — a broken stage passes audio through, never mutes. (Hush needs `weya_nc.dll` + model bundle; without them it stays disabled and DTLN-NS is used.)
- **High-band splice** — capture mic at 48 kHz, run the 16 kHz engine on the low band (0–8 kHz), then splice the real 8–24 kHz mic band back on at 48 kHz output. Real highs, not synthesized. Includes a dedicated high-band NS so keyboard clicks no longer keep their sharp part. Default on. The high-band VAD gate (closes the spliced highs while there is no voice) is on by default and can be toggled with the **High-band VAD gate** checkbox in the Profile section.
- **Voice never cut** — a soft limiter replaces hard clipping, and every fail path fades instead of muting.
- **Lightweight** — tiny models (NKF is 45 KB, the DTLN pairs a few MB) with native inference; actual CPU depends on your machine — check Task Manager during a call. NKF-AEC has the lightest engine core, but with Noise suppression on, all chains cost about the same (every chain runs one NS stage).
- **Low latency** — 30–40 ms round-trip
- **Works with any audio device** — speakers, earphones, headsets
- **Selectable sample rate** (16 / 48 kHz)
- **Optional system tray** — runs in the background like a real utility
- **Device filtering** — virtual cables hidden from Mic/Reference dropdowns
- **Live level meters** (meters show the post-stage signal, i.e. what Discord hears)
- **Clock-drift correction** — stable over long calls
- **Wallpaper customization**
- **Soundboard** — drop `.wav` / `.mp3` / `.flac` / `.ogg` files into the `sounds/` folder and play them on top of your voice (one pad at a time; a new click takes over). A separate monitor stream lets you hear the pads locally while voice apps still get them via CABLE. A **Soundboard** tab holds the pad grid, gain, monitor device and a Stop-all.
- **Auto-save settings** to `aec_config.txt`
- **Single-instance protection** — launching twice brings the existing window to front
- **Start with Windows** — auto-launch on boot, starts minimized to tray (Appearance tab)
- **Auto-start filtering** — automatically starts processing on launch with saved config

### Weak Hardware (low CPU / low RAM)

The models are tiny (NKF is 45 KB; the DTLN pairs are a few MB), so RAM is rarely the bottleneck — CPU depends on your machine (check Task Manager during a call). If your machine is very low-end, in order of impact:

1. **Pick the NKF-AEC profile** — smallest engine, designed for weak CPUs. Reveal it by ticking **Show other AEC engines** on the Appearance tab.
2. **Pick "Off" in Noise suppression** — drops the post-engine stage from the chain, halving the neural models loaded.
3. **Web UI: skip the native window** — instead of `web\start.bat` (which opens a WebView2 window), run `python -m web.server` and open `http://localhost:8000/` in a browser you already have open. Saves the WebView2 renderer processes (~100 MB+).
4. **Desktop: minimize to tray** — the render loop throttles when hidden, cutting idle CPU to near zero.
5. **Stay at 16 kHz** (the default) — 48 kHz costs roughly 3× the DSP work for no echo-cancellation benefit on DTLN or NKF.

---

## Quick Start — Desktop

> **Unsigned executable.** `aec_gui.exe` is not code-signed. Windows Defender SmartScreen, SecureAge APEX, or other antivirus may show **"Windows protected your PC"** or similar. This is expected — click **More info → Run anyway**. If you can't or won't click past warnings, use the [web UI](#quick-start-web-ui) instead (pure Python, 0 detections). See [SECURITY.md](SECURITY.md) for the full record.

1. **Install [VB-CABLE](https://vb-audio.com/Cable/)** (free virtual audio cable). Reboot.
2. **Download** the latest release from [Releases](https://github.com/samudinzul/aec-client/releases/latest). Right-click the ZIP → Properties → **Unblock** → extract it anywhere (skips SmartScreen first-run prompts from the download mark).
3. **Run `aec_gui.exe`**. If Windows blocks it: More info → Run anyway. Or add a folder exclusion in Windows Security → Virus & threat protection → Manage settings → Exclusions → Add/remove.
4. **Select your devices** (the Audio tab opens straight at Profile):
   - **Your microphone** → your physical mic
   - **Your speakers** → your physical speakers
   - **Send cleaned sound to** → `CABLE Input (VB-Audio Virtual Cable)` (picked automatically)
5. **Pick an engine** at the top of the Audio tab — the label shows the engine and its chain (e.g. `DTLN-AEC 128 → GTCRN`). Start with the default **DTLN-AEC 128**. The **Noise suppression** radio (Off / DTLN-NS / Hush / GTCRN) shows for every engine. Ticks and the sample rate under More can be changed any time without losing the selection.
6. **Click Start**. Keep speakers at a moderate volume. Very loud speakers make any canceller leave echo behind (and can push AEC3 into cutting mid-sentence) — if the room must be loud, stay on DTLN-AEC 128.
7. **In Discord** → Voice & Video settings:
   - **Input Device**: `CABLE Output (VB-Audio Virtual Cable)`
   - **Input Profile**: **Studio** — one tap that turns on Discord's noise cleanup. Echo and hiss are already removed by this app (the NS stage handles noise on every path).
   - Prefer manual control? Pick the **Custom** profile instead: Echo Cancellation **OFF** (this app does it — two cancellers stacked fight each other), Noise Suppression **Krisp** (**Standard** on weak PCs), Automatic Gain Control **OFF**.

Done. Talk normally with speakers on.

---

## Quick Start — Web UI

> **Zero detections, frozen 16 kHz.** The web UI is a pure-Python local server — no `.exe`, no installer, nothing for antivirus heuristics to flag. It scans **0 detections** on VirusTotal. It does **not** have GTCRN, the 48 kHz high-band splice, or automatic 48 kHz output. Use it if the desktop exe gets blocked by your antivirus, or if you prefer not to run unsigned binaries.

**One click:** double-click `web\start.bat` — it creates a local Python environment, installs packages (first run only, ~1 min), then opens the GUI in a native app window (Edge WebView2 — no browser needed). Click it again any time to open another window while the server keeps running; close the window (or Ctrl+C) to stop.

**Leaner (less RAM, no extra processes):** skip the native window — activate the venv and run `python -m web.server`, then open `http://localhost:8000/` in your already-running browser. No WebView2 window, no extra renderer processes.

Requirements: Windows 10/11 64-bit, Python 3.10+ (one-time, free), VB-CABLE, ~500 MB free.

**Installing Python** — any one of:
- **cmd.exe or PowerShell:** `winget install -e --id Python.Python.3.12`
- **python.org installer (manual):** https://www.python.org/downloads/ — download it yourself, run it, and tick **"Add python.exe to PATH"** on the first screen. (No scripted/silent installs anywhere in this project — downloaders that fetch and silently run executables are exactly what antivirus heuristics flag.)

Then close and reopen your terminal (or reboot) so `python` is on PATH.

Full docs: [web/README.md](web/README.md).

---

## Profiles

One combo at the top of the Audio tab selects the engine. The label shows the engine name directly — plus `→ NS` / `→ Hush` / `→ GTCRN` while noise suppression is ticked — so the menu always tells you exactly what runs. The engine never changes any other way.

| Label | Chain | Rate | Post stages | What it is for |
|-------|-------|------|-------------|----------------|
| **DTLN-AEC 128** *(default)* | DTLN-128 → NS | 16 kHz | DTLN-NS / Hush / GTCRN | Best echo + noise handling; DTLN-NS removes background noise. |
| **WebRTC AEC3** | WebRTC AEC3 → NS | 16 kHz (48 kHz optional) | DTLN-NS / Hush / GTCRN | Reliable, well-tested baseline: strongest canceller + noise suppression. |
| **NKF-AEC** | NKF → NS | 16 kHz | DTLN-NS / Hush / GTCRN | Weak CPUs: cheap canceller, same post stage. |

- The **Noise suppression** radio (Off / DTLN-NS / Hush / GTCRN) shows for every engine. Switching engines never resets it.
- Sample rate (More → Processing), gains and devices are independent of the profile. Only the 16-kHz-only engines (DTLN, NKF) force the rate back to 16 kHz.
- Status line shows the active chain, e.g. `Running (16000 Hz, DTLN-AEC + NS)`.
- AEC3 and NKF-AEC are other AEC engines: hidden by default, revealed by ticking **Show other AEC engines** on the Appearance tab.

---

## Profile Comparison

| Profile | Your voice | Echo removed | CPU | When to use it |
|--------|------------|--------------|-----|----------------|
| **DTLN-AEC 128** *(default)* | Sounds natural | Very good | Moderate | **Start here.** Cleanest overall; also removes background noise. |
| **WebRTC AEC3** | Can sound a bit processed | Strongest | Moderate | Echo still getting through (loud speakers, echoey room). |
| **NKF-AEC** | Usually natural | Good (linear-only) | Small core (≈Moderate with NS) | Busy PC; or natural voice with a light cleanup chain. |

**Voice** = how natural you sound when both sides talk at once. **Echo** = how much of the other person’s speaker sound is cancelled out. With **Noise suppression** on (the default), every chain also runs the NS pair — total CPU lands roughly the same on all three; the engine gap shows with NS off.

**Quick pick:**
1. Stay on **DTLN-AEC 128** unless something is wrong.
2. Still hearing echo? Try **WebRTC AEC3** (voice may sound cleaned up).
3. Busy PC? Try **NKF-AEC**. Can glitch if speaker delay drifts.

Keep speaker volume moderate — very loud speakers make any engine treat your voice as echo.

---

## Runtime Dependencies

The release ZIP bundles all required DLLs:

| File | Size | Purpose |
|------|------|---------|
| `aec_gui.exe` | ~1.9 MB | Main application (includes the NKF neural engine) |
| `libwebrtc-audio-processing-1-3.dll` | ~950 KB | WebRTC AEC3 + high-pass filter |
| `onnxruntime.dll` | ~16 MB | Neural inference (NKF, DTLN ONNX fallback; official MS build, uncompressed) |
| `msvcp140/vcruntime140*.dll` | ~900 KB | VC++ 14 runtime (required by onnxruntime.dll) |
| `tensorflowlite_c.dll` | ~4.5 MB | TFLite runtime for DTLN (primary path) |
| `weya_nc.dll` | ~14 MB | Hush NS backend runtime (loads at Start when picked) |
| `libwinpthread-1.dll` | ~63 KB | MinGW thread runtime |
| `libgcc_s_seh-1.dll` | ~150 KB | GCC runtime |
| `libstdc++-6.dll` | ~2.6 MB | C++ standard library |
| `models/nkf.onnx` | ~45 KB | NKF model |
| `models/dtln_aec_128_{1,2}.tflite` | ~7 MB | DTLN-AEC 128 pair (default profile) |
| `models/dtln_ns_128_{1,2}.tflite` | ~4 MB | DTLN noise reduction pair |
| `models/gtcrn_simple.onnx` | ~0.5 MB | GTCRN NS backend (optional) |
| `models/hush_16k_onnx.tar.gz` | ~8 MB | Hush NS bundle (optional backend) |

**External dependency (user-installed):** [VB-CABLE](https://vb-audio.com/Cable/)

---

## Architecture

How audio flows through the app:

```
Your microphone  ─────────┐
                             ├─→  Engine  ─→  NS  ─→  VB-CABLE  ─→  Discord / Zoom
Your speakers  ───────────┘   (AEC3 / NKF / DTLN)
```

1. **Capture** — the mic and the speaker output (loopback) are read at the same time.
2. **Cancel** — the engine subtracts the speaker sound from the mic, leaving your voice; noise suppression cleans it further.
3. **Deliver** — through the soft limiter to VB-CABLE; Discord uses that as its microphone (meters show this signal).

Settings save automatically. Only one copy runs at a time (reopening focuses the existing window).

---

## Why desktop has 48 kHz, web only 16 kHz

The two builds differ in sample rate for fundamental technical reasons, not by choice.

**Desktop (48 kHz via high-band splice):**
- All neural engines (DTLN, NKF, GTCRN, Hush) are trained at 16 kHz — they can't run at 48 kHz.
- WebRTC AEC3 supports 48 kHz natively, but the NS backends don't.
- The high-band splice solves this: capture mic at 48 kHz, run the 16 kHz engine on the low band (0–8 kHz, where echo cancellation matters), then splice the real 8–24 kHz mic band back on at 48 kHz output. Real highs, not synthesized.
- This requires C++ (miniaudio for 48 kHz capture, ONNX Runtime / TFLite for inference, 193-tap FIR resampler, STFT high-band NS). Pure Python can't do this at acceptable CPU cost.

**Web (16 kHz only, frozen):**
- Pure Python with no compiled extensions — no C++ runtime, no ONNX, no TFLite.
- The neural models (DTLN) run via LiteRT (TensorFlow Lite Python bindings), which is 10–50× slower than C++.
- 48 kHz splice (STFT, 3× resampling, VAD gating) would overload a Python pump thread.
- The web build's purpose is "zero VirusTotal detections" — adding compiled binaries or heavy DSP would compromise that.
- 16 kHz is sufficient for voice intelligibility (all speech energy is below 8 kHz). The splice restores "air" (8–24 kHz) but isn't essential.

**Design decision:** Desktop is the quality path (48 kHz splice, GTCRN, de-esser, AGC). Web is the zero-flag fallback (16 kHz, basic chain). This split is permanent — the web build will not track desktop features.

## Why the audio chain is ordered AEC → NS → HPF → Expander → Presence → Suppressor → AGC → Limiter

Each stage depends on the output of the previous one:

1. **AEC first** — the canceller needs the raw mic correlated with the speaker reference. Running NS first would distort the mic and break echo cancellation.
2. **NS second** — noise suppression models are trained on echo-cancelled speech. Feeding them AEC output is their intended input.
3. **HPF (80 Hz)** — strips hum/rumble/DC that AEC and NS leave behind.
4. **Expander** — gentle downward expansion to push noise floor down between words. After HPF so it measures the cleaned signal.
5. **Presence shelf (+4 dB @ 5 kHz)** — lifts consonant clarity. After expander so it doesn't fight the gate.
6. **De-esser** — reduces sibilance boosted by the presence shelf. After shelf, before output.
7. **Residual suppressor** — time-domain attenuation when echo dominates. After NS, before AGC, so AGC doesn't undo the suppression.
8. **AGC** — normalizes output level. After suppressor (measures pre-suppressor RMS to avoid compensating). Before limiter.
9. **Soft limiter (-6 dBFS knee)** — prevents clipping. Last stage before output.

This order is the industry standard (WebRTC, Teams, Zoom all use AEC → NS → post-processing). Changing it would degrade quality.

## Why high-band splice uses time-domain VAD, not spectral

The high-band NS uses a proper STFT (50% overlap, Hann window, overlap-add) and works cleanly. The residual suppressor originally used a naive per-frame FFT (no overlap-add) and caused crackling. The lesson: spectral processing is fine when done with proper OLA; naive per-frame FFT creates frame-boundary artifacts.

The VAD is a simple level-threshold gate (not a neural model): it closes the spliced high band while there is no voice and while the speakers are loud (hysteresis + echo-aware scaling). It is toggleable via the **High-band VAD gate** checkbox in the Profile section (persisted as config slot 38; default on).

## Why AGC defaults to off

AGC can pump (audible gain changes) and amplify noise when you're not speaking. It also fights with OBS's own AGC. Default off lets users opt in when they need consistent volume for streaming. Default on would surprise users with unnatural voice.

## Why GTCRN is desktop-only, not on web

GTCRN (Gated Temporal Convolutional Recurrent Network) is a neural noise suppressor that runs via ONNX Runtime. It is desktop-only for three reasons:

1. **Runtime dependency** — GTCRN needs ONNX Runtime (`onnxruntime.dll` / `libonnxruntime.so`), a ~16 MB native library. The web build's entire value proposition is "zero compiled binaries, zero VirusTotal detections." Adding ONNX Runtime would reintroduce the exact antivirus-flagging risk the web build exists to avoid.

2. **CPU cost** — GTCRN is heavier than DTLN-NS (more parameters, more compute). On the desktop (C++), it runs in ~2 ms per 10 ms frame. In pure Python via `onnxruntime` Python bindings, the same model takes 10–30 ms per frame — too slow for real-time 16 kHz audio without dropouts.

3. **Web already has Hush** — the web build ships DTLN-NS (default) and Hush (user-supplied). GTCRN's improvement over DTLN-NS is marginal for typical voice chat (mainly better keyboard-click suppression). The desktop gets GTCRN because it can afford the runtime; the web build's Hush covers the same use case (clicks + talkers) for users who install it.

**Design decision:** GTCRN is a desktop-only NS backend. The web build's NS backends are Off / DTLN-NS / Hush. This is permanent — GTCRN will not be ported to the web build.

## Why de-esser defaults to off

De-essing is taste-dependent and mic-dependent. USB condensers need it; dynamic mics don't. Default off avoids over-processing for users who don't need it.

## Why no mastering chain (EQ, compressor, auto-gain) by default

The app is designed for "natural voice" — cancel echo, suppress noise, ship a clean signal. A mastering chain (EQ, compressor, auto-gain) would "produce" the voice, which conflicts with Discord's own processing (Studio/Voice Isolation). Double-processing causes artifacts. AGC and de-esser are available as opt-in toggles for users who want them (e.g., for OBS streaming), but they default off to preserve naturalness.

## Why Hush is the default NS backend (not GTCRN)

Hush (weya_nc library) provides the best balance of noise suppression quality and CPU cost for typical voice chat. GTCRN is slightly better on keyboard clicks but heavier. DTLN-NS is cheapest but only handles steady hiss. Hush covers the most common use case (talkers + clicks) at moderate CPU. Users who need maximum click suppression can switch to GTCRN.

## Why WebRTC AEC3 and NKF-AEC are hidden by default

Most users only need one echo canceller. DTLN-AEC 128 is the default because it handles both echo and reverb well. Showing all four engines (DTLN, WebRTC AEC3, NKF, Off) overwhelms casual users. The "Show other AEC engines" toggle reveals WebRTC AEC3 (for users who prefer Chrome's canceller) and NKF-AEC (for weak CPUs). Off is always visible for users who want denoise-only.

## Why no code signing

Code signing requires a paid certificate ($200–400/year) or SignPath Foundation (free for OSS, but requires a public repo + release process). The app is built from public source — users can audit and rebuild. The web build exists as a zero-flag alternative for users who can't or won't run unsigned binaries. This is a deliberate trade-off: transparency over convenience.

## Why Windows-only

The app depends on Windows-specific APIs: VB-CABLE (virtual audio cable), miniaudio's WASAPI backend, WebRTC AEC3's Windows build, and the NS libraries' Windows DLLs. Porting to macOS/Linux would require replacing VB-CABLE with BlackHole/Soundflower, rewriting the audio backend, and rebuilding all native libraries. No macOS/Linux port is planned.

## Why no GPU acceleration

The neural models (DTLN, NKF, GTCRN) are small enough to run on CPU in real time. GPU inference would add latency (CPU→GPU→CPU transfer) and require CUDA/OpenCL/DirectML dependencies, increasing binary size and breaking the "zero compiled binaries" web build. CPU-only keeps the app simple and portable.

## Why the expander uses fixed thresholds (100/150 RMS)

An adaptive noise floor would chase sustained energy and mute held vowels. Fixed thresholds with hysteresis (open above 150, close below 100, 200 ms hangover) provide predictable behavior: voice opens the gate, silence closes it, and the hangover prevents chopping. Adaptive thresholds would be more "correct" but less predictable.

## Why the presence shelf is +4 dB at 5 kHz

5 kHz is where consonant clarity lives (s, t, k, p sounds). A +4 dB shelf at 5 kHz lifts these without touching the low-frequency body of the voice (below 1 kHz). Higher gain would cause harshness; lower gain wouldn't be noticeable. The shelf is after the expander so it doesn't fight the gate.

## Why SoftLimit knee is -6 dBFS

A -3 dBFS knee (previous value) only compressed signals above 70% of full scale — too late to prevent clipping on peaks. -6 dBFS (50% of full scale) starts compressing earlier, giving smoother limiting. Combined with the tanh curve, this sounds more "produced" without the square-wave distortion of a hard clip at 0 dBFS.

## Why residual suppressor is time-domain, not spectral

The spectral (FFT) version processed 160-sample frames without overlap-add, causing frame-boundary crackling. The time-domain version uses instantaneous RMS comparison — smooth, no artifacts, but less effective on echo. Trade-off: clean audio over maximum echo removal. The high-band NS uses spectral processing with proper OLA (50% overlap, Hann window) and works cleanly — the lesson is "spectral is fine with proper OLA, broken without it."

## Why config uses positional slots (not JSON)

The config is a simple text file (`aec_config.txt`) with one value per line. Positional slots allow backward compatibility: old configs missing new slots simply don't read them (default values apply). JSON would require a parser dependency and migration logic. The text format is human-readable and debuggable.

## Why start-with-Windows uses the registry (not a startup folder shortcut)

The Windows Startup folder (`shell:startup`) requires creating a `.lnk` shortcut file, which is fragile (path changes, user moves the exe, shortcut breaks). The registry (`HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run`) stores the exe path directly and is the standard Windows mechanism for auto-start. It also allows the app to remove itself cleanly when the user unticks the option.

## Why auto-start filtering is opt-in (not default)

Auto-starting audio processing on boot is convenient but risky: if a device was unplugged, the start fails and the user might not notice. Default off ensures the user consciously enables it. When enabled, a tray notification is shown if auto-start fails, so the user knows to check devices.

---

## Technical Stack

Desktop: C++17 + Dear ImGui + miniaudio, built with MinGW-w64 GCC / CMake / Ninja on MSYS2 UCRT64.

Web UI: Python (FastAPI + LiteRT + pyaudiowpatch + NumPy).

Engines: WebRTC AEC3 (Google), NKF-AEC ([William1617/REAL_TIME_NKF_AEC](https://github.com/William1617/REAL_TIME_NKF_AEC)), DTLN-AEC + DTLN-NS ([breizhn/DTLN-aec](https://github.com/breizhn/DTLN-aec)), Hush ([pulp-vision/Hush](https://github.com/pulp-vision/Hush)), GTCRN ([Xiaobin-Rong/gtcrn](https://github.com/Xiaobin-Rong/gtcrn)). Full credits in [Credits](#credits) and `LICENSES/THIRD-PARTY.txt`.

---

## About the Neural Engines

- **NKF-AEC** (Jiang et al., ICASSP 2023) — tiny neural Kalman core (45 KB model, 16 kHz) for weak CPUs, with built-in residual suppression. Self-releasing loop protection underneath; never mutes.
- **DTLN-AEC 128** (Westhausen & Meyer, ICASSP 2021) — dual-LSTM echo + noise canceller (1.8M params, 16 kHz). Needs `tensorflowlite_c.dll` next to the exe *or* the `.onnx` pair in `models/`; otherwise Start reports `Failed to load DTLN model` (other engines unaffected).
- **Noise suppression** — Off / DTLN-NS / Hush / GTCRN radio for every engine: **Hush** *(default)* kills keyboards, mice and background talkers better at slightly more CPU; **DTLN-NS** is a second DTLN pair that removes background noise after the engine; **GTCRN** is labelled "hiss + keyboard" — transparent on hiss and keyboard noise at low CPU. Fail-open — a broken stage passes audio through, never mutes. (Hush needs `weya_nc.dll` + model bundle; without them it stays disabled and DTLN-NS is used.)

---

## Building from Source

### Prerequisites

Install [MSYS2](https://www.msys2.org/) and open the **UCRT64** terminal. Then:

```bash
pacman -S mingw-w64-ucrt-x86_64-gcc
pacman -S mingw-w64-ucrt-x86_64-cmake
pacman -S mingw-w64-ucrt-x86_64-ninja
pacman -S mingw-w64-ucrt-x86_64-ccache
pacman -S mingw-w64-ucrt-x86_64-glfw
pacman -S mingw-w64-ucrt-x86_64-webrtc-audio-processing-1
pacman -S mingw-w64-ucrt-x86_64-onnxruntime   # headers + import lib only; the runtime DLL ships in libs/
pacman -S git zip
```

### Clone

```bash
git clone https://github.com/samudinzul/aec-client.git
cd aec-client
```

### Build the Main App

```bash
cd /path/to/aec-client
scripts/make-desktop-build.sh --fresh --run
```

First build: ~1 minute. Output: `build/aec_gui.exe` (launched by `--run`).
Without the script: `cmake -B build -G Ninja && cmake --build build`,
then run `build/aec_gui.exe`. See [scripts/README.md](scripts/README.md)
for flags. NKF compiles in-tree — no separate engine step.

---

### Download Models

Models ship in this repo (`models/`). From a fresh clone they should already be present; restore from upstream if missing:

```bash
mkdir -p models

# NKF-AEC (bundled)
#   models/nkf.onnx

# DTLN-AEC 128 pair (~1.9 MB + ~5.0 MB) — required for the default engine
curl -L -o models/dtln_aec_128_1.tflite \
  "https://raw.githubusercontent.com/breizhn/DTLN-aec/main/pretrained_models/dtln_aec_128_1.tflite"
curl -L -o models/dtln_aec_128_2.tflite \
  "https://raw.githubusercontent.com/breizhn/DTLN-aec/main/pretrained_models/dtln_aec_128_2.tflite"

# DTLN noise reduction pair (~1.5 MB + ~2.5 MB) — runs after the engine
# on every path (WebRTC NS is retired).
curl -L -o models/dtln_ns_128_1.tflite \
  "https://github.com/networkedaudio/Realtime_AudioDenoise_EchoCancellation/raw/master/model/model_1.tflite"
curl -L -o models/dtln_ns_128_2.tflite \
  "https://github.com/networkedaudio/Realtime_AudioDenoise_EchoCancellation/raw/master/model/model_2.tflite"

# Plus Windows tensorflowlite_c.dll next to aec_gui.exe (extract from a release ZIP),
# or convert the pairs to models/dtln_aec_128_{1,2}.onnx and
# models/dtln_ns_128_{1,2}.onnx (ONNX Runtime fallback).
```

See [MODELS.md](MODELS.md) for sizes and SHA-256 checks.

---

## Project Structure

```
aec-client/
├── src/
│   ├── main.cpp                    Entry point, GUI, audio pipeline
│   ├── aec3_wrapper.cpp/.h         WebRTC AEC3 C wrapper
│   ├── nkf_wrapper.cpp/.h          NKF-AEC C wrapper
│   ├── dtln_wrapper.cpp/.h         DTLN-AEC C wrapper (TFLite/ONNX)
│   ├── dtln_ns_wrapper.cpp/.h       DTLN noise reduction (TFLite/ONNX)
│   ├── hush_wrapper.cpp/.h          Hush NS backend (prebuilt weya_nc, LoadLibrary)
│   └── gtcrn_wrapper.cpp/.h         GTCRN NS backend (optional)
│
├── include/
│   ├── miniaudio.h                 Audio I/O
│   └── stb_image.h                 Image loading
│
├── libs/
│   └── tensorflowlite_c.dll        TFLite runtime for DTLN (bundled in release)
│   └── weya_nc.dll                Hush NS runtime (bundled in release)
│
├── third_party/
│   ├── imgui/                      Dear ImGui source
│   └── REAL_TIME_NKF_AEC/          NKF neural engine (patched)
│       ├── c/                      C++ source
│       └── python/                 Original model + scripts
│
├── models/
│   ├── nkf.onnx                    NKF model (45 KB)
│   ├── dtln_aec_128_{1,2}.tflite   DTLN-AEC 128 pair (default profile)
│   ├── dtln_ns_128_{1,2}.tflite    DTLN noise reduction pair
│   ├── gtcrn_simple.onnx           GTCRN NS backend (optional, ~0.5 MB)
│   └── hush_16k_onnx.tar.gz        Hush NS bundle (optional backend)
│
├── web/                        Pure-Python 16 kHz fallback (frozen; no .exe)
│   ├── start.bat               One-click launcher (venv + packages + native window)
│   ├── gui.py                  Native window (pywebview/WebView2) + in-process server; browser fallback
│   ├── server.py               FastAPI REST + WebSocket, serves ui/
│   ├── chain.py                DTLN → NS (port of the C++ frame pump)
│   ├── audio.py                pyaudiowpatch callback-mode mic/loopback/CABLE I/O
│   ├── dsp.py                  rFFT/OLA framing, resampling, meters
│   ├── dtln.py / dtln_ns.py    DTLN-AEC / DTLN-NS engines (LiteRT)
│   ├── hush.py                 Hush NS backend (user-supplied weya_nc lib, ctypes)
│   ├── aec3.py               WebRTC AEC3 engine (pywebrtc-audio)
│   ├── nkf.py                NKF-AEC engine + stages (onnxruntime, NumPy port)
│   ├── ui/imgui_web.html + imgui_web.js   The GUI (Dear ImGui port; index.html is the classic fallback)
│   ├── test_offline.py         WAV-in → WAV-out fidelity harness
│   ├── test_nkf_res.py       NKF RES regressions (T1–T3)
│   ├── test_nkf_loop.py      NKF closed-loop regressions (L1–L8)
│   ├── test_nkf_notch.py     NKF tracking-notch regressions (N1–N2)
│   ├── requirements*.txt        base / window / engines / full sets
│   └── README.md               Web UI docs
│
├── screenshots/
│   ├── main.png                    Desktop shot (README + release, left)
│   └── web-ui.png                  Web UI shot (README + release, right)
│
├── wallpapers/                     User-supplied backgrounds
│
├── release/                        Distribution builds (gitignored)
│
├── CMakeLists.txt                  Build configuration
├── scripts/
│   ├── make-desktop-build.sh      Desktop app build (quiet; --fresh to wipe, --run to launch, --with-smoke for test tools)
│   ├── make-web-build.sh          Web runtime prepare + verify (venv, packages, engine smoke; --fresh to wipe, --run to launch)
│   ├── test.sh                     Offline test suite (native + web)
│   ├── make-release-desktop.sh     Desktop release bundle + zip builder
│   ├── make-release-web.sh         Web release bundle + zip builder
│   └── templates/                  End-user doc templates (%%VERSION%%)
├── README.md                       This file
├── LICENSE                         MIT
├── CHANGELOG.md                    Version history
└── .gitignore
```

---

## Known limitations

- **Unsigned binary.** `aec_gui.exe` is not code-signed; SmartScreen / antivirus may flag it. See [SECURITY.md](SECURITY.md).
- **VB-CABLE required** for the virtual-mic routing. No alternative cable is bundled.
- **WebRTC AEC3 / NKF-AEC are "other AEC engines"** — hidden by default; tick **Show other AEC engines** on the Appearance tab to reveal them.
- **Web build is frozen at 16 kHz** and lacks GTCRN, the 48 kHz high-band splice and automatic 48 kHz output. It is the fallback, not the quality path.
- **Hush backend needs extra files** (`weya_nc.dll` + model bundle) to run; without them it stays disabled and DTLN-NS is used.
- **GTCRN / high-band splice are desktop-only.** They are not ported to the web build and will not be.
- **DTLN needs its model files** next to the exe (or the `.onnx` pair) or Start reports "Failed to load DTLN model"; other engines are unaffected.
- **Very loud speakers** can make any canceller leave echo or cut mid-sentence; keep speaker volume moderate.

## License

MIT License — see [LICENSE](LICENSE).

Third-party credits in [LICENSES/THIRD-PARTY.txt](LICENSES/THIRD-PARTY.txt).

---

## Credits

- **WebRTC Audio Processing** — Google (BSD-3)
- **NKF-AEC** — Jiang et al., ICASSP 2023 (MIT)
- **DTLN-AEC** — Westhausen & Meyer, ICASSP 2021 (MIT)
- **ONNX Runtime** — Microsoft (MIT)
- **Dear ImGui** — Omar Cornut (MIT)
- **miniaudio** — David Reid (MIT-0)
- **GLFW** — Marcus Geelnard & Camilla Löwy (zlib)
- **stb_image** — Sean Barrett (Public Domain)
- **pocketfft** — Max-Planck-Society (BSD-3)
- **AudioFile** — Adam Stark (MIT)
- **VB-CABLE** — VB-Audio (free for personal use)
- **DTLN noise reduction (DTLN-NS)** — networkedaudio, port of breizhn/DTLN denoise (MIT)
- **Hush** — pulp-vision ([Hush](https://github.com/pulp-vision/Hush), Apache-2.0)
- **GTCRN** — Xiaobin Rong et al., ICASSP 2024 (MIT)

---

## Contributing

Pull requests welcome. For major changes, please open an issue first.

## Support

- Report bugs: [Issues](https://github.com/samudinzul/aec-client/issues)
- Discussions: [Discussions](https://github.com/samudinzul/aec-client/discussions)
