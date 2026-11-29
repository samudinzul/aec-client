"""aec-web server — FastAPI REST + WebSocket, serves the browser UI.

Run from the repo root (so ``models/`` resolves)::

    pip install -r web/requirements.txt
    python -m web.server        # or: python web/server.py

Then open http://localhost:8000 — that page IS the GUI.
"""

import asyncio
import json
import os
import threading

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .audio import AudioRunner, list_devices, speaker_output_for_ref, _is_virtual_cable
from .chain import EXPERIMENTAL_ENGINES, PROFILES, Chain
from .soundboard import SoundBoard, decoders_available

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # repo root: models/ lives here
UI_DIR = os.path.join(HERE, "ui")

app = FastAPI(title="aec-web")
chain = Chain(model_dir=os.path.join(ROOT, "models"))
board = SoundBoard()
runner = None
runner_lock = threading.Lock()
prefs = {"mic": None, "ref": None, "out": None,
         "nsEnabled": True, "nsBackend": "dtln", "micGain": 1.0,
         "trayEnabled": True, "listenToSelf": False,
         "profile": 0, "experimentalEngines": False,
         "soundboardGain": 0.08, "monitorEnabled": True,
         "monitorGain": 0.30, "monitorDevice": None}


def monitor_output_index():
    """Playback endpoint the local soundboard monitor feeds.

    Default (-1 / None in the pref) follows "Your speakers": the
    playback device backing the selected loopback reference, exactly
    like the desktop's "Your speakers (follow)". An explicit device
    index wins when it still exists.
    """
    explicit = prefs.get("monitorDevice")
    devs = None
    if explicit is not None:
        devs = list_devices()
        if any(e["index"] == explicit for e in devs["playback"]):
            return explicit
    if devs is None:
        devs = list_devices()
    ref_name = next((e["name"] for e in devs["loopback"]
                     if e["index"] == prefs.get("ref")), "")
    derived = speaker_output_for_ref(ref_name, devs["playback"])
    if derived is not None:
        return derived
    # Fallback: first non-cable playback device (better than no
    # monitor at all).
    for e in devs["playback"]:
        if e.get("maxOutputChannels", 0) > 0 and not _is_virtual_cable(e.get("name", "")):
            return e["index"]
    return None


@app.get("/")
def index():
    return FileResponse(os.path.join(UI_DIR, "imgui_web.html"))


@app.get("/imgui_web.js")
def imgui_js():
    # Direct route (not only /static/): the HTML references this
    # path relatively, so a missing route here was a 404 which
    # surfaced in the browser as "Failed to load DearImGui script".
    return FileResponse(os.path.join(UI_DIR, "imgui_web.js"),
                        media_type="application/javascript")


@app.get("/imgui_web.css")
def imgui_css():
    return FileResponse(os.path.join(UI_DIR, "imgui_web.css"),
                        media_type="text/css")


@app.get("/favicon.ico")
def favicon():
    # Browsers request /favicon.ico by default; the pages also
    # reference /static/favicon.ico explicitly. Both serve the
    # same file (web/ui/favicon.ico, a copy of resources/app.ico).
    return FileResponse(os.path.join(UI_DIR, "favicon.ico"),
                        media_type="image/x-icon")


@app.get("/classic")
def classic():
    # Keep the old plain-HTML UI reachable for fallback/debug.
    return FileResponse(os.path.join(UI_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=UI_DIR), name="static")


@app.get("/api/devices")
def devices():
    try:
        return list_devices()
    except Exception as e:
        return {"capture": [], "loopback": [], "playback": [],
                "defaults": {}, "errors": {"audio": str(e)}}


@app.get("/api/state")
def state():
    st = chain.state()
    st["listenToSelf"] = bool(prefs.get("listenToSelf"))
    st["profile"] = prefs.get("profile", 0)
    st["experimentalEngines"] = bool(prefs.get("experimentalEngines"))
    st["soundboardPlaying"] = board.playing
    # Snapshot: /api/stop nulls `runner` from a worker thread;
    # a check-then-use race here raised and 500'd (the WS loop
    # already snapshots for the same reason).
    r = runner
    if r is not None:
        st["inRms"] = r.in_rms
        st["outRms"] = r.out_rms
        st["dropped"] = dict(r.dropped)
        st["deviceLost"] = bool(getattr(r, "device_lost", False))
        st["deviceLostMsg"] = getattr(r, "device_lost_msg", "") or ""
    else:
        st["deviceLost"] = False
        st["deviceLostMsg"] = ""
    st["residEnabled"] = bool(getattr(chain, "resid_enabled", False))
    st["agcEnabled"] = bool(getattr(chain, "agc_enabled", False))
    st["deesserEnabled"] = bool(getattr(chain, "deesser_enabled", False))
    return st


@app.get("/api/prefs")
def get_prefs():
    return prefs


@app.post("/api/prefs")
def set_prefs(body: dict):
    for k in ("mic", "ref", "out"):
        if k in body:
            prefs[k] = body[k]
    if "nsBackend" in body:
        # Radio: off / dtln / hush. Live (no reconfigure needed),
        # fail-closed: a hush pick without its files (or a bogus
        # value) keeps the previous backend — the UI resyncs from
        # state on the next tick, so the revert is visible.
        nb = str(body["nsBackend"])
        if nb in ("off", "dtln", "hush") and chain.set_ns_backend(nb):
            prefs["nsBackend"] = nb
            prefs["nsEnabled"] = nb != "off"
    elif "nsEnabled" in body:
        # Legacy bool clients (and the classic page on old load):
        # maps onto the radio without clobbering a hush pick.
        prefs["nsEnabled"] = bool(body["nsEnabled"])
        chain.ns_enabled = prefs["nsEnabled"]
        prefs["nsBackend"] = chain.ns_backend
    if "micGain" in body:
        # Live preamp gain, linear, clamped to 0.1x..4.0x
        # (the UI shows 0..200%, like the desktop client);
        # applies to the running chain immediately.
        try:
            g = float(body["micGain"])
        except (TypeError, ValueError):
            g = 1.0
        g = min(4.0, max(0.1, g))
        prefs["micGain"] = g
        chain.mic_gain = g
    if "trayEnabled" in body:
        # Read by the native window (gui.py) to hide
        # to the system tray instead of quitting.
        prefs["trayEnabled"] = bool(body["trayEnabled"])
    if "soundboardGain" in body:
        # Live: push into the running pump (desktop reads the
        # atomic every frame; here the runner holds the float).
        try:
            g = float(body["soundboardGain"])
        except (TypeError, ValueError):
            g = 1.0
        prefs["soundboardGain"] = min(2.0, max(0.0, g))
        r = runner  # snapshot: /api/stop may null it concurrently
        if r is not None:
            r.sb_gain = prefs["soundboardGain"]
    if "monitorEnabled" in body:
        # Live: the pump checks this every frame — unticking stops
        # the monitor feed immediately (stream stays open, starves).
        prefs["monitorEnabled"] = bool(body["monitorEnabled"])
        r = runner
        if r is not None:
            r.monitor_enabled = prefs["monitorEnabled"]
    if "monitorGain" in body:
        try:
            g = float(body["monitorGain"])
        except (TypeError, ValueError):
            g = 1.0
        prefs["monitorGain"] = min(2.0, max(0.0, g))
        r = runner
        if r is not None:
            r.monitor_gain = prefs["monitorGain"]
    if "monitorDevice" in body:
        # None (or -1) = follow "Your speakers". Stored only, like
        # devices: the monitor stream opens at Start.
        d = body["monitorDevice"]
        if d in (None, -1, ""):
            prefs["monitorDevice"] = None
        else:
            try:
                prefs["monitorDevice"] = int(d)
            except (TypeError, ValueError):
                prefs["monitorDevice"] = None
    if "listenToSelf" in body:
        # Stored only (like devices): the output stream
        # opens at Start, so this applies after Stop -> Start.
        prefs["listenToSelf"] = bool(body["listenToSelf"])
    if "experimentalEngines" in body:
        prefs["experimentalEngines"] = bool(body["experimentalEngines"])
    if "residEnabled" in body:
        prefs["residEnabled"] = bool(body["residEnabled"])
        chain.resid_enabled = prefs["residEnabled"]
    if "agcEnabled" in body:
        prefs["agcEnabled"] = bool(body["agcEnabled"])
        chain.agc_enabled = prefs["agcEnabled"]
    if "deesserEnabled" in body:
        prefs["deesserEnabled"] = bool(body["deesserEnabled"])
        chain.deesser_enabled = prefs["deesserEnabled"]
    if "profile" in body:
        # Desktop parity: experimental engines (NKF-AEC) are hidden AND
        # the selection falls back to DTLN without the flag (so a stale
        # pref can never strand the chain on a hidden engine). Off,
        # DTLN-AEC and WebRTC AEC3 are regular choices — WebRTC AEC3
        # graduated from experimental.
        try:
            prof = int(body["profile"])
        except (TypeError, ValueError):
            prof = 0
        if prof < 0 or prof >= len(PROFILES):
            prof = 0
        if (PROFILES[prof][1] in EXPERIMENTAL_ENGINES
                and not prefs["experimentalEngines"]):
            prof = 0
        if prof != prefs["profile"]:
            prefs["profile"] = prof
            # Always update the chain's selected engine (so the UI
            # reflects the choice even when stopped). Hot-swap while
            # running (streams are engine-agnostic; the new engine
            # starts reset). Fail closed: keep the old engine when
            # the backend is broken.
            name = PROFILES[prof][1]
            prev = chain.engine
            if not chain.set_engine(name):
                prefs["profile"] = next(
                    (i for i, (_, n) in enumerate(PROFILES)
                     if n == prev), 0)
            elif chain.running:
                # Only reset backend state when actually running.
                pass
    return prefs


@app.get("/api/sounds")
def sounds():
    return {"sounds": board.list(), "playing": board.playing,
            "dir": board.display_dir, "decoders": decoders_available()}


@app.post("/api/sounds/refresh")
def refresh_sounds():
    # Stop-only, like the desktop Refresh button: the running voice
    # holds indices into the loaded list, which must not move.
    return {"sounds": board.scan(), "playing": board.playing,
            "dir": board.display_dir, "decoders": decoders_available()}


@app.post("/api/soundboard")
def soundboard_cmd(body: dict):
    action = body.get("action")
    if action == "play":
        if not board.play(body.get("index", -1)):
            return {"ok": False, "error": "unknown sound",
                    "playing": board.playing}
    elif action == "stop":
        board.stop(body.get("index"))
    elif action == "stopAll":
        board.stop_all()
    else:
        return {"ok": False, "error": f"unknown action: {action!r}"}
    return {"ok": True, "playing": board.playing}


@app.post("/api/start")
def start():
    global runner
    with runner_lock:
        if chain.running:
            return {"ok": True, "state": chain.state()}
        prof = prefs.get("profile", 0)
        if prof < 0 or prof >= len(PROFILES):
            prof = 0
        name = PROFILES[prof][1]
        if chain.engine != name and not chain.set_engine(name):
            return {"ok": False, "error": chain.last_error or
                    "engine backend unavailable"}
        if not chain.start():
            return {"ok": False, "error": chain.last_error or
                    "Failed to load DTLN model"}
        # Migrate the legacy bool onto the radio (a stored "hush"
        # wins; a stored bool only applies when no radio was saved).
        nb = prefs.get("nsBackend")
        if nb in ("off", "dtln", "hush"):
            chain.set_ns_backend(nb)
            prefs["nsBackend"] = chain.ns_backend
            prefs["nsEnabled"] = chain.ns_backend != "off"
        else:
            chain.ns_enabled = prefs.get("nsEnabled", True)
            prefs["nsBackend"] = chain.ns_backend
        chain.mic_gain = prefs.get("micGain", 1.0)
        if any(prefs[k] is None for k in ("mic", "ref", "out")):
            chain.stop()
            return {"ok": False,
                    "error": "pick a microphone, speaker reference "
                             "and output device first"}
        out_idx = prefs["out"]
        if prefs.get("listenToSelf"):
            # Route the cleaned mic to the speakers (desktop
            # Listen-to-myself): hear yourself for testing instead
            # of feeding the voice app. The desktop derives this from
            # the ref loopback; here the Output row is shown while on
            # so the destination is visible and controllable — which
            # matters, because when the loopback name doesn't map to
            # a playback endpoint the audio went nowhere and the user
            # heard nothing with no clue why. Prefer the derived
            # speaker (desktop parity); fall back to the explicit
            # pick only if derivation fails.
            devs = list_devices()
            ref_name = next((e["name"] for e in devs["loopback"]
                             if e["index"] == prefs["ref"]), "")
            derived = speaker_output_for_ref(ref_name, devs["playback"])
            if derived is not None:
                out_idx = derived
            if out_idx is None:
                chain.stop()
                return {"ok": False,
                        "error": "Listen to myself: no speaker output "
                                 "matches the selected reference — pick "
                                 "the speakers as Output, or untick it"}
        # Local soundboard monitor: a separate playback device, and
        # only when the toggle is on. With Listen to myself the main
        # output already lands on the speakers and already carries
        # the soundboard, so a second stream would only double it.
        mon_idx = None
        if (prefs.get("monitorEnabled") and board.sounds
                and not prefs.get("listenToSelf")):
            try:
                mon_idx = monitor_output_index()
            except Exception:
                mon_idx = None  # fail-open: pads still reach the cable
        try:
            runner = AudioRunner(chain, prefs["mic"], prefs["ref"], out_idx,
                                 soundboard=board,
                                 sb_gain=prefs.get("soundboardGain", 0.08),
                                 monitor_idx=mon_idx,
                                 monitor_gain=prefs.get("monitorGain", 0.30),
                                 monitor_enabled=prefs.get("monitorEnabled", True))
            runner.start()
        except Exception as e:
            chain.stop()
            runner = None
            return {"ok": False, "error": f"audio failed to start: {e}"}
        return {"ok": True, "state": chain.state()}


@app.post("/api/stop")
def stop():
    global runner
    with runner_lock:
        if runner is not None:
            try:
                runner.stop()
            except Exception:
                pass
            runner = None
        chain.stop()
        # A sounding pad must not survive Stop and resume mid-file
        # on the next Start — clear the voice immediately (no pump
        # thread is left to consume a stop_all() request).
        board.reset()
        return {"ok": True, "state": chain.state()}


@app.websocket("/ws")
async def ws_meters(ws: WebSocket):
    await ws.accept()
    while True:
        try:
            st = chain.state()
            st["listenToSelf"] = bool(prefs.get("listenToSelf"))
            st["profile"] = prefs.get("profile", 0)
            st["experimentalEngines"] = bool(
                prefs.get("experimentalEngines"))
            st["soundboardPlaying"] = board.playing
            # Snapshot: the stop endpoint nulls `runner`
            # from a worker thread; reading it after the
            # None-check raised and dropped the socket on
            # every Stop (the "server disconnected" bug).
            r = runner
            if r is not None:
                st["inRms"] = r.in_rms
                st["refRms"] = r.ref_rms
                st["outRms"] = r.out_rms
                st["dropped"] = dict(r.dropped)
            await ws.send_text(json.dumps({"type": "state", **st}))
        except WebSocketDisconnect:
            break
        except Exception:
            pass  # transient: keep the meter stream alive
        await asyncio.sleep(0.033)  # ~30 Hz meters (localhost JSON is cheap)


def main():
    import uvicorn
    # Load the DTLN pairs BEFORE the port opens:
    # the browser (and the Start button) then see
    # a fully-loaded server, so Start is instant
    # on the first process too — without this, a
    # quick Start click waits out the ~5 s model
    # load (cold disk cache; a second process is
    # fast only because the cache is warm).
    print("Loading models… (a few seconds)",
          flush=True)
    chain.preload()
    # Decode the soundboard pads up front so the first tab open
    # shows them, like the desktop's launch-time ScanSounds().
    try:
        n = len(board.scan())
        print(f"Soundboard: dir={board.display_dir} "
              f"decoders={decoders_available()} loaded={n}",
              flush=True)
    except Exception as e:  # pragma: no cover - never block startup
        print(f"Soundboard: scan failed ({e})", flush=True)
    # Single worker, always: extra workers would duplicate the
    # preloaded models in RAM and fight over the one audio pump.
    uvicorn.run(app, host="127.0.0.1", port=8000,
                workers=1, log_level="warning")


if __name__ == "__main__":
    main()
