"""学情报告 PDF：纯标准库生成（不新增依赖），CJK 使用 STSong-Light CID。"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.answer_record import AnswerRecord
from app.models.attempt import Attempt
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.paper import Paper
from app.models.question import Question
from app.models.student import Student
from app.services.class_service import require_owned_class
from app.services.llm.base import AllProvidersFailed
from app.services.llm.errors import LLMError
from app.services.llm.router import build_router
from app.utils.time import iso_utc

SH_TZ = timezone(timedelta(hours=8))


def _mask_email(email: str | None) -> str:
    if not email:
        return "-"
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}" if domain else "***"


def _pdf_hex(text: str) -> str:
    return text.encode("utf-16-be").hex().upper()


def _wrap(text: str, width: int = 42) -> list[str]:
    return [text[i : i + width] for i in range(0, len(text), width)] or [""]


class _Pdf:
    def __init__(self) -> None:
        self.pages: list[list[str]] = []
        self.lines: list[str] = []

    def add(self, text: str) -> None:
        for line in _wrap(text):
            self.lines.append(line)
            if len(self.lines) >= 42:
                self.pages.append(self.lines)
                self.lines = []

    def finish(self) -> bytes:
        if self.lines:
            self.pages.append(self.lines)
        if not self.pages:
            self.pages = [[]]
        objects: list[bytes] = []

        def obj(body: str) -> int:
            objects.append(body.encode("latin-1"))
            return len(objects)

        font_id = obj(
            "<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light "
            "/Encoding /UniGB-UCS2-H /DescendantFonts [2 0 R] >>"
        )
        obj(
            "<< /Type /Font /Subtype /CIDFontType0 /BaseFont /STSong-Light "
            "/CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 2 >> >>"
        )
        page_ids = []
        content_ids = []
        for lines in self.pages:
            content = ["BT", "/F1 10 Tf", "50 800 Td"]
            first = True
            for line in lines:
                if not first:
                    content.append("0 -18 Td")
                first = False
                content.append(f"<{_pdf_hex(line)}> Tj")
            content.append("ET")
            stream = "\n".join(content).encode("latin-1")
            content_ids.append(obj(f"<< /Length {len(stream)} >>\nstream\n{stream.decode('latin-1')}\nendstream"))
            page_ids.append(None)
        pages_obj_index = 3 + 2 * len(self.pages)
        for index, cid in enumerate(content_ids):
            page_ids[index] = obj(
                f"<< /Type /Page /Parent {pages_obj_index} 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {cid} 0 R >>"
            )
        pages_id = obj("<< /Type /Pages /Kids [" + " ".join(f"{p} 0 R" for p in page_ids) + f"] /Count {len(page_ids)} >>")
        catalog_id = obj(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
        # pages_obj_index must equal pages_id
        if pages_obj_index != pages_id:
            raise RuntimeError("pdf page index mismatch")
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for i, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{i} 0 obj\n".encode("latin-1"))
            out.extend(body)
            out.extend(b"\nendobj\n")
        xref = len(out)
        out.extend(f"xref\n0 {len(objects)+1}\n".encode("latin-1"))
        out.extend(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            out.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
        out.extend(
            f"trailer\n<< /Size {len(objects)+1} /Root {catalog_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode(
                "latin-1"
            )
        )
        return bytes(out)


def _stats(db: Session, student: Student, class_id: int, from_d: date, to_d: date) -> dict[str, Any]:
    start = datetime.combine(from_d, datetime.min.time())
    end = datetime.combine(to_d, datetime.max.time())
    papers = db.query(Paper).filter(Paper.class_id == class_id, Paper.status == "published").all()
    attempts = (
        db.query(Attempt)
        .filter(
            Attempt.class_id == class_id,
            Attempt.student_id == student.id,
            Attempt.started_at >= start,
            Attempt.started_at <= end,
        )
        .order_by(Attempt.started_at.asc())
        .all()
    )
    graded = [a for a in attempts if a.status in ("submitted", "graded")]
    rate = (
        sum(float(a.total_score or 0) / float(a.full_score) for a in graded if a.full_score)
        / len(graded)
        if graded
        else 0
    )
    trend_rates = [
        round(float(a.total_score or 0) / float(a.full_score) * 100, 1)
        for a in graded if a.full_score
    ]
    trend = {"rates": trend_rates, "insufficient": len(trend_rates) < 3}
    if not trend["insufficient"]:
        n = len(trend_rates)
        mean_x = (n - 1) / 2
        mean_y = sum(trend_rates) / n
        denom = sum((i - mean_x) ** 2 for i in range(n)) or 1
        trend["first_rate"] = trend_rates[0]
        trend["last_rate"] = trend_rates[-1]
        trend["delta"] = round(trend_rates[-1] - trend_rates[0], 1)
        trend["slope"] = round(
            sum((i - mean_x) * (y - mean_y) for i, y in enumerate(trend_rates)) / denom, 2
        )
    else:
        trend["first_rate"] = None
        trend["last_rate"] = None
        trend["delta"] = None
        trend["slope"] = None
    rows = []
    for attempt in list(reversed(attempts))[:30]:
        paper = db.get(Paper, attempt.paper_id)
        rows.append(
            {
                "title": paper.title if paper else "-",
                "due": iso_utc(paper.due_at) if paper and paper.due_at else "-",
                "submitted": attempt.submitted_at.strftime("%Y-%m-%d %H:%M") if attempt.submitted_at else "-",
                "score": float(attempt.total_score or 0),
                "full": float(attempt.full_score or 0),
                "rate": round(float(attempt.total_score or 0) / float(attempt.full_score) * 100, 1)
                if attempt.full_score
                else 0,
            }
        )
    wrong_rows = (
        db.query(Question.type, func.count(AnswerRecord.id))
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .join(Attempt, Attempt.id == AnswerRecord.attempt_id)
        .filter(
            Attempt.student_id == student.id,
            Attempt.class_id == class_id,
            AnswerRecord.is_correct == 0,
            Attempt.started_at >= start,
            Attempt.started_at <= end,
        )
        .group_by(Question.type)
        .all()
    )
    weak_rows = (
        db.query(Question.knowledge_tag, func.count(AnswerRecord.id), func.sum(
            case((AnswerRecord.is_correct == 0, 1), else_=0)
        ))
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .join(Attempt, Attempt.id == AnswerRecord.attempt_id)
        .filter(
            Attempt.student_id == student.id,
            Attempt.class_id == class_id,
            Attempt.started_at >= start,
            Attempt.started_at <= end,
        )
        .group_by(Question.knowledge_tag)
        .all()
    )
    weak = []
    for tag, total, wrong in weak_rows:
        total = int(total or 0)
        if total:
            weak.append({"tag": tag or "未分类", "error_rate": round(int(wrong or 0) / total * 100, 1), "total": total})
    weak.sort(key=lambda item: item["error_rate"], reverse=True)
    return {
        "papers": len(papers),
        "attempts": len(attempts),
        "submitted": len(graded),
        "graded": sum(1 for a in attempts if a.status == "graded"),
        "avg_rate": round(rate * 100, 1),
        "level": student.level,
        "xp": int(student.xp_total or 0),
        "details": rows,
        "total_details": len(attempts),
        "wrong": {str(k): int(v) for k, v in wrong_rows},
        "trend": trend,
        "weak": weak[:3],
    }


def _analysis(stats: dict[str, Any]) -> tuple[str, bool]:
    trend = stats.get("trend", {})
    weak = stats.get("weak", [])
    trend_text = (
        "样本不足，不做趋势判断"
        if trend.get("insufficient")
        else f"首次{trend['first_rate'] if 'first_rate' in trend else trend['rates'][0]}%，"
        f"末次{trend['rates'][-1]}%，变化{trend.get('delta')}%，线性斜率{trend.get('slope')}"
    )
    prompt = (
        "请用 150-250 字中文写学情分析。只能引用下面给定数字，不得推测、不得编造；"
        "不得出现学生姓名/邮箱/ID。趋势：" + trend_text
        + "；薄弱点：" + json.dumps(weak, ensure_ascii=False)
        + f"；作业总数={stats['papers']}, 已提交={stats['submitted']}, 已批改={stats['graded']}, "
        f"平均得分率={stats['avg_rate']}%, 等级={stats['level']}, XP={stats['xp']}。"
        "只输出分析正文。"
    )
    try:
        result = build_router().chat([{"role": "user", "content": prompt}], max_tokens=300, temperature=0.3)
        text = " ".join(result.content.split())
        if len(text) < 50:
            return "", False
        return text[:250], True
    except (AllProvidersFailed, LLMError):
        return "", False


def build_report_pdf(
    db: Session,
    *,
    current,
    student_id: int | None,
    class_id: int | None,
    from_d: date,
    to_d: date,
) -> tuple[bytes, str]:
    if current.role == "student":
        student = db.get(Student, current.user_id)
        target_class = int(current.class_id or 0)
        if class_id is not None and class_id != target_class:
            raise PermissionError("class")
    else:
        if student_id is None or class_id is None:
            raise ValueError("teacher requires student_id and class_id")
        require_owned_class(db, class_id, current.user_id)
        enrollment = (
            db.query(ClassEnrollment)
            .filter(
                ClassEnrollment.class_id == class_id,
                ClassEnrollment.student_id == student_id,
                ClassEnrollment.status == 1,
            )
            .first()
        )
        if enrollment is None:
            raise PermissionError("student")
        student = db.get(Student, student_id)
        target_class = class_id
    if student is None:
        raise LookupError("student")
    klass = db.get(Class, target_class)
    if klass is None or klass.status != 1:
        raise PermissionError("class")
    stats = _stats(db, student, target_class, from_d, to_d)
    analysis, analysed = _analysis(stats)
    now = datetime.now(SH_TZ)
    pdf = _Pdf()
    pdf.add("青芽 SproutLearn · 学情报告")
    pdf.add(f"姓名：{student.name}    学号/邮箱：{student.student_no or _mask_email(student.email)}")
    pdf.add(f"课程：{klass.course_name} · {klass.class_name}")
    pdf.add(f"报告区间：{from_d.isoformat()} 至 {to_d.isoformat()}    生成时间：{now.strftime('%Y-%m-%d %H:%M')} (Asia/Shanghai)")
    pdf.add("")
    pdf.add("一、概览")
    pdf.add(f"作业总数：{stats['papers']}    已提交：{stats['submitted']}    已批改：{stats['graded']}")
    pdf.add(f"平均得分率：{stats['avg_rate']}%    当前等级：{stats['level']}    XP：{stats['xp']}")
    pdf.add("")
    pdf.add("二、成绩明细")
    if not stats["details"]:
        pdf.add("该时间段暂无学习记录")
    else:
        pdf.add("作业名 | 截止时间 | 提交时间 | 得分 | 得分率")
        for row in stats["details"]:
            pdf.add(f"{row['title']} | {row['due']} | {row['submitted']} | {row['score']:.2f}/{row['full']:.2f} | {row['rate']}%")
        if stats["total_details"] > 30:
            pdf.add(f"（仅显示前 30 行，共 {stats['total_details']} 行）")
    pdf.add("")
    pdf.add("三、成绩趋势")
    trend = stats["trend"]
    if trend["insufficient"]:
        pdf.add("样本不足，不做趋势判断（需至少 3 次作答）")
    else:
        pdf.add(f"较首次 {trend['delta']:+.1f}%    线性斜率 {trend['slope']:+.2f}")
        for i, value in enumerate(trend["rates"], 1):
            bars = "#" * max(1, round(value / 10))
            pdf.add(f"第{i}次 {value:5.1f}% | {bars}")
    pdf.add("")
    pdf.add("四、薄弱知识点 Top3")
    if stats["weak"]:
        for item in stats["weak"]:
            pdf.add(f"{item['tag']}：错误率 {item['error_rate']}%（{item['total']} 次作答）")
    else:
        pdf.add("该时间段暂无可统计的薄弱点")
    pdf.add("")
    pdf.add("五、错题分布")
    if stats["wrong"]:
        for qtype, count in sorted(stats["wrong"].items()):
            pdf.add(f"{qtype}：{count} 次")
    else:
        pdf.add("该时间段暂无错题记录")
    pdf.add("")
    pdf.add("六、AI 学情分析")
    if analysed:
        pdf.add(analysis)
    else:
        pdf.add("本期分析生成失败，以下数据均真实。")
    pdf.add("")
    pdf.add("七、推荐行动")
    if stats["weak"]:
        for item in stats["weak"]:
            pdf.add(f"- 重点复习「{item['tag']}」，本次错误率 {item['error_rate']}%")
    else:
        pdf.add("- 保持当前练习节奏，继续完成待办作业")
        pdf.add("- 每次提交后查看错题摘要，及时复盘")
        pdf.add("- 有疑问时使用小芽查询本人学情")
    pdf.add("")
    pdf.add(f"本报告数据来自平台作答记录，生成于 {now.strftime('%Y-%m-%d %H:%M')} (Asia/Shanghai)。")
    safe_name = "".join(ch for ch in student.name if ch not in "\\/:*?\"<>|") or "学生"
    filename = f"学情报告_{safe_name}_{from_d.isoformat()}_{to_d.isoformat()}.pdf"
    return pdf.finish(), filename
