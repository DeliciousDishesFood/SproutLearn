"""机器人通知幂等记录（bot_notice）。"""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, text

from app.models.base import Base, bigint_unsigned, pk_bigint


class BotNotice(Base):
    __tablename__ = "bot_notice"
    __table_args__ = (
        UniqueConstraint("paper_id", "kind", name="uk_bot_notice_paper_kind"),
        UniqueConstraint("dedupe_key", name="uk_bot_notice_dedupe_key"),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    class_id = Column(
        bigint_unsigned(), ForeignKey("class.id", ondelete="CASCADE"), nullable=False
    )
    # 试卷通知必填；班级公告无关联试卷，允许为空。
    paper_id = Column(
        bigint_unsigned(), ForeignKey("paper.id", ondelete="CASCADE"), nullable=True
    )
    # 公告类通知的幂等键（班级 + 标题 + 正文摘要）；试卷通知为空。
    dedupe_key = Column(String(64), nullable=True)
    kind = Column(String(32), nullable=False)
    sent_at = Column(DateTime, nullable=True)
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    message_id = Column(String(64), nullable=True)
    reason = Column(String(32), nullable=True)
    error_code = Column(String(32), nullable=True)
    error_message = Column(String(255), nullable=True)
    attempt_count = Column(Integer, nullable=False, default=0, server_default="0")
    last_attempt_at = Column(DateTime, nullable=True, server_default=text("CURRENT_TIMESTAMP"))
