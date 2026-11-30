"""学情报告 PDF 渲染（ReportLab）。

分层：
- 数据层 `_stats` / `_analysis`：只做聚合与 AI 分析，不关心排版；
- 渲染层：把同一份 stats 画成可读性更好的报告（页头、KPI 卡、成绩表、趋势图、薄弱点条形图、建议卡）。

依赖说明：CJK 使用 ReportLab 内置 CID 字体 STSong-Light，无需额外字体文件；
颜色与字号集中在 `_Palette`，避免各段各写一套。
"""

from __future__ import annotations

import io
import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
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

FONT = "STSong-Light"
if FONT not in pdfmetrics.getRegisteredFontNames():
    pdfmetrics.registerFont(UnicodeCIDFont(FONT))


class _Palette:
    """统一配色：低饱和绿为主色，语义色只用于分数高低。"""

    brand = colors.HexColor("#2E7D4F")
    lime = colors.HexColor("#A8D96A")
    ink = colors.HexColor("#1F2A24")
    muted = colors.HexColor("#6B7A73")
    line = colors.HexColor("#DCE6DC")
    bg = colors.HexColor("#F3F7F2")
    white = colors.white
    good = colors.HexColor("#2E9E5B")
    warn = colors.HexColor("#D9902B")
    bad = colors.HexColor("#C0553E")
    teal = colors.HexColor("#3D8B8B")


def _mask_email(email: str | None) -> str:
    if not email:
        return "-"
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}" if domain else "***"


def _fmt_due(raw: str) -> str:
    """把后端 iso_utc 串（...Z）转成东八区 %m-%d %H:%M；无法解析时原样返回。"""
    if not raw or raw == "-":
        return "-"
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(SH_TZ)
        return dt.strftime("%m-%d %H:%M")
    except ValueError:
        return raw


def _rate_color(rate: float):
    if rate >= 80:
        return _Palette.good
    if rate >= 60:
        return _Palette.warn
    return _Palette.bad


# ---------------------------------------------------------------------------
# 数据层（与排版无关）
# ---------------------------------------------------------------------------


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
        result = build_router().chat([{"role": "user", "content": prompt}], max_tokens=500, temperature=0.3)
        text = " ".join(result.content.split())
        if len(text) < 50:
            return "", False
        # 超长时按句末标点截断，避免 PDF 上出现半句话
        if len(text) > 420:
            head = text[:420]
            cut = max(head.rfind("。"), head.rfind("；"), head.rfind("！"))
            text = head[: cut + 1] if cut > 200 else head
        return text, True
    except (AllProvidersFailed, LLMError):
        return "", False


# ---------------------------------------------------------------------------
# 渲染层
# ---------------------------------------------------------------------------

PAGE_W, PAGE_H = A4
MARGIN = 40
CONTENT_W = PAGE_W - MARGIN * 2


def _style(name: str, size: float, *, color=None, leading: float | None = None, align=TA_LEFT) -> ParagraphStyle:
    return ParagraphStyle(
        name,
        fontName=FONT,
        fontSize=size,
        leading=leading or size * 1.55,
        textColor=color or _Palette.ink,
        alignment=align,
        wordWrap="CJK",
    )


ST_TITLE = _style("title", 19, color=_Palette.white, leading=24)
ST_SUB = _style("sub", 9.5, color=colors.HexColor("#E8F3E4"))
ST_SECTION = _style("section", 12.5, color=_Palette.brand, leading=18)
ST_BODY = _style("body", 9.5)
ST_SMALL = _style("small", 8.5, color=_Palette.muted)
ST_KPI_NUM = _style("kpi_num", 20, color=_Palette.ink, leading=24, align=TA_CENTER)
ST_KPI_LABEL = _style("kpi_label", 8.5, color=_Palette.muted, align=TA_CENTER)
ST_CELL = _style("cell", 8.8)
ST_CELL_R = _style("cell_r", 8.8, align=TA_RIGHT)
ST_HEAD = _style("head", 8.8, color=_Palette.white)


class _Section(Flowable):
    """章节标题：左侧色块 + 标题文字 + 细分隔线。"""

    def __init__(self, text: str, width: float = CONTENT_W) -> None:
        super().__init__()
        self.text = text
        self.width = width
        self.height = 26

    def draw(self) -> None:
        c = self.canv
        c.setFillColor(_Palette.brand)
        c.roundRect(0, 4, 3.2, 14, 1.6, stroke=0, fill=1)
        c.setFillColor(_Palette.brand)
        c.setFont(FONT, 12.5)
        c.drawString(10, 7, self.text)
        c.setStrokeColor(_Palette.line)
        c.setLineWidth(0.8)
        c.line(0, 2, self.width, 2)


class _TrendChart(Flowable):
    """折线 + 面积填充的趋势图；数据不足时画一条说明文字。"""

    def __init__(self, values: list[float], width: float = CONTENT_W, height: float = 132) -> None:
        super().__init__()
        self.values = values
        self.width = width
        self.height = height

    def wrap(self, aw: float, ah: float):
        return self.width, self.height

    def draw(self) -> None:
        c = self.canv
        left, right, top, bottom = 34, self.width - 12, self.height - 14, 24
        plot_h = top - bottom
        plot_w = right - left

        # 横向网格 + Y 轴刻度（0/25/50/75/100）
        c.setFont(FONT, 7)
        for value in (0, 25, 50, 75, 100):
            y = bottom + plot_h * value / 100
            c.setStrokeColor(_Palette.line)
            c.setLineWidth(0.5)
            c.line(left, y, right, y)
            c.setFillColor(_Palette.muted)
            c.drawRightString(left - 6, y - 2.4, str(value))

        if len(self.values) < 2:
            c.setFillColor(_Palette.muted)
            c.setFont(FONT, 9)
            c.drawString(left + 8, bottom + plot_h / 2, "作答次数不足，暂不绘制趋势")
            return

        n = len(self.values)
        step = plot_w / (n - 1)
        points = [
            (left + i * step, bottom + plot_h * min(100, max(0, v)) / 100)
            for i, v in enumerate(self.values)
        ]

        # 面积填充
        path = c.beginPath()
        path.moveTo(points[0][0], bottom)
        for x, y in points:
            path.lineTo(x, y)
        path.lineTo(points[-1][0], bottom)
        path.close()
        c.setFillColor(colors.HexColor("#E4F2E5"))
        c.drawPath(path, stroke=0, fill=1)

        # 折线
        c.setStrokeColor(_Palette.brand)
        c.setLineWidth(2)
        c.setLineJoin(1)
        line_path = c.beginPath()
        line_path.moveTo(points[0][0], points[0][1])
        for x, y in points[1:]:
            line_path.lineTo(x, y)
        c.drawPath(line_path, stroke=1, fill=0)

        # 数据点与数值标注（点太密时只标首末）
        for i, (x, y) in enumerate(points):
            c.setFillColor(_Palette.white)
            c.setStrokeColor(_Palette.brand)
            c.circle(x, y, 2.6, stroke=1, fill=1)
            if i in (0, n - 1) or n <= 12:
                c.setFillColor(_Palette.ink)
                c.setFont(FONT, 6.8)
                c.drawCentredString(x, y + 6, f"{self.values[i]:.0f}")

        # X 轴标签（首末）
        c.setFillColor(_Palette.muted)
        c.setFont(FONT, 7)
        c.drawString(left, bottom - 12, "第 1 次")
        c.drawRightString(right, bottom - 12, f"第 {n} 次")


class _WeakBars(Flowable):
    """薄弱知识点横条：标签 + 条形 + 百分比。"""

    def __init__(self, items: list[dict[str, Any]], width: float = CONTENT_W) -> None:
        super().__init__()
        self.items = items
        self.width = width
        self.row_h = 30
        self.height = max(1, len(items)) * self.row_h + (8 if not items else 0)

    def wrap(self, aw: float, ah: float):
        return self.width, self.height

    def draw(self) -> None:
        c = self.canv
        if not self.items:
            c.setFillColor(_Palette.muted)
            c.setFont(FONT, 9)
            c.drawString(0, 6, "该时间段暂无可统计的薄弱点")
            return
        label_w = 96
        bar_max = self.width - label_w - 92
        top = self.height - 6
        for index, item in enumerate(self.items):
            y = top - index * self.row_h
            c.setFillColor(_Palette.ink)
            c.setFont(FONT, 9)
            c.drawString(0, y - 10, str(item["tag"])[:12])
            bar_w = max(6, bar_max * min(100, float(item["error_rate"])) / 100)
            c.setFillColor(colors.HexColor("#E9F1E8"))
            c.roundRect(label_w, y - 13, bar_max, 9, 4.5, stroke=0, fill=1)
            c.setFillColor(_rate_color(100 - float(item["error_rate"])))
            c.roundRect(label_w, y - 13, bar_w, 9, 4.5, stroke=0, fill=1)
            c.setFillColor(_Palette.muted)
            c.setFont(FONT, 8)
            c.drawString(label_w + bar_max + 10, y - 11, f"错误率 {item['error_rate']}%")
            c.drawString(label_w + bar_max + 10, y - 21, f"{item['total']} 次作答")


def _kpi_row(stats: dict[str, Any]) -> Table:
    cards = [
        ("作业总数", f"{stats['papers']}", _Palette.ink),
        ("已提交", f"{stats['submitted']}", _Palette.ink),
        ("平均得分率", f"{stats['avg_rate']}%", _rate_color(stats["avg_rate"])),
        ("等级 / XP", f"Lv.{stats['level']} · {stats['xp']}", _Palette.brand),
    ]
    card_w = CONTENT_W / 4 - 4
    inner_cards = []
    for label, value, color in cards:
        inner = Table(
            [
                [Paragraph(f'<font color="{color.hexval()}">{value}</font>', ST_KPI_NUM)],
                [Paragraph(label, ST_KPI_LABEL)],
            ],
            colWidths=[card_w],
        )
        inner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _Palette.bg),
                    ("BOX", (0, 0), (-1, -1), 0.6, _Palette.line),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("TOPPADDING", (0, 0), (0, 0), 9),
                    ("BOTTOMPADDING", (0, 0), (0, 0), 0),
                    ("TOPPADDING", (0, 1), (0, 1), 2),
                    ("BOTTOMPADDING", (0, 1), (0, 1), 8),
                ]
            )
        )
        inner_cards.append(inner)

    table = Table([inner_cards], colWidths=[card_w] * 4)
    table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return table


def _detail_table(rows: list[dict[str, Any]]) -> Table:
    head = ["作业名称", "截止", "提交时间", "得分", "得分率"]
    data: list[list[Any]] = [[Paragraph(h, ST_HEAD) for h in head]]
    for row in rows:
        color = _rate_color(float(row["rate"]))
        data.append(
            [
                Paragraph(str(row["title"])[:26], ST_CELL),
                Paragraph(_fmt_due(row["due"]), ST_CELL),
                Paragraph(str(row["submitted"]), ST_CELL),
                Paragraph(f"{row['score']:.0f} / {row['full']:.0f}", ST_CELL_R),
                Paragraph(f'<font color="{color.hexval()}">{row["rate"]}%</font>', ST_CELL_R),
            ]
        )
    widths = [CONTENT_W * 0.34, CONTENT_W * 0.16, CONTENT_W * 0.24, CONTENT_W * 0.13, CONTENT_W * 0.13]
    table = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), _Palette.brand),
        ("TEXTCOLOR", (0, 0), (-1, 0), _Palette.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, _Palette.line),
        ("BOX", (0, 0), (-1, -1), 0.6, _Palette.line),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#FAFCFA")))
    table.setStyle(TableStyle(style))
    return table


def _callout(text: str) -> Table:
    """AI 分析：左侧竖条 + 浅底色，避免与正文混淆。"""
    body = Paragraph(text, _style("callout", 9.3, leading=16))
    table = Table([["", body]], colWidths=[4, CONTENT_W - 4])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), _Palette.lime),
                ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#F7FBF4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (1, 0), (1, 0), 10),
                ("RIGHTPADDING", (1, 0), (1, 0), 10),
                ("TOPPADDING", (1, 0), (1, 0), 9),
                ("BOTTOMPADDING", (1, 0), (1, 0), 9),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 0),
                ("TOPPADDING", (0, 0), (0, 0), 0),
                ("BOTTOMPADDING", (0, 0), (0, 0), 0),
            ]
        )
    )
    return table


def _wrong_chips(wrong: dict[str, int]) -> Table:
    names = {"single": "单选题", "multiple": "多选题", "judge": "判断题", "blank": "填空题", "short": "简答题"}
    cells = []
    for qtype, count in sorted(wrong.items()):
        cells.append(
            [
                Paragraph(f'<font color="{_Palette.bad.hexval()}">{count}</font>', _style("chip_num", 14, align=TA_CENTER)),
                Paragraph(names.get(qtype, qtype), ST_KPI_LABEL),
            ]
        )
    if not cells:
        return Table([[Paragraph("该时间段暂无错题记录", ST_SMALL)]], colWidths=[CONTENT_W])
    table = Table(cells, colWidths=[CONTENT_W / len(cells)] * len(cells))
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDF5F3")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#F0D6CF")),
                ("INNERGRID", (0, 0), (-1, -1), 6, colors.white),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def _recommendations(stats: dict[str, Any]) -> list[Any]:
    items: list[tuple[str, str]] = []
    if stats["weak"]:
        for item in stats["weak"]:
            items.append(
                (
                    f"重点复习「{item['tag']}」",
                    f"本期该知识点错误率 {item['error_rate']}%，共 {item['total']} 次作答；建议先看错题解析，再做 5 道同类练习。",
                )
            )
    if len(items) < 3:
        items.append(("保持练习节奏", "按待办清单完成本周作业，避免临近截止集中提交。"))
    if len(items) < 3:
        items.append(("提交后复盘", "每次提交后先看错题摘要，把不会的题当场问小芽，比考前集中复习更有效。"))
    items = items[:3]

    rows = []
    for index, (title, detail) in enumerate(items, 1):
        rows.append(
            [
                Paragraph(
                    f'<font color="{_Palette.brand.hexval()}" size=13>{index:02d}</font>',
                    _style("num", 13, align=TA_CENTER),
                ),
                [
                    Paragraph(title, _style("rec_title", 9.6, color=_Palette.ink)),
                    Paragraph(detail, _style("rec_detail", 8.8, color=_Palette.muted, leading=14)),
                ],
            ]
        )
    table = Table(rows, colWidths=[34, CONTENT_W - 34])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBFDFB")),
                ("BOX", (0, 0), (-1, -1), 0.6, _Palette.line),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, _Palette.line),
                ("LEFTPADDING", (1, 0), (1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return [table]


def _page_decor(canvas: pdfcanvas.Canvas, doc) -> None:
    """页眉色带（仅首页）+ 页脚页码。"""
    canvas.saveState()
    if doc.page == 1:
        canvas.setFillColor(_Palette.brand)
        canvas.rect(0, PAGE_H - 108, PAGE_W, 108, stroke=0, fill=1)
        canvas.setFillColor(_Palette.lime)
        canvas.rect(0, PAGE_H - 112, PAGE_W, 4, stroke=0, fill=1)
    else:
        canvas.setStrokeColor(_Palette.line)
        canvas.setLineWidth(0.8)
        canvas.line(MARGIN, PAGE_H - 46, PAGE_W - MARGIN, PAGE_H - 46)
        canvas.setFillColor(_Palette.muted)
        canvas.setFont(FONT, 8)
        canvas.drawString(MARGIN, PAGE_H - 42, "青芽 SproutLearn · 学情报告")
    # 页脚
    canvas.setStrokeColor(_Palette.line)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, 34, PAGE_W - MARGIN, 34)
    canvas.setFillColor(_Palette.muted)
    canvas.setFont(FONT, 7.5)
    canvas.drawString(MARGIN, 24, "数据来源：平台作答记录 · 生成于 Asia/Shanghai")
    canvas.drawRightString(PAGE_W - MARGIN, 24, f"第 {doc.page} 页")
    canvas.restoreState()


def _render(
    *,
    student: Student,
    klass: Class,
    stats: dict[str, Any],
    analysis: str,
    analysed: bool,
    from_d: date,
    to_d: date,
    now: datetime,
) -> bytes:
    buffer = io.BytesIO()
    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=124,
        bottomMargin=52,
        title=f"学情报告 {student.name}",
        author="青芽 SproutLearn",
    )

    def page_decor(canvas, doc_):
        _page_decor(canvas, doc_)
        if doc_.page == 1:
            canvas.saveState()
            canvas.setFillColor(_Palette.white)
            canvas.setFont(FONT, 19)
            canvas.drawString(MARGIN, PAGE_H - 52, "青芽 SproutLearn · 学情报告")
            canvas.setFont(FONT, 9.5)
            canvas.setFillColor(colors.HexColor("#E8F3E4"))
            canvas.drawString(MARGIN, PAGE_H - 70, f"报告区间 {from_d.isoformat()} 至 {to_d.isoformat()}")
            canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 70, f"生成时间 {now.strftime('%Y-%m-%d %H:%M')}")
            canvas.drawString(MARGIN, PAGE_H - 90, f"{student.name}    {klass.course_name} · {klass.class_name}")
            canvas.restoreState()

    doc.addPageTemplates(
        [
            PageTemplate(
                id="main",
                frames=[Frame(MARGIN, doc.bottomMargin, CONTENT_W, PAGE_H - doc.topMargin - doc.bottomMargin)],
                onPage=page_decor,
            )
        ]
    )

    story: list[Any] = []

    story.append(Spacer(1, 6))

    # 一、概览
    story.append(_Section("一、学习概览"))
    story.append(_kpi_row(stats))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            f"本期共发布 {stats['papers']} 份作业，已提交 {stats['submitted']} 份，其中已批改 {stats['graded']} 份。"
            f"作业与练习的平均得分率为 <b>{stats['avg_rate']}%</b>。",
            ST_BODY,
        )
    )
    story.append(Spacer(1, 14))

    # 二、成绩明细
    story.append(_Section("二、成绩明细"))
    if stats["details"]:
        story.append(_detail_table(stats["details"][:18]))
        if stats["total_details"] > 18:
            story.append(Spacer(1, 4))
            story.append(Paragraph(f"仅展示最近 18 条，本期共 {stats['total_details']} 条作答记录。", ST_SMALL))
    else:
        story.append(Paragraph("该时间段暂无学习记录。", ST_BODY))
    story.append(Spacer(1, 14))

    # 三、趋势
    trend = stats["trend"]
    trend_block: list[Any] = [_Section("三、成绩趋势")]
    if trend["insufficient"]:
        trend_block.append(Paragraph("作答次数不足 3 次，暂不绘制趋势；建议先完成几份作业再看变化。", ST_BODY))
    else:
        delta = trend["delta"]
        arrow_color = _Palette.good.hexval() if delta >= 0 else _Palette.bad.hexval()
        trend_block.append(
            Paragraph(
                f"最近 {len(trend['rates'])} 次作答，首次 {trend['first_rate']}% → 末次 {trend['last_rate']}%，"
                f"变化 <font color=\"{arrow_color}\">{delta:+.1f}%</font>；"
                f"线性斜率 {trend['slope']:+.2f}（正值为上升）。",
                ST_BODY,
            )
        )
        trend_block.append(Spacer(1, 4))
        trend_block.append(_TrendChart(trend["rates"]))
    story.append(KeepTogether(trend_block))
    story.append(Spacer(1, 14))

    # 四、薄弱知识点
    story.append(
        KeepTogether(
            [
                _Section("四、薄弱知识点 Top3"),
                Paragraph("按知识点作答错误率排序，错误率越高越需要优先复习。", ST_SMALL),
                Spacer(1, 4),
                _WeakBars(stats["weak"]),
            ]
        )
    )
    story.append(Spacer(1, 14))

    # 五、错题分布
    story.append(_Section("五、错题题型分布"))
    story.append(_wrong_chips(stats["wrong"]))
    story.append(Spacer(1, 14))

    # 六、AI 分析
    story.append(_Section("六、AI 学情分析"))
    if analysed:
        story.append(_callout(analysis))
    else:
        story.append(
            _callout(
                "本期未生成 AI 分析（模型暂不可用）。为保证可信，系统不会用推测内容填充；"
                "上方所有统计数字均来自真实作答记录。"
            )
        )
    story.append(Spacer(1, 14))

    # 七、推荐行动
    story.append(_Section("七、推荐行动"))
    for flow in _recommendations(stats):
        story.append(flow)

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "说明：本报告所有统计均由作答记录直接聚合；AI 仅负责组织语言，不参与计算，也不会在数据不足时编造结论。",
            ST_SMALL,
        )
    )

    doc.build(story)
    return buffer.getvalue()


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
    pdf = _render(
        student=student,
        klass=klass,
        stats=stats,
        analysis=analysis,
        analysed=analysed,
        from_d=from_d,
        to_d=to_d,
        now=now,
    )
    safe_name = "".join(ch for ch in student.name if ch not in "\\/:*?\"<>|") or "学生"
    filename = f"学情报告_{safe_name}_{from_d.isoformat()}_{to_d.isoformat()}.pdf"
    return pdf, filename
