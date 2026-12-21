"""Produce OTShield_Project_Demo.mp4 (exactly 180 s, 1920x1080, 30 fps) from the RUNNING application.

Pipeline (all local, inside D:\\OTShield):
  1. Screen recording of the real dashboard via the Chromium DevTools screencast of headless Microsoft Edge
     (Playwright drives real clicks; a visible cursor is injected for viewers).
  2. Title / architecture / conclusion cards rendered with Pillow.
  3. English narration synthesised offline with Windows SAPI (System.Speech).
  4. Subtitles (SRT) timed to the narration audio of each segment.
  5. FFmpeg (bundled with imageio-ffmpeg) assembles, burns subtitles and encodes H.264/AAC.
Requires the app to be running: start.bat (or run.py --no-browser).
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from media_common import (AMBER, BORDER, GREEN, MUTED, PANEL, RED, TEXT, brand_bar, canvas, fit_image, font,  # noqa
                          shield, text_block)

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "media" / "work"
OUTDIR = ROOT / "media"
FF = imageio_ffmpeg.get_ffmpeg_exe()
from otshield.utils.paths import load_lab_config  # noqa: E402

BASE = f"http://localhost:{load_lab_config()['dashboard_port']}"
W, H, FPS = 1920, 1080, 30
TOTAL = 180.0
VOICE = "Microsoft Zira Desktop"

SEGMENTS = [
    {"id": "s1_intro", "start": 0, "dur": 15, "kind": "card",
     "text": "OTShield is an industrial network segmentation and security validation platform. It models an OT "
             "network as zones and conduits, enforces policy through a gateway, and proves every decision with "
             "real TCP connections."},
    {"id": "s2a_arch", "start": 15, "dur": 12, "kind": "card",
     "text": "Everything runs natively on Windows. The dashboard drives a validation engine that sends traffic "
             "through a policy enforcement gateway to simulated devices, all on loopback only."},
    {"id": "s2b_zones", "start": 27, "dur": 13, "kind": "browser",
     "text": "The lab has five security zones, from Enterprise IT down to the industrial control zone. Conduits "
             "define exactly which services may cross each boundary."},
    {"id": "s3_dashboard", "start": 40, "dur": 25, "kind": "browser",
     "text": "The overview shows live metrics read directly from the database. The topology is generated from the "
             "same data: green paths were allowed and validated, red paths were blocked by the gateway. Every asset "
             "is simulated, with its own loopback address."},
    {"id": "s4_policy", "start": 65, "dur": 25, "kind": "browser",
     "text": "In the policy manager, each rule has a source, destination, service, action and priority. Lower "
             "numbers are evaluated first, equal priority conflicts resolve to deny, and anything unmatched is "
             "denied by default."},
    {"id": "s5_validation", "start": 90, "dur": 45, "kind": "browser",
     "text": "Now a real test. The HMI connects from its own loopback address to PLC 01 on Modbus port 502. The "
             "gateway matches rule P-010, forwards the request, and the PLC records its own receipt. Next, the IT "
             "workstation tries the same PLC. Rule P-030 denies it, and the PLC receives nothing. Finally, I "
             "disable P-010 and repeat the HMI test: the same connection is now denied by default. Restoring the "
             "baseline brings it back. These are genuine TCP interactions inside an isolated virtual lab."},
    {"id": "s6_findings", "start": 135, "dur": 25, "kind": "browser",
     "text": "The analyzer reviews the rule base for broad, duplicate, shadowed or conflicting rules, and states "
             "whether real traffic demonstrated each finding. The reports page then generates a PDF technical "
             "report from the live results."},
    {"id": "s7_conclusion", "start": 160, "dur": 20, "kind": "card",
     "text": "OTShield combines zones and conduits, a deterministic policy engine, enforcement, and evidence based "
             "validation, built with Python, Streamlit, SQLite and Plotly. It is an educational demonstration, not "
             "a production firewall."},
]

CURSOR_JS = """
(() => {
  if (window.__otsCursor) return; window.__otsCursor = true;
  const add = () => {
    const c = document.createElement('div'); c.id='ots-cursor';
    c.style.cssText='position:fixed;left:0;top:0;width:22px;height:22px;border-radius:50%;z-index:2147483647;'+
      'pointer-events:none;background:rgba(245,158,11,.35);border:2px solid #f59e0b;transform:translate(-50%,-50%);'+
      'transition:left .05s linear, top .05s linear;';
    document.body.appendChild(c);
    document.addEventListener('mousemove', e => { c.style.left=e.clientX+'px'; c.style.top=e.clientY+'px'; }, true);
    document.addEventListener('mousedown', e => {
      const r=document.createElement('div');
      r.style.cssText='position:fixed;z-index:2147483646;pointer-events:none;border-radius:50%;'+
        'border:3px solid #f59e0b;left:'+e.clientX+'px;top:'+e.clientY+'px;width:10px;height:10px;'+
        'transform:translate(-50%,-50%);transition:all .45s ease-out;opacity:1';
      document.body.appendChild(r);
      requestAnimationFrame(()=>{ r.style.width='60px'; r.style.height='60px'; r.style.opacity='0'; });
      setTimeout(()=>r.remove(), 600);
    }, true);
  };
  if (document.body) add(); else document.addEventListener('DOMContentLoaded', add);
})();
"""


def run(cmd, cwd=None, timeout=900):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))[:300]}\n{p.stderr[-2000:]}")
    return p


# ------------------------------------------------------------------ cards
def card_intro(path: Path):
    img, d = canvas(W, H)
    shield(d, 260, 430, 120)
    d.text((440, 300), "OTShield", font=font(150, True), fill=AMBER)
    d.text((448, 480), "Industrial Network Segmentation & Security Validation Platform", font=font(44), fill=TEXT)
    chips = ["Security zones & conduits", "Policy Enforcement Gateway", "Real TCP validation", "Evidence & reports"]
    x = 448
    for c in chips:
        f = font(28, True)
        w = d.textlength(c, font=f) + 44
        d.rounded_rectangle((x, 590, x + w, 646), radius=28, outline=AMBER, width=2, fill=PANEL)
        d.text((x + 22, 600), c, font=f, fill=TEXT)
        x += w + 18
    text_block(d, (448, 720), "The problem: flat OT networks let one compromised IT endpoint reach PLCs directly. "
               "Segmentation rules exist on paper but are rarely verified against real traffic.", font(32), MUTED,
               max_w=1300)
    d.text((448, 900), "Educational OT/ICS demonstration · Windows-native · loopback-only virtual lab",
           font=font(26), fill=MUTED)
    brand_bar(d, W, H)
    img.save(path)


def card_arch(path: Path):
    src = ROOT / "docs" / "diagrams" / "architecture.png"
    Image.open(src).convert("RGB").resize((W, H)).save(path)


def card_conclusion(path: Path, metrics: dict):
    img, d = canvas(W, H)
    shield(d, 160, 170, 70)
    d.text((270, 110), "OTShield", font=font(96, True), fill=AMBER)
    d.text((276, 230), "What was demonstrated - with recorded evidence", font=font(38), fill=TEXT)
    items = [
        f"{metrics.get('zones', 5)} security zones · {metrics.get('assets', 9)} simulated assets · "
        f"{metrics.get('conduits', 5)} conduits",
        "Deterministic policy engine: priority → deny-overrides → default deny",
        "Policy Enforcement Gateway on 127.0.0.1 - forwards only ALLOW",
        f"Validation: {metrics.get('passed', '?')}/{metrics.get('total', '?')} scenarios passed with device-side "
        f"receipts",
        f"Automated tests: {metrics.get('tests_passed', '?')}/{metrics.get('tests_total', '?')} passed · "
        f"acceptance {metrics.get('acc_passed', '?')}/{metrics.get('acc_total', '?')}",
    ]
    y = 340
    for it in items:
        d.ellipse((276, y + 14, 292, y + 30), fill=GREEN)
        d.text((316, y), it, font=font(34), fill=TEXT)
        y += 72
    d.text((276, 730), "Python · Streamlit · SQLite · Pydantic · Plotly · NetworkX · ReportLab · Pytest",
           font=font(34, True), fill=AMBER)
    d.text((276, 800), "Local interactive demo: start.bat  →  http://localhost:8501", font=font(30), fill=TEXT)
    d.text((276, 860), "Educational demonstration - not a production firewall; ISA/IEC 62443 used as a design "
           "reference only.", font=font(26), fill=MUTED)
    brand_bar(d, W, H)
    img.save(path)


# ------------------------------------------------------------------ narration
def tts(text: str, wav: Path, rate: int = 0):
    ps = (f"Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SelectVoice('{VOICE}'); $s.Rate = {rate}; $s.Volume = 100; "
          f"$s.SetOutputToWaveFile('{wav}'); $s.Speak([IO.File]::ReadAllText('{wav.with_suffix('.txt')}')); "
          f"$s.Dispose()")
    wav.with_suffix(".txt").write_text(text, encoding="utf-8")
    run(["powershell", "-NoProfile", "-Command", ps])


def wav_dur(p: Path) -> float:
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


# ------------------------------------------------------------------ recording
class Recorder:
    def __init__(self, page, cdp, folder: Path):
        self.page, self.cdp, self.folder = page, cdp, folder
        self.frames = []
        self.t0 = None
        folder.mkdir(parents=True, exist_ok=True)

    async def start(self):
        self.cdp.on("Page.screencastFrame", self._on)
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": W, "maxHeight": H,
                                                     "everyNthFrame": 1})
        self.t0 = time.perf_counter()

    def _on(self, params):
        t = time.perf_counter() - self.t0
        p = self.folder / f"f{len(self.frames):05d}.jpg"
        p.write_bytes(base64.b64decode(params["data"]))
        self.frames.append((t, p))
        asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]}))

    async def stop(self):
        await self.cdp.send("Page.stopScreencast")


async def move_click(pg, locator, pause=0.35):
    locator = locator.first
    box = await locator.bounding_box()
    if box:
        await pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=18)
        await asyncio.sleep(pause)
    await locator.click()


async def hover(pg, locator, steps=20):
    locator = locator.first
    box = await locator.bounding_box()
    if box:
        await pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=steps)


async def scroll_main(pg, y, smooth=True):
    await pg.evaluate("([y, s]) => { const m = document.querySelector('[data-testid=\"stMain\"]') || "
                      "document.scrollingElement; m.scrollTo({top: y, behavior: s ? 'smooth' : 'auto'}); }",
                      [y, smooth])


async def select_combo(pg, index, text):
    inp = pg.locator("[data-testid='stSelectbox'] input[role='combobox']").nth(index)
    await move_click(pg, inp)
    await pg.keyboard.press("Control+A")
    await pg.keyboard.type(text, delay=45)
    await asyncio.sleep(0.4)
    await pg.get_by_role("option", name=text).first.click()


async def until(t0, t):
    """Sleep until t seconds after t0 (keeps the timeline aligned with narration)."""
    d = t - (time.perf_counter() - t0)
    if d > 0:
        await asyncio.sleep(d)


async def seg_zones(pg, t0):
    await until(t0, 2.0)
    await hover(pg, pg.locator("text=Conduits").first)
    await scroll_main(pg, 380)
    await until(t0, 7.5)
    await hover(pg, pg.get_by_text("C-SCADA-CTRL").first)
    await until(t0, 13)


async def seg_dashboard(pg, t0):
    await until(t0, 1.5)
    await hover(pg, pg.locator("[data-testid='stMetric']").nth(4))
    await until(t0, 5.0)
    await move_click(pg, pg.get_by_text("Network Topology").first)
    await pg.wait_for_selector("text=Edges drawn")
    await asyncio.sleep(1.2)
    await scroll_main(pg, 120)
    await until(t0, 11.0)
    await select_combo(pg, 0, "PLC-01")
    await until(t0, 15.5)
    await scroll_main(pg, 160)
    await until(t0, 18.0)
    await move_click(pg, pg.get_by_text("Asset Inventory").first)
    await until(t0, 25)


async def seg_policy(pg, t0):
    await until(t0, 2.0)
    await hover(pg, pg.locator("[data-testid='stDataFrame']").first)
    await until(t0, 8.0)
    await move_click(pg, pg.get_by_text("How rules are evaluated"))
    await asyncio.sleep(0.8)
    await scroll_main(pg, 330)
    await until(t0, 15.0)
    await move_click(pg, pg.get_by_role("tab", name="Decision simulator (dry-run)"))
    await asyncio.sleep(0.8)
    await scroll_main(pg, 700)
    await until(t0, 25)


async def seg_validation(pg, t0):
    await until(t0, 2.5)
    await move_click(pg, pg.get_by_role("button", name="Run scenario"))
    await pg.wait_for_selector("text=Destination reached")
    await asyncio.sleep(0.6)
    await scroll_main(pg, 230)
    await until(t0, 7.5)
    await hover(pg, pg.get_by_text("YES - device receipt"))
    await until(t0, 12.5)
    await scroll_main(pg, 0)
    await asyncio.sleep(0.6)
    await select_combo(pg, 0, "S03 - Unauthorized IT to PLC 01")
    await asyncio.sleep(0.4)
    await move_click(pg, pg.get_by_role("button", name="Run scenario"))
    await pg.wait_for_selector("text=NO - no receipt")
    await asyncio.sleep(0.6)
    await scroll_main(pg, 230)
    await until(t0, 21.0)
    await hover(pg, pg.get_by_text("NO - no receipt"))
    await until(t0, 24.0)
    await scroll_main(pg, 0)
    await asyncio.sleep(0.5)
    await move_click(pg, pg.get_by_role("tab", name="Policy change & retest"))
    await asyncio.sleep(1.0)
    await move_click(pg, pg.get_by_role("button", name="1 · Run (before)"))
    await until(t0, 29.0)
    await move_click(pg, pg.get_by_role("button", name="2 · Disable P-010"))
    await until(t0, 32.5)
    await move_click(pg, pg.get_by_role("button", name="3 · Re-run (after)"))
    await asyncio.sleep(1.5)
    await scroll_main(pg, 200)
    await until(t0, 38.5)
    await move_click(pg, pg.get_by_role("button", name="4 · Restore baseline policies"))
    await asyncio.sleep(1.2)
    await move_click(pg, pg.get_by_role("button", name="3 · Re-run (after)"))
    await until(t0, 45)


async def seg_findings(pg, t0):
    await until(t0, 1.5)
    await move_click(pg, pg.get_by_role("button", name="Run policy analysis"))
    await asyncio.sleep(2.5)
    await until(t0, 7.0)
    await scroll_main(pg, 320)
    await until(t0, 11.5)
    await move_click(pg, pg.get_by_text("Reports").first)
    await pg.wait_for_selector("text=Generate technical report")
    await asyncio.sleep(0.8)
    await move_click(pg, pg.get_by_role("button", name="Generate technical report"))
    await pg.wait_for_selector("text=Generated:", timeout=60000)
    await asyncio.sleep(0.8)
    await scroll_main(pg, 520)
    await until(t0, 25)


BROWSER = {"s2b_zones": ("zones", "text=Conduits", seg_zones),
           "s3_dashboard": ("overview", "text=Blocked connections", seg_dashboard),
           "s4_policy": ("policies", "text=Policy Manager", seg_policy),
           "s5_validation": ("validation", "text=Run all scenarios", seg_validation),
           "s6_findings": ("analysis", "text=Run policy analysis", seg_findings)}


async def record_browser(seg) -> list:
    from playwright.async_api import async_playwright
    page_name, ready, fn = BROWSER[seg["id"]]
    folder = WORK / seg["id"]
    shutil.rmtree(folder, ignore_errors=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="msedge", headless=True)
        ctx = await b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
        await ctx.add_init_script(CURSOR_JS)
        pg = await ctx.new_page()
        await pg.goto(f"{BASE}/?page={page_name}")
        await pg.wait_for_selector(ready, timeout=60000)
        await asyncio.sleep(2.5)
        await pg.mouse.move(W * 0.6, H * 0.55)
        cdp = await ctx.new_cdp_session(pg)
        rec = Recorder(pg, cdp, folder)
        await rec.start()
        t0 = time.perf_counter()
        await fn(pg, t0)
        await until(t0, seg["dur"])
        await rec.stop()
        await asyncio.sleep(0.3)
        await b.close()
    return rec.frames


def frames_to_clip(frames, dur: float, out: Path):
    lst = out.with_suffix(".txt")
    lines = []
    if not frames:
        raise RuntimeError(f"no frames recorded for {out.name}")
    # first frame covers t=0
    frames = [(0.0, frames[0][1])] + [f for f in frames[1:] if f[0] < dur]
    for i, (t, p) in enumerate(frames):
        nxt = frames[i + 1][0] if i + 1 < len(frames) else dur
        lines.append(f"file '{p.as_posix()}'\nduration {max(nxt - t, 0.001):.4f}")
    lines.append(f"file '{frames[-1][1].as_posix()}'")
    lst.write_text("\n".join(lines), encoding="utf-8")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS},format=yuv420p", "-t", f"{dur}", "-c:v", "libx264",
         "-preset", "medium", "-crf", "18", str(out)])


def card_clip(png: Path, dur: float, out: Path):
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-i", str(png), "-t", f"{dur}",
         "-vf", f"scale={W}:{H},fps={FPS},fade=t=in:st=0:d=0.6,fade=t=out:st={dur - 0.6}:d=0.6,format=yuv420p",
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", str(out)])


# ------------------------------------------------------------------ subtitles
def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def chunks(text: str, maxlen: int = 84) -> list[str]:
    out = []
    for sent in re.split(r"(?<=[.!?:])\s+", text.strip()):
        words, cur = sent.split(), ""
        for w in words:
            if len(cur) + len(w) + 1 > maxlen:
                out.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()
        if cur:
            out.append(cur)
    return out


def build_srt(segs, lead: float) -> str:
    entries = []
    for s in segs:
        parts = chunks(s["text"])
        total_chars = sum(len(p) for p in parts)
        t = s["start"] + lead
        span = s["audio_dur"]
        for p in parts:
            d = span * len(p) / total_chars
            entries.append((t, min(t + d, s["start"] + s["dur"] - 0.05), p))
            t += d
    return "\n".join(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(entries, 1))


# ------------------------------------------------------------------ main
def load_metrics() -> dict:
    sys.path.insert(0, str(ROOT / "src"))
    from otshield.database import Database
    from otshield.utils.paths import DEFAULT_DB_PATH
    from otshield.validation import compute_metrics
    db = Database(DEFAULT_DB_PATH)
    m = compute_metrics(db)
    c = db.counts()
    out = {"zones": c["zones"], "assets": c["assets"], "conduits": c["conduits"], "passed": m["passed_scenarios"],
           "total": m["total_scenarios"]}
    try:
        t = json.loads((ROOT / "reports" / "TEST_RESULTS.json").read_text(encoding="utf-8"))
        out.update(tests_passed=t["passed"], tests_total=t["total"])
        a = json.loads((ROOT / "reports" / "ACCEPTANCE_RESULTS.json").read_text(encoding="utf-8"))
        out.update(acc_passed=a["passed"], acc_total=a["total"])
    except (OSError, KeyError, ValueError):
        pass
    return out


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    assert abs(sum(s["dur"] for s in SEGMENTS) - TOTAL) < 1e-6
    lead = 0.35
    # 1) narration (rate raised automatically if a segment's speech would not fit)
    for s in SEGMENTS:
        wav = WORK / f"{s['id']}.wav"
        for rate in (0, 1, 2, 3):
            tts(s["text"], wav, rate)
            if wav_dur(wav) <= s["dur"] - lead - 0.5:
                break
        s["audio_dur"] = wav_dur(wav)
        s["rate"] = rate
        print(f"[tts] {s['id']}: {s['audio_dur']:.1f}s of {s['dur']}s (rate {rate})")
    # 2) visuals
    metrics = load_metrics()
    clips = []
    for s in SEGMENTS:
        out = WORK / f"{s['id']}.mp4"
        if s["kind"] == "card":
            png = WORK / f"{s['id']}.png"
            {"s1_intro": card_intro, "s2a_arch": card_arch}.get(s["id"], lambda p: card_conclusion(p, metrics))(png)
            card_clip(png, s["dur"], out)
        else:
            frames = asyncio.run(record_browser(s))
            print(f"[rec] {s['id']}: {len(frames)} screencast frames")
            frames_to_clip(frames, s["dur"], out)
        clips.append(out)
    assemble()


def assemble():
    """Join the recorded clips, narration and subtitles. Re-runnable alone: make_video.py --assemble-only."""
    lead = 0.35
    card_conclusion(WORK / "s7_conclusion.png", load_metrics())  # always shows the latest recorded results
    card_clip(WORK / "s7_conclusion.png", SEGMENTS[-1]["dur"], WORK / "s7_conclusion.mp4")
    for s in SEGMENTS:
        s["audio_dur"] = wav_dur(WORK / f"{s['id']}.wav")
    (WORK / "subs.srt").write_text(build_srt(SEGMENTS, lead), encoding="utf-8")
    (WORK / "clips.txt").write_text("\n".join(f"file '{s['id']}.mp4'" for s in SEGMENTS), encoding="utf-8")
    quiet = [FF, "-y", "-hide_banner", "-loglevel", "error"]
    run([*quiet, "-f", "concat", "-safe", "0", "-i", "clips.txt", "-c", "copy", "video_raw.mp4"], cwd=WORK)
    # Audio and video are encoded separately and then muxed. A single filter graph with both the amix/apad audio
    # chain and the subtitles video chain deadlocks in the bundled FFmpeg 9.0.2 (each chain alone finishes in seconds).
    audio_inputs, filters = [], []
    for i, s in enumerate(SEGMENTS):
        audio_inputs += ["-i", f"{s['id']}.wav"]
        ms = int((s["start"] + lead) * 1000)
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(SEGMENTS)))
    filters.append(f"{mix}amix=inputs={len(SEGMENTS)}:normalize=0,apad=whole_dur={TOTAL}[aout]")
    run([*quiet, *audio_inputs, "-filter_complex", ";".join(filters), "-map", "[aout]", "-t", f"{TOTAL}",
         "-c:a", "aac", "-b:a", "160k", "narration.m4a"], cwd=WORK)
    style = ("FontName=Segoe UI,FontSize=11,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             "BackColour=&H99000000,BorderStyle=4,Outline=0,Shadow=0,MarginV=22")
    run([*quiet, "-i", "video_raw.mp4", "-vf", f"subtitles=subs.srt:force_style='{style}'", "-an",
         "-t", f"{TOTAL}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-pix_fmt", "yuv420p", "video_subs.mp4"], cwd=WORK)
    built = WORK / "OTShield_Project_Demo.mp4"
    run([*quiet, "-i", "video_subs.mp4", "-i", "narration.m4a", "-map", "0:v", "-map", "1:a", "-c", "copy",
         "-t", f"{TOTAL}", "-movflags", "+faststart", str(built)], cwd=WORK)
    shutil.copy(WORK / "subs.srt", OUTDIR / "OTShield_Subtitles_EN.srt")
    (OUTDIR / "video_segments.json").write_text(json.dumps(SEGMENTS, indent=2), encoding="utf-8")
    final = OUTDIR / "OTShield_Project_Demo.mp4"
    try:
        os.replace(built, final)
    except PermissionError:
        print(f"[video] {final} is locked by another program; finished video kept at {built}")
        return built
    print(f"[video] {final}")
    return final


if __name__ == "__main__":
    assemble() if "--assemble-only" in sys.argv else main()
