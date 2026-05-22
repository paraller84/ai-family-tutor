"""AI家庭教师 — 学生端路由（原生sqlite3）

## 功能索引

| 路由 | 方法 | 用途 |
|------|------|------|
| /home | GET | 学生首页（含练习入口+🗑️清除今日记录按钮） |
| /practice/start/<subject>/<mode> | GET | 开始练习（daily/challenge/exam） |
| /practice/<session_id> | GET | 逐题作答（看拼音写词语有拼音标签） |
| /practice/answer/<session_id> | POST | 提交单题答案 |
| /practice/clear-today | GET | 🗑️ 清除今日做题记录+错题+重置计划 |
| /result/<session_id> | GET | 练习结果页 |
| /checkin | POST | 每日打卡 |
| /report | GET | 学习报告 |
| /history | GET | 学习历史 |
| /wrong-book | GET | 错题本 |

注：clear-today 功能已实现完整（含错题+旧记录），学生首页已有入口按钮。
"""
import json
from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash, jsonify)
from db import get_db, dict_from_row, dicts_from_rows
from models import TITLES, COIN_REWARDS, COIN_SPEND
from services.practice_engine import (start_practice, get_current_question,
                                        submit_answer, get_session_report)
from services.library_service import (get_today_schedule, get_schedule_detail,
                                       submit_schedule_answer, get_schedule_result)
from services.coin_service import get_balance, add_coins
from services.report_service import get_student_stats, get_knowledge_graph
from services.ocr_service import correct as ocr_correct
from services.student_service import (
    get_monthly_checkins, get_chinese_subject_stats,
    get_lessons_grouped_by_unit, get_calendar_day_detail,
    save_photo_correction as svc_save_photo_correction
)

student_bp = Blueprint('student', __name__, url_prefix='/student')


@student_bp.context_processor
def inject_student():
    """自动注入当前学生信息到所有学生端模板"""
    import datetime as dt
    student_id = session.get('student_id')
    if not student_id:
        return {}
    
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return {}
    
    # 今日统计（含连续天数）
    today_stats = get_student_stats(student_id)
    
    return {
        'student': student,
        '_streak_days': today_stats.get('streak_days', 0),
    }


def require_student():
    """检查学生登录状态"""
    student_id = session.get('student_id')
    if not student_id:
        flash('请先选择学生', 'warning')
        return redirect(url_for('auth.entry'))
    return None


@student_bp.route('/home')
def home():
    """学生今日首页"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        session.pop('student_id', None)
        return redirect(url_for('auth.entry'))

    # 今日练习计划（从 practice_schedule 读取）
    today_schedules = get_today_schedule(student_id)

    # 获取今日统计
    today_stats = get_student_stats(student_id)
    
    # 按类型分组排期
    unit_tests_from_schedule = [s for s in today_schedules if s.get('practice_type') == 'unit_test']
    daily_practices = [s for s in today_schedules if s.get('practice_type') == 'daily']
    lesson_practices = [s for s in today_schedules if s.get('practice_type') not in ('unit_test', 'daily')]
    
    # 此外：直接从 practice_library 查所有可用单元测验（即使排程在未来日期）
    lib_unit_tests = dicts_from_rows(db.execute(
        "SELECT pl.*, ps.id as schedule_id, ps.status as schedule_status, ps.schedule_date "
        "FROM practice_library pl "
        "LEFT JOIN practice_schedule ps ON ps.library_id=pl.id AND ps.student_id=? "
        "WHERE pl.student_id=? AND pl.practice_type='unit_test' "
        "ORDER BY pl.id DESC",
        (student_id, student_id)
    ).fetchall())
    
    # 规范字段名：排程数据用 id，库数据用 schedule_id → 统一用 schedule_id
    for s in unit_tests_from_schedule:
        s['schedule_id'] = s.get('schedule_id') or s.get('id')
    
    # 合并：优先用排程数据，没有排程的用库数据
    all_unit_tests = unit_tests_from_schedule + [
        lib for lib in lib_unit_tests
        if not any(s.get('library_id') == lib['id'] for s in unit_tests_from_schedule)
    ]
    
    # 获取本学期已有的所有练习类型
    all_libs = dicts_from_rows(db.execute(
        "SELECT DISTINCT practice_type, title, id FROM practice_library "
        "WHERE student_id=? ORDER BY id DESC",
        (student_id,)
    ).fetchall())
    
    recent_rows = db.execute(
        "SELECT ps.id, ps.schedule_date as started_at, pl.title, pl.practice_type as mode, pl.subject, "
        "pl.question_count as total_questions, "
        "(SELECT COUNT(*) FROM practice_records pr WHERE pr.schedule_id=ps.id AND pr.is_correct=1) as correct_count "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON pl.id=ps.library_id "
        "WHERE ps.student_id=? ORDER BY ps.schedule_date DESC LIMIT 5",
        (student_id,)
    ).fetchall()
    recent_sessions = dicts_from_rows(recent_rows)

    # 检查是否已打卡
    import datetime as dt
    today_str = dt.date.today().isoformat()
    checkin_row = db.execute(
        "SELECT id FROM daily_checkins WHERE student_id=? AND checkin_date=?",
        (student_id, today_str)
    ).fetchone()

    # v1.3 增强：月历数据
    today = dt.date.today()
    calendar_data = get_monthly_checkins(student_id, today.year, today.month)
    calendar_data['year'] = today.year
    calendar_data['month'] = today.month

    # v1.3 增强：科目统计（各科获得称号数 + 今日积分）
    subject_stats = {}
    for subj in ('chinese', 'math', 'english'):
        # 各科称号数
        title_count = db.execute(
            "SELECT COUNT(DISTINCT st.title_id) as cnt "
            "FROM student_titles st "
            "JOIN students s ON s.id=st.student_id "
            "WHERE st.student_id=? AND st.title_id LIKE ?",
            (student_id, f'%{subj}%')
        ).fetchone()['cnt'] or 0

        # 今日各科积分
        today_coins = db.execute(
            "SELECT COALESCE(SUM(amount), 0) as total "
            "FROM coin_transactions "
            "WHERE student_id=? AND subject=? AND amount>0 "
            "AND date(created_at)=?",
            (student_id, subj, today_str)
        ).fetchone()['total'] or 0

        subject_stats[subj] = {
            'title_count': title_count,
            'coins_today': today_coins,
        }

    return render_template('student/home.html',
                           student=student,
                           stats=today_stats,
                           schedules=today_schedules,
                           unit_tests=all_unit_tests,
                           daily_practices=daily_practices,
                           lesson_practices=lesson_practices,
                           recent_sessions=recent_sessions,
                           checked_in=checkin_row is not None,
                           calendar_data=calendar_data,
                           subject_stats=subject_stats)


@student_bp.route('/subject')
def subject():
    """学科选择"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return redirect(url_for('auth.entry'))

    # 今日各科练习数
    today_str = __import__('datetime').date.today().isoformat()
    today_questions = {}
    for subj in ('chinese', 'math', 'english'):
        subj_zh = {'chinese': '语文', 'math': '数学', 'english': '英语'}
        row = db.execute(
            "SELECT COALESCE(SUM(pl.question_count), 0) as cnt "
            "FROM practice_schedule ps "
            "JOIN practice_library pl ON ps.library_id=pl.id "
            "WHERE ps.student_id=? AND pl.subject=? AND ps.schedule_date=? "
            "AND ps.status IN ('assigned','in_progress','completed')",
            (student_id, subj, today_str)
        ).fetchone()
        today_questions[subj] = row['cnt'] if row else 0

    return render_template('student/subject.html', student=student,
                           today_questions=today_questions)


@student_bp.route('/mode/<subject>')
def mode(subject):
    """练习模式选择"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    return render_template('student/mode.html',
                           student=student, subject=subject)


@student_bp.route('/practice/<subject>/<mode>')
def start_practice_route(subject, mode):
    """开始练习"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    result = start_practice(student_id, subject, mode)
    if not result or 'id' not in result:
        flash(result.get('error', '开始练习失败'), 'error')
        return redirect(url_for('student.subject'))

    session_id = result['id']
    return redirect(url_for('student.question',
                            session_id=session_id, index=0))


@student_bp.route('/practice/<int:session_id>/question/<int:index>')
def question(session_id, index):
    """显示当前题目"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    row = db.execute(
        "SELECT * FROM practice_sessions WHERE id=? AND student_id=?",
        (session_id, student_id)
    ).fetchone()
    session_obj = dict_from_row(row)
    if not session_obj:
        flash('练习会话不存在', 'error')
        return redirect(url_for('student.subject'))

    q_data = get_current_question(session_id, index)
    if q_data is None:
        return redirect(url_for('student.result', session_id=session_id))

    return render_template('student/practice.html',
                           session=session_obj,
                           question=q_data,
                           index=index,
                           total=session_obj['total_questions'])


@student_bp.route('/practice/<int:session_id>/answer', methods=['POST'])
def answer(session_id):
    """提交答案"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    # 支持 JSON 和表单两种提交方式
    if request.is_json:
        data = request.get_json() or {}
    else:
        data = request.form or {}
    index = int(data.get('index', 0))
    user_answer = data.get('answer', '')

    result = submit_answer(session_id, index, user_answer)

    # 如果是表单提交，重定向到下一题或结果页
    if not request.is_json:
        next_idx = result.get('next_index')
        if next_idx is not None:
            return redirect(url_for('student.question',
                                    session_id=session_id, index=next_idx))
        else:
            return redirect(url_for('student.result', session_id=session_id))

    return jsonify(result)


@student_bp.route('/practice/<int:session_id>/result')
def result(session_id):
    """练习结果页"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    report = get_session_report(session_id)
    if not report:
        flash('报告不存在', 'error')
        return redirect(url_for('student.subject'))

    # 获取会话数据
    db = get_db()
    row = db.execute(
        "SELECT * FROM practice_sessions WHERE id=? AND student_id=?",
        (session_id, student_id)
    ).fetchone()
    session_obj = dict_from_row(row) if row else {}

    return render_template('student/result.html',
                           session=session_obj,
                           report=report)


@student_bp.route('/practice/schedule/<int:schedule_id>/start')
def start_schedule_practice(schedule_id):
    """基于 practice_schedule 开始练习"""
    return redirect(url_for('student.schedule_practice', schedule_id=schedule_id))


# ============================================================
# v5.0 练习库路线（基于 practice_schedule + practice_library）
# ============================================================

@student_bp.route('/practice/schedule/<int:schedule_id>')
def schedule_practice(schedule_id):
    """进入基于 practice_schedule 的练习"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    schedule = get_schedule_detail(schedule_id)
    if not schedule or schedule.get('student_id') != student_id:
        flash('练习计划不存在', 'error')
        return redirect(url_for('student.home'))

    # 已经有答题记录 -> 跳到上次未做的题
    from db import get_db
    db = get_db()
    answered = db.execute(
        "SELECT question_id FROM practice_records WHERE schedule_id=? AND student_id=?",
        (schedule_id, student_id)
    ).fetchall()
    answered_ids = {r['question_id'] for r in answered}
    start_index = 0
    for i, q in enumerate(schedule['questions']):
        if q['id'] not in answered_ids:
            start_index = i
            break
    else:
        return redirect(url_for('student.schedule_result', schedule_id=schedule_id))

    db.execute(
        "UPDATE practice_schedule SET status='in_progress', "
        "started_at=COALESCE(started_at, datetime('now')) WHERE id=? AND status='assigned'",
        (schedule_id,)
    )
    db.commit()

    return redirect(url_for('student.schedule_question',
                            schedule_id=schedule_id, index=start_index))


@student_bp.route('/practice/schedule/<int:schedule_id>/q/<int:index>')
def schedule_question(schedule_id, index):
    """显示练习库中的某道题"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    schedule = get_schedule_detail(schedule_id)
    if not schedule or schedule.get('student_id') != student_id:
        flash('练习计划不存在', 'error')
        return redirect(url_for('student.home'))

    questions = schedule['questions']
    if index < 0 or index >= len(questions):
        return redirect(url_for('student.schedule_result', schedule_id=schedule_id))

    q = questions[index]
    q['index'] = index
    q['total'] = len(questions)

    return render_template('student/schedule_practice.html',
                           schedule=schedule, question=q,
                           index=index, total=len(questions))


@student_bp.route('/practice/schedule/<int:schedule_id>/answer', methods=['POST'])
def schedule_answer(schedule_id):
    """提交练习库答案"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    if request.is_json:
        data = request.get_json() or {}
    else:
        data = request.form or {}

    question_id = int(data.get('question_id', 0))
    user_answer = data.get('answer', '').strip()

    db = get_db()
    q = db.execute("SELECT * FROM question_bank WHERE id=?", (question_id,)).fetchone()
    if not q:
        return jsonify({'error': '题目不存在'}), 404

    correct_answer = (q['answer'] or '').strip()
    
    # 组词造句宽松匹配：只需包含关键词即可
    if q['question_type'] == 'sentence_form':
        keyword = correct_answer
        is_correct = keyword in user_answer
    else:
        is_correct = user_answer == correct_answer

    # ⭐ 错题本灌入：答错时写入 wrong_questions
    if not is_correct:
        existing_w = db.execute(
            "SELECT id, wrong_count FROM wrong_questions WHERE student_id=? AND question_text=?",
            (student_id, q['question_text'])
        ).fetchone()
        if existing_w:
            db.execute(
                "UPDATE wrong_questions SET wrong_count=wrong_count+1, last_wrong_at=datetime('now'), "
                "user_answer=?, mastered=0 WHERE id=?",
                (user_answer, existing_w['id'])
            )
        else:
            db.execute(
                "INSERT INTO wrong_questions (student_id, subject, question_text, correct_answer, user_answer, "
                "knowledge_point) VALUES (?, ?, ?, ?, ?, ?)",
                (student_id, q['subject'], q['question_text'], correct_answer, user_answer, q['knowledge_point'])
            )
        db.commit()

    result = submit_schedule_answer(schedule_id, question_id, user_answer, is_correct, student_id)

    response_data = {
        'is_correct': is_correct,
        'correct_answer': correct_answer,
        'answer_char_count': len(correct_answer),
        'done': result.get('done', False),
        'next_index': int(data.get('index', 0)) + 1,
    }

    if not request.is_json:
        if response_data['done']:
            try:
                from services.report_v2_service import generate_agent_analysis
                generate_agent_analysis(schedule_id, student_id)
            except Exception:
                pass
            return redirect(url_for('student.schedule_report_v2', schedule_id=schedule_id))
        return redirect(url_for('student.schedule_question',
                                schedule_id=schedule_id, index=response_data['next_index']))

    if response_data['done']:
        try:
            from services.report_v2_service import generate_agent_analysis
            generate_agent_analysis(schedule_id, student_id)
        except Exception:
            pass

    return jsonify(response_data)


@student_bp.route('/practice/schedule/<int:schedule_id>/result')
def schedule_result(schedule_id):
    """练习结果页"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    report = get_schedule_result(schedule_id, student_id)
    if not report:
        flash('报告不存在', 'error')
        return redirect(url_for('student.home'))

    return render_template('student/schedule_result.html', report=report)


@student_bp.route('/schedule/<int:schedule_id>/report')
def schedule_report_v2_new(schedule_id):
    """v2 Agent分析报告页（设计规范路径）"""
    return schedule_report_v2(schedule_id)

@student_bp.route('/schedule/<int:schedule_id>/v2/result')
def schedule_report_v2(schedule_id):
    """v2 Agent分析报告页"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    report = get_schedule_result(schedule_id, student_id)
    if not report:
        flash('报告不存在', 'error')
        return redirect(url_for('student.home'))

    # 解析 agent_analysis JSON
    import json
    analysis = {}
    aa = report['schedule'].get('agent_analysis') if report.get('schedule') else None
    if aa:
        try:
            analysis = json.loads(aa) if isinstance(aa, str) else aa
        except Exception:
            analysis = {}
    report['analysis'] = analysis

    subject_map = {'chinese': '语文', 'math': '数学', 'english': '英语'}
    return render_template('student/report_v2.html', report=report, subject_map=subject_map)


@student_bp.route('/history')
def history():
    """练习历史"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))
    db = get_db()
    rows = db.execute(
        "SELECT ps.*, pl.title, pl.practice_type, pl.subject, pl.question_count "
        "FROM practice_schedule ps "
        "JOIN practice_library pl ON ps.library_id=pl.id "
        "WHERE ps.student_id=? ORDER BY ps.schedule_date DESC LIMIT 20",
        (student_id,)
    ).fetchall()
    histories = dicts_from_rows(rows)
    # 计算每项的正确率
    for h in histories:
        record = db.execute(
            "SELECT COUNT(*) as total, SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END) as correct "
            "FROM practice_records WHERE schedule_id=?",
            (h['id'],)
        ).fetchone()
        if record and record['total'] > 0:
            h['_accuracy'] = round(record['correct'] / record['total'] * 100, 1)
        else:
            h['_accuracy'] = None
    return render_template('student/history.html', histories=histories)


@student_bp.route('/report/learning')
def learning_report():
    """每课掌握情况 + 错误字词统计"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    semester = '3下'  # 默认学期

    # 1. 每课掌握情况
    lesson_stats = dicts_from_rows(db.execute("""
        SELECT
          qb.lesson_number,
          tl.lesson_title,
          SUM(CASE WHEN pr.is_correct = 1 THEN 1 ELSE 0 END) as correct_count,
          SUM(CASE WHEN pr.is_correct = 0 THEN 1 ELSE 0 END) as wrong_count,
          COUNT(pr.id) as total_attempts
        FROM practice_records pr
        JOIN question_bank qb ON pr.question_id = qb.id
        LEFT JOIN textbook_lessons tl
          ON tl.lesson_number = qb.lesson_number AND tl.semester = ?
        WHERE pr.student_id = ? AND qb.lesson_number IS NOT NULL
        GROUP BY qb.lesson_number
        ORDER BY qb.lesson_number
    """, (semester, student_id)).fetchall())

    for s in lesson_stats:
        s['accuracy'] = round(s['correct_count'] / s['total_attempts'] * 100, 1) if s['total_attempts'] > 0 else 0

    # 2. 错误字词排行（按错误次数降序）
    wrong_words = dicts_from_rows(db.execute("""
        SELECT
          qb.lesson_number,
          tl.lesson_title as lesson_name,
          qb.question_text,
          qb.answer,
          qb.question_type,
          COUNT(pr.id) as wrong_count,
          MAX(pr.answered_at) as last_wrong_at
        FROM practice_records pr
        JOIN question_bank qb ON pr.question_id = qb.id
        LEFT JOIN textbook_lessons tl
          ON tl.lesson_number = qb.lesson_number AND tl.semester = ?
        WHERE pr.student_id = ? AND pr.is_correct = 0 AND qb.lesson_number IS NOT NULL
        GROUP BY pr.question_id
        ORDER BY wrong_count DESC, last_wrong_at DESC
        LIMIT 50
    """, (semester, student_id)).fetchall())

    # 3. 题型分布统计
    type_stats = dicts_from_rows(db.execute("""
        SELECT
          qb.question_type,
          COUNT(pr.id) as total_attempts,
          SUM(CASE WHEN pr.is_correct = 1 THEN 1 ELSE 0 END) as correct_count,
          ROUND(AVG(CASE WHEN pr.is_correct = 1 THEN 100.0 ELSE 0 END), 1) as accuracy
        FROM practice_records pr
        JOIN question_bank qb ON pr.question_id = qb.id
        WHERE pr.student_id = ?
        GROUP BY qb.question_type
        ORDER BY total_attempts DESC
    """, (student_id,)).fetchall())

    type_labels = {
        'pinyin_to_word': '看拼音写词语',
        'choose_pinyin': '选择正确读音',
        'fill_blank': '填空题',
        'write_char': '写汉字',
        'sentence_form': '组词造句',
    }

    # 4. 字词知识图谱：每课会认字+会写字+词语的掌握情况
    kp_stats = dicts_from_rows(db.execute("""
        SELECT
          qb.lesson_number,
          qb.question_type,
          qb.answer,
          SUM(CASE WHEN pr.is_correct = 1 THEN 1 ELSE 0 END) as correct_count,
          COUNT(pr.id) as total_attempts
        FROM practice_records pr
        JOIN question_bank qb ON pr.question_id = qb.id
        WHERE pr.student_id = ? AND qb.lesson_number IS NOT NULL
        GROUP BY qb.lesson_number, qb.answer, qb.question_type
        ORDER BY qb.lesson_number, correct_count DESC
    """, (student_id,)).fetchall())

    # 5. 每课字词总表（用于知识图谱展示）
    lesson_kp = {}
    for s in lesson_stats:
        lesson_num = s['lesson_number']
        # 该课会认字
        chars_recognize = dicts_from_rows(db.execute("""
            SELECT tc.char, tc.pinyin
            FROM textbook_chars tc
            JOIN textbook_lessons tl ON tc.lesson_id = tl.id
            WHERE tl.lesson_number = ? AND tc.char_type = 'recog'
        """, (lesson_num,)).fetchall())
        # 该课会写字
        chars_write = dicts_from_rows(db.execute("""
            SELECT tc.char, tc.pinyin
            FROM textbook_chars tc
            JOIN textbook_lessons tl ON tc.lesson_id = tl.id
            WHERE tl.lesson_number = ? AND tc.char_type = 'write'
        """, (lesson_num,)).fetchall())
        # 该课词语
        words = dicts_from_rows(db.execute("""
            SELECT tw.word, tw.pinyin
            FROM textbook_words tw
            JOIN textbook_lessons tl ON tw.lesson_id = tl.id
            WHERE tl.lesson_number = ?
        """, (lesson_num,)).fetchall())
        lesson_kp[lesson_num] = {
            'recognize_chars': chars_recognize,
            'write_chars': chars_write,
            'words': words,
        }

    # 6. 总体统计
    total_stats = db.execute("""
        SELECT
          COUNT(DISTINCT qb.lesson_number) as lesson_count,
          COUNT(pr.id) as total_attempts,
          SUM(CASE WHEN pr.is_correct = 1 THEN 1 ELSE 0 END) as total_correct
        FROM practice_records pr
        JOIN question_bank qb ON pr.question_id = qb.id
        WHERE pr.student_id = ? AND qb.lesson_number IS NOT NULL
    """, (student_id,)).fetchone()
    total_stats = dict_from_row(total_stats)
    total_stats['overall_accuracy'] = round(
        total_stats['total_correct'] / total_stats['total_attempts'] * 100, 1
    ) if total_stats['total_attempts'] > 0 else 0

    # 学生信息
    student = dict_from_row(db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone())

    return render_template('student/learning_report.html',
                         student=student,
                         lesson_stats=lesson_stats,
                         wrong_words=wrong_words,
                         total_stats=total_stats,
                         type_stats=type_stats,
                         type_labels=type_labels,
                         lesson_kp=lesson_kp,
                         kp_stats=kp_stats)


@student_bp.route('/wrong-book')
def wrong_book():
    """错题本"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    wrongs = dicts_from_rows(db.execute(
        "SELECT * FROM wrong_questions WHERE student_id=? AND mastered=0 "
        "ORDER BY last_wrong_at DESC LIMIT 50",
        (student_id,)
    ).fetchall())
    return render_template('student/wrong_book.html', wrongs=wrongs)


@student_bp.route('/knowledge-graph')
def knowledge_graph():
    """知识图谱"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    graph_data = {}
    for subj in ('math', 'english', 'chinese'):
        graph_data[subj] = get_knowledge_graph(student_id, subj)
    return render_template('student/knowledge_graph.html', graph_data=graph_data, subject='chinese')


@student_bp.route('/honor-wall')
def honor_wall():
    """荣誉墙"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    student = dict_from_row(row)
    if not student:
        return redirect(url_for('auth.entry'))
    return render_template('student/honor_wall.html', student=student)


@student_bp.route('/honor-list')
def honor_list():
    """荣誉列表"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))
    return render_template('student/honor_list.html')


@student_bp.route('/coin-rules')
def coin_rules():
    """积分规则"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))
    return render_template('student/coin_rules.html')


@student_bp.route('/coin-shop', methods=['GET', 'POST'])
def coin_shop():
    """积分商城"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())

    if request.method == 'POST':
        item = request.form.get('item', '')
        if item == 'game_30min' and student['coins'] >= 200:
            db.execute(
                "INSERT INTO coin_approvals (student_id, item_name, cost) VALUES (?,?,?)",
                (student_id, '30分钟游戏时间', 200)
            )
            db.commit()
            flash('兑换申请已提交，等待家长审核', 'success')
            return redirect(url_for('student.coin_shop'))
        elif item == 'extra_tv' and student['coins'] >= 150:
            db.execute(
                "INSERT INTO coin_approvals (student_id, item_name, cost) VALUES (?,?,?)",
                (student_id, '额外30分钟电视', 150)
            )
            db.commit()
            flash('兑换申请已提交，等待家长审核', 'success')
            return redirect(url_for('student.coin_shop'))
        flash('积分不足或物品不存在', 'error')

    approvals = dicts_from_rows(db.execute(
        "SELECT * FROM coin_approvals WHERE student_id=? "
        "AND (status IS NULL OR status = 'pending') ORDER BY created_at DESC LIMIT 10",
        (student_id,)
    ).fetchall())

    return render_template('student/coin_shop.html',
                           student=student, approvals=approvals)


@student_bp.route('/handwriting-demo')
def handwriting_demo():
    """手写练习演示页面（原型）"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))
    return render_template('student/handwriting_demo.html')


@student_bp.route('/practice/clear-today')
def clear_today_records():
    """清除今天的做题记录（含错题记录），重置练习计划状态为 assigned"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    import datetime as dt
    today = dt.date.today().isoformat()
    db = get_db()

    # 1. 找出今天的 practice_schedule
    sched_ids = [
        r['id'] for r in db.execute(
            "SELECT id FROM practice_schedule WHERE student_id=? AND schedule_date=?",
            (student_id, today)
        ).fetchall()
    ]

    if sched_ids:
        placeholders = ','.join('?' * len(sched_ids))

        # 2. 删除 practice_records
        deleted = db.execute(
            f"DELETE FROM practice_records WHERE schedule_id IN ({placeholders})",
            sched_ids
        ).rowcount

        # 3. 重置 practice_schedule 状态
        db.execute(
            f"UPDATE practice_schedule SET status='assigned', started_at=NULL, completed_at=NULL "
            f"WHERE id IN ({placeholders})",
            sched_ids
        )
    else:
        deleted = 0

    # 4. 清除今日生成的错题记录
    wrong_deleted = db.execute(
        "DELETE FROM wrong_questions WHERE student_id=? AND date(last_wrong_at)=?",
        (student_id, today)
    ).rowcount

    # 5. 清除旧系统 session 和 answers
    old_ids = [
        r['id'] for r in db.execute(
            "SELECT id FROM practice_sessions WHERE student_id=? AND date(started_at)=?",
            (student_id, today)
        ).fetchall()
    ]
    if old_ids:
        old_placeholders = ','.join('?' * len(old_ids))
        db.execute(
            f"DELETE FROM practice_answers WHERE session_id IN ({old_placeholders})",
            old_ids
        )
        db.execute(
            f"DELETE FROM practice_sessions WHERE id IN ({old_placeholders})",
            old_ids
        )
        deleted += 1  # signal that old records were also cleared

    db.commit()

    flash(f'已清除今日做题记录（含错题）', 'success')
    return redirect(url_for('student.home'))


@student_bp.route('/checkin', methods=['POST'])
def checkin():
    """打卡"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    db = get_db()
    import datetime as dt
    today_str = dt.date.today().isoformat()
    existing = db.execute(
        "SELECT id FROM daily_checkins WHERE student_id=? AND checkin_date=?",
        (student_id, today_str)
    ).fetchone()
    if existing:
        return jsonify({'checked_in': True, 'ok': True, 'msg': '今天已打卡', 'already': True})

    db.execute(
        "INSERT INTO daily_checkins (student_id, checkin_date) VALUES (?, ?)",
        (student_id, today_str)
    )
    db.commit()

    from services.coin_service import add_coins
    add_coins(student_id, 5, 'daily_checkin', '每日打卡奖励')

    return jsonify({'checked_in': True, 'ok': True, 'msg': '打卡成功！+5积分', 'already': False})


@student_bp.route('/logout')
def logout():
    """学生退出"""
    session.pop('student_id', None)
    session.pop('student_name', None)
    return redirect(url_for('auth.entry'))


# ============================================================
# v1.3 学生端增强路由
# ============================================================


@student_bp.route('/chinese')
def chinese():
    """语文科目页（4卡片数据）"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())
    if not student:
        return redirect(url_for('auth.entry'))

    # 4卡片统计数据
    stats = get_chinese_subject_stats(student_id)

    return render_template('student/chinese.html',
                           student=student, stats=stats)


@student_bp.route('/daily-practice')
def daily_practice():
    """日常练习列表页（今日 + 过去分组）"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())
    if not student:
        return redirect(url_for('auth.entry'))

    # 查询所有日常练习
    import datetime as dt
    today_str = dt.date.today().isoformat()

    all_practices = dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject,
               pl.question_count, pl.coverage
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id=pl.id
        WHERE ps.student_id=? AND pl.subject='chinese'
          AND pl.practice_type='daily'
        ORDER BY ps.schedule_date DESC, ps.id DESC
    """, (student_id,)).fetchall())

    # 为每个练习计算正确率
    for p in all_practices:
        record = db.execute(
            "SELECT COUNT(*) as total, SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END) as correct "
            "FROM practice_records WHERE schedule_id=?",
            (p['id'],)
        ).fetchone()
        p['_total'] = record['total'] if record else 0
        p['_correct'] = record['correct'] if record else 0
        p['_accuracy'] = round(p['_correct'] / max(p['_total'], 1) * 100, 1)

    # 按日期分组
    today_practices = [p for p in all_practices if p['schedule_date'] == today_str]
    past_practices = [p for p in all_practices if p['schedule_date'] != today_str]

    return render_template('student/daily_practice.html',
                           student=student,
                           today_list=today_practices,
                           past_list=past_practices)


@student_bp.route('/course-practice')
def course_practice():
    """课程练习列表页（按单元分组）"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())
    if not student:
        return redirect(url_for('auth.entry'))

    semester = db.execute(
        "SELECT COALESCE(semester, '3下') as sem FROM student_settings WHERE student_id=?",
        (student_id,)
    ).fetchone()
    semester = semester['sem'] if semester else '3下'

    # 获取教材单元
    units = dicts_from_rows(db.execute(
        "SELECT * FROM textbook_units WHERE student_id=? AND semester=? ORDER BY unit_number",
        (student_id, semester)
    ).fetchall())

    # 获取课文列表
    lessons = dicts_from_rows(db.execute(
        "SELECT * FROM textbook_lessons WHERE student_id=? AND semester=? ORDER BY lesson_number",
        (student_id, semester)
    ).fetchall())

    # 按单元分组
    unit_groups = []
    for unit in units:
        unit_lessons = [l for l in lessons if l.get('unit_id') == unit['id']]
        # 统计每课是否有练习计划
        for l in unit_lessons:
            schedule = db.execute(
                "SELECT ps.id, ps.status FROM practice_schedule ps "
                "JOIN practice_library pl ON ps.library_id=pl.id "
                "JOIN practice_library_questions plq ON plq.library_id=pl.id "
                "JOIN question_bank qb ON plq.question_id=qb.id "
                "WHERE ps.student_id=? AND qb.lesson_number=? "
                "LIMIT 1",
                (student_id, l['lesson_number'])
            ).fetchone()
            l['_has_practice'] = schedule is not None
            l['_schedule_status'] = schedule['status'] if schedule else None

        unit_groups.append({
            'unit_number': unit['unit_number'],
            'unit_name': unit['unit_name'],
            'lessons': unit_lessons,
        })

    return render_template('student/course_practice.html',
                           student=student,
                           units=unit_groups)


@student_bp.route('/unit-practice')
def unit_practice():
    """单元练习列表页（含状态）"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())
    if not student:
        return redirect(url_for('auth.entry'))

    semester = db.execute(
        "SELECT COALESCE(semester, '3下') as sem FROM student_settings WHERE student_id=?",
        (student_id,)
    ).fetchone()
    semester = semester['sem'] if semester else '3下'

    # 获取单元练习（practice_type='unit_test' 的练习计划）
    unit_practices = dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject,
               pl.question_count, pl.coverage
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id=pl.id
        WHERE ps.student_id=? AND pl.subject='chinese'
          AND pl.practice_type='unit_test'
        ORDER BY ps.schedule_date DESC, ps.id DESC
    """, (student_id,)).fetchall())

    # 补充：从 practice_library 中获取未排程的单元练习
    lib_units = dicts_from_rows(db.execute("""
        SELECT pl.*, NULL as schedule_date, 'assigned' as status,
               NULL as started_at, NULL as completed_at
        FROM practice_library pl
        WHERE pl.student_id=? AND pl.subject='chinese'
          AND pl.practice_type='unit_test'
          AND pl.id NOT IN (
              SELECT library_id FROM practice_schedule WHERE student_id=?
          )
        ORDER BY pl.id DESC
    """, (student_id, student_id)).fetchall())

    all_units = unit_practices + lib_units

    # 为每个单元练习计算正确率
    for u in all_units:
        schedule_id = u.get('id')
        if schedule_id:
            record = db.execute(
                "SELECT COUNT(*) as total, SUM(CASE WHEN is_correct=1 THEN 1 ELSE 0 END) as correct "
                "FROM practice_records WHERE schedule_id=?",
                (schedule_id,)
            ).fetchone()
            u['_total'] = record['total'] if record and record['total'] else 0
            u['_correct'] = record['correct'] if record and record['correct'] else 0
            u['_accuracy'] = round(u['_correct'] / max(u['_total'], 1) * 100, 1)
        else:
            u['_total'] = 0
            u['_correct'] = 0
            u['_accuracy'] = 0

    return render_template('student/unit_practice.html',
                           student=student,
                           units=all_units)


@student_bp.route('/calendar')
def calendar():
    """学习日历月视图"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())
    if not student:
        return redirect(url_for('auth.entry'))

    import datetime as dt
    today = dt.date.today()

    # 获取本月打卡+练习数据
    calendar_data = get_monthly_checkins(student_id, today.year, today.month)

    return render_template('student/calendar.html',
                           student=student,
                           year=today.year,
                           month=today.month,
                           month_name=f'{today.year}年{today.month}月',
                           calendar=calendar_data)


@student_bp.route('/calendar/<int:year>/<int:month>')
def calendar_api(year, month):
    """日历数据API（JSON）"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    if month < 1 or month > 12:
        return jsonify({'error': '月份无效'}), 400

    calendar_data = get_monthly_checkins(student_id, year, month)

    return jsonify({
        'year': year,
        'month': month,
        'days': calendar_data['days'],
        'total': calendar_data['total'],
        'done': calendar_data['done'],
    })


@student_bp.route('/photo-correction')
def photo_correction():
    """拍照批改页面"""
    student_id = session.get('student_id')
    if not student_id:
        return redirect(url_for('auth.entry'))

    db = get_db()
    student = dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=?", (student_id,)
    ).fetchone())
    if not student:
        return redirect(url_for('auth.entry'))

    return render_template('student/photo_correction.html',
                           student=student)


@student_bp.route('/photo-correction/upload', methods=['POST'])
def photo_correction_upload():
    """拍照上传 + OCR批改"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    subject = request.form.get('subject', 'chinese')
    if subject not in ('chinese', 'math', 'english'):
        return jsonify({'error': '不支持的科目'}), 400

    # 获取上传的图片
    if 'photo' not in request.files:
        return jsonify({'error': '未上传图片'}), 400

    photo = request.files['photo']
    if photo.filename == '':
        return jsonify({'error': '未选择图片'}), 400

    # 读取图片数据
    image_data = photo.read()

    # 调用 OCR 批改服务
    result = svc_save_photo_correction(student_id, subject, image_data)

    if not result.get('success'):
        return jsonify({'error': result.get('error', '批改失败')}), 500

    return jsonify({
        'success': True,
        'items': result['items'],
        'summary': result['summary'],
        'wrong_saved': result['wrong_saved'],
    })
