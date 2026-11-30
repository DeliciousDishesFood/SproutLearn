"""学情报告 PDF 核心测试。"""

from __future__ import annotations

from datetime import date
from io import BytesIO

from pypdf import PdfReader

from app.deps import CurrentUser
from app.services import report_pdf


def test_report_pdf_valid_and_no_data_text(client, student, monkeypatch):
    monkeypatch.setattr(report_pdf, "_analysis", lambda stats: ("", False))
    with client.testing_session() as db:
        from app.models.student import Student
        row = db.get(Student, student["user"]["id"])
        current = CurrentUser(user_id=row.id, role="student", class_id=1, jti="t", exp=0)
        pdf, name = report_pdf.build_report_pdf(
            db,
            current=current,
            student_id=None,
            class_id=None,
            from_d=date(2026, 1, 1),
            to_d=date(2026, 12, 31),
        )
    assert pdf.startswith(b"%PDF")
    assert name.endswith(".pdf")
    reader = PdfReader(BytesIO(pdf))
    text = reader.pages[0].extract_text()
    assert "青芽" in text
    assert "该时间段暂无学习记录" in text


def test_report_v2_trend_and_recommendations(client, student, monkeypatch):
    from datetime import datetime
    from app.models.attempt import Attempt
    from app.models.paper import Paper

    monkeypatch.setattr(report_pdf, "_analysis", lambda stats: ("本期分析生成失败，以下数据均真实。", False))
    with client.testing_session() as db:
        from app.models.student import Student
        row = db.get(Student, student["user"]["id"])
        for i, rate in enumerate((60, 80, 100)):
            paper = Paper(
                class_id=1, title=f"趋势测试作业{i + 1}", mode="fixed", kind="homework",
                blank_mode="smart", question_count=1, total_score=100, status="published", created_by=1,
            )
            db.add(paper)
            db.commit()
            db.refresh(paper)
            db.add(Attempt(
                paper_id=paper.id, class_id=1, student_id=row.id,
                started_at=datetime(2026, 1, i + 1, 10, 0), submitted_at=datetime(2026, 1, i + 1, 11, 0),
                status="graded", total_score=rate, full_score=100,
            ))
        db.commit()
        current = CurrentUser(user_id=row.id, role="student", class_id=1, jti="t", exp=0)
        pdf, _ = report_pdf.build_report_pdf(
            db, current=current, student_id=None, class_id=None,
            from_d=date(2026, 1, 1), to_d=date(2026, 1, 31),
        )
    # 排版改版后章节可能跨页，断言基于全文而非首页
    reader = PdfReader(BytesIO(pdf))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    assert "成绩趋势" in text and "变化 +40.0%" in text
    assert "薄弱知识点 Top3" in text and "推荐行动" in text
