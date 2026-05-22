"""AI家庭教师 — 称号服务（原生sqlite3）"""
from datetime import datetime, date
from flask import current_app
from db import get_db, dict_from_row, dicts_from_rows
from models import TITLES
from services.coin_service import add_coins


def get_earned_titles(student_id):
    """获取学生已获得的称号列表"""
    db = get_db()
    earned = dicts_from_rows(db.execute(
        "SELECT * FROM student_titles WHERE student_id=? ORDER BY earned_at DESC",
        (student_id,)
    ).fetchall())

    result = []
    for et in earned:
        title_def = TITLES.get(et['title_id'], {})
        result.append({
            'title_id': et['title_id'],
            'name': title_def.get('name', et['title_id']),
            'icon': title_def.get('icon', '🏅'),
            'category': title_def.get('category', ''),
            'earned_at': et.get('earned_at'),
            'is_first': et['is_first'],
        })
    return result


def get_all_titles():
    """返回所有称号定义"""
    return TITLES


def get_titles_by_category(category):
    """按类别获取称号"""
    return {
        tid: tdef for tid, tdef in TITLES.items()
        if tdef.get('category') == category
    }


def check_and_award_titles(student_id):
    """检查并颁发新称号
    返回: list of newly earned title dicts
    """
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return []

    earned_ids = {
        st['title_id']
        for st in dicts_from_rows(
            db.execute("SELECT title_id FROM student_titles WHERE student_id=?", (student_id,)).fetchall()
        )
    }
    newly_earned = []

    # 计算统计信息
    total_answers = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records WHERE student_id=?",
        (student_id,)
    ).fetchone()['cnt']

    correct_answers = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records WHERE student_id=? AND is_correct=1",
        (student_id,)
    ).fetchone()['cnt']

    # 连续打卡天数
    from services.coin_service import get_streak_days
    streak_days = get_streak_days(student_id)

    # ---- 学识类（累计答对题数） ----
    scholar_titles = [
        ('scholar_beginner', 100),
        ('scholar_bronze', 500),
        ('scholar_silver', 1500),
        ('scholar_gold', 3000),
        ('scholar_diamond', 5000),
    ]
    for tid, threshold in scholar_titles:
        if tid not in earned_ids and correct_answers >= threshold:
            newly_earned.append(tid)

    # ---- 坚持类（连续打卡） ----
    persist_titles = [
        ('persist_sprout', 3),
        ('persist_seedling', 7),
        ('persist_tree', 14),
        ('persist_pine', 21),
        ('persist_star', 30),
        ('persist_flame', 100),
    ]
    for tid, threshold in persist_titles:
        if tid not in earned_ids and streak_days >= threshold:
            newly_earned.append(tid)

    # ---- 实力类 ----
    subjects = ['math', 'english', 'chinese']
    subject_correct_rate = {}
    for subj in subjects:
        subj_total = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject=?",
            (student_id, subj)
        ).fetchone()['cnt']

        if subj_total >= 50:
            subj_correct = db.execute(
                "SELECT COUNT(*) as cnt FROM practice_records pr "
                "JOIN question_bank qb ON pr.question_id=qb.id "
                "WHERE pr.student_id=? AND qb.subject=? AND pr.is_correct=1",
                (student_id, subj)
            ).fetchone()['cnt']
            subject_correct_rate[subj] = subj_correct / subj_total
        else:
            subject_correct_rate[subj] = 0.0

    if subject_correct_rate.get('math', 0) >= 0.8 and 'power_math' not in earned_ids:
        newly_earned.append('power_math')
    if subject_correct_rate.get('english', 0) >= 0.8 and 'power_eng' not in earned_ids:
        newly_earned.append('power_eng')
    if subject_correct_rate.get('chinese', 0) >= 0.8 and 'power_cn' not in earned_ids:
        newly_earned.append('power_cn')

    # 三科全能
    has_all_subject_titles = (
        'power_math' in earned_ids or 'power_math' in newly_earned
    ) and (
        'power_eng' in earned_ids or 'power_eng' in newly_earned
    ) and (
        'power_cn' in earned_ids or 'power_cn' in newly_earned
    )
    if has_all_subject_titles and 'power_allround' not in earned_ids:
        newly_earned.append('power_allround')

    # ---- 突破类 ----
    challenge_correct = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_records pr "
        "JOIN practice_schedule ps2 ON pr.schedule_id=ps2.id "
        "JOIN practice_library pl ON ps2.library_id=pl.id "
        "WHERE pr.is_correct=1 AND pr.student_id=? AND pl.practice_type='challenge'",
        (student_id,)
    ).fetchone()['cnt']
    if challenge_correct >= 50 and 'break_challenger' not in earned_ids:
        newly_earned.append('break_challenger')

    # 知识点掌握数（mastery >= 0.8)
    mastered_kps = db.execute(
        "SELECT COUNT(*) as cnt FROM knowledge_points "
        "WHERE student_id=? AND mastery_level>=0.8",
        (student_id,)
    ).fetchone()['cnt']
    if mastered_kps >= 3 and 'break_comeback' not in earned_ids:
        newly_earned.append('break_comeback')

    # 速度之星
    if correct_answers >= 100 and (correct_answers / max(total_answers, 1)) >= 0.8:
        if 'break_speed' not in earned_ids:
            newly_earned.append('break_speed')

    # 错题克星
    mastered_wrong = db.execute(
        "SELECT COUNT(*) as cnt FROM wrong_questions "
        "WHERE student_id=? AND mastered=1",
        (student_id,)
    ).fetchone()['cnt']
    if mastered_wrong >= 100 and 'break_buster' not in earned_ids:
        newly_earned.append('break_buster')

    # ---- 颁发新称号 ----
    saved_earned = []
    for tid in newly_earned:
        existing = db.execute(
            "SELECT id FROM student_titles WHERE student_id=? AND title_id=?",
            (student_id, tid)
        ).fetchone()
        if existing:
            continue

        is_first = 1 if tid not in earned_ids else 0
        db.execute(
            "INSERT INTO student_titles (student_id, title_id, is_first) VALUES (?,?,?)",
            (student_id, tid, is_first)
        )

        # 首次获得称号奖励积分
        if is_first:
            bonus = current_app.config.get('COIN_REWARDS', {}).get('first_title', 20)
            add_coins(student_id, bonus, f'获得称号: {TITLES.get(tid, {}).get("name", tid)}')

        title_def = TITLES.get(tid, {})
        saved_earned.append({
            'title_id': tid,
            'name': title_def.get('name', tid),
            'icon': title_def.get('icon', '🏅'),
            'category': title_def.get('category', ''),
            'is_first': bool(is_first),
        })

    if saved_earned:
        db.commit()

    return saved_earned
