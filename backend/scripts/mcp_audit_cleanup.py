"""M0 审计保留期清理：默认 dry-run，180 天，批量 5000。"""

from __future__ import annotations

import argparse
from datetime import timedelta

from app.config import get_settings
from app.database import SessionLocal
from app.models.ai_tool_call_log import AiToolCallLog
from app.utils.time import now_naive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--days", type=int, default=None)
    parser.add_argument("--batch", type=int, default=5000)
    args = parser.parse_args()
    days = args.days if args.days is not None else get_settings().mcp_audit_retention_days
    cutoff = now_naive() - timedelta(days=days)
    total = 0
    with SessionLocal() as db:
        query = db.query(AiToolCallLog).filter(AiToolCallLog.created_at < cutoff)
        total = query.count()
        if not args.dry_run:
            deleted = 0
            while True:
                ids = [row[0] for row in query.with_entities(AiToolCallLog.id).limit(args.batch).all()]
                if not ids:
                    break
                db.query(AiToolCallLog).filter(AiToolCallLog.id.in_(ids)).delete(
                    synchronize_session=False
                )
                db.commit()
                deleted += len(ids)
            print(f"deleted={deleted}")
            return
    print(f"dry_run=1 cutoff={cutoff.isoformat(sep=' ')} would_delete={total}")


if __name__ == "__main__":
    main()
