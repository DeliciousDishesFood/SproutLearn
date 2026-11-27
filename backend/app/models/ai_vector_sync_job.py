"""向量同步 job：断点/重试；M0 不引入队列。"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Column, DateTime, Index, Integer, String, text

from app.models.base import Base, bigint_unsigned, pk_bigint


class AiVectorSyncJob(Base):
    __tablename__ = "ai_vector_sync_job"
    __table_args__ = (
        Index("uk_ai_vec_job_doc_ops", "doc_id", "operation", "collection", unique=True),
        Index("idx_ai_vec_job_status", "status", "updated_at"),
        Index("idx_ai_vec_job_class", "class_id", "updated_at"),
        CheckConstraint("operation IN ('index','reindex','delete')", name="chk_ai_vec_job_operation"),
        CheckConstraint(
            "status IN ('pending','running','succeeded','partial','failed','skipped')",
            name="chk_ai_vec_job_status",
        ),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    doc_id = Column(bigint_unsigned(), nullable=False)
    class_id = Column(bigint_unsigned(), nullable=False)
    operation = Column(String(16), nullable=False, default="index", server_default="index")
    collection = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    chunk_total = Column(Integer, nullable=False, default=0, server_default="0")
    chunk_done = Column(Integer, nullable=False, default=0, server_default="0")
    cursor_index = Column(Integer, nullable=True)
    last_error = Column(String(500), nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at = Column(DateTime, nullable=True, server_default=text("CURRENT_TIMESTAMP"))
