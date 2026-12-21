"""Report generation from live data."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

from ..database import Database
from ..utils.paths import REPORTS_DIR
from .builder import build_report
from .renderers import render_markdown, render_pdf


def generate_reports(db: Database, out_dir: Path = REPORTS_DIR, basename: str = "OTShield_Technical_Report",
                     include_screenshots: bool = True) -> Dict[str, str]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    blocks, metrics = build_report(db, include_screenshots=include_screenshots)
    md_path = out_dir / f"{basename}.md"
    md_path.write_text(render_markdown(blocks, img_rel_to=out_dir), encoding="utf-8")
    pdf_path = render_pdf(blocks, out_dir / f"{basename}.pdf")
    summary = f"{metrics['passed_scenarios']}/{metrics['executed_scenarios']} scenarios passed; " \
              f"{metrics['findings_total']} findings"
    db.add_report("technical_report_md", str(md_path), summary)
    db.add_report("technical_report_pdf", str(pdf_path), summary)
    db.audit("report.generate", "report", basename, {"md": str(md_path), "pdf": str(pdf_path)}, actor="user")
    return {"markdown": str(md_path), "pdf": str(pdf_path), "summary": summary}
