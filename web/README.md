# aec-web — local web UI for AEC Client (frozen 16 kHz fallback)

Real-time echo cancellation + noise suppression in a
native app window (or your browser), powered
by a plain Python script on your own machine. No `.exe`, no installer,
nothing for antivirus heuristics to flag.

> **Frozen at 16 kHz.** This build remains the zero-flag fallback,
> but it no longer tracks desktop features. It has the proven
> DTLN-AEC / WebRTC AEC3 / NKF-AEC chain with DTLN-NS or Hush.
> It does **not** have GTCRN, the 48 kHz high-band splice,
> automatic 48 kHz output. For the best sound
> quality, use the desktop app (v1.14.1 or newer). Maintenance
> here is limited to security, compatibility, and release fixes.
>
> **Why no GTCRN on web:** GTCRN needs ONNX Runtime (a ~16 MB
> native library) which would reintroduce antivirus-flagging risk
> and run 10-30x slower in Python. The web build already ships
> Hush for click/talker suppression — same use case, user-supplied.
>
> Recent audio improvements (v1.14.1): residual echo suppressor,
> auto-gain (AGC), and mic gain applied post-processing (matching
> desktop behavior).

## What you need first

1. **Windows 10 or 11 (64-bit).**
2. **Python 3.10 or newer** — must be installed *before*
   the first run (the starter script uses it to create a local
   environment), any one of:
   - **winget (recommended):** open a terminal and run
     `winget install -e --id Python.Python.3.12`, then continue below.
   - **Manual:** download the installer from the official site
     (python.org/downloads), run it yourself, and tick
     **"Add python.exe to PATH"** on the first screen.
   - Either way, no silent or scripted installs: you download
     and run the installer yourself, like any normal program.
   Close and reopen your terminal afterwards so `python` is on PATH.
   Check with `python --version` (3.12 recommended; 3.14 works too —
   every package below ships wheels for it). Python from the
   Microsoft Store also works, but the two routes above are more reliable.
3. **VB-CABLE** (https://vb-audio.com/Cable/, free) — install and reboot.
4. About 500 MB free disk (Python environment + packages + models).

You do NOT need: admin rights, a C++ compiler, CMake, Node, or Docker.
Everything else (FastAPI, numpy, LiteRT,
pyaudiowpatch, pywebview, pystray, Pillow)
installs itself on first run.

## Why this exists

`aec_gui.exe` is unsigned and bundles ONNX Runtime + TFLite, so
aggressive AI heuristics flag it (standing: SecureAge APEX only,
1/71, clean behavior tab — disputed per release, see `SECURITY.md`).
A code-signing certificate is the only fix for the exe. SignPath
Foundation provides free signing for OSS projects; until a signed
desktop build ships, this project sidesteps the flag instead:
**ship `.py`, not `.exe`.** Every ML package here is a mainstream
reputable wheel; nothing we write is a PE binary. **Never freeze this
with PyInstaller/Nuitka** — that reintroduces the exact problem.

## Setup

**One click:** double-click `web\start.bat`. It creates
the local environment, installs the full package set
(first run only, ~1 min, needs internet — base server,
native window, and all 3 engines), then opens the GUI
in a native app window (Edge WebView2 — built into
Windows 10/11, so no browser is needed) once the models
are loaded. The NKF-AEC profile appears
once you tick "Show other AEC engines" on the Appearance
tab (WebRTC AEC3 is a regular choice now). Click it again any time to open another
window against the running server. Stop: close the
window — the server stops with it — or press Ctrl+C in
the console. The Appearance tab minimizes to the system
tray instead (on by default — the server keeps running;
the console hides once the UI loads (no taskbar button),
so only the window is visible, and only the tray icon
is visible while the window is closed; Show restores
both, Quit from the tray icon stops it).

**Leaner (less RAM, no extra processes):** skip the native
window — activate the venv and run `python -m web.server`,
then open http://localhost:8000/ in your already-running
browser. No WebView2 window, no extra renderer processes.
With a base-only venv (`pip install -r
web\requirements-base.txt`, ~140 MB) the DTLN profiles keep
working and the rest show "(unavailable)"; add engines back
any time with `pip install -r web\requirements-engines.txt`.
Everything is pure script either way: no `.exe`, no
installer, nothing for antivirus to flag.

Running start.bat inside Windows Terminal?
The terminal window itself stays (it holds your
own tabs) — double-click start.bat instead for
the fully hidden experience, or minimize the
terminal yourself. If WebView2 is ever
missing, the default browser opens instead.

**Manual path** (same thing, step by step):

```bash
cd C:\path\to\aec-client
python -m venv .venv && .venv\Scripts\activate
pip install -r web\requirements.txt
python -m web.server
```

Open http://localhost:8000 — that page IS the GUI.

## Use

1. Install VB-CABLE (https://vb-audio.com/Cable/, free) and reboot.
2. In the page: Microphone = your mic, Speaker Reference = your
   speakers (loopback), Output = CABLE Input.
3. If your mic is quiet, raise the **Microphone level** slider
   under More → Levels (0–200%, live, default 100%). Boosting
   also boosts background noise — watch the Mic meter.
4. Click Start. Talk with speakers on.
5. In Discord: input = CABLE Output.
6. Optional, live: the **Noise suppression** radio (Off / DTLN-NS /
   Hush) switches the post-engine stage without restarting.
   Off halves model CPU at the cost of background hiss.
7. **Soundboard** — drop `.wav` / `.mp3` / `.flac` / `.ogg` files
   into `web\sounds\` and open the Soundboard tab. Click a pad to
   play a sound on top of your voice (one pad at a time; a new click
   takes over). The tab also has a gain slider, a "Play soundboard to
   my speakers" monitor toggle with a device dropdown, a Stop-all
   button, and its own Start / Reset-to-defaults transport plus live
   meters (same as the Audio tab). Files are decoded once at startup, so a pad click never
   touches the disk.

## What runs

- **DTLN-AEC 128** (`models/dtln_aec_128_*.tflite` via `ai-edge-litert`)
  — the default desktop profile, ported sample-accurately: 512-block /
  128-shift / 257-bin, Hann-free rFFT like the C++ pocketfft path.
- **WebRTC AEC3** (`pywebrtc-audio` EchoCanceller) — the same Chrome
  code as the desktop path (AEC + capture HP filter, no NS/AGC),
  a regular choice (no experimental gate).
- **Off (no AEC)** — mic passes straight to the NS stage
  (denoise-only mode), always available, no backend needed.
- **NKF-AEC** (`models/nkf.onnx` via `onnxruntime`) — NumPy port of
  the desktop Kalman core + wrapper stages (TDC alignment,
  shadow/crossfade exposure, divergence guard, loop brakes,
  loop-gated tracking notch, intrinsic Wiener RES),
  experimental-gated. Hot-swappable while running; telemetry
  mirrors the desktop lines.
- **DTLN-NS** (`models/dtln_ns_128_*.tflite`) after the engine,
  fail-open — missing/broken models pass audio through, never mute.
  Default NS backend; the radio also offers **Off** and **Hush**.
- **Hush** (optional NS backend — model bundle ships in `models/`,
  runs through `onnxruntime`, no DLL needed)
  — pulp-vision/Hush via a NumPy port of its DeepFilterNet streaming
  runtime (`web/hush_onnx.py`, same wheel as NKF — needs the engines
  pack). Without `onnxruntime`, falls back to the `weya_nc` shared
  library in `%LOCALAPPDATA%\aec-web\hush\` (or `WEYA_NC_LIB` env)
  via stdlib `ctypes`; `HUSH_BACKEND=ctypes` forces the DLL path
  (in-app A/B of the two runtimes). The radio disables itself while
  neither path works; a mid-run failure passes audio through with
  the error in state (same fail-open contract as DTLN-NS).
- **Mic preamp** (`chain.py` `mic_gain`, `micGain` pref): 0–200%
  (linear 0.0×…2.0×, clamped to 0.1×…4.0× server-side) applied to
  the mic before the engine, for quiet microphones.

16 kHz only (same auto-lock as the desktop neural engines). This
is the complete web feature set: the frozen build deliberately
stops here, so GTCRN and the 48 kHz high-band splice remain
desktop-only.

## Files

| File | Role | Mirrors |
|------|------|---------|
| `dsp.py` | rFFT/OLA framing, int16/float, RMS | `dtln_wrapper.cpp` DSP |
| `dtln.py` | DTLN-AEC engine + LiteRT backend | `DtlnNew/Process/Stats` |
| `aec3.py` | WebRTC AEC3 engine (EchoCanceller) | `Aec3New/CancelEcho` |
| `nkf.py` | NKF-AEC engine + stages + RES/brakes | `NkfNew/Process`, `NKFImpl` |
| `dtln_ns.py` | DTLN-NS stage + ring + stats | `DtlnNsNew/Process/Stats` |
| `hush.py` | Hush NS backend via user-supplied weya_nc lib (ctypes, fail-closed select / fail-open run) | Hush `weya_nc.h` C ABI |
| `chain.py` | Engine select + NS stacking, fail-open | `main.cpp` frame pump |
| `audio.py` | pyaudiowpatch callback-mode mic/loopback/CABLE I/O, resampled to 16 kHz at the edges | desktop device model |
| `server.py` | FastAPI REST + WS + serves `ui/` | Audio tab semantics |
| `gui.py` | Native window (pywebview/WebView2): in-process server, preloads models before opening, attaches to a running server, system tray, browser fallback | — |
| `ui/imgui_web.{html,js,css}` | Dear ImGui-style GUI (DOM) | `DrawUI` tabs/sections/footer |
| `ui/index.html` | Classic fallback GUI at `/classic` | — |
| `test_offline.py` | WAV-in → WAV-out fidelity harness + engine smoke | — |
| `test_nkf_res.py` | NKF RES regressions (T1–T3) | — |
| `test_nkf_loop.py` | NKF closed-loop regressions (L1–L8) | `tools/nkf_smoke.cpp` role |
| `test_nkf_notch.py` | NKF tracking-notch regressions (N1–N2) | — |
| `requirements*.txt` | base / window / engines / full sets | — |
| `start.bat` | Double-click launcher (full install, native window) | — |

## Verify the port

```bash
python web\test_offline.py mic.wav ref.wav out.wav
```

Plays a mic/ref pair through the chain offline. Compare `out.wav`
against the desktop app's output on the same pair — RMS must match
within tolerance (see script output).
