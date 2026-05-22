"""AI家庭教师 — 学习报告服务（原生sqlite3）"""
from datetime import datetime, date, timedelta
from flask import current_app
from db import get_db, dict_from_row, dicts_from_rows
from config import Config; LEVELS = Config.LEVELS
from services.coin_service import get_daily_earned, get_streak_days


def get_student_stats(student_id):
    """获取学生综合统计
    返回: dict with keys:
        total_answers, correct_count, correct_rate,
        accuracy_by_subject, coins_earned_today, streak_days,
        level_info (name, icon, current_exp, next_level_exp)
    """
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return {}

    # 总答题数和正确数
    total_answers = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records "
        "WHERE student_id=?",
        (student_id,)
    ).fetchone()['cnt']

    correct_count = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records "
        "WHERE student_id=? AND is_correct=1",
        (student_id,)
    ).fetchone()['cnt']

    correct_rate = round(correct_count / max(total_answers, 1) * 100, 1)

    # 各科正确率
    subjects = ['math', 'english', 'chinese']
    accuracy_by_subject = {}
    for subj in subjects:
        subj_total = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id = qb.id "
            "WHERE pr.student_id=? AND qb.subject=?",
            (student_id, subj)
        ).fetchone()['cnt']

        if subj_total > 0:
            subj_correct = db.execute(
                "SELECT COUNT(*) as cnt FROM practice_records pr "
                "JOIN question_bank qb ON pr.question_id = qb.id "
                "WHERE pr.student_id=? AND qb.subject=? AND pr.is_correct=1",
                (student_id, subj)
            ).fetchone()['cnt']
            accuracy_by_subject[subj] = round(subj_correct / subj_total * 100, 1)
        else:
            accuracy_by_subject[subj] = 0.0

    # 等级信息
    levels = current_app.config.get('LEVELS', LEVELS)
    current_exp = student['exp'] or 0
    current_level = levels[0]
    next_level_exp = None

    for level in reversed(levels):
        if current_exp >= level['min_exp']:
            current_level = level
            break

    for i, level in enumerate(levels):
        if level == current_level and i + 1 < len(levels):
            next_level_exp = levels[i + 1]['min_exp']
            break

    # 连续打卡
    streak_days = get_streak_days(student_id)

    # 今日获得积分
    coins_today = get_daily_earned(student_id)

    return {
        'total_answers': total_answers,
        'correct_count': correct_count,
        'correct_rate': correct_rate,
        'accuracy_by_subject': accuracy_by_subject,
        'coins_earned_today': coins_today,
        'streak_days': streak_days,
        'level_info': {
            'name': current_level.get('name', ''),
            'icon': current_level.get('icon', ''),
            'current_exp': current_exp,
            'current_min': current_level.get('min_exp', 0),
            'current_max': current_level.get('max_exp', float('inf')),
            'next_level_exp': next_level_exp,
        },
    }


def get_weekly_report(student_id):
    """获取本周学习报告
    返回: dict
    """
    db = get_db()
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)

    monday_dt = datetime.combine(monday, datetime.min.time())
    sunday_dt = datetime.combine(sunday, datetime.max.time())

    answers = dicts_from_rows(db.execute(
        "SELECT pr.* FROM practice_records pr "
        "WHERE pr.student_id=? AND pr.answered_at>=? AND pr.answered_at<=?",
        (student_id, monday_dt.isoformat(), sunday_dt.isoformat())
    ).fetchall())

    total = len(answers)
    correct = sum(1 for a in answers if a['is_correct'])
    rate = round(correct / max(total, 1) * 100, 1)

    # 每日答题数
    daily_counts = {}
    for i in range(7):
        day = monday + timedelta(days=i)
        day_str = day.isoformat()
        day_start = datetime.combine(day, datetime.min.time()).isoformat()
        day_end = datetime.combine(day, datetime.max.time()).isoformat()
        count = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records "
            "WHERE student_id=? AND answered_at>=? AND answered_at<=?",
            (student_id, day_start, day_end)
        ).fetchone()['cnt']
        daily_counts[day_str] = count

    # 本周打卡天数
    checkin_count = db.execute(
        "SELECT COUNT(*) as cnt FROM daily_checkins "
        "WHERE student_id=? AND checkin_date>=? AND checkin_date<=?",
        (student_id, monday.isoformat(), sunday.isoformat())
    ).fetchone()['cnt']

    return {
        'period': {
            'start': monday.isoformat(),
            'end': sunday.isoformat(),
        },
        'total_answers': total,
        'correct_count': correct,
        'correct_rate': rate,
        'daily_counts': daily_counts,
        'checkin_days': checkin_count,
    }


def get_monthly_report(student_id):
    """获取本月学习报告
    返回: dict
    """
    db = get_db()
    today = date.today()
    month_start = date(today.year, today.month, 1)
    if today.month == 12:
        month_end = date(today.year + 1, 1, 1) - timedelta(days=1)
    else:
        month_end = date(today.year, today.month + 1, 1) - timedelta(days=1)

    month_start_dt = datetime.combine(month_start, datetime.min.time())
    month_end_dt = datetime.combine(month_end, datetime.max.time())

    all_answers = dicts_from_rows(db.execute(
        "SELECT pr.*, qb.subject FROM practice_records pr "
        "JOIN question_bank qb ON pr.question_id = qb.id "
        "WHERE pr.student_id=? AND pr.answered_at>=? AND pr.answered_at<=?",
        (student_id, month_start_dt.isoformat(), month_end_dt.isoformat())
    ).fetchall())

    total = len(all_answers)
    correct = sum(1 for a in all_answers if a['is_correct'])
    rate = round(correct / max(total, 1) * 100, 1)

    # 各科统计
    subjects = ['math', 'english', 'chinese']
    subject_stats = {}
    for subj in subjects:
        subj_answers = [a for a in all_answers if a.get('subject') == subj]
        subj_total = len(subj_answers)
        subj_correct = sum(1 for a in subj_answers if a['is_correct'])
        subject_stats[subj] = {
            'total': subj_total,
            'correct': subj_correct,
            'rate': round(subj_correct / max(subj_total, 1) * 100, 1),
        }

    # 本月打卡天数
    checkin_count = db.execute(
        "SELECT COUNT(*) as cnt FROM daily_checkins "
        "WHERE student_id=? AND checkin_date>=? AND checkin_date<=?",
        (student_id, month_start.isoformat(), month_end.isoformat())
    ).fetchone()['cnt']

    # 本月获得积分
    month_coins = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM coin_transactions "
        "WHERE student_id=? AND amount>0 AND created_at>=? AND created_at<=?",
        (student_id, month_start_dt.isoformat(), month_end_dt.isoformat())
    ).fetchone()['total']

    return {
        'period': {
            'start': month_start.isoformat(),
            'end': month_end.isoformat(),
        },
        'total_answers': total,
        'correct_count': correct,
        'correct_rate': rate,
        'subject_stats': subject_stats,
        'checkin_days': checkin_count,
        'coins_earned': month_coins,
    }


def get_knowledge_mastery(student_id, subject):
    """获取指定科目的知识点掌握情况
    从 practice_records + question_bank 汇总计算
    如果总记录数不足20条则返回空列表
    返回: list of {kp_name, mastery, total, correct}
    """
    db = get_db()

    # 数据量不足时返回空
    total_records = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records WHERE student_id=?",
        (student_id,)
    ).fetchone()['cnt']
    if total_records < 20:
        return []

    # 从 practice_records + question_bank 按知识点汇总
    rows = db.execute(
        "SELECT qb.knowledge_point as kp_name, "
        "       COUNT(*) as total, "
        "       SUM(CASE WHEN pr.is_correct=1 THEN 1 ELSE 0 END) as correct "
        "FROM practice_records pr "
        "JOIN question_bank qb ON pr.question_id = qb.id "
        "WHERE pr.student_id=? AND qb.subject=? AND qb.knowledge_point!='' "
        "GROUP BY qb.knowledge_point "
        "ORDER BY qb.knowledge_point ASC",
        (student_id, subject)
    ).fetchall()

    result = []
    for row in rows:
        total = row['total']
        correct = row['correct']
        mastery = round(correct / max(total, 1) * 100, 1)
        result.append({
            'kp_name': row['kp_name'],
            'mastery': mastery,
            'total': total,
            'correct': correct,
        })
    return result


def get_knowledge_graph(student_id, subject):
    """知识图谱数据 (简版)"""
    return get_knowledge_mastery(student_id, subject)


def get_learning_progress(student_id, subject):
    """获取学习进度摘要
    返回: dict
    """
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return {}

    # 练题目数
    total_answers = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records pr "
        "JOIN question_bank qb ON pr.question_id = qb.id "
        "WHERE pr.student_id=? AND qb.subject=?",
        (student_id, subject)
    ).fetchone()['cnt']

    correct_count = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records pr "
        "JOIN question_bank qb ON pr.question_id = qb.id "
        "WHERE pr.student_id=? AND qb.subject=? AND pr.is_correct=1",
        (student_id, subject)
    ).fetchone()['cnt']

    # 未掌握的知识点数量
    weak_kps = db.execute(
        "SELECT COUNT(*) as cnt FROM knowledge_points "
        "WHERE student_id=? AND subject=? AND mastery_level<0.6",
        (student_id, subject)
    ).fetchone()['cnt']

    mastered_kps = db.execute(
        "SELECT COUNT(*) as cnt FROM knowledge_points "
        "WHERE student_id=? AND subject=? AND mastery_level>=0.8",
        (student_id, subject)
    ).fetchone()['cnt']

    total_kps = db.execute(
        "SELECT COUNT(*) as cnt FROM knowledge_points "
        "WHERE student_id=? AND subject=?",
        (student_id, subject)
    ).fetchone()['cnt']

    # 错题总数和已掌握
    wrong_total = db.execute(
        "SELECT COUNT(*) as cnt FROM wrong_questions "
        "WHERE student_id=? AND subject=?",
        (student_id, subject)
    ).fetchone()['cnt']

    wrong_mastered = db.execute(
        "SELECT COUNT(*) as cnt FROM wrong_questions "
        "WHERE student_id=? AND subject=? AND mastered=1",
        (student_id, subject)
    ).fetchone()['cnt']

    return {
        'subject': subject,
        'total_answers': total_answers,
        'correct_count': correct_count,
        'correct_rate': round(correct_count / max(total_answers, 1) * 100, 1),
        'knowledge_points': {
            'total': total_kps,
            'mastered': mastered_kps,
            'weak': weak_kps,
        },
        'wrong_questions': {
            'total': wrong_total,
            'mastered': wrong_mastered,
            'remaining': wrong_total - wrong_mastered,
        },
    }
