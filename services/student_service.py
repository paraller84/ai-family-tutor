"""AI家庭教师 v1.3 — 学生端业务服务（原生sqlite3）

提供学生端 v1.3 新增功能所需的所有数据库查询/写入函数。
"""
import datetime as dt
import json
import base64
import os
from db import get_db, dict_from_row, dicts_from_rows


def get_monthly_checkins(student_id, year, month):
    """获取月度打卡数据

    返回:
        {days: [{day, checked, has_practice}], total, done}
    """
    db = get_db()
    # 计算月初和月末
    start_date = dt.date(year, month, 1)
    if month == 12:
        end_date = dt.date(year + 1, 1, 1) - dt.timedelta(days=1)
    else:
        end_date = dt.date(year, month + 1, 1) - dt.timedelta(days=1)

    month_days = (end_date - start_date).days + 1

    # 查询本月所有打卡日期
    checkin_rows = dicts_from_rows(db.execute(
        "SELECT checkin_date FROM daily_checkins "
        "WHERE student_id=? AND checkin_date>=? AND checkin_date<=?",
        (student_id, start_date.isoformat(), end_date.isoformat())
    ).fetchall())
    checkin_dates = set(r['checkin_date'] for r in checkin_rows)

    # 查询本月有练习记录的日期
    practice_rows = dicts_from_rows(db.execute(
        "SELECT DISTINCT schedule_date as pdate FROM practice_schedule "
        "WHERE student_id=? AND schedule_date>=? AND schedule_date<=? "
        "AND status='completed'",
        (student_id, start_date.isoformat(), end_date.isoformat())
    ).fetchall())
    practice_dates = set(r['pdate'] for r in practice_rows)

    # 构造每日数据
    days = []
    done_count = 0
    first_weekday = start_date.weekday()  # 0=Mon, 6=Sun
    for i in range(month_days):
        d = start_date + dt.timedelta(days=i)
        day_str = d.isoformat()
        checked = day_str in checkin_dates
        has_practice = day_str in practice_dates
        if checked or has_practice:
            done_count += 1
        days.append({
            'day': d.day,
            'checked': checked,
            'has_practice': has_practice,
            'weekday': d.weekday(),
        })

    today = dt.date.today()
    return {
        'days': days,
        'total': month_days,
        'done': done_count,
        'today': today.day if today.month == month and today.year == year else 0,
        'first_weekday': first_weekday,
    }


def get_chinese_subject_stats(student_id):
    """获取语文科目四卡片统计数据

    返回:
        {daily_count, course_count, unit_count, wrong_book_count}
    """
    db = get_db()
    today_str = dt.date.today().isoformat()

    # 1. 今日日常练习数（practice_type='daily' 且是今天的计划）
    daily_row = db.execute(
        "SELECT COUNT(DISTINCT ps.id) as cnt "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON ps.library_id=pl.id "
        "WHERE ps.student_id=? AND pl.subject='chinese' "
        "AND pl.practice_type='daily' AND ps.schedule_date=?",
        (student_id, today_str)
    ).fetchone()
    daily_count = daily_row['cnt'] if daily_row else 0

    # 2. 课程练习数（practice_type='lesson' 的练习计划数）
    course_row = db.execute(
        "SELECT COUNT(DISTINCT ps.id) as cnt "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON ps.library_id=pl.id "
        "WHERE ps.student_id=? AND pl.subject='chinese' "
        "AND pl.practice_type='lesson'",
        (student_id,)
    ).fetchone()
    course_count = course_row['cnt'] if course_row else 0

    # 3. 单元练习数（practice_type='unit_test' 的练习计划数）
    unit_row = db.execute(
        "SELECT COUNT(DISTINCT ps.id) as cnt "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON ps.library_id=pl.id "
        "WHERE ps.student_id=? AND pl.subject='chinese' "
        "AND pl.practice_type='unit_test'",
        (student_id,)
    ).fetchone()
    unit_count = unit_row['cnt'] if unit_row else 0

    # 4. 错题本数量（语文未掌握错题）
    wrong_row = db.execute(
        "SELECT COUNT(*) as cnt FROM wrong_questions "
        "WHERE student_id=? AND subject='chinese' AND mastered=0",
        (student_id,)
    ).fetchone()
    wrong_book_count = wrong_row['cnt'] if wrong_row else 0

    return {
        'daily_count': daily_count,
        'course_count': course_count,
        'unit_count': unit_count,
        'wrong_book_count': wrong_book_count,
    }


def get_lessons_grouped_by_unit(student_id, semester='3下'):
    """按单元分组获取语文课程练习列表

    返回:
        [{unit_number, unit_name, lessons: [{lesson_number, lesson_title,
          practice_count, correct_count, accuracy, status}]}]
    """
    db = get_db()

    # 获取教材单元
    units = dicts_from_rows(db.execute(
        "SELECT * FROM textbook_units "
        "WHERE student_id=? AND semester=? "
        "ORDER BY unit_number",
        (student_id, semester)
    ).fetchall())

    # 获取教材课文
    lessons = dicts_from_rows(db.execute(
        "SELECT * FROM textbook_lessons "
        "WHERE student_id=? AND semester=? "
        "ORDER BY lesson_number",
        (student_id, semester)
    ).fetchall())

    # 建立 lesson_number -> unit_id 映射
    lesson_to_unit = {}
    for l in lessons:
        lesson_to_unit[l['lesson_number']] = l.get('unit_id')
    lesson_map = {l['lesson_number']: l for l in lessons}

    # 查询每课的练习统计
    lesson_stats = dicts_from_rows(db.execute(
        "SELECT qb.lesson_number, "
        "  COUNT(pr.id) as practice_count, "
        "  SUM(CASE WHEN pr.is_correct=1 THEN 1 ELSE 0 END) as correct_count, "
        "  MAX(pr.answered_at) as last_practice_at "
        "FROM practice_records pr "
        "JOIN question_bank qb ON pr.question_id=qb.id "
        "WHERE pr.student_id=? AND qb.subject='chinese' "
        "  AND qb.lesson_number IS NOT NULL "
        "GROUP BY qb.lesson_number",
        (student_id,)
    ).fetchall())

    # 查询练习计划状态（是否有 assigned/in_progress 的计划）
    schedule_stats = dicts_from_rows(db.execute(
        "SELECT qb.lesson_number, ps.status, ps.schedule_date "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON ps.library_id=pl.id "
        "JOIN practice_library_questions plq ON plq.library_id=pl.id "
        "JOIN question_bank qb ON plq.question_id=qb.id "
        "WHERE ps.student_id=? AND pl.subject='chinese' "
        "  AND qb.lesson_number IS NOT NULL "
        "ORDER BY ps.schedule_date DESC",
        (student_id,)
    ).fetchall())

    # 合并统计
    stats_by_lesson = {}
    for s in lesson_stats:
        ln = s['lesson_number']
        total = s['practice_count']
        correct = s['correct_count'] or 0
        stats_by_lesson[ln] = {
            'practice_count': total,
            'correct_count': correct,
            'accuracy': round(correct / max(total, 1) * 100, 1),
        }

    # 获取每课最新状态
    status_by_lesson = {}
    for s in schedule_stats:
        ln = s['lesson_number']
        if ln not in status_by_lesson:
            status_by_lesson[ln] = s['status']

    # 按单元分组
    result = []
    for unit in units:
        unit_lessons = []
        for l in lessons:
            if l.get('unit_id') == unit['id']:
                ln = l['lesson_number']
                l_data = {
                    'lesson_number': ln,
                    'lesson_title': l['lesson_title'],
                    'practice_count': 0,
                    'correct_count': 0,
                    'accuracy': 0,
                    'status': 'pending',
                }
                if ln in stats_by_lesson:
                    l_data.update(stats_by_lesson[ln])
                if ln in status_by_lesson:
                    l_data['status'] = status_by_lesson[ln]
                unit_lessons.append(l_data)

        result.append({
            'unit_number': unit['unit_number'],
            'unit_name': unit['unit_name'],
            'lessons': unit_lessons,
        })

    # 如果没有教材数据，尝试从 practice_library 推断分组
    if not result:
        # 按图书馆中的课程练习分组
        lib_entries = dicts_from_rows(db.execute(
            "SELECT pl.* FROM practice_library pl "
            "WHERE pl.student_id=? AND pl.subject='chinese' "
            "AND pl.practice_type IN ('lesson', 'unit_test') "
            "ORDER BY pl.id",
            (student_id,)
        ).fetchall())

        # 按 title 推断单元
        seen_units = {}
        for entry in lib_entries:
            title = entry.get('title', '')
            # 尝试从标题提取单元信息
            import re
            m = re.search(r'第([一二三四五六七八九十\d]+)单元', title)
            unit_num = 0
            if m:
                cn_nums = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
                           '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
                unit_key = m.group(1)
                unit_num = cn_nums.get(unit_key, int(unit_key) if unit_key.isdigit() else 0)
            if unit_num and unit_num not in seen_units:
                seen_units[unit_num] = {
                    'unit_number': unit_num,
                    'unit_name': f'第{unit_num}单元',
                    'lessons': [],
                }
            if unit_num and unit_num in seen_units:
                seen_units[unit_num]['lessons'].append({
                    'lesson_number': entry['id'],
                    'lesson_title': title,
                    'practice_count': 0,
                    'correct_count': 0,
                    'accuracy': 0,
                    'status': 'active',
                })
        result = list(seen_units.values())

    return result


def get_calendar_day_detail(student_id, date_str):
    """获取某天的练习详情

    返回:
        [{time, subject, title, practice_type, status, correct_count, total}]
    """
    db = get_db()
    schedules = dicts_from_rows(db.execute(
        "SELECT ps.*, pl.title, pl.practice_type, pl.subject, pl.question_count "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON ps.library_id=pl.id "
        "WHERE ps.student_id=? AND ps.schedule_date=? "
        "ORDER BY ps.id",
        (student_id, date_str)
    ).fetchall())

    details = []
    for s in schedules:
        records = db.execute(
            "SELECT COUNT(*) as total, SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END) as correct "
            "FROM practice_records WHERE schedule_id=? AND student_id=?",
            (s['id'], student_id)
        ).fetchone()
        total = records['total'] if records else 0
        correct = records['correct'] if records else 0
        details.append({
            'time': s.get('started_at') or s.get('schedule_date', ''),
            'subject': s['subject'],
            'title': s['title'],
            'practice_type': s['practice_type'],
            'subject_zh': {'chinese': '语文', 'math': '数学', 'english': '英语'}.get(s['subject'], s['subject']),
            'status': s['status'],
            'correct_count': correct,
            'total': total,
            'accuracy': round(correct / max(total, 1) * 100, 1),
        })

    return details


def save_photo_correction(student_id, subject, image_data):
    """拍照批改：通过OCR识别图片，对比答案，保存到错题本

    参数:
        student_id: int
        subject: str ('chinese', 'math', 'english')
        image_data: 图片字节数据或文件路径

    返回:
        {success, items: [{correct, wrong}], summary, wrong_saved}
    """
    from services.ocr_service import correct as ocr_correct

    # 保存临时图片文件
    upload_dir = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        'instance', 'uploads', 'corrections'
    )
    os.makedirs(upload_dir, exist_ok=True)

    # image_data 可能是已上传的文件对象或字节
    import tempfile
    if isinstance(image_data, bytes):
        tmp_path = os.path.join(upload_dir, f'correction_{student_id}_{dt.datetime.now().strftime("%Y%m%d_%H%M%S")}.jpg')
        with open(tmp_path, 'wb') as f:
            f.write(image_data)
    else:
        # 可能是文件路径或 file-like object
        tmp_path = image_data

    # 调用 OCR 批改
    ocr_result = ocr_correct(tmp_path, subject)

    if not ocr_result.get('success'):
        # 清理临时文件
        if tmp_path and os.path.exists(tmp_path) and 'temp' not in tmp_path:
            pass  # 保留日志用
        return {
            'success': False,
            'error': ocr_result.get('error', 'OCR识别失败'),
        }

    data = ocr_result.get('data', {})
    items = data.get('items', [])
    summary = data.get('summary', {})

    # 将错题保存到 wrong_questions
    db = get_db()
    wrong_saved = 0
    for item in items:
        if not item.get('is_correct', True):
            question_text = item.get('question', '')
            correct_answer = item.get('correct_answer', '')
            user_answer = item.get('student_answer', '')

            if question_text:
                existing = db.execute(
                    "SELECT id FROM wrong_questions WHERE student_id=? AND question_text=?",
                    (student_id, question_text)
                ).fetchone()
                if existing:
                    db.execute(
                        "UPDATE wrong_questions SET wrong_count=wrong_count+1, "
                        "last_wrong_at=datetime('now'), user_answer=? WHERE id=?",
                        (user_answer, existing['id'])
                    )
                else:
                    db.execute(
                        "INSERT INTO wrong_questions "
                        "(student_id, subject, question_text, correct_answer, user_answer) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (student_id, subject, question_text, correct_answer, user_answer)
                    )
                wrong_saved += 1

    db.commit()

    # 清理临时文件
    if 'tmp_path' in dir() and tmp_path and os.path.exists(tmp_path):
        try:
            os.remove(tmp_path)
        except Exception:
            pass

    return {
        'success': True,
        'items': items,
        'summary': summary,
        'wrong_saved': wrong_saved,
    }
