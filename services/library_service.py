"""AI家庭教师 v5.0 — 练习库读取服务（只读）"""
from db import get_db, dict_from_row, dicts_from_rows
import json


def get_today_schedule(student_id):
    """获取学生今天的练习计划（含补做）"""
    import datetime as dt
    today = dt.date.today().isoformat()
    db = get_db()

    rows = dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject, 
               pl.question_count, pl.coverage
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.student_id = ?
          AND ps.schedule_date <= ?
          AND ps.status != 'completed'
        ORDER BY ps.schedule_date ASC, ps.id ASC
    """, (student_id, today)).fetchall())

    for r in rows:
        cov = r.get('coverage')
        r['coverage'] = json.loads(cov) if cov and (cov.startswith('{') or cov.startswith('[')) else cov
        r['is_makeup'] = r['schedule_date'] < today
        r['is_today'] = r['schedule_date'] == today
    return rows


def get_schedule_detail(schedule_id):
    """获取单个练习计划的详细内容（题目列表）"""
    db = get_db()
    row = db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject, 
               pl.question_count, pl.coverage
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.id = ?
    """, (schedule_id,)).fetchone()
    if not row:
        return None
    schedule = dict_from_row(row)
    cov = schedule.get('coverage')
    schedule['coverage'] = json.loads(cov) if cov and (cov.startswith('{') or cov.startswith('[')) else cov

    questions = dicts_from_rows(db.execute("""
        SELECT plq.sort_order, qb.*
        FROM practice_library_questions plq
        JOIN question_bank qb ON plq.question_id = qb.id
        WHERE plq.library_id = ?
        ORDER BY plq.sort_order
    """, (schedule['library_id'],)).fetchall())

    # 批量查询课程名称
    lesson_nums = set(q.get('lesson_number') for q in questions if q.get('lesson_number'))
    lesson_names = {}
    if lesson_nums:
        placeholders = ','.join('?' * len(lesson_nums))
        ls_rows = db.execute(
            f"SELECT lesson_number, lesson_title FROM textbook_lessons WHERE lesson_number IN ({placeholders})",
            tuple(lesson_nums)
        ).fetchall()
        for ls in ls_rows:
            lesson_names[ls['lesson_number']] = ls['lesson_title']

    for q in questions:
        q['choices'] = json.loads(q['choices']) if q.get('choices') else None
        # 添加 answer_char_count 用于手写格子数量
        q['answer_char_count'] = len(q.get('answer', '') or '')
        # 添加课程名称
        ln = q.get('lesson_number')
        q['lesson_name'] = lesson_names.get(ln, '') if ln else ''
        # 解析拼音音节（看拼音写词语用）
        if q['question_type'] == 'pinyin_to_word':
            qt = q.get('question_text', '')
            if '：' in qt:
                pinyin_part = qt.split('：', 1)[1]
            else:
                pinyin_part = qt
            q['pinyin_syllables'] = pinyin_part.split()
        elif q['question_type'] == 'write_char':
            qt = q.get('question_text', '')
            if '：' in qt:
                pinyin_part = qt.split('：', 1)[1]
            else:
                pinyin_part = qt
            q['pinyin_syllables'] = pinyin_part.split() if pinyin_part.strip() else []
        elif q['question_type'] == 'sentence_form':
            qt = q.get('question_text', '')
            # 从 question_text 提取关键词（格式：用XX造句）
            import re as _re
            m = _re.search(r'用[「「『『""](.+?)[」』""]造句', qt)
            q['keyword'] = m.group(1) if m else qt.replace('造句', '').replace('用', '').strip()
        else:
            q['pinyin_syllables'] = []

    schedule['questions'] = questions
    return schedule


def get_upcoming_schedule(student_id, limit=7):
    """获取未来7天的练习计划预览"""
    import datetime as dt
    today = dt.date.today().isoformat()
    future = (dt.date.today() + dt.timedelta(days=limit)).isoformat()
    db = get_db()

    return dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject, pl.question_count
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.student_id = ?
          AND ps.schedule_date >= ?
          AND ps.schedule_date <= ?
        ORDER BY ps.schedule_date ASC
    """, (student_id, today, future)).fetchall())


def submit_schedule_answer(schedule_id, question_id, user_answer, is_correct, student_id):
    """记录答题结果到 practice_records，并检查是否全部完成"""
    import datetime as dt
    import random
    db = get_db()

    # 更新 schedule 状态为 in_progress
    db.execute(
        "UPDATE practice_schedule SET status='in_progress', started_at=COALESCE(started_at, datetime('now')) "
        "WHERE id=? AND status='assigned'",
        (schedule_id,)
    )

    # 记录答题
    q = db.execute("SELECT * FROM question_bank WHERE id=?", (question_id,)).fetchone()
    if q:
        db.execute(
            "INSERT INTO practice_records (student_id, schedule_id, question_id, "
            "question_type, question_text, user_answer, correct_answer, is_correct) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (student_id, schedule_id, question_id,
             q['question_type'], q['question_text'],
             user_answer, q['answer'], 1 if is_correct else 0)
        )
        # 更新 question_bank 统计
        db.execute(
            "UPDATE question_bank SET total_attempts=total_attempts+1, "
            "correct_attempts=correct_attempts+?, last_used_at=datetime('now') WHERE id=?",
            (1 if is_correct else 0, question_id)
        )
        # 更新有效难度
        correct_rate = (q['correct_attempts'] + (1 if is_correct else 0)) / (q['total_attempts'] + 1)
        if q['total_attempts'] + 1 >= 3:
            effective = 1.0 + (1.0 - correct_rate) * 4.0
            db.execute(
                "UPDATE question_bank SET difficulty_effective=? WHERE id=?",
                (round(effective, 2), question_id)
            )

    db.commit()

    # 检查是否所有题目都答完
    schedule = db.execute("""
        SELECT pl.question_count FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.id = ?
    """, (schedule_id,)).fetchone()

    if schedule:
        total = schedule['question_count']
        answered = db.execute(
            "SELECT COUNT(DISTINCT question_id) as cnt FROM practice_records "
            "WHERE schedule_id=? AND student_id=?",
            (schedule_id, student_id)
        ).fetchone()['cnt']

        if answered >= total:
            db.execute(
                "UPDATE practice_schedule SET status='completed', completed_at=datetime('now') "
                "WHERE id=?",
                (schedule_id,)
            )
            db.commit()
            return {'done': True, 'answered': answered, 'total': total}

    return {'done': False}


def get_schedule_result(schedule_id, student_id):
    """获取练习结果报告"""
    db = get_db()
    schedule = get_schedule_detail(schedule_id)
    if not schedule or schedule.get('student_id') != student_id:
        return None

    records = dicts_from_rows(db.execute(
        "SELECT * FROM practice_records WHERE schedule_id=? AND student_id=? ORDER BY id",
        (schedule_id, student_id)
    ).fetchall())

    total = len(records)
    correct = sum(1 for r in records if r['is_correct'])
    wrong = [r for r in records if not r['is_correct']]

    return {
        'schedule': schedule,
        'records': records,
        'total': total,
        'correct': correct,
        'wrong': wrong,
        'wrong_count': total - correct,
        'accuracy': round(correct / total * 100, 1) if total > 0 else 0,
    }
