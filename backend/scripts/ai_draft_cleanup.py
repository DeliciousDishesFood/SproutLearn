"""M2 草稿过期清理：默认 dry-run。"""

from __future__ import annotations

import argparse
from datetime import timedelta

from app.database import SessionLocal
from app.models.ai_action_draft import AiActionDraft
from app.utils.time import now_naive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--batch", type=int, default=5000)
    args = parser.parse_args()
    with SessionLocal() as db:
        now = now_naive()
        expired_q = db.query(AiActionDraft).filter(
            AiActionDraft.status == "pending",
            AiActionDraft.expires_at < now,
        )
        stale_q = db.query(AiActionDraft).filter(
            AiActionDraft.status == "confirming",
            AiActionDraft.decided_at < now - timedelta(minutes=5),
        )
        if args.dry_run:
            print(f"dry_run=1 would_expire={expired_q.count()} would_fail_stale={stale_q.count()}")
            return
        expired = expired_q.update(
            {"status": "expired", "decided_at": now}, synchronize_session=False
        )
        stale = stale_q.update(
            {
                "status": "failed",
                "error_message": "确认超时（进程中断）",
                "decided_at": now,
            },
            synchronize_session=False,
        )
        db.commit()
        print(f"expired={expired} failed_stale={stale}")


if __name__ == "__main__":
    main()
