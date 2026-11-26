"""M-A 二维码 SVG 生成：纯 Python qrcode，失败降级 null，不落库/不写内容日志。"""

from __future__ import annotations

from loguru import logger


def render_svg(content: str) -> str | None:
    if not (content or "").strip():
        return None
    try:
        import qrcode
        from qrcode.image.svg import SvgPathImage

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(content)
        qr.make(fit=True)
        image = qr.make_image(image_factory=SvgPathImage)
        raw = image.to_string()
        return raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
    except Exception as exc:  # noqa: BLE001 - 二维码失败不能阻断令牌签发
        logger.warning("qr svg render failed error={}", type(exc).__name__)
        return None
