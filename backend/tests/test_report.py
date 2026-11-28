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
