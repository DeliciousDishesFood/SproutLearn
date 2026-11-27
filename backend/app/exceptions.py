"""统一业务异常与错误码枚举（错误码唯一清单，禁止临时新增）。"""

from enum import IntEnum
from typing import Any


class ErrorCode(IntEnum):
    """第 4.2 章错误码；所有业务异常必须使用这里登记的值。"""

    OK = 0
    VALIDATION_ERROR = 40001
    CAPTCHA_INVALID = 40002
    EMAIL_CODE_INVALID = 40003
    DUE_AT_INVALID = 40004
    UNAUTHORIZED = 40101
    SESSION_EXPIRED = 40102
    BAD_CREDENTIALS = 40103
    ROLE_FORBIDDEN = 40301
    CLASS_FORBIDDEN = 40302
    PASSWORD_CHANGE_REQUIRED = 40303
    ACCOUNT_DISABLED = 40304
    CLASS_ARCHIVED = 40305
    EMAIL_BIND_REQUIRED = 40306
    NOT_FOUND = 40401
    STUDENT_NO_EXISTS = 40901
    INVITE_INVALID = 40902
    QQ_ALREADY_BOUND = 40903
    ACCOUNT_EXISTS = 40904
    BIND_CODE_INVALID = 40905
    DOC_DUPLICATE = 40906
    CLASS_LIMIT = 40907
    QUESTION_BANK_EMPTY = 40908
    PAPER_PUBLISHED_FORBIDDEN = 40909
    ATTEMPT_SUBMITTED = 40910
    PAPER_STATE_CONFLICT = 40911
    QUESTION_BANK_NOT_EMPTY = 40912
    QUESTION_BANK_NAME_EXISTS = 40913
    EMAIL_EXISTS = 40914
    ENROLLMENT_EXISTS = 40915
    ENROLLMENT_INVALID = 40916
    QR_TOKEN_INVALID = 40917
    MCP_KEY_MISSING = 43001
    MCP_KEY_INVALID = 43002
    MCP_KEY_SUBJECT_DISABLED = 43003
    MCP_TOOL_NOT_FOUND = 43004
    MCP_PARAMS_INVALID = 43005
    MCP_SUBJECT_PARAM_FORBIDDEN = 43006
    MCP_RATE_LIMITED = 43007
    MCP_DEPENDENCY_UNAVAILABLE = 43008
    MCP_INTERNAL_ERROR = 43009
    MCP_TOOL_TIMEOUT = 43010
    FILE_TOO_LARGE = 41301
    IMPORT_TOO_LARGE = 41302
    UNSUPPORTED_FORMAT = 41501
    NO_TEXT_LAYER = 42201
    PARSE_FAILED = 42202
    IMPORT_FORMAT_ERROR = 42203
    RATE_LIMITED = 42901
    EMAIL_CODE_COOLDOWN = 42902
    EMAIL_CODE_QUOTA = 42903
    INTERNAL_ERROR = 50001
    DEPENDENCY_UNAVAILABLE = 50301
    EMAIL_SEND_FAILED = 50302


# 错误码 → 默认 HTTP 状态码；异常构造未显式传 http_status 时使用
DEFAULT_HTTP_STATUS: dict[int, int] = {
    ErrorCode.OK: 200,
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.CAPTCHA_INVALID: 400,
    ErrorCode.EMAIL_CODE_INVALID: 400,
    ErrorCode.DUE_AT_INVALID: 400,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.SESSION_EXPIRED: 401,
    ErrorCode.BAD_CREDENTIALS: 401,
    ErrorCode.ROLE_FORBIDDEN: 403,
    ErrorCode.CLASS_FORBIDDEN: 403,
    ErrorCode.PASSWORD_CHANGE_REQUIRED: 403,
    ErrorCode.ACCOUNT_DISABLED: 403,
    ErrorCode.CLASS_ARCHIVED: 403,
    ErrorCode.EMAIL_BIND_REQUIRED: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.STUDENT_NO_EXISTS: 409,
    ErrorCode.INVITE_INVALID: 409,
    ErrorCode.QQ_ALREADY_BOUND: 409,
    ErrorCode.ACCOUNT_EXISTS: 409,
    ErrorCode.BIND_CODE_INVALID: 409,
    ErrorCode.DOC_DUPLICATE: 409,
    ErrorCode.CLASS_LIMIT: 409,
    ErrorCode.QUESTION_BANK_EMPTY: 409,
    ErrorCode.PAPER_PUBLISHED_FORBIDDEN: 409,
    ErrorCode.ATTEMPT_SUBMITTED: 409,
    ErrorCode.PAPER_STATE_CONFLICT: 409,
    ErrorCode.QUESTION_BANK_NOT_EMPTY: 409,
    ErrorCode.QUESTION_BANK_NAME_EXISTS: 409,
    ErrorCode.EMAIL_EXISTS: 409,
    ErrorCode.ENROLLMENT_EXISTS: 409,
    ErrorCode.ENROLLMENT_INVALID: 409,
    ErrorCode.QR_TOKEN_INVALID: 409,
    ErrorCode.MCP_KEY_MISSING: 401,
    ErrorCode.MCP_KEY_INVALID: 401,
    ErrorCode.MCP_KEY_SUBJECT_DISABLED: 403,
    ErrorCode.MCP_TOOL_NOT_FOUND: 404,
    ErrorCode.MCP_PARAMS_INVALID: 422,
    ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN: 403,
    ErrorCode.MCP_RATE_LIMITED: 429,
    ErrorCode.MCP_DEPENDENCY_UNAVAILABLE: 503,
    ErrorCode.MCP_INTERNAL_ERROR: 500,
    ErrorCode.MCP_TOOL_TIMEOUT: 504,
    ErrorCode.FILE_TOO_LARGE: 413,
    ErrorCode.IMPORT_TOO_LARGE: 413,
    ErrorCode.UNSUPPORTED_FORMAT: 415,
    ErrorCode.NO_TEXT_LAYER: 422,
    ErrorCode.PARSE_FAILED: 422,
    ErrorCode.IMPORT_FORMAT_ERROR: 422,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.EMAIL_CODE_COOLDOWN: 429,
    ErrorCode.EMAIL_CODE_QUOTA: 429,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.DEPENDENCY_UNAVAILABLE: 503,
    ErrorCode.EMAIL_SEND_FAILED: 503,
}


class AppException(Exception):
    """业务异常：路由层只抛出该异常，由全局处理器统一转统一响应体。"""

    def __init__(
        self,
        code: int | ErrorCode,
        message: str,
        http_status: int | None = None,
        data: Any = None,
    ) -> None:
        self.code = int(code)
        self.message = message
        self.http_status = http_status or DEFAULT_HTTP_STATUS.get(self.code, 400)
        self.data = data
        super().__init__(message)

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


class AppExceptionFactory:
    """按错误码快速构造异常，避免业务层散落 HTTP 状态码。"""

    @staticmethod
    def validation(message: str = "参数校验失败", data: Any = None) -> AppException:
        return AppException(ErrorCode.VALIDATION_ERROR, message, data=data)

    @staticmethod
    def unauthorized(message: str = "未登录") -> AppException:
        return AppException(ErrorCode.UNAUTHORIZED, message)

    @staticmethod
    def session_expired(message: str = "登录已过期") -> AppException:
        return AppException(ErrorCode.SESSION_EXPIRED, message)

    @staticmethod
    def bad_credentials(message: str = "账号或密码错误") -> AppException:
        return AppException(ErrorCode.BAD_CREDENTIALS, message)

    @staticmethod
    def role_forbidden(message: str = "角色无权限") -> AppException:
        return AppException(ErrorCode.ROLE_FORBIDDEN, message)

    @staticmethod
    def class_forbidden(message: str = "无权访问该班级资源") -> AppException:
        return AppException(ErrorCode.CLASS_FORBIDDEN, message)

    @staticmethod
    def not_found(message: str = "资源不存在") -> AppException:
        return AppException(ErrorCode.NOT_FOUND, message)

    @staticmethod
    def rate_limited(message: str = "请求过于频繁，请稍后再试") -> AppException:
        return AppException(ErrorCode.RATE_LIMITED, message)

    @staticmethod
    def dependency_unavailable(message: str = "依赖服务不可用") -> AppException:
        return AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, message)
