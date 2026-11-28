"""学情报告 PDF 接口。"""

from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.deps import CurrentUser, get_current_user, get_db
from app.exceptions import AppException, ErrorCode
from app.middleware import rate_limit
from app.services import report_pdf
from app.utils import cache_keys

router = APIRouter(prefix="/me", tags=["report"])


def _parse(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AppException(ErrorCode.VALIDATION_ERROR, "日期格式必须为 YYYY-MM-DD") from exc


@router.get("/report")
async def my_report(
    from_: str = Query(alias="from"),
    to: str = Query(),
    class_id: int | None = Query(default=None, ge=1),
    student_id: int | None = Query(default=None, ge=1),
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from_d, to_d = _parse(from_), _parse(to)
    if from_d > to_d:
        raise AppException(ErrorCode.VALIDATION_ERROR, "开始日期不能晚于结束日期")
    if (to_d - from_d).days > 180:
        raise AppException(ErrorCode.VALIDATION_ERROR, "时间跨度不能超过 180 天")
    hour = datetime.now().strftime("%Y%m%d%H")
    if not rate_limit.hit(cache_keys.report_hour_key(current.user_id, hour), "5/3600"):
        raise AppException(ErrorCode.RATE_LIMITED, "报告生成过于频繁，请稍后再试")
    try:
        pdf, filename = await run_in_threadpool(
            report_pdf.build_report_pdf,
            db,
            current=current,
            student_id=student_id,
            class_id=class_id,
            from_d=from_d,
            to_d=to_d,
        )
    except PermissionError as exc:
        raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该范围") from exc
    except ValueError as exc:
        raise AppException(ErrorCode.VALIDATION_ERROR, str(exc)) from exc
    except LookupError as exc:
        raise AppException(ErrorCode.NOT_FOUND, "学生不存在") from exc
    from urllib.parse import quote

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "no-store",
        },
    )
