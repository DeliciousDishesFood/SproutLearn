"""M1 五工具：只读、scope 注入、无 class_id 入参。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.answer_record import AnswerRecord
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_doc import KnowledgeDoc
from app.models.attempt import Attempt
from app.models.class_enrollment import ClassEnrollment
from app.models.paper import Paper
from app.models.question import Question
from app.models.student import Student
from app.services.retrieval.service import SubjectScope, retrieve
from app.utils.time import iso_utc

TOOL_NAMES = ("study_overview", "wrong_questions", "papers", "scores", "knowledge_search", "class_overview", "student_trend", "class_weak_points", "platform_guide")


class _Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScoresArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paper_id: int | None = Field(default=None, ge=1)
    course_id: int | None = Field(default=None, ge=1)


class PapersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str | None = Field(default=None, pattern="^(submitted|pending|graded|ungraded|expired)$")
    paper_id: int | None = Field(default=None, ge=1)


class WrongArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paper_id: int | None = Field(default=None, ge=1)


class StudentTrendArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int | None = Field(default=None, ge=1)
    student_id: int | None = Field(default=None, ge=1)


class ClassWeakArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int | None = Field(default=None, ge=1)
    top_n: int = Field(default=5, ge=1, le=10)


class PlatformGuideArgs(BaseModel):
    """平台文档检索入参：只接受自然语言问题，不接受任何 id 类字段。"""

    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=200)
    top_k: int = Field(default=3, ge=1, le=5)


class KnowledgeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=8)
    score_threshold: float = Field(default=0.5, ge=0, le=1)


@dataclass(frozen=True)
class ToolContext:
    scope: SubjectScope
    class_id: int
    request_id: str


@dataclass
class ToolOutcome:
    status: str
    data: dict[str, Any]
    summary: str
    degraded: bool = False
    error_code: int | None = None


def _student(db: Session, scope: SubjectScope) -> Student | None:
    return db.get(Student, scope.subject_id)


def study_overview(db: Session, ctx: ToolContext) -> ToolOutcome:
    if ctx.scope.role == "student":
        student = _student(db, ctx.scope)
        if student is None:
            return ToolOutcome("error", {}, "无法读取学习概览", error_code=50001)
        papers = db.query(func.count(Paper.id)).filter(
            Paper.class_id == ctx.class_id, Paper.status == "published"
        ).scalar() or 0
        attempts = db.query(func.count(Attempt.id)).filter(
            Attempt.class_id == ctx.class_id, Attempt.student_id == ctx.scope.subject_id
        ).scalar() or 0
        data = {
            "class_id": ctx.class_id,
            "level": student.level,
            "xp_total": int(student.xp_total or 0),
            "published_papers": int(papers),
            "my_attempts": int(attempts),
        }
        return ToolOutcome("ok", data, f"当前等级 {student.level}，XP {student.xp_total}，已发布作业 {papers} 份")
    active = db.query(func.count(func.distinct(ClassEnrollment.student_id))).filter(
        ClassEnrollment.class_id == ctx.class_id,
        ClassEnrollment.status == 1,
    ).scalar() or 0
    papers = db.query(func.count(Paper.id)).filter(Paper.class_id == ctx.class_id).scalar() or 0
    data = {"class_id": ctx.class_id, "active_students": int(active), "papers": int(papers)}
    return ToolOutcome("ok", data, f"本班活跃学生 {active} 人，试卷 {papers} 份")


def wrong_questions(db: Session, ctx: ToolContext, args: WrongArgs | None = None) -> ToolOutcome:
    scope_filters = [Attempt.class_id == ctx.class_id]
    if ctx.scope.role == "student":
        scope_filters.append(Attempt.student_id == ctx.scope.subject_id)
    query = (
        db.query(Question.id, Question.stem)
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .join(Attempt, Attempt.id == AnswerRecord.attempt_id)
        .filter(*scope_filters, AnswerRecord.is_correct == 0)
    )
    if args is not None and args.paper_id is not None:
        paper = db.get(Paper, args.paper_id)
        if paper is None or paper.class_id != ctx.class_id:
            return ToolOutcome("denied", {}, "无权访问该试卷", error_code=43006)
        query = query.filter(Attempt.paper_id == args.paper_id)
    rows = query.order_by(AnswerRecord.id.desc()).limit(10).all()
    data = {
        "class_id": ctx.class_id,
        "items": [{"question_id": qid, "stem_excerpt": (stem or "")[:120]} for qid, stem in rows],
    }
    if args is not None and args.paper_id is not None:
        answered = (
            db.query(func.count(AnswerRecord.id))
            .join(Attempt, Attempt.id == AnswerRecord.attempt_id)
            .filter(*scope_filters, Attempt.paper_id == args.paper_id)
            .scalar()
            or 0
        )
        if not answered:
            return ToolOutcome("ok", data, "该次练习还没有作答记录")
        if not rows:
            return ToolOutcome("ok", data, f"该次练习共作答 {answered} 题，全部答对，没有错题")
    return ToolOutcome("ok", data, f"找到 {len(rows)} 条错题摘要")


def papers(db: Session, ctx: ToolContext, args: PapersArgs | None = None) -> ToolOutcome:
    query = db.query(Paper).filter(Paper.class_id == ctx.class_id)
    if ctx.scope.role == "student":
        query = query.filter(Paper.status == "published")
    if args is not None and args.paper_id is not None:
        paper = db.get(Paper, args.paper_id)
        if paper is None or paper.class_id != ctx.class_id:
            return ToolOutcome("denied", {}, "无权访问该试卷", error_code=43006)
        query = query.filter(Paper.id == args.paper_id)
    rows = query.order_by(Paper.created_at.desc(), Paper.id.desc()).limit(20).all()
    data = {
        "class_id": ctx.class_id,
        "items": [
            {
                "paper_id": row.id,
                "title": row.title[:120],
                "status": row.status,
                "due_at_utc": iso_utc(row.due_at),
            }
            for row in rows
        ],
    }
    return ToolOutcome("ok", data, f"共 {len(rows)} 份试卷")


def scores(db: Session, ctx: ToolContext, args: ScoresArgs) -> ToolOutcome:
    query = db.query(Attempt).filter(Attempt.class_id == ctx.class_id)
    if ctx.scope.role == "student":
        query = query.filter(Attempt.student_id == ctx.scope.subject_id)
    if args.course_id is not None and args.course_id != ctx.class_id:
        return ToolOutcome("denied", {}, "无权访问该课程", error_code=43006)
    if args.paper_id is not None:
        paper = db.get(Paper, args.paper_id)
        if paper is None or paper.class_id != ctx.class_id:
            return ToolOutcome("denied", {}, "无权访问该试卷", error_code=43006)
        query = query.filter(Attempt.paper_id == args.paper_id)
    rows = query.filter(Attempt.status.in_(("submitted", "graded"))).all()
    if ctx.scope.role == "student":
        data = {
            "class_id": ctx.class_id,
            "items": [
                {
                    "attempt_id": row.id,
                    "paper_id": row.paper_id,
                    "total_score": float(row.total_score or 0),
                    "full_score": float(row.full_score or 0),
                }
                for row in rows
            ],
        }
        summary = f"你共有 {len(rows)} 次已提交作答"
    else:
        rate = (
            sum(float(row.total_score or 0) / float(row.full_score) for row in rows if row.full_score)
            / len(rows)
            if rows
            else 0
        )
        data = {"class_id": ctx.class_id, "submitted_count": len(rows), "average_rate": round(rate, 4)}
        summary = f"本班已提交 {len(rows)} 次，平均得分率 {rate:.2%}"
    return ToolOutcome("ok", data, summary)


def knowledge_search(db: Session, ctx: ToolContext, args: KnowledgeArgs) -> ToolOutcome:
    platform_words = ("怎么", "如何", "创建", "建班", "组卷", "导入", "发布", "机器人", "绑定", "密码", "导出", "指南")
    result = retrieve(
        args.query,
        ctx.scope,
        top_k=args.top_k,
        score_threshold=args.score_threshold,
        db=db,
        include_platform=any(word in args.query for word in platform_words),
    )
    if result.reason == "keyword_error":
        return ToolOutcome("error", {"class_id": ctx.class_id}, "知识库检索失败", degraded=True, error_code=50301)
    enriched = []
    for item in result.items:
        chunk = db.get(KnowledgeChunk, item.get("knowledge_id"))
        if chunk is None:
            continue
        doc = db.get(KnowledgeDoc, chunk.doc_id)
        if chunk.class_id != ctx.class_id and not (doc is not None and doc.class_id is None):
            continue
        enriched.append(
            {
                **item,
                "doc_name": (doc.title if doc else chunk.doc_name)[:120],
                "excerpt": (chunk.content or "")[:240],
            }
        )
    return ToolOutcome(
        "ok",
        {
            "class_id": ctx.class_id,
            "mode": result.mode,
            "degraded": result.degraded,
            "original_len": result.original_len,
            "items": enriched,
        },
        f"检索到 {len(enriched)} 条片段",
        degraded=result.degraded,
    )


def _trend_row(attempts):
    rates = [
        float(a.total_score or 0) / float(a.full_score) * 100
        for a in attempts if a.full_score
    ]
    if len(rates) < 3:
        return None
    n = len(rates)
    mean_x = (n - 1) / 2
    mean_y = sum(rates) / n
    denom = sum((i - mean_x) ** 2 for i in range(n)) or 1
    slope = sum((i - mean_x) * (y - mean_y) for i, y in enumerate(rates)) / denom
    return {
        "attempts": n,
        "first_rate": round(rates[0], 1),
        "last_rate": round(rates[-1], 1),
        "delta": round(rates[-1] - rates[0], 1),
        "slope": round(slope, 2),
    }


def student_trend(db: Session, ctx: ToolContext, args: StudentTrendArgs) -> ToolOutcome:
    from app.models.student import Student

    target = ctx.scope.subject_id if ctx.scope.role == "student" else args.student_id
    query = (
        db.query(Attempt)
        .filter(Attempt.class_id == ctx.class_id)
        .order_by(Attempt.submitted_at.asc(), Attempt.id.asc())
    )
    if target is not None:
        query = query.filter(Attempt.student_id == target)
    rows = query.all()
    grouped: dict[int, list] = {}
    for attempt in rows:
        grouped.setdefault(attempt.student_id, []).append(attempt)
    students = {s.id: s.name for s in db.query(Student).filter(Student.id.in_(grouped)).all()}
    result = []
    for sid, attempts in grouped.items():
        row = _trend_row(attempts)
        if row is None:
            continue
        result.append({"student_id": sid, "name": students.get(sid, "学生"), **row})
    result.sort(key=lambda item: item["delta"])
    insufficient = len(result) == 0
    return ToolOutcome(
        "ok",
        {
            "class_id": ctx.class_id,
            "student_id": target,
            "insufficient_data": insufficient,
            "declining_top3": result[:3],
            "students": result,
        },
        f"趋势样本 {len(result)} 人" if not insufficient else "作答不足 3 次，无法计算趋势",
    )


def class_weak_points(db: Session, ctx: ToolContext, args: ClassWeakArgs) -> ToolOutcome:
    from sqlalchemy import case, func

    if ctx.scope.role != "teacher":
        return ToolOutcome("denied", {}, "仅教师可查看班级薄弱点", error_code=40301)
    rows = (
        db.query(
            Question.id,
            Question.knowledge_tag,
            func.count(AnswerRecord.id),
            func.sum(case((AnswerRecord.is_correct == 0, 1), else_=0)),
            func.count(func.distinct(Attempt.student_id)),
        )
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .join(Attempt, Attempt.id == AnswerRecord.attempt_id)
        .filter(Attempt.class_id == ctx.class_id)
        .group_by(Question.id, Question.knowledge_tag)
        .all()
    )
    points = []
    for qid, tag, total, wrong, students in rows:
        total = int(total or 0)
        if total < 1:
            continue
        points.append(
            {
                "question_id": qid,
                "knowledge_tag": tag,
                "wrong_count": int(wrong or 0),
                "total_count": total,
                "error_rate": round(int(wrong or 0) / total * 100, 1),
                "students": int(students or 0),
            }
        )
    points.sort(key=lambda item: item["error_rate"], reverse=True)
    return ToolOutcome(
        "ok",
        {"class_id": ctx.class_id, "top_n": args.top_n, "points": points[: args.top_n]},
        f"错误率 Top {min(args.top_n, len(points))}",
    )


def class_overview(db: Session, ctx: ToolContext) -> ToolOutcome:
    if ctx.scope.role != "teacher":
        return ToolOutcome("denied", {}, "无权访问本班学情", error_code=40301)
    students = db.query(func.count(func.distinct(ClassEnrollment.student_id))).filter(
        ClassEnrollment.class_id == ctx.class_id, ClassEnrollment.status == 1
    ).scalar() or 0
    papers = db.query(func.count(Paper.id)).filter(Paper.class_id == ctx.class_id).scalar() or 0
    submitted = db.query(func.count(Attempt.id)).filter(
        Attempt.class_id == ctx.class_id, Attempt.status.in_(("submitted", "graded"))
    ).scalar() or 0
    rate = round(submitted / max(1, students * max(1, papers)) * 100, 1)
    return ToolOutcome("ok", {"class_id": ctx.class_id, "students": int(students), "papers": int(papers), "submission_rate": rate}, f"本班 {students} 人，{papers} 份作业，提交率 {rate}%")


def platform_guide(db: Session, ctx: ToolContext, args: "PlatformGuideArgs") -> ToolOutcome:
    """检索平台自带的使用文档（MCP 接入、组卷、入班、机器人配置等）。

    与 knowledge_search 的区别：那个查的是**教师上传的课程资料**，本工具查的是
    **产品自带说明书**，因此不受班级 scope 限制，也不涉及学生数据。
    """
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent
    dirs = [base / "mcp" / "static", base.parent / "content" / "docs"]
    sections: list[tuple[str, str, str]] = []
    for directory in dirs:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.md")):
            try:
                raw = path.read_text(encoding="utf-8")
            except OSError:
                continue
            heading = path.stem
            body: list[str] = []
            for line in raw.splitlines():
                if line.startswith("#"):
                    if body:
                        sections.append((path.name, heading, "\n".join(body).strip()))
                    heading = line.lstrip("#").strip() or heading
                    body = []
                else:
                    body.append(line)
            if body:
                sections.append((path.name, heading, "\n".join(body).strip()))
    if not sections:
        return ToolOutcome("error", {"items": []}, "平台文档暂不可用", degraded=True, error_code=50301)

    query = args.query.strip()
    grams = {query[i : i + 2] for i in range(max(0, len(query) - 1))} | {query}
    scored: list[tuple[int, str, str, str]] = []
    for source, heading, text in sections:
        haystack = heading * 3 + text
        score = sum(haystack.count(gram) for gram in grams if gram)
        if score:
            scored.append((score, source, heading, text))
    scored.sort(key=lambda item: item[0], reverse=True)

    items = [
        {"source": source, "heading": heading, "excerpt": text[:360]}
        for _, source, heading, text in scored[: args.top_k]
    ]
    if not items:
        return ToolOutcome("ok", {"items": []}, "平台文档未覆盖该问题")
    return ToolOutcome("ok", {"items": items}, "找到 %d 条平台文档" % len(items))


def parse_arguments(name: str, args: dict[str, Any]) -> tuple[BaseModel, ToolOutcome | None]:
    if name == "scores":
        return ScoresArgs.model_validate(args), None
    if name == "papers":
        return PapersArgs.model_validate(args), None
    if name == "wrong_questions":
        return WrongArgs.model_validate(args), None
    if name == "knowledge_search":
        return KnowledgeArgs.model_validate(args), None
    if name == "student_trend":
        return StudentTrendArgs.model_validate(args), None
    if name == "class_weak_points":
        return ClassWeakArgs.model_validate(args), None
    if name == "platform_guide":
        return PlatformGuideArgs.model_validate(args), None
    return _Empty.model_validate(args), None


def execute(db: Session, ctx: ToolContext, name: str, args: dict[str, Any]) -> ToolOutcome:
    parsed, error = parse_arguments(name, args)
    if error is not None:
        return error
    if name == "study_overview":
        return study_overview(db, ctx)
    if name == "wrong_questions":
        return wrong_questions(db, ctx, parsed)  # type: ignore[arg-type]
    if name == "papers":
        return papers(db, ctx, parsed)  # type: ignore[arg-type]
    if name == "scores":
        return scores(db, ctx, parsed)  # type: ignore[arg-type]
    if name == "class_overview":
        return class_overview(db, ctx)
    if name == "student_trend":
        return student_trend(db, ctx, parsed)  # type: ignore[arg-type]
    if name == "class_weak_points":
        return class_weak_points(db, ctx, parsed)  # type: ignore[arg-type]
    if name == "knowledge_search":
        return knowledge_search(db, ctx, parsed)  # type: ignore[arg-type]
    if name == "platform_guide":
        return platform_guide(db, ctx, parsed)  # type: ignore[arg-type]
    return ToolOutcome("denied", {}, "无法执行该操作", error_code=43004)
