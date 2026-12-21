"""Assemble final_delivery/ and write FINAL_DELIVERY_CHECKLIST.md from checks performed on the real files.

Result numbers ({{TESTS}} etc.) in docs/portfolio are filled from reports/*.json, so documents cannot drift from the
recorded runs. The video is fully decoded to verify duration, size, frame rate and audible narration.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from otshield.database import Database  # noqa: E402
from otshield.utils.paths import DEFAULT_DB_PATH  # noqa: E402
from otshield.validation import compute_metrics  # noqa: E402

OUT = ROOT / "final_delivery"
PORT = ROOT / "docs" / "portfolio"
FF = imageio_ffmpeg.get_ffmpeg_exe()


def tokens() -> dict:
    t = json.loads((ROOT / "reports" / "TEST_RESULTS.json").read_text(encoding="utf-8"))
    a = json.loads((ROOT / "reports" / "ACCEPTANCE_RESULTS.json").read_text(encoding="utf-8"))
    m = compute_metrics(Database(DEFAULT_DB_PATH))
    return {"TESTS": f"{t['passed']}/{t['total']}", "ACC": f"{a['passed']}/{a['total']}",
            "SCEN": f"{m['passed_scenarios']}/{m['total_scenarios']}", "DATE": t["timestamp"][:10],
            "PYTHON": t["python"], "TESTS_AT": t["timestamp"], "ACC_AT": a["timestamp"]}


def render(src: Path, dst: Path, tok: dict) -> None:
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: str(tok[m.group(1)]), src.read_text(encoding="utf-8"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8", newline="\n")


def copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def mmss(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def probe_video(path: Path) -> dict:
    """Decode the whole file and return what was actually found."""
    r = subprocess.run([FF, "-hide_banner", "-i", str(path), "-map", "0:v", "-map", "0:a", "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600)
    e = r.stderr
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", e)
    size = re.search(r"Video: (\w+).*?(\d{3,5})x(\d{3,5})", e)
    fps = re.search(r"([\d.]+) fps", e)
    frames = re.findall(r"frame=\s*(\d+)", e)
    vol = re.search(r"mean_volume: (-?[\d.]+) dB", e)
    return {"decoded": r.returncode == 0,
            "duration": int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else 0.0,
            "codec": size[1] if size else "?", "size": f"{size[2]}x{size[3]}" if size else "?",
            "fps": float(fps[1]) if fps else 0.0, "frames": int(frames[-1]) if frames else 0,
            "mean_volume": float(vol[1]) if vol else -99.0}


def video_documents(segments: list, v: dict, out: Path) -> None:
    rows = [f"| {mmss(s['start'])} - {mmss(s['start'] + s['dur'])} | {SCENES[s['id']]} | {s['text']} |" for s in segments]
    (out / "OTShield_Demo_Script_EN.md").write_text("\n".join([
        "# OTShield demo video - script (English)", "",
        "Total: 180 seconds. This is the narration spoken in the video.", "",
        "| Time | On screen | Narration |", "|---|---|---|", *rows, ""]), encoding="utf-8")
    (out / "VIDEO_PRODUCTION_NOTES.md").write_text("\n".join([
        "# Video production notes", "",
        "Built by `scripts/make_video.py` from the running application.", "",
        "| Item | Value measured on the delivered file |", "|---|---|",
        f"| Duration | {v['duration']:.2f} s |", f"| Decoded frames | {v['frames']} |",
        f"| Picture | {v['codec']}, {v['size']}, {v['fps']:g} fps |",
        f"| Narration level | {v['mean_volume']:.1f} dB mean |", "",
        "## How it was made", "",
        "- The application scenes are a recording of the real dashboard in headless Microsoft Edge, driven by real "
        "clicks. A cursor marker was added so viewers can follow them.",
        "- The connections and decisions shown happened during the recording.",
        "- The screen capture delivers a new image only when the page changes, so still moments hold one frame.",
        "- The title, architecture and closing scenes are designed cards, not screen recordings.",
        "- The narration is synthetic: the offline Windows voice Microsoft Zira.",
        "- Subtitles are timed from the length of each narration segment and burned in. The same text is in the SRT file.",
        "", "## Rebuild", "", "With the application running:", "",
        "```powershell", ".venv\\Scripts\\python.exe scripts\\make_video.py", "```", "",
        "To repeat only the final assembly:", "",
        "```powershell", ".venv\\Scripts\\python.exe scripts\\make_video.py --assemble-only", "```", "",
        "Audio and video are encoded separately because the bundled FFmpeg 9.0.2 hangs when both run in one filter "
        "graph.", ""]), encoding="utf-8")


SCENES = {"s1_intro": "Title card", "s2a_arch": "Architecture card", "s2b_zones": "Security Zones page",
          "s3_dashboard": "Overview, Network Topology, Asset Inventory", "s4_policy": "Policy Manager",
          "s5_validation": "Validation Lab: S01, S03, policy change and retest",
          "s6_findings": "Security Analysis, Reports", "s7_conclusion": "Closing card"}


def main() -> int:
    tok = tokens()
    for sub in ("linkedin", "github", "demo", "video"):
        for src in sorted((PORT / sub).glob("*.md")):
            render(src, OUT / sub / src.name, tok)
    for n in ("OTShield_Technical_Report.pdf", "OTShield_Technical_Report.md", "TEST_REPORT.md",
              "END_TO_END_TEST_REPORT.md"):
        copy(ROOT / "reports" / n, OUT / "report" / n)
    md = OUT / "report" / "OTShield_Technical_Report.md"
    md.write_text(md.read_text(encoding="utf-8").replace("../screenshots/", "../screenshots/raw/"), encoding="utf-8")
    copy(ROOT / "docs" / "SECURITY_REVIEW.md", OUT / "report" / "SECURITY_REVIEW.md")
    for p in sorted((ROOT / "screenshots").glob("*.png")):
        copy(p, OUT / "screenshots" / "raw" / p.name)
    for p in sorted((ROOT / "media" / "linkedin_carousel").iterdir()):
        copy(p, OUT / "screenshots" / "linkedin_carousel" / p.name)
    copy(ROOT / "media" / "linkedin_carousel" / "OTShield_LinkedIn_Carousel.pdf",
         OUT / "presentation" / "OTShield_LinkedIn_Carousel.pdf")
    for p in sorted((ROOT / "docs" / "diagrams").iterdir()):
        copy(p, OUT / "diagrams" / p.name)

    # The finished file stays in media/work when media/OTShield_Project_Demo.mp4 is locked by another program.
    cands = [ROOT / "media" / "work" / "OTShield_Project_Demo.mp4", ROOT / "media" / "OTShield_Project_Demo.mp4"]
    src = next((p for p in cands if p.exists()), None)
    video = OUT / "video" / "OTShield_Project_Demo.mp4"
    if src:
        copy(src, video)
        copy(ROOT / "media" / "OTShield_Subtitles_EN.srt", OUT / "video" / "OTShield_Subtitles_EN.srt")
    v = probe_video(video) if video.exists() else {"decoded": False, "duration": 0, "codec": "?", "size": "?",
                                                   "fps": 0, "frames": 0, "mean_volume": -99}
    video_documents(json.loads((ROOT / "media" / "video_segments.json").read_text(encoding="utf-8")), v, OUT / "video")
    video_ok = (v["decoded"] and abs(v["duration"] - 180) < 0.05 and v["frames"] == 5400 and v["size"] == "1920x1080"
                and v["fps"] == 30 and v["mean_volume"] > -45)

    expected = {
        "report": ["OTShield_Technical_Report.pdf", "OTShield_Technical_Report.md", "TEST_REPORT.md",
                   "END_TO_END_TEST_REPORT.md", "SECURITY_REVIEW.md"],
        "video": ["OTShield_Project_Demo.mp4", "OTShield_Demo_Script_EN.md", "OTShield_Demo_Script_AR.md",
                  "OTShield_Subtitles_EN.srt", "VIDEO_PRODUCTION_NOTES.md"],
        "screenshots/raw": [f"{i:02d}_" for i in range(1, 14)],
        "screenshots/linkedin_carousel": [f"slide_{i:02d}_" for i in range(1, 11)] + ["OTShield_LinkedIn_Carousel.pdf"],
        "linkedin": ["LINKEDIN_POST.md", "LINKEDIN_PROJECT_DESCRIPTION.md", "LINKEDIN_SKILLS.md",
                     "LINKEDIN_MEDIA_GUIDE.md", "LINKEDIN_CAROUSEL_PLAN.md"],
        "github": ["GITHUB_REPOSITORY_DESCRIPTION.md", "GITHUB_RELEASE_NOTES.md", "GITHUB_UPLOAD_GUIDE.md"],
        "demo": ["LOCAL_DEMO_GUIDE.md", "DEPLOYMENT_GUIDE.md", "PUBLIC_DEMO_SECURITY_REVIEW.md"],
        "diagrams": ["architecture.png", "zones_conduits.png"],
        "presentation": ["OTShield_LinkedIn_Carousel.pdf"],
    }
    file_rows, missing = [], []
    for folder, names in expected.items():
        for n in names:
            hits = sorted((OUT / folder).glob(n + "*"))
            size = sum(p.stat().st_size for p in hits)
            ok = bool(hits) and size > 200
            if not ok:
                missing.append(f"{folder}/{n}")
            file_rows.append(f"| `{folder}/{hits[0].name if hits else n}` | {size / 1024:,.0f} KB | "
                             f"{'Completed' if ok else 'Not Completed'} |")
    raw = [p.read_bytes() for p in (OUT / "screenshots" / "raw").glob("*.png")]
    unique = len(set(raw)) == len(raw)
    # personal data must not travel with the package
    me = [x.lower() for x in (os.environ.get("USERNAME", ""),) if x]
    leaks = [str(p.relative_to(OUT)) for p in OUT.rglob("*") if p.suffix in (".md", ".srt")
             and p.name != "FINAL_DELIVERY_CHECKLIST.md" and any(x in p.read_text(encoding="utf-8").lower() for x in me)]

    def status(ok):
        return "Completed" if ok else "Not Completed"

    def all_passed(x):
        return x.split("/")[0] == x.split("/")[1]
    lines = [
        "# Final delivery checklist", "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} by `scripts/build_delivery.py`. File and video results were measured "
        "on the delivered files.", "", "## Results", "", "| Check | Result | Status |", "|---|---|---|",
        f"| Automated tests ({tok['TESTS_AT']}) | {tok['TESTS']} passed | {status(all_passed(tok['TESTS']))} |",
        f"| Acceptance test on the real application ({tok['ACC_AT']}) | {tok['ACC']} passed | "
        f"{status(all_passed(tok['ACC']))} |",
        f"| Validation scenarios in the current database | {tok['SCEN']} passed | {status(all_passed(tok['SCEN']))} |",
        f"| Video decodes fully | {v['frames']} frames, {v['duration']:.2f} s, {v['size']}, {v['fps']:g} fps, narration "
        f"{v['mean_volume']:.1f} dB | {status(video_ok)} |",
        f"| Screenshots are all different images | {len(set(raw))} of {len(raw)} unique | {status(unique)} |",
        f"| Windows user name absent from text files | {'none found' if not leaks else ', '.join(leaks)} | "
        f"{status(not leaks)} |",
        "", "## Files", "", "| File | Size | Status |", "|---|---|---|", *file_rows, "",
        "## Needs your decision", "",
        "| Item | Status | Next action |", "|---|---|---|",
        "| Git repository and GitHub publication | Not Completed (not authorised) | Follow "
        "`github/GITHUB_UPLOAD_GUIDE.md` |",
        "| LICENSE file | Not Completed | `pyproject.toml` says MIT; confirm and add a file with your name |",
        "| LinkedIn publication | Not Completed (not authorised) | Follow `linkedin/LINKEDIN_MEDIA_GUIDE.md` |",
        "| Public demo | Partially Completed: public mode built and tested locally, not deployed | Close the items in "
        "`demo/PUBLIC_DEMO_SECURITY_REVIEW.md` |", "",
        "## Not independently verified", "",
        "- Narration clarity and subtitle timing were checked by level, length and sample frames, not by a listener.",
        "- Only Windows 11 with Python 3.11 was tested.", ""]
    (OUT / "FINAL_DELIVERY_CHECKLIST.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    ok = not missing and video_ok and unique and not leaks
    print(f"[delivery] video {v}")
    print(f"[delivery] missing={missing} unique_screenshots={unique} name_leaks={leaks} -> {'OK' if ok else 'INCOMPLETE'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
