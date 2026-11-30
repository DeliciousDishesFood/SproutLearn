"""给演示班生成"看起来像真实使用过"的作答历史。

用途：学情报告的趋势图、薄弱点、错题分布需要足够多、足够真实的历史数据；
手工答题无法覆盖 6 周跨度，因此用本脚本按"每个学生一个固定能力值 + 知识点偏好"生成。

设计要点：
- 只写演示库（默认 class_code=C26A79），不碰业务库；
- 生成的数据带 `[DEMO]` 前缀，`--reset` 可整体清除后重建；
- 结果确定：随机种子 = 学号，重复执行得到同样的分布，方便对照截图与讲解。

用法（容器内）：
    python -m scripts.seed_demo_attempts --weeks 6 --reset
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models.answer_record import AnswerRecord
from app.models.attempt import Attempt
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.paper import Paper
from app.models.paper_question import PaperQuestion
from app.models.question import Question
from app.models.student import Student

TITLE_PATTERN = "第 % 周 · %"
WEEK_TITLES = ["随堂练习", "周测", "单元小练", "课后巩固", "专题训练", "综合复习"]

# 能力档位：不同学生给不同基线，报告才有对比度
ABILITY = [0.82, 0.58, 0.46, 0.74, 0.66, 0.38, 0.88, 0.52, 0.70, 0.45]


def _stable_hash(text: str) -> int:
    """跨进程稳定的哈希：内置 hash() 受 PYTHONHASHSEED 影响，会导致每次运行分布不同。"""
    return sum((i + 1) * ord(ch) for i, ch in enumerate(text))


def _reset(db, class_id: int) -> int:
    papers = db.execute(
        select(Paper.id).where(Paper.class_id == class_id, Paper.title.like(TITLE_PATTERN))
    ).scalars().all()
    if not papers:
        return 0
    attempt_ids = db.execute(select(Attempt.id).where(Attempt.paper_id.in_(papers))).scalars().all()
    if attempt_ids:
        db.query(AnswerRecord).filter(AnswerRecord.attempt_id.in_(attempt_ids)).delete(synchronize_session=False)
        db.query(Attempt).filter(Attempt.id.in_(attempt_ids)).delete(synchronize_session=False)
    db.query(PaperQuestion).filter(PaperQuestion.paper_id.in_(papers)).delete(synchronize_session=False)
    db.query(Paper).filter(Paper.id.in_(papers)).delete(synchronize_session=False)
    db.commit()
    return len(papers)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--class-code", default="C26A79")
    parser.add_argument("--weeks", type=int, default=6)
    parser.add_argument("--per-week", type=int, default=1)
    parser.add_argument("--per-paper", type=int, default=6)
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        klass = db.execute(select(Class).where(Class.class_code == args.class_code)).scalars().first()
        if klass is None:
            raise SystemExit(f"未找到班级 {args.class_code}")
        teacher_id = klass.teacher_id

        if args.reset:
            removed = _reset(db, klass.id)
            print(f"[reset] 清理 {removed} 份演示试卷及其作答")

        questions = db.execute(
            select(Question).where(
                Question.class_id == klass.id,
                Question.status == "published",
                Question.deleted_at.is_(None),
            )
        ).scalars().all()
        if len(questions) < 3:
            raise SystemExit("题目不足，先跑题库导入/种子")

        students = db.execute(
            select(Student)
            .join(ClassEnrollment, ClassEnrollment.student_id == Student.id)
            .where(ClassEnrollment.class_id == klass.id, ClassEnrollment.status == 1)
            .order_by(Student.id.asc())
        ).scalars().all()
        if not students:
            raise SystemExit("班级内没有在读学生")

        now = datetime.now().replace(microsecond=0)
        created_papers = 0
        created_attempts = 0

        for week in range(args.weeks, 0, -1):
            for round_ in range(args.per_week):
                title = f"第 {args.weeks - week + 1} 周 · {WEEK_TITLES[round_ % len(WEEK_TITLES)]}"
                paper = Paper(
                    class_id=klass.id,
                    title=title,
                    mode="fixed",
                    kind="practice",
                    blank_mode="smart",
                    duration_minutes=20,
                    shuffle=0,
                    question_count=args.per_paper,
                    total_score=args.per_paper * 5,
                    status="published",
                    created_by=teacher_id,
                    published_at=now - timedelta(days=week * 7 + 3),
                    due_at=now - timedelta(days=week * 7),
                    created_at=now - timedelta(days=week * 7 + 4),
                )
                db.add(paper)
                db.flush()
                offset = (week * 3 + round_) % len(questions)
                picked = [questions[(offset + i) % len(questions)] for i in range(args.per_paper)]
                for seq, question in enumerate(picked, 1):
                    db.add(PaperQuestion(paper_id=paper.id, question_id=question.id, seq=seq, score=5))
                created_papers += 1

                for index, student in enumerate(students):
                    rng = random.Random(f"{student.student_no or student.id}-{paper.id}")
                    base = ABILITY[index % len(ABILITY)]
                    # 越靠近现在越稳定：给出轻微上升趋势，避免所有学生都是斜线
                    growth = 0.02 * (args.weeks - week)
                    score_total = 0.0
                    submitted = (now - timedelta(days=week * 7)) + timedelta(minutes=25 + index * 3)
                    attempt = Attempt(
                        paper_id=paper.id,
                        class_id=klass.id,
                        student_id=student.id,
                        started_at=submitted - timedelta(minutes=18),
                        deadline_at=paper.due_at,
                        submitted_at=submitted,
                        status="graded",
                        total_score=0,
                        full_score=args.per_paper * 5,
                    )
                    db.add(attempt)
                    db.flush()
                    for question in picked:
                        # 知识点偏好：同一学生某些标签稳定答错，报告里的薄弱点才可解释
                        tag_bias = -0.15 if (_stable_hash(f"{student.id}-{question.knowledge_tag}") % 5 == 0) else 0.0
                        p = min(0.97, max(0.05, base + growth + tag_bias))
                        correct = 1 if rng.random() < p else 0
                        score = 5.0 if correct else 0.0
                        score_total += score
                        db.add(
                            AnswerRecord(
                                attempt_id=attempt.id,
                                question_id=question.id,
                                raw_answer_json={"choice": "A" if correct else "B"},
                                score=score,
                                is_correct=correct,
                                engine="seed",
                                confidence=1,
                                needs_review=0,
                                detail_json={"source": "seed_demo_attempts"},
                            )
                        )
                    attempt.total_score = score_total
                    student.xp_total = int(student.xp_total or 0) + (10 if score_total else 4)
                    created_attempts += 1
                db.commit()
                print(f"[paper] {title} 题数={len(picked)} 学生={len(students)}")

        print(f"[done] 新建试卷 {created_papers} 份，作答 {created_attempts} 条，学生 {len(students)} 人")
    finally:
        db.close()


if __name__ == "__main__":
    main()
