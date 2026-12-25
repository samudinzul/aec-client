# Security

## What "zero false positives" means

Rule zero: no build we ship may be flagged as malware by any antivirus — no virus/trojan labels, no heuristic warnings, no SmartScreen prompts. Not "low risk": zero.

## Desktop app (`aec_gui.exe`)

The desktop app is an unsigned Windows program that bundles machine-learning runtimes (ONNX Runtime, TFLite). Because it is unsigned and uncommon, some antivirus engines flag it even though its behavior is clean. Known flags:

- **Microsoft Defender**: `Trojan:Win32/Wacatac.C!ml` — a cloud/ML heuristic on rare unsigned binaries. Not a real trojan.
- **SecureAge APEX**: `Malicious` — aggressive AI heuristic.

The release ZIPs scan clean (0 detections) on VirusTotal; only the standalone `.exe` trips these two engines. The app does nothing malicious: no network, no registry writes, no autorun, no process injection, no elevation. Audio + local files + tray icon only.

How to handle it: right-click the downloaded zip → Properties → **Unblock** before extracting (avoids SmartScreen prompts). If your AV flags the exe, you can safely allow or whitelist it — the app is open source and its behavior is clean. False-positive submissions to Microsoft and SecureAge are handled by the maintainer; you do not need to submit anything yourself.

The only real fix is a **code-signing certificate** (~$200–400/yr, or free via SignPath Foundation for open source). Until then, the desktop app carries this small flag risk — which is why the web build exists.

## Web build (zero by construction)

The web version is pure Python + data, no compiled binaries. It ships zero `.exe`/`.dll`/`.pyd` files, so no antivirus can flag it. It is the safe fallback if your AV blocks the desktop app. Trade-off: 16 kHz only, fewer features.

## Release hygiene

Every release is scanned on VirusTotal before publishing. Hashes (`sha256sum`) are printed by the build scripts. `CHANGELOG.md` documents what changed and why it is safe. If a release is flagged, file an issue with the engine name, the detection label, the file hash, and the VirusTotal link. Do not use packers or obfuscators — they make things worse.

## Reporting false positives

False positives are tracked by the maintainer via vendor submission channels. If you hit one, filing an issue with the engine name, detection label, file hash, and VirusTotal link helps, but you do not need to submit anything yourself. Never "fix" a detection with a packer, obfuscator, or renamed extension.

See the submission links above. Never "fix" a detection with a packer, obfuscator, or renamed extension.
