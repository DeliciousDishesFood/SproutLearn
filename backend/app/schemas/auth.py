"""M-A 认证请求模型：注册、登录、邮箱验证码、绑定/换绑、重置/改密。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

from app.utils.validators import (
    validate_account,
    validate_email,
    validate_name,
    validate_password,
    validate_phone,
    validate_student_no,
)

EmailPurpose = Literal[
    "register_student",
    "register_teacher",
    "reset_password",
    "bind_legacy",
    "rebind_email",
    "change_password",
    "export_data",
]


def _email(value: str | None) -> str:
    text = (value or "").strip().lower()
    if len(text) > 254:
        raise ValueError("邮箱长度不能超过 254 个字符")
    result = validate_email(text)
    if result is None:
        raise ValueError("邮箱不能为空")
    return result


class TeacherRegisterRequest(BaseModel):
    email: str | None = None
    account: str | None = None
    name: str
    password: str
    captcha_id: str | None = None
    captcha_code: str | None = None
    email_code: str | None = None
    phone: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return validate_name(value)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)

    @field_validator("account")
    @classmethod
    def _account(cls, value: str | None) -> str | None:
        return validate_account(value) if value else None

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        return _email(value) if value else None

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return validate_phone(value)

    @model_validator(mode="after")
    def _choose_identifier(self) -> "TeacherRegisterRequest":
        if not self.email and not self.account:
            raise ValueError("邮箱或账号至少填写一个")
        return self


class StudentRegisterRequest(BaseModel):
    email: str
    password: str
    name: str
    captcha_id: str
    captcha_code: str
    email_code: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _email(value)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return validate_name(value)


class CaptchaIssueResponse(BaseModel):
    captcha_id: str
    svg: str
    expires_in: int


class EmailCodeRequest(BaseModel):
    email: str
    purpose: EmailPurpose
    captcha_id: str
    captcha_code: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _email(value)


class LoginRequest(BaseModel):
    role: Literal["teacher", "student"]
    email: str | None = None
    account: str | None = None
    class_code: str | None = None
    student_no: str | None = None
    password: str
    captcha_id: str | None = None
    captcha_code: str | None = None

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        return _email(value) if value else None

    @model_validator(mode="after")
    def _check_role_fields(self) -> "LoginRequest":
        if self.role == "teacher":
            if not self.email and not self.account:
                raise ValueError("教师登录必须填写邮箱或账号")
            if self.account:
                self.account = validate_account(self.account)
        else:
            if not self.email and (not self.class_code or not self.student_no):
                raise ValueError("学生登录必须填写邮箱，或班级编号与学号")
            if self.class_code:
                self.class_code = self.class_code.strip().upper()
                if len(self.class_code) != 6 or not self.class_code.isalnum():
                    raise ValueError("班级编号必须为 6 位字母或数字")
                if self.student_no:
                    self.student_no = validate_student_no(self.student_no)
        return self


class StudentJoinRequest(BaseModel):
    invite_code: str
    student_no: str
    name: str
    password: str

    @field_validator("invite_code")
    @classmethod
    def _invite_code(cls, value: str) -> str:
        code = (value or "").strip().upper()
        if len(code) != 6 or not code.isalnum():
            raise ValueError("邀请码必须为 6 位大写字母或数字")
        return code

    @field_validator("student_no")
    @classmethod
    def _student_no(cls, value: str) -> str:
        return validate_student_no(value)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return validate_name(value)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str
    email_code: str | None = None

    @field_validator("current_password", "new_password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)


class PasswordResetRequest(BaseModel):
    email: str
    new_password: str
    captcha_id: str
    captcha_code: str
    email_code: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _email(value)

    @field_validator("new_password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)


class EmailBindRequest(BaseModel):
    email: str
    password: str
    captcha_id: str
    captcha_code: str
    email_code: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _email(value)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)


class EmailRebindRequest(BaseModel):
    new_email: str
    password: str
    captcha_id: str
    captcha_code: str
    email_code: str

    @field_validator("new_email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _email(value)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        return validate_password(value)
