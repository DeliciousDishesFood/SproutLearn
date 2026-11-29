"""M2 草稿过期清理：默认 dry-run。"""

from __future__ import annotations

import argparse

from app.database import SessionLocal
from app.models.ai_action_draft import AiActionDraft
from app.utils.time import now_naive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--batch", type=int, default=5000)
    args = parser.parse_args()
    with SessionLocal() as db:
        query = db.query(AiActionDraft).filter(
            AiActionDraft.status == "pending",
            AiActionDraft.expires_at < now_naive(),
        )
        total = query.count()
        if args.dry_run:
            print(f"dry_run=1 would_expire={total}")
            return
        changed = 0
        while True:
            rows = query.limit(args.batch).all()
            if not rows:
                break
            for row in rows:
                row.status = "expired"
                row.decided_at = now_naive()
            db.commit()
            changed += len(rows)
        print(f"expired={changed}")


if __name__ == "__main__":
    main()
