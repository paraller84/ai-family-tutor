"""AI家庭教师 — 积分服务"""
from datetime import datetime, date, timedelta
from flask import current_app
from models import db, Student, CoinTransaction, DailyCheckin, StudentTitle, TITLES, COIN_REWARDS


def add_coins(student_id, amount, reason, subject=None):
    """为学生添加积分
    返回: {coins_added, new_balance, daily_total}
    """
    student = Student.query.get(student_id)
    if not student:
        return {'coins_added': 0, 'new_balance': 0, 'daily_total': 0}

    # 检查每日限额
    daily_total = get_daily_earned(student_id)
    daily_limit = current_app.config.get('COIN_DAILY_LIMIT', 100)

    # 如果金额为正，要检查是否超出当日上限
    if amount > 0:
        if daily_total + amount > daily_limit:
            amount = daily_limit - daily_total
            if amount <= 0:
                return {'coins_added': 0, 'new_balance': student.coins, 'daily_total': daily_total}

    student.coins = (student.coins or 0) + amount
    student.exp = (student.exp or 0) + amount  # 经验与积分同步累加

    txn = CoinTransaction(
        student_id=student_id,
        amount=amount,
        balance_after=student.coins,
        reason=reason,
        subject=subject,
    )
    db.session.add(txn)
    db.session.commit()

    return {
        'coins_added': amount,
        'new_balance': student.coins,
        'daily_total': get_daily_earned(student_id),
    }


def spend_coins(student_id, amount, reason):
    """消费积分
    返回: bool 是否成功
    """
    student = Student.query.get(student_id)
    if not student:
        return False
    if (student.coins or 0) < amount:
        return False

    student.coins -= amount
    txn = CoinTransaction(
        student_id=student_id,
        amount=-amount,
        balance_after=student.coins,
        reason=reason,
    )
    db.session.add(txn)
    db.session.commit()
    return True


def get_balance(student_id):
    """获取积分余额"""
    student = Student.query.get(student_id)
    if not student:
        return 0
    return student.coins or 0


def get_daily_earned(student_id):
    """获取今日已获得的积分总数（正金额流水）"""
    today_start = datetime.combine(date.today(), datetime.min.time())
    total = db.session.query(db.func.coalesce(
        db.func.sum(CoinTransaction.amount), 0
    )).filter(
        CoinTransaction.student_id == student_id,
        CoinTransaction.amount > 0,
        CoinTransaction.created_at >= today_start,
    ).scalar()
    return total or 0


def check_daily_limit(student_id, subject):
    """检查某个科目今日是否已达积分上限
    返回: bool (True = 还能获得积分)
    """
    subject_limits = current_app.config.get('COIN_SUBJECT_LIMIT', {})
    subject_limit = subject_limits.get(subject, 40)

    today_start = datetime.combine(date.today(), datetime.min.time())
    subject_total = db.session.query(db.func.coalesce(
        db.func.sum(CoinTransaction.amount), 0
    )).filter(
        CoinTransaction.student_id == student_id,
        CoinTransaction.amount > 0,
        CoinTransaction.subject == subject,
        CoinTransaction.created_at >= today_start,
    ).scalar() or 0

    return subject_total < subject_limit


def get_today_checkin(student_id):
    """检查今日是否已打卡
    返回: bool
    """
    checkin = DailyCheckin.query.filter_by(
        student_id=student_id,
        checkin_date=date.today(),
    ).first()
    return checkin is not None


def record_checkin(student_id, subject):
    """记录打卡并奖励积分
    返回: dict {checked_in, coins_earned, streak_days}
    """
    if get_today_checkin(student_id):
        return {
            'checked_in': False,
            'coins_earned': 0,
            'streak_days': get_streak_days(student_id),
            'message': '今日已打卡',
        }

    checkin = DailyCheckin(
        student_id=student_id,
        subject=subject,
    )
    db.session.add(checkin)
    db.session.commit()

    # 发放打卡积分
    reward = COIN_REWARDS.get('checkin', 2)
    add_coins(student_id, reward, f'{subject}每日打卡', subject=subject)

    # 额外连续打卡奖励
    streak_days = get_streak_days(student_id)
    streak_bonus = 0
    if streak_days == 3:
        streak_bonus = COIN_REWARDS.get('streak_3days', 5)
        add_coins(student_id, streak_bonus, '连续打卡3天奖励')
    elif streak_days == 7:
        streak_bonus = COIN_REWARDS.get('streak_7days', 15)
        add_coins(student_id, streak_bonus, '连续打卡7天奖励')
    elif streak_days == 14:
        streak_bonus = COIN_REWARDS.get('streak_14days', 40)
        add_coins(student_id, streak_bonus, '连续打卡14天奖励')
    elif streak_days == 30:
        streak_bonus = COIN_REWARDS.get('streak_30days', 100)
        add_coins(student_id, streak_bonus, '连续打卡30天奖励')

    return {
        'checked_in': True,
        'coins_earned': reward + streak_bonus,
        'streak_days': streak_days,
    }


def get_streak_days(student_id):
    """获取连续打卡天数"""
    checkins = DailyCheckin.query.filter_by(
        student_id=student_id,
    ).order_by(DailyCheckin.checkin_date.desc()).all()

    if not checkins:
        return 0

    # 检查今天或昨天是否有打卡（如果是今天打了卡，从今天开始算连续）
    today = date.today()
    if checkins[0].checkin_date != today:
        if checkins[0].checkin_date != today - timedelta(days=1):
            return 0  # 最近一次打卡不是今天或昨天，连续中断

    streak = 1
    for i in range(1, len(checkins)):
        prev_date = checkins[i - 1].checkin_date
        curr_date = checkins[i].checkin_date
        expected = prev_date - timedelta(days=1)
        if curr_date == expected:
            streak += 1
        else:
            break

    return streak


def check_title_unlock(student_id):
    """检查是否有新称号解锁
    返回: list of 新解锁的title_id
    """
    from services.title_service import check_and_award_titles
    return check_and_award_titles(student_id)
