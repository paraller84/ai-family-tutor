"""AI家庭教师 — 积分服务（原生sqlite3）"""
from datetime import datetime, date, timedelta
from flask import current_app
from db import get_db, dict_from_row, dicts_from_rows
from models import TITLES, COIN_REWARDS


def add_coins(student_id, amount, reason, subject=None):
    """为学生添加积分
    返回: {coins_added, new_balance, daily_total}
    """
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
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
                return {'coins_added': 0, 'new_balance': student['coins'], 'daily_total': daily_total}

    new_coins = (student['coins'] or 0) + amount
    new_exp = (student['exp'] or 0) + amount

    db.execute(
        "UPDATE students SET coins=?, exp=? WHERE id=?",
        (new_coins, new_exp, student_id)
    )

    db.execute(
        "INSERT INTO coin_transactions (student_id, amount, balance_after, reason, subject) "
        "VALUES (?,?,?,?,?)",
        (student_id, amount, new_coins, reason, subject)
    )
    db.commit()

    return {
        'coins_added': amount,
        'new_balance': new_coins,
        'daily_total': get_daily_earned(student_id),
    }


def spend_coins(student_id, amount, reason):
    """消费积分
    返回: bool 是否成功
    """
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return False
    if (student['coins'] or 0) < amount:
        return False

    new_balance = student['coins'] - amount
    db.execute("UPDATE students SET coins=? WHERE id=?", (new_balance, student_id))
    db.execute(
        "INSERT INTO coin_transactions (student_id, amount, balance_after, reason) "
        "VALUES (?,?,?,?)",
        (student_id, -amount, new_balance, reason)
    )
    db.commit()
    return True


def get_balance(student_id):
    """获取积分余额"""
    db = get_db()
    row = db.execute("SELECT coins FROM students WHERE id=?", (student_id,)).fetchone()
    if not row:
        return 0
    return row['coins'] or 0


def get_daily_earned(student_id):
    """获取今日已获得的积分总数（正金额流水）"""
    db = get_db()
    today_start = datetime.combine(date.today(), datetime.min.time()).isoformat()
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM coin_transactions "
        "WHERE student_id=? AND amount>0 AND created_at>=?",
        (student_id, today_start)
    ).fetchone()
    return row['total'] or 0


def check_daily_limit(student_id, subject):
    """检查某个科目今日是否已达积分上限
    返回: bool (True = 还能获得积分)
    """
    subject_limits = current_app.config.get('COIN_SUBJECT_LIMIT', {})
    subject_limit = subject_limits.get(subject, 40)

    db = get_db()
    today_start = datetime.combine(date.today(), datetime.min.time()).isoformat()
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM coin_transactions "
        "WHERE student_id=? AND amount>0 AND subject=? AND created_at>=?",
        (student_id, subject, today_start)
    ).fetchone()
    subject_total = row['total'] or 0

    return subject_total < subject_limit


def get_today_checkin(student_id):
    """检查今日是否已打卡
    返回: bool
    """
    db = get_db()
    today_str = date.today().isoformat()
    row = db.execute(
        "SELECT id FROM daily_checkins WHERE student_id=? AND checkin_date=?",
        (student_id, today_str)
    ).fetchone()
    return row is not None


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

    db = get_db()
    db.execute(
        "INSERT INTO daily_checkins (student_id, checkin_date, subject) VALUES (?,?,?)",
        (student_id, date.today().isoformat(), subject)
    )
    db.commit()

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
    db = get_db()
    rows = dicts_from_rows(db.execute(
        "SELECT * FROM daily_checkins WHERE student_id=? ORDER BY checkin_date DESC",
        (student_id,)
    ).fetchall())

    if not rows:
        return 0

    # 检查今天或昨天是否有打卡
    today = date.today()
    first_date = datetime.fromisoformat(rows[0]['checkin_date']).date() if isinstance(rows[0]['checkin_date'], str) else rows[0]['checkin_date']
    if first_date != today:
        if first_date != today - timedelta(days=1):
            return 0  # 最近一次打卡不是今天或昨天，连续中断

    streak = 1
    for i in range(1, len(rows)):
        prev_date = datetime.fromisoformat(rows[i-1]['checkin_date']).date() if isinstance(rows[i-1]['checkin_date'], str) else rows[i-1]['checkin_date']
        curr_date = datetime.fromisoformat(rows[i]['checkin_date']).date() if isinstance(rows[i]['checkin_date'], str) else rows[i]['checkin_date']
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
