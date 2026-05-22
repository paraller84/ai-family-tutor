"""AI家庭教师 — 家长端路由（原生sqlite3）"""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from db import get_db, dict_from_row, dicts_from_rows
from models import TITLES, COIN_REWARDS, COIN_SPEND
from datetime import datetime, date
from services.ocr_service import recognize as ocr_recognize
from services.vocab_service import (
    add_chinese_char, add_english_word,
    batch_import_shengzibiao, batch_import_cn_recog, batch_import_cishu,
    batch_import_cn_write,
    batch_import_cn_words,
    batch_import_write_char, batch_import_word_comp,
    batch_import_highlight_words, save_lesson_text,
    get_semesters,
)

parent_bp = Blueprint('parent', __name__, url_prefix='/parent')


def require_parent():
    """检查家长登录状态"""
    if not session.get('parent_logged_in'):
        flash('请先进行家长身份验证', 'warning')
        return redirect(url_for('auth.parent_login'))
    return None


@parent_bp.route('/dashboard')
def dashboard():
    """家长中心首页 — 按 P0 原型设计重写"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0)
    today_start_iso = today_start.isoformat()

    # ── 积分栏 ──
    total_coin_row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM coin_transactions"
    ).fetchone()
    total_coin_balance = abs(total_coin_row['total']) if total_coin_row else 0

    today_coin_row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM coin_transactions "
        "WHERE created_at >= ?", (today_start_iso,)
    ).fetchone()
    today_coins_earned = today_coin_row['total'] if today_coin_row else 0

    # 本周一
    week_start = today_start - __import__('datetime').timedelta(days=today_start.weekday())
    week_coin_row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM coin_transactions "
        "WHERE created_at >= ?", (week_start.isoformat(),)
    ).fetchone()
    week_coins = week_coin_row['total'] if week_coin_row else 0

    pending_approvals = db.execute(
        "SELECT COUNT(*) as cnt FROM coin_approvals WHERE status='pending'"
    ).fetchone()['cnt']

    # ── 今日待办（今日练习） ──
    today_schedules = []
    for s in students:
        rows = dicts_from_rows(db.execute("""
            SELECT ps.id, ps.schedule_date, ps.status,
                   pl.title, pl.practice_type, pl.subject, pl.question_count
            FROM practice_schedule ps
            JOIN practice_library pl ON ps.library_id = pl.id
            WHERE ps.student_id=? AND ps.schedule_date=date('now')
            ORDER BY ps.schedule_date
        """, (s['id'],)).fetchall())
        for r in rows:
            r['student_name'] = s['name']
            today_schedules.append(r)

    # ── 学科掌握（以语文为主） ──
    chinese_mastery = None
    for s in students[:1]:  # 取第一个学生
        # 本周语文统计
        total = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject='chinese'",
            (s['id'],)
        ).fetchone()['cnt']

        correct = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject='chinese' AND pr.is_correct=1",
            (s['id'],)
        ).fetchone()['cnt']

        accuracy = round(correct / total * 100, 1) if total > 0 else 0

        # 本周答题数
        week_total = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject='chinese' AND pr.answered_at >= ?",
            (s['id'], week_start.isoformat())
        ).fetchone()['cnt']

        # 按课掌握情况（取最近的5课）
        lesson_stats = dicts_from_rows(db.execute("""
            SELECT qb.lesson_number,
                   tl.lesson_title,
                   COUNT(*) as total_q,
                   SUM(CASE WHEN pr.is_correct=1 THEN 1 ELSE 0 END) as correct_q
            FROM practice_records pr
            JOIN question_bank qb ON pr.question_id=qb.id
            LEFT JOIN textbook_lessons tl ON qb.lesson_number = tl.lesson_number
            WHERE pr.student_id=? AND qb.subject='chinese' AND qb.lesson_number IS NOT NULL
            GROUP BY qb.lesson_number
            ORDER BY qb.lesson_number DESC
            LIMIT 5
        """, (s['id'],)).fetchall())

        for ls in lesson_stats:
            acc = round(ls['correct_q'] / ls['total_q'] * 100, 1) if ls['total_q'] > 0 else 0
            ls['accuracy'] = acc
            if acc >= 80:
                ls['level'] = 'good'
                ls['level_label'] = '掌握良好'
            elif acc >= 60:
                ls['level'] = 'mid'
                ls['level_label'] = '建议复习'
            else:
                ls['level'] = 'bad'
                ls['level_label'] = '需要加强'

        # 平均用时
        avg_time_row = db.execute(
            "SELECT AVG(response_seconds) as avg FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject='chinese' AND pr.response_seconds IS NOT NULL",
            (s['id'],)
        ).fetchone()
        avg_time = round(avg_time_row['avg'], 1) if avg_time_row and avg_time_row['avg'] else 0

        # 近期schedule的Agent评估
        ai_comment = None
        analysis_row = db.execute(
            "SELECT agent_analysis FROM practice_schedule "
            "WHERE student_id=? AND agent_analysis IS NOT NULL "
            "ORDER BY completed_at DESC LIMIT 1",
            (s['id'],)
        ).fetchone()
        if analysis_row and analysis_row['agent_analysis']:
            try:
                import json
                ai_comment = json.loads(analysis_row['agent_analysis'])
            except (json.JSONDecodeError, TypeError):
                ai_comment = None

        # 本周错题数
        week_wrong = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject='chinese' "
            "AND pr.is_correct=0 AND pr.answered_at >= ?",
            (s['id'], week_start.isoformat())
        ).fetchone()['cnt']

        chinese_mastery = {
            'total': total,
            'correct': correct,
            'wrong': total - correct,
            'accuracy': accuracy,
            'week_total': week_total,
            'week_wrong': week_wrong,
            'avg_time': avg_time,
            'lesson_stats': lesson_stats,
            'ai_comment': ai_comment,
            'student_name': s['name'],
        }

    # ── 本月练习日程（增强：多科目badge+积分） ──
    import calendar as cal_mod
    now = datetime.utcnow()
    year = now.year
    month = now.month
    first_day = datetime(year, month, 1)
    last_day_date = datetime(year, month, cal_mod.monthrange(year, month)[1], 23, 59, 59)

    # 按天聚合：哪些天有练习，分科目
    daily_practice = {}
    for s in students:
        rows = dicts_from_rows(db.execute("""
            SELECT date(ps.schedule_date) as d, pl.subject, pl.practice_type
            FROM practice_schedule ps
            JOIN practice_library pl ON ps.library_id = pl.id
            WHERE ps.student_id=?
              AND ps.schedule_date BETWEEN ? AND ?
              AND ps.status IN ('in_progress', 'completed')
        """, (s['id'], first_day.date().isoformat(), last_day_date.date().isoformat())).fetchall())
        for r in rows:
            day_key = r['d']
            if day_key not in daily_practice:
                daily_practice[day_key] = {'chinese': False, 'math': False, 'english': False}
            subj = r['subject'] or 'chinese'
            if subj in daily_practice[day_key]:
                daily_practice[day_key][subj] = True

    # 每日积分
    daily_coins = {}
    coin_rows = db.execute(
        "SELECT date(created_at) as d, COALESCE(SUM(amount), 0) as total "
        "FROM coin_transactions WHERE created_at >= ? AND created_at <= ? "
        "GROUP BY date(created_at)",
        (first_day.date().isoformat(), last_day_date.date().isoformat())
    ).fetchall()
    for r in coin_rows:
        d = r['d']
        t = r['total']
        if t > 0:
            daily_coins[d] = f'+{int(t)}'

    practice_dates = []
    for d_str, subjects in daily_practice.items():
        day = int(d_str.split('-')[2])
        practice_dates.append(day)

    return render_template('parent/dashboard.html',
                           students=students,
                           total_coin_balance=total_coin_balance,
                           today_coins_earned=today_coins_earned,
                           week_coins=week_coins,
                           pending_approvals=pending_approvals,
                           today_schedules=today_schedules,
                           chinese_mastery=chinese_mastery,
                           practice_dates=practice_dates,
                           daily_practice=daily_practice,
                           daily_coins=daily_coins,
                           now=now)


@parent_bp.route('/students')
def students():
    """学生管理"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    all_students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1 ORDER BY created_at DESC"
    ).fetchall())
    return render_template('parent/student_manage.html', students=all_students)


@parent_bp.route('/students/add', methods=['POST'])
def students_add():
    """新增学生"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    name = request.form.get('name', '').strip()
    pin = request.form.get('pin', '').strip()
    avatar = request.form.get('avatar', '😊')
    grade = request.form.get('grade', '三年级')

    if not name or not pin:
        flash('姓名和PIN码不能为空', 'error')
        return redirect(url_for('parent.students'))

    # 获取第一个家庭（暂定只有一个家庭）
    db = get_db()
    family_row = db.execute("SELECT * FROM families LIMIT 1").fetchone()
    family = dict_from_row(family_row)
    if not family:
        flash('家庭账号不存在', 'error')
        return redirect(url_for('parent.students'))

    db.execute(
        "INSERT INTO students (family_id, name, pin, avatar, grade) VALUES (?,?,?,?,?)",
        (family['id'], name, pin, avatar, grade)
    )
    db.commit()

    flash(f'学生 {name} 添加成功！', 'success')
    return redirect(url_for('parent.students'))


@parent_bp.route('/students/<int:id>/edit', methods=['POST'])
def students_edit(id):
    """编辑学生"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        flash('学生不存在', 'error')
        return redirect(url_for('parent.students'))

    name = request.form.get('name', student['name']).strip()
    pin = request.form.get('pin', student['pin']).strip()
    avatar = request.form.get('avatar', student['avatar'])
    grade = request.form.get('grade', student['grade'])
    is_active = 1 if request.form.get('is_active', '1') == '1' else 0

    db.execute(
        "UPDATE students SET name=?, pin=?, avatar=?, grade=?, is_active=? WHERE id=?",
        (name, pin, avatar, grade, is_active, id)
    )
    db.commit()
    flash(f'学生 {name} 信息已更新', 'success')
    return redirect(url_for('parent.students'))


@parent_bp.route('/reports')
def reports():
    """学习报告总览（支持?student_id=筛选）"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()

    student_id = request.args.get('student_id', type=int)
    if student_id:
        # 单个学生详细报告（来自科目管理入口）
        student = dict_from_row(db.execute(
            "SELECT * FROM students WHERE id=? AND is_active=1",
            (student_id,)).fetchone())
        if not student:
            flash('学生不存在', 'error')
            return redirect(url_for('parent.dashboard'))
        # 重定向到对应科目报告
        return redirect(url_for('chinese.reports', student_id=student_id))

    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    reports_data = []
    for student in students:
        sid = student['id']
        # 本周练习次数
        week_start = datetime.utcnow().replace(hour=0, minute=0, second=0)
        week_start = datetime.fromordinal(week_start.toordinal() - week_start.weekday())

        weekly_count = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records "
            "WHERE student_id=? AND answered_at >= ?",
            (sid, week_start.isoformat())
        ).fetchone()['cnt']

        # 总体正确率
        total = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records WHERE student_id=?",
            (sid,)
        ).fetchone()['cnt']

        correct = db.execute(
            "SELECT COUNT(*) as cnt FROM practice_records WHERE student_id=? AND is_correct=1",
            (sid,)
        ).fetchone()['cnt']

        accuracy = (correct / total * 100) if total > 0 else 0
        reports_data.append({
            'student': student,
            'weekly_sessions': weekly_count,
            'accuracy': round(accuracy, 1),
            'total_answers': total,
            'correct_answers': correct
        })

    return render_template('parent/reports.html', reports=reports_data, students=students)
@parent_bp.route('/reports/<int:student_id>')
def reports_detail(student_id):
    """某学生详细报告"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        flash('学生不存在', 'error')
        return redirect(url_for('parent.reports'))

    # 按科目统计
    report = {}
    max_total = 0
    for subject in ('math', 'english', 'chinese'):
        answers = db.execute(
            "SELECT pr.* FROM practice_records pr "
            "JOIN question_bank qb ON pr.question_id=qb.id "
            "WHERE pr.student_id=? AND qb.subject=?",
            (student_id, subject)
        ).fetchall()
        total = len(answers)
        correct = sum(1 for a in answers if a['is_correct'])
        acc = round(correct / total * 100, 1) if total > 0 else 0
        report[subject] = {
            'total': total,
            'correct': correct,
            'accuracy': acc,
            'coins_earned': 0,
            'max_coins': 0,
        }
        if total > max_total:
            max_total = total
    for subj in ('math', 'english', 'chinese'):
        if report[subj]:
            report[subj]['max'] = max_total or 1

    # 错题汇总
    wrong_rows = db.execute(
        "SELECT pr.user_answer, pr.correct_answer, qb.question_text, qb.knowledge_point "
        "FROM practice_records pr "
        "JOIN question_bank qb ON pr.question_id=qb.id "
        "WHERE pr.student_id=? AND pr.is_correct=0 "
        "ORDER BY pr.answered_at DESC LIMIT 10",
        (student_id,)
    ).fetchall()
    report['wrong_questions'] = [{
        'question_text': r['question_text'],
        'user_answer': r['user_answer'],
        'correct_answer': r['correct_answer'],
        'knowledge_point': r['knowledge_point'],
    } for r in wrong_rows]

    report['recommendations'] = []

    all_students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    return render_template('parent/reports.html',
                           selected_student=student,
                           students=all_students,
                           report=report)


@parent_bp.route('/plans')
def plans():
    """学习计划管理"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    plans_data = []
    for student in students:
        student_plans = dicts_from_rows(db.execute(
            "SELECT * FROM learning_plans WHERE student_id=?",
            (student['id'],)
        ).fetchall())
        plans_dict = {p['subject']: p for p in student_plans}
        plans_data.append({
            'student': student,
            'plans': plans_dict
        })

    return render_template('parent/plans.html', plans_data=plans_data)


@parent_bp.route('/plans/update', methods=['POST'])
def plans_update():
    """更新学习计划"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    student_id = request.form.get('student_id', type=int)
    subject = request.form.get('subject', '')
    daily_goal = request.form.get('daily_goal', type=int, default=10)
    enabled = 1 if request.form.get('enabled', '1') == '1' else 0

    db = get_db()
    existing = db.execute(
        "SELECT id FROM learning_plans WHERE student_id=? AND subject=?",
        (student_id, subject)
    ).fetchone()

    if existing:
        db.execute(
            "UPDATE learning_plans SET daily_goal=?, enabled=? WHERE id=?",
            (daily_goal, enabled, existing['id'])
        )
    else:
        db.execute(
            "INSERT INTO learning_plans (student_id, subject, daily_goal, enabled) "
            "VALUES (?,?,?,?)",
            (student_id, subject, daily_goal, enabled)
        )
    db.commit()

    flash('学习计划已更新', 'success')
    return redirect(url_for('parent.plans'))


@parent_bp.route('/coin-overview')
def coin_overview():
    """积分管理总览（单页三Tab — 按原型重写）"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))
    db = get_db()
    
    # 总余额
    total_row = db.execute(
        "SELECT COALESCE(SUM(amount),0) as total FROM coin_transactions"
    ).fetchone()
    total_coins = total_row['total'] if total_row else 0

    # 今日/本周/本月积分
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0).isoformat()
    week_start = (datetime.utcnow() - __import__('datetime').timedelta(
        days=datetime.utcnow().weekday())).replace(hour=0, minute=0, second=0).isoformat()
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0).isoformat()

    today_coins = db.execute(
        "SELECT COALESCE(SUM(amount),0) as t FROM coin_transactions WHERE created_at>=?",
        (today_start,)).fetchone()['t']
    week_coins = db.execute(
        "SELECT COALESCE(SUM(amount),0) as t FROM coin_transactions WHERE created_at>=?",
        (week_start,)).fetchone()['t']
    month_coins = db.execute(
        "SELECT COALESCE(SUM(amount),0) as t FROM coin_transactions WHERE created_at>=?",
        (month_start,)).fetchone()['t']

    # 各学生余额
    student_balances = dicts_from_rows(db.execute(
        "SELECT s.id, s.name, COALESCE(SUM(t.amount),0) as balance "
        "FROM coin_transactions t JOIN students s ON s.id=t.student_id GROUP BY s.id"
    ).fetchall())

    # 最近100条流水（带学生姓名）
    records = dicts_from_rows(db.execute(
        "SELECT t.*, s.name as student_name "
        "FROM coin_transactions t JOIN students s ON s.id=t.student_id "
        "ORDER BY t.created_at DESC LIMIT 100"
    ).fetchall())

    # 待审批
    pending_count = db.execute(
        "SELECT COUNT(*) as cnt FROM coin_approvals WHERE status='pending'"
    ).fetchone()['cnt']
    pending_approvals = dicts_from_rows(db.execute(
        "SELECT a.*, s.name as student_name "
        "FROM coin_approvals a JOIN students s ON s.id=a.student_id "
        "WHERE a.status='pending' ORDER BY a.created_at DESC"
    ).fetchall())

    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    # 已审批（最近10条）
    approved_approvals = dicts_from_rows(db.execute(
        "SELECT a.*, s.name as student_name "
        "FROM coin_approvals a JOIN students s ON s.id=a.student_id "
        "WHERE a.status!='pending' ORDER BY a.processed_at DESC LIMIT 10"
    ).fetchall())

    return render_template('parent/coin_overview.html',
        total_coins=total_coins,
        today_coins=today_coins, week_coins=week_coins, month_coins=month_coins,
        student_balances=student_balances,
        records=records,
        pending_count=pending_count,
        pending_approvals=pending_approvals,
        approved_approvals=approved_approvals,
        students=students)


@parent_bp.route('/coin-reward', methods=['POST'])
def coin_reward():
    """手动奖励积分"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    student_id = request.form.get('student_id', type=int)
    reason = request.form.get('reason', '').strip()
    amount_str = request.form.get('amount', '').strip()

    # 验证
    if not student_id:
        flash('请选择学生', 'error')
        return redirect(url_for('parent.coin_overview'))
    if not reason:
        flash('请填写奖励原因', 'error')
        return redirect(url_for('parent.coin_overview'))
    if not amount_str:
        flash('请输入积分数量', 'error')
        return redirect(url_for('parent.coin_overview'))
    try:
        amount = int(amount_str)
    except ValueError:
        flash('积分数量必须是整数', 'error')
        return redirect(url_for('parent.coin_overview'))
    if amount <= 0:
        flash('积分数量必须是正整数', 'error')
        return redirect(url_for('parent.coin_overview'))
    if amount > 1000:
        flash('单次奖励不能超过1000积分', 'error')
        return redirect(url_for('parent.coin_overview'))

    db = get_db()
    # 查询当前余额
    cur_balance_row = db.execute(
        "SELECT COALESCE(SUM(amount),0) as balance FROM coin_transactions WHERE student_id=?",
        (student_id,)
    ).fetchone()
    current_balance = cur_balance_row['balance'] if cur_balance_row else 0
    balance_after = current_balance + amount

    db.execute(
        "INSERT INTO coin_transactions (student_id, amount, balance_after, reason) "
        "VALUES (?,?,?,?)",
        (student_id, amount, balance_after, reason)
    )
    db.commit()
    flash(f'成功奖励 {amount} 积分', 'success')
    return redirect(url_for('parent.coin_overview'))


@parent_bp.route('/coin-records')
def coin_records():
    """积分消费记录"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    student_id = request.args.get('student_id', type=int)
    if student_id:
        records = dicts_from_rows(db.execute(
            "SELECT * FROM coin_transactions WHERE student_id=? "
            "ORDER BY created_at DESC LIMIT 100",
            (student_id,)
        ).fetchall())
    else:
        records = dicts_from_rows(db.execute(
            "SELECT * FROM coin_transactions ORDER BY created_at DESC LIMIT 100"
        ).fetchall())

    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    return render_template('parent/coin_records.html',
                           records=records,
                           students=students,
                           selected_student_id=student_id)


@parent_bp.route('/coin-approvals')
def coin_approvals():
    """积分审批列表"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    approvals = dicts_from_rows(db.execute(
        "SELECT * FROM coin_approvals WHERE status='pending' ORDER BY created_at DESC"
    ).fetchall())
    return render_template('parent/coin_approvals.html', approvals=approvals)


@parent_bp.route('/coin-approvals/<int:id>/<action>', methods=['POST'])
def coin_approval_action(id, action):
    """审批积分消费申请"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    row = db.execute("SELECT * FROM coin_approvals WHERE id=?", (id,)).fetchone()
    approval = dict_from_row(row)
    if not approval:
        flash('审批记录不存在', 'error')
        return redirect(url_for('parent.coin_approvals'))

    if approval['status'] != 'pending':
        flash(f'该申请已被{"批准" if approval["status"]=="approved" else "拒绝"}，不能重复操作', 'warning')
        return redirect(url_for('parent.coin_approvals'))

    if action == 'approve':
        # 扣除学生积分
        student_row = db.execute(
            "SELECT * FROM students WHERE id=?",
            (approval['student_id'],)
        ).fetchone()
        student = dict_from_row(student_row)
        if student:
            new_coins = student['coins'] - approval['cost']
            db.execute("UPDATE students SET coins=? WHERE id=?", (new_coins, approval['student_id']))
            # 记录消费流水
            db.execute(
                "INSERT INTO coin_transactions (student_id, amount, balance_after, reason) "
                "VALUES (?,?,?,?)",
                (approval['student_id'], -approval['cost'], new_coins, f'消费: {approval["item_name"]}')
            )
        db.execute(
            "UPDATE coin_approvals SET status='approved', processed_at=? WHERE id=?",
            (datetime.utcnow().isoformat(), id)
        )
        flash(f'已批准 {approval["item_name"]}', 'success')
    elif action == 'reject':
        db.execute(
            "UPDATE coin_approvals SET status='rejected', processed_at=? WHERE id=?",
            (datetime.utcnow().isoformat(), id)
        )
        flash(f'已拒绝 {approval["item_name"]}', 'info')
    else:
        flash('无效操作', 'error')
        return redirect(url_for('parent.coin_approvals'))

    db.commit()
    return redirect(url_for('parent.coin_approvals'))


@parent_bp.route('/vocab')
def vocab():
    """词汇管理首页"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))
    return render_template('parent/vocab_index.html')


@parent_bp.route('/vocab/en')
def vocab_en():
    """英文词汇管理"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    student_id = request.args.get('student_id', type=int)
    if student_id:
        words = dicts_from_rows(db.execute(
            "SELECT * FROM english_words WHERE student_id=? ORDER BY created_at DESC",
            (student_id,)
        ).fetchall())
    else:
        words = dicts_from_rows(db.execute(
            "SELECT * FROM english_words ORDER BY created_at DESC"
        ).fetchall())

    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    return render_template('parent/vocab/en_import.html',
                           words=words,
                           students=students,
                           selected_student_id=student_id)


@parent_bp.route('/vocab/en/add', methods=['POST'])
def vocab_en_add():
    """添加英文单词"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    student_id = request.form.get('student_id', type=int)
    word = request.form.get('word', '').strip()
    meaning = request.form.get('meaning', '').strip()
    phonetic = request.form.get('phonetic', '').strip()
    example = request.form.get('example', '').strip()

    if not student_id or not word:
        flash('学生和单词不能为空', 'error')
        return redirect(url_for('parent.vocab_en'))

    db = get_db()
    db.execute(
        "INSERT INTO english_words (student_id, word, meaning, phonetic, example) "
        "VALUES (?,?,?,?,?)",
        (student_id, word, meaning, phonetic, example)
    )
    db.commit()

    flash(f'单词 {word} 已添加', 'success')
    return redirect(url_for('parent.vocab_en'))


@parent_bp.route('/vocab/cn-write')
def vocab_cn_write():
    """中文会写词汇管理（统一模板）"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    student_id = request.args.get('student_id', type=int)
    if student_id:
        write_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='write' AND student_id=? "
            "ORDER BY created_at DESC",
            (student_id,)
        ).fetchall())
        recognize_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='recognize' AND student_id=? "
            "ORDER BY created_at DESC",
            (student_id,)
        ).fetchall())
    else:
        write_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='write' "
            "ORDER BY created_at DESC"
        ).fetchall())
        recognize_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='recognize' "
            "ORDER BY created_at DESC"
        ).fetchall())

    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    return render_template('parent/chinese/vocab.html',
                           write_chars=write_chars,
                           recognize_chars=recognize_chars,
                           students=students,
                           active_tab='write',
                           selected_student_id=student_id)


@parent_bp.route('/vocab/cn-recognize')
def vocab_cn_recognize():
    """中文会认词汇管理（统一模板）"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    student_id = request.args.get('student_id', type=int)
    if student_id:
        write_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='write' AND student_id=? "
            "ORDER BY created_at DESC",
            (student_id,)
        ).fetchall())
        recognize_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='recognize' AND student_id=? "
            "ORDER BY created_at DESC",
            (student_id,)
        ).fetchall())
    else:
        write_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='write' "
            "ORDER BY created_at DESC"
        ).fetchall())
        recognize_chars = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE recognition_type='recognize' "
            "ORDER BY created_at DESC"
        ).fetchall())

    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    return render_template('parent/chinese/vocab.html',
                           write_chars=write_chars,
                           recognize_chars=recognize_chars,
                           students=students,
                           active_tab='recognize',
                           selected_student_id=student_id)


@parent_bp.route('/vocab/photo-import')
def vocab_photo_import():
    """拍照导入词汇"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    # 封装语义学期列表供表单下拉
    semesters = [
        {"value": "1上", "label": "一年级上学期"},
        {"value": "1下", "label": "一年级下学期"},
        {"value": "2上", "label": "二年级上学期"},
        {"value": "2下", "label": "二年级下学期"},
        {"value": "3上", "label": "三年级上学期"},
        {"value": "3下", "label": "三年级下学期"},
        {"value": "4上", "label": "四年级上学期"},
        {"value": "4下", "label": "四年级下学期"},
        {"value": "5上", "label": "五年级上学期"},
        {"value": "5下", "label": "五年级下学期"},
        {"value": "6上", "label": "六年级上学期"},
        {"value": "6下", "label": "六年级下学期"},
    ]
    
    # 默认选第一个学生
    student_id = session.get('current_student_id')
    if not student_id and students:
        student_id = students[0]['id']
    
    student_name = ''
    for s in students:
        if s['id'] == student_id:
            student_name = s['name']
            break
    
    return redirect(url_for('chinese.photo_import', student_id=student_id))


@parent_bp.route('/vocab/ocr', methods=['POST'])
def vocab_ocr():
    """拍照识别：仅识别，返回预览数据"""
    return _ocr_import_impl(action='ocr')


@parent_bp.route('/vocab/ocr/import', methods=['POST'])
def vocab_ocr_import():
    """拍照识别+确认入库"""
    return _ocr_import_impl(action='import')


def _ocr_import_impl(action):
    """OCR识别+入库实现（学期感知）

    支持类型:
      en → 英语单词
      cn_write → 会写字
      cn_recog → 会认字练习册
      shengzibiao → 生字表/识字表
      cishu → 看拼音写词语

    流程:
      action='ocr'     → 仅识别，返回预览
      action='import'  → 识别+确认入库（需传 semester）
    """
    if not session.get('parent_logged_in'):
        return {'error': '未登录'}, 401

    import os, tempfile

    if 'photo' not in request.files:
        return {'error': '请选择图片'}, 400

    photo = request.files['photo']
    vocab_type = request.form.get('vocab_type', 'en')
    student_id = request.form.get('student_id', type=int)
    semester = request.form.get('semester', '')

    if not student_id:
        return {'error': '请选择学生'}, 400

    # 新类型需要 semester
    new_types = {'shengzibiao', 'cn_recog', 'cishu', 'cn_write', 'cn_words', 'write_char', 'word_comp', 'cn_highlight_words'}
    if vocab_type in new_types and not semester:
        return {'error': '请选择学期（新类型必填）'}, 400

    # Save to temp file
    suffix = os.path.splitext(photo.filename or '.jpg')[1] or '.jpg'
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        photo.save(tmp)
        tmp_path = tmp.name

    try:
        # 1. OCR识别
        result = ocr_recognize(tmp_path, vocab_type)
        if not result.get('success'):
            return {'error': result.get('error', 'OCR识别失败')}, 500

        data = result.get('data', {})
        warnings = result.get('warnings', [])

        # 2a. 课文高亮词语：自动匹配页码→课文标题
        if vocab_type == 'cn_highlight_words' and isinstance(data, dict):
            page_number = data.get('page_number')
            if page_number and semester:
                from services.vocab_service import get_lesson_by_page
                lesson_info = get_lesson_by_page(student_id, semester, page_number)
                if lesson_info.get('lesson_number'):
                    data['lesson_number'] = lesson_info['lesson_number']
                    if not data.get('lesson_title'):
                        data['lesson_title'] = lesson_info.get('lesson_title', '')

        # 2. 仅识别模式：返回预览数据
        if action == 'ocr':
            preview = _build_preview(data, vocab_type)
            return {
                'success': True,
                'data': data,
                'preview': preview,
                'warnings': warnings,
                'raw_text': result.get('raw_text', ''),
            }

        # 3. 确认入库模式
        BATCH = {
            'shengzibiao': lambda: batch_import_shengzibiao(
                student_id, data.get('lessons', []), semester),
            'cn_recog': lambda: batch_import_cn_recog(
                student_id, data.get('chars', []), semester),
            'cishu': lambda: batch_import_cishu(
                student_id, data.get('entries', []), semester),
            'cn_write': lambda: batch_import_cn_write(
                student_id, data.get('lessons', []), semester),
            'cn_words': lambda: batch_import_cn_words(
                student_id, data.get('lessons', []), semester),
            'write_char': lambda: batch_import_write_char(
                student_id, data.get('pairs', []), semester),
            'word_comp': lambda: batch_import_word_comp(
                student_id, data.get('entries', []), semester),
            'cn_highlight_words': lambda: _import_cn_highlight_words(
                student_id, data, semester),
            'en': lambda: _import_legacy_en(
                student_id, data),
        }

        importer = BATCH.get(vocab_type)
        if importer:
            import_result = importer()
            return {
                'success': True,
                'imported': import_result.get('total', 0),
                'data': data,
                'warnings': warnings,
                'import_result': import_result,
            }

        return {'success': True, 'data': data, 'imported': 0}

    except Exception as e:
        return {'error': str(e)}, 500
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _build_preview(data: dict, vocab_type: str) -> dict:
    """构建前端预览摘要"""
    if vocab_type == 'shengzibiao':
        lessons = data.get('lessons', [])
        total_chars = sum(len(l.get('chars', [])) for l in lessons)
        return {'label': f'{len(lessons)}课 {total_chars}字', 'count': total_chars,
                'detail': [f'第{l.get("lesson","?")}课: {len(l.get("chars",[]))}字' for l in lessons]}
    elif vocab_type == 'cn_recog':
        chars = data.get('chars', [])
        return {'label': f'{len(chars)}个字', 'count': len(chars),
                'detail': [f'{c.get("char","?")}({c.get("pinyin","")}) -> {c.get("words",[])}' for c in chars]}
    elif vocab_type == 'cishu':
        entries = data.get('entries', [])
        return {'label': f'{len(entries)}个词语', 'count': len(entries),
                'detail': [f'{e.get("word","?")}({e.get("pinyin","")})' for e in entries]}
    elif vocab_type in ('cn_write', 'cn_words'):
        lessons = data.get('lessons', [])
        if vocab_type == 'cn_words':
            total = sum(len(l.get('words', [])) for l in lessons)
            return {'label': f'{len(lessons)}课 {total}个词语', 'count': total,
                    'detail': [f'第{l.get("lesson","?")}课: {len(l.get("words",[]))}个词'
                               for l in lessons]}
        total_chars = sum(len(l.get('chars', [])) for l in lessons)
        return {'label': f'{len(lessons)}课 {total_chars}字', 'count': total_chars,
                'detail': [f'第{l.get("lesson","?")}课: {len(l.get("chars",[]))}字' for l in lessons]}
    elif vocab_type == 'en':
        words = data.get('words', [])
        return {'label': f'{len(words)}个单词', 'count': len(words),
                'detail': [f'{w.get("word","?")} -> {w.get("meaning","")}' for w in words]}
    elif vocab_type == 'cn_highlight_words':
        words = data.get('words', [])
        title = data.get('lesson_title') or '未匹配课文'
        page = data.get('page_number', '?')
        return {'label': f'{title}(p.{page}) {len(words)}个词语', 'count': len(words),
                'detail': [f'{title}: {",".join(words[:5])}{"..." if len(words)>5 else ""}']}
    return {'label': '未知', 'count': 0, 'detail': []}


def _import_legacy_cn(student_id, data, recog_type):
    """旧模式中文导入（不带学期）"""
    count = 0
    for c in data.get('chars', []):
        add_chinese_char(
            student_id=student_id,
            char=c.get('char', ''),
            pinyin=c.get('pinyin', ''),
            meaning=c.get('meaning', ''),
            recognition_type=recog_type,
        )
        count += 1
    return {'total': count}


def _import_legacy_en(student_id, data):
    """旧模式英文导入"""
    count = 0
    for w in data.get('words', []):
        add_english_word(
            student_id=student_id,
            word=w.get('word', ''),
            meaning=w.get('meaning', ''),
            phonetic=w.get('phonetic', ''),
            example=w.get('example', '')
        )
        count += 1
    return {'total': count}


@parent_bp.route('/question-bank')
def question_bank():
    """题库管理首页"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    questions = dicts_from_rows(db.execute(
        "SELECT * FROM questions WHERE is_active=1 ORDER BY created_at DESC"
    ).fetchall())
    return render_template('parent/question_bank/index.html', questions=questions)


@parent_bp.route('/question-bank/add', methods=['POST'])
def question_bank_add():
    """新增题目"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    subject = request.form.get('subject', '')
    qtype = request.form.get('question_type', '')
    difficulty = request.form.get('difficulty', 'basic')
    question_text = request.form.get('question_text', '').strip()
    answer = request.form.get('answer', '').strip()
    explanation = request.form.get('explanation', '').strip()
    knowledge_point = request.form.get('knowledge_point', '').strip()

    if not question_text or not answer:
        flash('题目和答案不能为空', 'error')
        return redirect(url_for('parent.question_bank'))

    db = get_db()
    db.execute(
        "INSERT INTO questions (subject, question_type, difficulty, question_text, answer, "
        "explanation, knowledge_point) VALUES (?,?,?,?,?,?,?)",
        (subject, qtype, difficulty, question_text, answer, explanation, knowledge_point)
    )
    db.commit()
    flash('题目已添加', 'success')
    return redirect(url_for('parent.question_bank'))


@parent_bp.route('/question-bank/<int:id>/delete', methods=['POST'])
def question_bank_delete(id):
    """删除题目（软删除）"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    db.execute("UPDATE questions SET is_active=0 WHERE id=?", (id,))
    db.commit()
    flash('题目已删除', 'success')
    return redirect(url_for('parent.question_bank'))


@parent_bp.route('/semesters')
def semesters_api():
    """获取当前学生的已有学期列表（API）"""
    if not session.get('parent_logged_in'):
        return {'error': '未登录'}, 401

    student_id = request.args.get('student_id', type=int)
    if not student_id:
        return {'error': '请传 student_id'}, 400

    return {'success': True, 'semesters': get_semesters(student_id)}


@parent_bp.route('/vocab/by-semester')
def vocab_by_semester():
    """按学期查看词汇（API）"""
    if not session.get('parent_logged_in'):
        return {'error': '未登录'}, 401

    student_id = request.args.get('student_id', type=int)
    semester = request.args.get('semester', '')
    rtype = request.args.get('type', 'recognize')  # recognize / write

    if not student_id or not semester:
        return {'error': '参数不全'}, 400

    from services.vocab_service import get_chinese_chars
    chars = get_chinese_chars(student_id, rtype, semester)
    return {'success': True, 'chars': chars, 'total': len(chars)}


def _import_cn_highlight_words(student_id: int, data: dict, semester: str) -> dict:
    """导入课文高亮词语 + 课文全文（双轨入库）"""
    words = data.get('words', [])
    source_text = data.get('source_text', '')
    lesson_title = data.get('lesson_title', '') or ''
    lesson_number = data.get('lesson_number')

    result = {'words': 0, 'text': False, 'total': 0}

    # 轨道1：词语入库
    if words:
        r = batch_import_highlight_words(
            student_id, words, semester,
            lesson_title=lesson_title,
            lesson_number=lesson_number
        )
        result['words'] = r.get('total', 0)

    # 轨道2：课文全文入库
    if source_text and source_text != 'null':
        page_number = data.get('page_number')
        r = save_lesson_text(
            student_id, semester, source_text,
            lesson_title=lesson_title,
            lesson_number=lesson_number,
            page_number=page_number
        )
        result['text'] = r.get('success', False)

    result['total'] = result['words'] + (1 if result['text'] else 0)

    # 预习下一页裁剪：记录last_page_imported供前端提示
    if data.get('page_number'):
        from flask import session
        session['last_page_imported'] = data['page_number']

    return result


@parent_bp.route('/settings/<int:student_id>', methods=['GET', 'POST'])
def settings(student_id):
    """家长出题设置页面：当前课号、难度偏好、学期"""
    if not session.get('parent_logged_in'):
        return redirect(url_for('auth.parent_login'))

    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        flash('学生不存在', 'error')
        return redirect(url_for('parent.dashboard'))

    from services.settings_service import get_student_settings, update_student_settings
    all_students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())

    if request.method == 'POST':
        current_lesson = request.form.get('current_lesson', type=int) or 1
        difficulty_pref = request.form.get('difficulty_pref', type=int) or 3
        semester = request.form.get('semester', '3下')
        update_student_settings(student_id,
                                current_lesson=current_lesson,
                                difficulty_pref=difficulty_pref,
                                semester=semester)
        flash('出题设置已保存', 'success')
        return redirect(url_for('parent.settings', student_id=student_id))

    settings = get_student_settings(student_id)
    return render_template('parent/settings.html',
                           student=student,
                           settings=settings,
                           students=all_students,
                           is_own_child=True)
