"""M-A 学生-班级入班关系（class_enrollment）。"""

from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import relationship

from app.models.base import Base, TimestampMixin, bigint_unsigned, pk_bigint, tinyint


class ClassEnrollment(Base, TimestampMixin):
    __tablename__ = "class_enrollment"
    __table_args__ = (
        UniqueConstraint("student_id", "class_id", name="uk_enroll_student_class"),
        UniqueConstraint("class_id", "roster_no", name="uk_enroll_class_roster"),
        Index("idx_enroll_student_status", "student_id", "status"),
        Index("idx_enroll_class_status", "class_id", "status"),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    student_id = Column(
        bigint_unsigned(), ForeignKey("student.id", ondelete="CASCADE"), nullable=False
    )
    class_id = Column(
        bigint_unsigned(), ForeignKey("class.id", ondelete="CASCADE"), nullable=False
    )
    roster_no = Column(String(32), nullable=True)
    status = Column(tinyint(), nullable=False, default=1, server_default="1")
    source = Column(String(16), nullable=False, default="migration", server_default="migration")
    joined_at = Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    left_at = Column(DateTime, nullable=True)

    student = relationship("Student", lazy="joined")
    klass = relationship("Class", lazy="joined")
