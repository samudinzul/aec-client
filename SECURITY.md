# Security posture: zero false-positive tolerance

Rule zero of this project: **no build we ship may read as malicious
to any antivirus** — no virus/malware/trojan flags, no heuristic
detections, no SmartScreen warnings. Not "low risk": zero. Every
decision below follows from that rule.

## Threat model (current: SecureAge APEX)

- The unsigned desktop `.exe` bundles ONNX Runtime + TFLite and is
  rare (low prevalence). That profile draws aggressive AI heuristics;
  the standing flag is SecureAge APEX only, with a clean behavior
  tab (8 LOW + 10 INFO, zero dropped files / C2 / persistence).
  The bundled runtimes are legitimate; the *profile* (unsigned +
  uncommon + ML code) is what fires, never the behavior.
- v1.13.0 record: both release ZIPs scan 0 detections. Standalone
  `aec_gui.exe`: SecureAge only (Defender, Bitdefender, Kaspersky,
  ESET clean).
- One Bitdefender-family container heuristic fired on an interim web
  ZIP — and cleared to 0 when the trigger (a downloader-shaped doc
  snippet) was removed. Lesson, now policy (see Web build):
  heuristics read *content*, not file roles — a doc file can
  out-flag an executable.
- Any PE binary we compile ourselves (`.exe`, `.dll`, `.pyd`) has
  the same problem: zero cloud reputation. Mainstream wheels
  (numpy, onnxruntime) do not — prevalence is its own reputation.

## Desktop build (`aec_gui.exe`) — reduced risk, not zero

Hardened as far as an unsigned binary can be; every item is
enforced, not advisory:

- No packers, ever (`scripts/make-desktop-build.sh`, `CMakeLists.txt`).
  UPX-packing trips the exact heuristics this project dodges.
- Symbols stripped, dead code GC'd (`-s`, `--gc-sections`, MinSizeRel).
- Full publisher metadata in `version.rc` (Company/Product/FileVersion
  + icon). An anonymous exe is the worst reputation profile; the
  desktop release script **fails the build** if the metadata version
  drifts from `APP_VERSION`.
- Embedded `asInvoker` manifest (`aec_gui.manifest`, version-locked
  by the same asserts): declares up front the app never elevates —
  no UAC prompt, no admin token, nothing for behavior monitors to
  question. Minimal on purpose (no DPI/compat declarations that
  would change rendering or lie to the OS).
- `nkf_smoke.exe` stays a console app (no `-mwindows` games).
- Clean API surface (audited, re-audit on every new Windows call):
  no sockets, no registry writes, no Run-key/autorun persistence,
  no process creation or injection, no debugger-evasion, no
  elevation requests. Audio + local files + tray icon only.
- User data (config, logs, crash dumps) stays next to the exe
  (portable-app layout). Never move it under system locations, and
  never write outside the app folder + `%TEMP%` — Controlled
  Folder Access and behavior monitors both key off write scope.
- Vendored DLLs ship byte-identical from the vendor. Never
  strip, repack, or "optimize" `libs/onnxruntime.dll` — modifying
  a signed vendor binary voids its signature and reads as
  tampering to every heuristic.

Residual risk, stated plainly: none of the above is code signing.
**A code-signing certificate is the only reliable fix for the
exe.** A commercial certificate costs ~$200–400/yr; the free route
for an MIT/public/released OSS project is **SignPath Foundation**
(CI-built artifacts, manual release approval, published policy).
Until a signed build ships, the exe carries nonzero flag risk, and
that is why the web build exists.

## Known false positives (unsigned exe)

The standalone `aec_gui.exe` is expected to trip ML heuristics on
some engines even though its behavior is clean. Known labels:

- **Microsoft Defender**: `Trojan:Win32/Wacatac.C!ml` — a
  cloud/ML heuristic on rare unsigned binaries that bundle ML
  runtimes. Not a real trojan; the behavior tab is clean.
- **SecureAge APEX**: `Malicious` — aggressive AI heuristic on
  unsigned uncommon PE + ML code. Single-vendor flag, routinely
  disregarded industry-wide.

The release ZIPs scan clean (0 detections) on VirusTotal; only the
standalone exe carries these flags, and only on the engines above.
They are fought with process, not code tricks:

- Submit to Microsoft Security Intelligence (filesubmission
  portal, "incorrectly detected as malware") and link the
  submission in the release notes.
- File SecureAge's false-positive form at
  https://www.secureage.com/article-report-false-positive
- Cleared verdicts accumulate to the file's and publisher's
  reputation over releases. Never "fix" a detection with a
  packer, obfuscator, or renamed extension.

## Web build (`AEC-Web-vX-win64.zip`) — zero by construction

- **Frozen at 16 kHz as the zero-flag fallback.** It stays
  downloadable and scan-clean, but it does not track desktop-only
  features (GTCRN, the 48 kHz high-band splice, automatic 48 kHz
  output). Web changes are limited to security,
  compatibility, and release mechanics — no new audio features.
  The desktop app is the quality path.
- Pure script + data only. `scripts/make-release-web.sh` asserts
  **twice** (staging + zip contents) that no `.exe`, `.dll`, `.pyd`,
  cache, or venv is present — the build fails otherwise. No
  exceptions. The optional Hush NS backend pairs the SHIPPED
  model bundle (`models/hush_16k_onnx.tar.gz`, data like the DTLN
  pairs) with `onnxruntime` (mainstream wheel, same as NKF) via a
  NumPy port of the DeepFilterNet streaming runtime — no DLL
  needed. A user-supplied `weya_nc` library (outside the repo,
  stdlib `ctypes`) remains as fallback; the DLL must never be
  committed or staged. Selection is fail-closed while neither path
  works, so a stock install behaves exactly as if Hush did not
  exist.
- Dependencies are mainstream PyPI wheels installed on the user's
  machine by the launchers. Never freeze with PyInstaller/Nuitka —
  that reintroduces the packed-binary target.
- Shipped docs and scripts must contain no downloader-shaped
  content — no silent download-and-execute one-liners, even as
  documentation. Proven 2026-10: a PowerShell
  download-and-silently-run snippet inside `web/README.md` got the
  file typed as a script and flagged 7/54, outscoring the actual
  `.bat` launcher (0/60). Install guidance describes manual steps;
  automation lives in `.bat` files using only package managers.
- Do not add a compiled component to the web bundle without
  updating this file and the release asserts first.

## Release hygiene

- Every version ships once, under a new tag, after the asserts pass.
  Exception, used once (v1.13.0 web asset): a script/data-only refresh
  under the same tag is allowed **iff** the bundle is rebuilt from the
  tagged source, fully rescanned, and recorded — new hashes + links in
  the release notes and a CHANGELOG addendum. Anything touching the
  desktop `.exe` always takes a new version instead.
- Re-uploading an asset to an existing release (e.g. `gh release upload
  ... --clobber`) is only permitted for the script/data-only refresh
  above. It must never be used to swap a desktop `.exe` or its DLLs
  without a new version and tag.
- Before publishing, upload both zips to VirusTotal manually and
  record the verdict with the release notes. A single detection on
  a previously-clean build blocks the release until explained.
- Read reports correctly, or the noise will steer you wrong:
  (a) the Detection tab is the verdict — Relations IPs/domains/tags
  are sandbox-environment noise (a 1/92 flag on a Microsoft shared
  IP with 41,051 tenants implicates a stranger, never your file);
  (b) the Relations file list identifies WHICH inner file fires (a
  clean 0/61 row exonerates; a flagged row names the surgery);
  (c) only the FINAL bytes matter — verdicts attach to hashes, so
  never dispute or celebrate an interim build; scan what ships.
- A Defender/ML false positive on the exe is fought with process,
  not code tricks: submit the file to Microsoft Security
  Intelligence (filesubmission portal, "incorrectly detected as
  malware") and link the submission in the release notes. Cleared
  verdicts accumulate to the file's and publisher's reputation —
  this is the free, legitimate path that actually moves ML verdicts
  over releases. Never "fix" a detection with a packer, an
  obfuscator, or a renamed extension.
- End-user download note (both READMEs): right-click the zip →
  Properties → **Unblock** before extracting. A
  Mark-of-the-Web-tagged extraction makes every script launch
  ask SmartScreen first — unblocking at the zip keeps first-run
  clean. (Scripts themselves carry no AMSI-trigger strings:
  audited — no powershell, downloaders, registry, or encoded
  commands; just python/pip/curl-to-localhost.)
- `CHANGELOG.md` is the audit trail: what changed, in which
  version, and why it is safe.

## Reporting

False positive on a release? File an issue with the engine name,
the detection label, the file hash (`sha256sum` is printed by both
release scripts), and the VirusTotal link. Do not "fix" it with a
packer, an obfuscator, or a renamed extension — those feed the
heuristics, they don't starve them.

Standing vendor channels:
- SecureAge APEX (the v1.11.0 exe flag): false-positive submission
  at https://www.secureage.com/article-report-false-positive
  (their engine is AI-heuristic and aggressive by design — single-
  vendor flags from it are routinely disregarded industry-wide,
  but filing clears it for their users too).
