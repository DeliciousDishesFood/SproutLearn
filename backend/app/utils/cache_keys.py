"""Redis Key 统一工厂：业务代码禁止手拼 Key（第 6 章）。"""

SESSION = "session:{jti}"
JWT_BLACKLIST = "jwt:blacklist:{jti}"
LOGIN_FAIL = "login:fail:{account}"
RATE_LOGIN_IP = "rate:login:{ip}"
RATE_JOIN_IP = "rate:join:{ip}"
RATE_INVITE_RESET = "rate:invite:reset:{class_id}"
RATE_UPLOAD = "rate:upload:{teacher_id}"
RATE_CLASS_CREATE = "rate:class_create:{teacher_id}"
MCP_RATE = "mcp:rate:{key_id}"
MCP_DAILY = "mcp:daily:{key_id}"
ASSISTANT_DAILY = "ai:assistant:daily:{role}:{subject_id}:{date}"
ASSISTANT_COOLDOWN = "ai:assistant:cooldown:{role}:{subject_id}"
REPORT_HOUR = "ai:report:hour:{subject_id}:{hour}"
QQ_GATEWAY_STATUS = "qq:gateway:status"
MCP_PUBLIC_TOOLS = "rate:mcp:public:{ip}"
QQ_BIND_CODE = "qq:bind:code:{code}"
QQ_BIND_STUDENT = "qq:bind:student:{student_id}"
QQ_BIND_ATTEMPT = "qq:bind:attempt:{openid}"
QQ_GROUP_BIND = "qq:group:bind:{code}"
PARSE_LOCK = "lock:parse:{doc_id}"
QUESTION_IMPORT = "question:import:{token}"
QUOTE_RANDOM = "quote:random:{type}"
EXPLAIN = "explain:{question_id}:{updated_at}"
BOT_CHAT = "bot:chat:{openid}"
ASK_SPROUT_COOLDOWN = "ask:sprout:cooldown:{student_id}"
ASK_SPROUT_DAILY = "ask:sprout:daily:{student_id}:{date}"
AI_IMPORT_DAILY = "rate:ai_import:{teacher_id}:{date}"
AI_IMPORT_MINUTE = "rate:ai_import:minute:{teacher_id}:{minute}"
PASSWORD_CHANGE_FAIL = "password:change:fail:{role}:{user_id}"
PASSWORD_RESET_STUDENT = "password:reset:student:{student_id}:{hour}"
PASSWORD_RESET_TEACHER = "password:reset:teacher:{teacher_id}:{day}"
CAPTCHA = "captcha:{captcha_id}"
EMAIL_CODE = "email:code:{purpose}:{email_hash}"
EMAIL_COOLDOWN = "email:cooldown:{purpose}:{email_hash}"
EMAIL_QUOTA = "email:quota:{email_hash}"
ENROLL_QR = "enroll:qr:{token_hash}"
QQ_ACTIVE_CLASS = "qq:active_class:{openid}"
RATE_CAPTCHA_IP = "rate:captcha:ip:{ip}"
RATE_EMAIL_CODE_IP = "rate:emailcode:ip:{ip}"
RATE_ENROLL_STUDENT = "rate:enroll:{student_id}"
RATE_ACTIVATE_STUDENT = "rate:activate:{student_id}"
RATE_ENROLL_TOKEN_TEACHER = "rate:enroll_token:{teacher_id}"


def session_key(jti: str) -> str:
    return SESSION.format(jti=jti)


def jwt_blacklist_key(jti: str) -> str:
    return JWT_BLACKLIST.format(jti=jti)


def login_fail_key(account: str) -> str:
    return LOGIN_FAIL.format(account=account.lower())


def rate_login_key(ip: str) -> str:
    return RATE_LOGIN_IP.format(ip=ip)


def rate_join_key(ip: str) -> str:
    return RATE_JOIN_IP.format(ip=ip)


def rate_invite_reset_key(class_id: int) -> str:
    return RATE_INVITE_RESET.format(class_id=class_id)


def rate_upload_key(teacher_id: int) -> str:
    return RATE_UPLOAD.format(teacher_id=teacher_id)


def rate_class_create_key(teacher_id: int) -> str:
    return RATE_CLASS_CREATE.format(teacher_id=teacher_id)


def mcp_rate_key(key_id: int) -> str:
    return MCP_RATE.format(key_id=key_id)


def mcp_daily_key(key_id: int) -> str:
    return MCP_DAILY.format(key_id=key_id)


def qq_bind_code_key(code: str) -> str:
    return QQ_BIND_CODE.format(code=code)


def qq_bind_student_key(student_id: int) -> str:
    return QQ_BIND_STUDENT.format(student_id=student_id)


def qq_bind_attempt_key(openid: str) -> str:
    return QQ_BIND_ATTEMPT.format(openid=openid)


def qq_group_bind_key(code: str) -> str:
    return QQ_GROUP_BIND.format(code=code)


def parse_lock_key(doc_id: int) -> str:
    return PARSE_LOCK.format(doc_id=doc_id)


def question_import_key(token: str) -> str:
    return QUESTION_IMPORT.format(token=token)


def quote_key(quote_type: str) -> str:
    return QUOTE_RANDOM.format(type=quote_type)


def explain_key(question_id: int, updated_at: str) -> str:
    return EXPLAIN.format(question_id=question_id, updated_at=updated_at)


def bot_chat_key(openid: str) -> str:
    return BOT_CHAT.format(openid=openid)



def ask_sprout_cooldown_key(student_id: int) -> str:
    return ASK_SPROUT_COOLDOWN.format(student_id=student_id)


def ask_sprout_daily_key(student_id: int, day: str) -> str:
    return ASK_SPROUT_DAILY.format(student_id=student_id, date=day)


def ai_import_daily_key(teacher_id: int, day: str) -> str:
    return AI_IMPORT_DAILY.format(teacher_id=teacher_id, date=day)


def ai_import_minute_key(teacher_id: int, minute: str) -> str:
    return AI_IMPORT_MINUTE.format(teacher_id=teacher_id, minute=minute)


def password_change_fail_key(role: str, user_id: int) -> str:
    return PASSWORD_CHANGE_FAIL.format(role=role, user_id=user_id)


def password_reset_student_key(student_id: int, hour: str) -> str:
    return PASSWORD_RESET_STUDENT.format(student_id=student_id, hour=hour)


def password_reset_teacher_key(teacher_id: int, day: str) -> str:
    return PASSWORD_RESET_TEACHER.format(teacher_id=teacher_id, day=day)


def captcha_key(captcha_id: str) -> str:
    return CAPTCHA.format(captcha_id=captcha_id)


def email_code_key(purpose: str, email_hash: str) -> str:
    return EMAIL_CODE.format(purpose=purpose, email_hash=email_hash)


def email_cooldown_key(purpose: str, email_hash: str) -> str:
    return EMAIL_COOLDOWN.format(purpose=purpose, email_hash=email_hash)


def email_quota_key(email_hash: str) -> str:
    return EMAIL_QUOTA.format(email_hash=email_hash)


def enroll_qr_key(token_hash: str) -> str:
    return ENROLL_QR.format(token_hash=token_hash)


def qq_active_class_key(openid: str) -> str:
    return QQ_ACTIVE_CLASS.format(openid=openid)


def rate_captcha_ip_key(ip: str) -> str:
    return RATE_CAPTCHA_IP.format(ip=ip)


def rate_email_code_ip_key(ip: str) -> str:
    return RATE_EMAIL_CODE_IP.format(ip=ip)


def rate_enroll_student_key(student_id: int) -> str:
    return RATE_ENROLL_STUDENT.format(student_id=student_id)


def rate_activate_student_key(student_id: int) -> str:
    return RATE_ACTIVATE_STUDENT.format(student_id=student_id)


def rate_enroll_token_teacher_key(teacher_id: int) -> str:
    return RATE_ENROLL_TOKEN_TEACHER.format(teacher_id=teacher_id)


def assistant_daily_key(role: str, subject_id: int, date: str) -> str:
    return ASSISTANT_DAILY.format(role=role, subject_id=subject_id, date=date)


def assistant_cooldown_key(role: str, subject_id: int) -> str:
    return ASSISTANT_COOLDOWN.format(role=role, subject_id=subject_id)


def report_hour_key(subject_id: int, hour: str) -> str:
    return REPORT_HOUR.format(subject_id=subject_id, hour=hour)


def mcp_public_tools_key(ip: str) -> str:
    return MCP_PUBLIC_TOOLS.format(ip=ip)
