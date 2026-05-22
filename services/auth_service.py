"""AI家庭教师 — 认证与PIN管理服务（原生sqlite3）"""
from datetime import datetime, timedelta
from flask import current_app
from werkzeug.security import check_password_hash
from db import get_db, dict_from_row


def verify_parent_pin(family_id, pin):
    """验证家长PIN码"""
    db = get_db()
    row = db.execute("SELECT * FROM families WHERE id=?", (family_id,)).fetchone()
    if not row:
        return False
    family = dict_from_row(row)
    # Check if locked
    if family.get('pin_locked_until'):
        locked_until = datetime.fromisoformat(family['pin_locked_until'])
        if datetime.utcnow() < locked_until:
            return False
    if check_password_hash(family['pin_hash'], pin):
        return True
    return False


def verify_student_pin(student_id, pin):
    """验证学生PIN码"""
    db = get_db()
    row = db.execute(
        "SELECT * FROM students WHERE id=? AND is_active=1",
        (student_id,)
    ).fetchone()
    if not row:
        return False
    student = dict_from_row(row)
    return student['pin'] == pin


def check_pin_locked(family_id):
    """检查家庭PIN是否被锁定"""
    db = get_db()
    row = db.execute("SELECT pin_locked_until FROM families WHERE id=?", (family_id,)).fetchone()
    if not row:
        return False
    locked_until = row['pin_locked_until']
    if not locked_until:
        return False
    return datetime.utcnow() < datetime.fromisoformat(locked_until)


def increment_pin_attempts(family_id):
    """增加PIN尝试次数，返回剩余尝试次数。
    达到上限时锁定账号指定分钟数（来自app.config）。"""
    db = get_db()
    row = db.execute("SELECT * FROM families WHERE id=?", (family_id,)).fetchone()
    if not row:
        return 0

    family = dict_from_row(row)
    attempts = (family.get('pin_attempts') or 0) + 1
    db.execute("UPDATE families SET pin_attempts=? WHERE id=?", (attempts, family_id))
    db.commit()

    max_attempts = current_app.config.get('PIN_MAX_ATTEMPTS', 5)
    remaining = max_attempts - attempts

    if remaining <= 0:
        lock_minutes = current_app.config.get('PIN_LOCK_MINUTES', 15)
        locked_until = (datetime.utcnow() + timedelta(minutes=lock_minutes)).isoformat()
        db.execute("UPDATE families SET pin_locked_until=? WHERE id=?", (locked_until, family_id))
        db.commit()

    return max(remaining, 0)


def reset_pin_attempts(family_id):
    """重置PIN尝试次数和解锁"""
    db = get_db()
    db.execute(
        "UPDATE families SET pin_attempts=0, pin_locked_until=NULL WHERE id=?",
        (family_id,)
    )
    db.commit()


# ========== 兼容现有路由，以下函数供 routes/auth.py 使用 ==========

def verify_pin(pin):
    """验证家长的PIN（供routes/auth.py使用）
    注：当前系统只有一个家庭账号"""
    db = get_db()
    row = db.execute("SELECT * FROM families LIMIT 1").fetchone()
    if not row:
        return False
    family = dict_from_row(row)
    return verify_parent_pin(family['id'], pin)


def get_student_by_pin(pin):
    """根据学生PIN查找学生（供routes/auth.py使用）"""
    db = get_db()
    row = db.execute(
        "SELECT * FROM students WHERE pin=? AND is_active=1",
        (pin,)
    ).fetchone()
    return dict_from_row(row) if row else None
