"""AI家庭教师 — 学生设置服务（原生sqlite3）"""
from db import get_db, dict_from_row


def get_student_settings(student_id):
    """获取学生设置，不存在则创建默认"""
    db = get_db()
    row = db.execute(
        "SELECT * FROM student_settings WHERE student_id=?",
        (student_id,)
    ).fetchone()
    if row:
        return dict_from_row(row)

    # 创建默认设置
    db.execute(
        "INSERT INTO student_settings (student_id, current_lesson, difficulty_pref, semester) "
        "VALUES (?, 1, 3, '3下')",
        (student_id,)
    )
    db.commit()
    row = db.execute(
        "SELECT * FROM student_settings WHERE student_id=?",
        (student_id,)
    ).fetchone()
    return dict_from_row(row)


def update_student_settings(student_id, **kwargs):
    """更新学生设置
    支持字段: current_lesson, difficulty_pref, semester
    """
    db = get_db()
    allowed = {'current_lesson', 'difficulty_pref', 'semester'}
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates:
        return get_student_settings(student_id)

    set_parts = []
    values = []
    for key, val in updates.items():
        set_parts.append(f"{key}=?")
        values.append(val)

    set_parts.append("updated_at=datetime('now')")
    values.append(student_id)

    db.execute(
        f"UPDATE student_settings SET {', '.join(set_parts)} WHERE student_id=?",
        values
    )
    db.commit()
    return get_student_settings(student_id)
