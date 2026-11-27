"""MCP Key 管理 CLI（dev/staging；生产需 --allow-prod）。"""

from __future__ import annotations

import argparse

from app.config import get_settings
from app.database import SessionLocal
from app.services import mcp_key_service


def main() -> None:
    parser = argparse.ArgumentParser(prog="mcp_key")
    sub = parser.add_subparsers(dest="cmd", required=True)
    issue = sub.add_parser("issue")
    issue.add_argument("--owner-role", default="teacher")
    issue.add_argument("--owner-id", type=int, required=True)
    issue.add_argument("--scopes", required=True, help="class:95,overview:read")
    issue.add_argument("--name", default="MCP Key")
    issue.add_argument("--expires-days", type=int, default=None)
    issue.add_argument("--allow-prod", action="store_true")
    listing = sub.add_parser("list")
    listing.add_argument("--owner-id", type=int, default=None)
    revoke = sub.add_parser("revoke")
    revoke.add_argument("--key-id", type=int, required=True)
    rotate = sub.add_parser("rotate")
    rotate.add_argument("--key-id", type=int, required=True)
    args = parser.parse_args()

    settings = get_settings()
    if settings.app_env == "production" and not (
        getattr(args, "allow_prod", False)
    ):
        raise SystemExit("production 需显式 --allow-prod")
    if not settings.mcp_key_pepper:
        raise SystemExit("MCP_KEY_PEPPER 未配置")

    with SessionLocal() as db:
        if args.cmd == "issue":
            scopes = [item.strip() for item in args.scopes.split(",") if item.strip()]
            raw, row = mcp_key_service.issue_key(
                db,
                owner_role=args.owner_role,
                owner_id=args.owner_id,
                scopes=scopes,
                name=args.name,
                expires_days=args.expires_days,
            )
            print(f"id={row.id}")
            print(raw)
        elif args.cmd == "list":
            for row in mcp_key_service.list_keys(db, args.owner_id):
                print(
                    f"id={row.id} prefix={row.key_prefix} role={row.owner_role} "
                    f"owner={row.owner_id} status={row.status} expires={row.expires_at} "
                    f"scopes={row.scopes}"
                )
        elif args.cmd == "revoke":
            print("revoked" if mcp_key_service.revoke_key(db, args.key_id) else "not_found")
        elif args.cmd == "rotate":
            raw, row = mcp_key_service.rotate_key(db, args.key_id)
            print(f"id={row.id}")
            print(raw)


if __name__ == "__main__":
    main()
