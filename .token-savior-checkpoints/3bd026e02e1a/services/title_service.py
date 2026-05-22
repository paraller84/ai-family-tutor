"""AI家庭教师 — 称号服务"""
from datetime import datetime, date
from flask import current_app
from models import db, Student, StudentTitle, PracticeAnswer, DailyCheckin, KnowledgePoint
from models import TITLES
from services.coin_service import add_coins


def get_earned_titles(student_id):
    """获取学生已获得的称号列表"""
    earned = StudentTitle.query.filter_by(student_id=student_id).order_by(
        StudentTitle.earned_at.desc()
    ).all()

    result = []
    for et in earned:
        title_def = TITLES.get(et.title_id, {})
        result.append({
            'title_id': et.title_id,
            'name': title_def.get('name', et.title_id),
            'icon': title_def.get('icon', '🏅'),
            'category': title_def.get('category', ''),
            'earned_at': et.earned_at.isoformat() if et.earned_at else None,
            'is_first': et.is_first,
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
    student = Student.query.get(student_id)
    if not student:
        return []

    earned_ids = {st.title_id for st in StudentTitle.query.filter_by(student_id=student_id).all()}
    newly_earned = []

    # 计算统计信息
    total_answers = PracticeAnswer.query.filter(
        PracticeAnswer.session_id.in_(
            db.session.query(PracticeAnswer.session_id).join(
                PracticeAnswer.session
            ).filter(
                PracticeAnswer.session.has(student_id=student_id)
            )
        )
    ).count()

    correct_answers = PracticeAnswer.query.filter(
        PracticeAnswer.is_correct == True,
        PracticeAnswer.session_id.in_(
            db.session.query(PracticeAnswer.session_id).join(
                PracticeAnswer.session
            ).filter(
                PracticeAnswer.session.has(student_id=student_id)
            )
        )
    ).count()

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
    # 各科正确率统计
    subjects = ['math', 'english', 'chinese']
    subject_correct_rate = {}
    for subj in subjects:
        subj_total = db.session.query(db.func.count(PracticeAnswer.id)).join(
            PracticeAnswer.session
        ).filter(
            PracticeAnswer.session.has(student_id=student_id),
            PracticeAnswer.session.has(subject=subj),
        ).scalar() or 0

        if subj_total >= 50:
            subj_correct = db.session.query(db.func.count(PracticeAnswer.id)).join(
                PracticeAnswer.session
            ).filter(
                PracticeAnswer.is_correct == True,
                PracticeAnswer.session.has(student_id=student_id),
                PracticeAnswer.session.has(subject=subj),
            ).scalar() or 0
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
    # 挑战题答对数
    challenge_correct = db.session.query(db.func.count(PracticeAnswer.id)).join(
        PracticeAnswer.session
    ).filter(
        PracticeAnswer.is_correct == True,
        PracticeAnswer.session.has(student_id=student_id),
        PracticeAnswer.session.has(mode='challenge'),
    ).scalar() or 0
    if challenge_correct >= 50 and 'break_challenger' not in earned_ids:
        newly_earned.append('break_challenger')

    # 知识点掌握数（mastery >= 0.8)
    mastered_kps = KnowledgePoint.query.filter_by(
        student_id=student_id
    ).filter(
        KnowledgePoint.mastery_level >= 0.8
    ).count()
    if mastered_kps >= 3 and 'break_comeback' not in earned_ids:
        newly_earned.append('break_comeback')

    # 速度之星（简单判断：总回答数超过100且正确率>=80%）
    # 这里简化处理
    if correct_answers >= 100 and (correct_answers / max(total_answers, 1)) >= 0.8:
        if 'break_speed' not in earned_ids:
            newly_earned.append('break_speed')

    # 错题克星：消灭100道错题（WrongQuestion中mastered=True）
    from models import WrongQuestion
    mastered_wrong = WrongQuestion.query.filter_by(
        student_id=student_id,
        mastered=True,
    ).count()
    if mastered_wrong >= 100 and 'break_buster' not in earned_ids:
        newly_earned.append('break_buster')

    # ---- 颁发新称号 ----
    saved_earned = []
    for tid in newly_earned:
        # 检查是否已拥有（避免并发竞态）
        existing = StudentTitle.query.filter_by(
            student_id=student_id, title_id=tid
        ).first()
        if existing:
            continue

        is_first = tid not in earned_ids
        st = StudentTitle(
            student_id=student_id,
            title_id=tid,
            is_first=is_first,
        )
        db.session.add(st)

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
            'is_first': is_first,
        })

    if saved_earned:
        db.session.commit()

    return saved_earned
