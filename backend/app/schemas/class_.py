"""班级相关请求模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, field_validator

from app.config import get_settings
from app.utils.validators import validate_text_field


class ClassCreateRequest(BaseModel):
    class_name: str
    course_name: str

    @field_validator("class_name")
    @classmethod
    def _class_name(cls, value: str) -> str:
        return validate_text_field(value, "班级名称", get_settings().text_field_max_len)

    @field_validator("course_name")
    @classmethod
    def _course_name(cls, value: str) -> str:
        return validate_text_field(value, "课程名称", get_settings().text_field_max_len)


class StudentStatusRequest(BaseModel):
    status: Literal[0, 1]


class EnrollmentCreateRequest(BaseModel):
    invite_code: str
    roster_no: str | None = None

    @field_validator("invite_code")
    @classmethod
    def _invite(cls, value: str) -> str:
        code = (value or "").strip().upper()
        if len(code) != 6 or not code.isalnum():
            raise ValueError("邀请码必须为 6 位大写字母或数字")
        return code

    @field_validator("roster_no")
    @classmethod
    def _roster(cls, value: str | None) -> str | None:
        text = (value or "").strip()
        if len(text) > 32:
            raise ValueError("班内序号不能超过 32 个字符")
        return text or None


class QrEnrollRequest(BaseModel):
    token: str
    confirm: bool = False

    @field_validator("token")
    @classmethod
    def _token(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("二维码令牌不能为空")
        return text
