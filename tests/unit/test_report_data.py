from otshield.reporting.builder import build_report
from otshield.reporting.renderers import render_markdown


def test_report_blocks_cover_all_sections(db):
    blocks, metrics = build_report(db, include_screenshots=True)
    h1 = [v for k, v in blocks if k == "h1"]
    assert len(h1) == 31  # 31 numbered sections + cover page = 32 required sections
    assert blocks[0][0] == "title"
    assert metrics["executed_scenarios"] == 0


def test_report_states_no_results_when_none(db):
    md = render_markdown(build_report(db)[0])
    assert "No validation has been executed yet" in md
    assert "no compliance or certification is claimed" in md.lower() or "does not claim compliance" in md.lower()
