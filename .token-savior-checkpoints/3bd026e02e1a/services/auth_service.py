"""AI家庭教师 — 认证与PIN管理服务"""
from datetime import datetime, timedelta
from flask import current_app
from werkzeug.security import check_password_hash
from models import db, Family, Student


def verify_parent_pin(family_id, pin):
    """验证家长PIN码"""
    family = Family.query.get(family_id)
    if not family:
        return False
    # Check if locked
    if family.pin_locked_until and datetime.utcnow() < family.pin_locked_until:
        return False
    if check_password_hash(family.pin_hash, pin):
        return True
    return False


def verify_student_pin(student_id, pin):
    """验证学生PIN码"""
    student = Student.query.get(student_id)
    if not student or not student.is_active:
        return False
    return student.pin == pin


def check_pin_locked(family_id):
    """检查家庭PIN是否被锁定"""
    family = Family.query.get(family_id)
    if not family:
        return False
    if not family.pin_locked_until:
        return False
    return datetime.utcnow() < family.pin_locked_until


def increment_pin_attempts(family_id):
    """增加PIN尝试次数，返回剩余尝试次数。
    达到上限时锁定账号指定分钟数（来自app.config）。"""
    family = Family.query.get(family_id)
    if not family:
        return 0

    family.pin_attempts = (family.pin_attempts or 0) + 1
    db.session.commit()

    max_attempts = current_app.config.get('PIN_MAX_ATTEMPTS', 5)
    remaining = max_attempts - family.pin_attempts

    if remaining <= 0:
        lock_minutes = current_app.config.get('PIN_LOCK_MINUTES', 15)
        family.pin_locked_until = datetime.utcnow() + timedelta(minutes=lock_minutes)
        db.session.commit()

    return max(remaining, 0)


def reset_pin_attempts(family_id):
    """重置PIN尝试次数和解锁"""
    family = Family.query.get(family_id)
    if not family:
        return
    family.pin_attempts = 0
    family.pin_locked_until = None
    db.session.commit()


# ========== 兼容现有路由，以下函数供 routes/auth.py 使用 ==========

def verify_pin(pin):
    """验证家长的PIN（供routes/auth.py使用）
    注：当前系统只有一个家庭账号"""
    family = Family.query.first()
    if not family:
        return False
    return verify_parent_pin(family.id, pin)


def get_student_by_pin(pin):
    """根据学生PIN查找学生（供routes/auth.py使用）"""
    return Student.query.filter_by(pin=pin, is_active=True).first()
