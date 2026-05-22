"""AI家庭教师 — 语文管理 Blueprint (v6 重构)"""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from db import get_db, dict_from_row, dicts_from_rows
from datetime import datetime, date, timedelta
import json

chinese_bp = Blueprint('chinese', __name__,
                       url_prefix='/parent/chinese/<int:student_id>',
                       template_folder='../templates/parent/chinese')

def _require_parent():
    if not session.get('parent_logged_in'):
        flash('请先进行家长身份验证', 'warning')
        return None
    return True

def _get_student(student_id):
    db = get_db()
    return dict_from_row(db.execute(
        "SELECT * FROM students WHERE id=? AND is_active=1",
        (student_id,)).fetchone())

# ---- 语文管理仪表盘 ----
@chinese_bp.route('/')
def dashboard(student_id):
    '''语文管理主页 — 按7图标原型设计重写'''
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        flash('学生不存在', 'error')
        return redirect(url_for('parent.dashboard'))
    db = get_db()

    # 7图标数据
    char_count = db.execute(
        "SELECT COUNT(*) as c FROM chinese_chars WHERE student_id=?",
        (student_id,)).fetchone()['c']
    word_count = db.execute(
        "SELECT COUNT(*) as c FROM chinese_words WHERE student_id=?",
        (student_id,)).fetchone()['c']
    tb_char_count = db.execute(
        "SELECT COUNT(DISTINCT tc.char) as c FROM textbook_chars tc "
        "JOIN textbook_lessons tl ON tc.lesson_id=tl.id "
        "WHERE tc.student_id=?", (student_id,)).fetchone()['c']
    tb_word_count = db.execute(
        "SELECT COUNT(DISTINCT tw.word) as c FROM textbook_words tw "
        "JOIN textbook_lessons tl ON tw.lesson_id=tl.id "
        "WHERE tw.student_id=?", (student_id,)).fetchone()['c']
    # 古诗/课文 — 当前无 lesson_type 字段，均为课文
    text_count = db.execute(
        "SELECT COUNT(*) as c FROM textbook_lessons WHERE student_id=?",
        (student_id,)).fetchone()['c']
    poem_count = 0
    paper_count = db.execute(
        "SELECT COUNT(*) as c FROM exam_papers WHERE student_id=?",
        (student_id,)).fetchone()['c']
    qb_count = db.execute(
        "SELECT COUNT(*) as c FROM question_bank WHERE student_id=? AND subject='chinese' AND status='active'",
        (student_id,)).fetchone()['c']
    lib_count = db.execute(
        "SELECT COUNT(*) as c FROM practice_library WHERE student_id=? AND subject='chinese'",
        (student_id,)).fetchone()['c']

    # 练习卷分类统计
    lib_breakdown = dicts_from_rows(db.execute(
        "SELECT practice_type, COUNT(*) as cnt FROM practice_library "
        "WHERE student_id=? AND subject='chinese' GROUP BY practice_type",
        (student_id,)).fetchall())
    bd_map = {r['practice_type']: r['cnt'] for r in lib_breakdown}

    # 学生设置
    settings_row = db.execute(
        "SELECT * FROM student_settings WHERE student_id=?",
        (student_id,)).fetchone()
    settings = dict_from_row(settings_row) if settings_row else {}
    semester_val = settings.get('semester', '3下')
    current_lesson = settings.get('current_lesson', 1)

    # 计算当前单元 — 通过 textbook_lessons.unit_id → textbook_units
    lesson_row = db.execute(
        "SELECT unit_id FROM textbook_lessons WHERE student_id=? AND lesson_number=?",
        (student_id, current_lesson)).fetchone()
    current_unit = f'第{current_lesson}课'
    if lesson_row and lesson_row['unit_id']:
        urow = db.execute(
            "SELECT unit_number, unit_name FROM textbook_units WHERE id=?",
            (lesson_row['unit_id'],)).fetchone()
        if urow:
            current_unit = f'第{urow["unit_number"]}单元 · {urow["unit_name"]}'

    # 可用学期列表
    semesters = dicts_from_rows(db.execute(
        "SELECT DISTINCT semester FROM student_settings WHERE student_id=? AND semester IS NOT NULL",
        (student_id,)).fetchall())
    if not semesters:
        semesters = [{'semester': '3下'}]

    return render_template('dashboard.html', student=student,
        settings=settings,
        char_count=char_count + tb_char_count,
        word_count=word_count + tb_word_count,
        poem_count=poem_count, text_count=text_count,
        paper_count=paper_count, qb_count=qb_count,
        lib_count=lib_count,
        lib_breakdown=bd_map,
        semester=semester_val, current_lesson=current_lesson,
        current_unit=current_unit, semesters=semesters)

# ---- 内容管理 ----
@chinese_bp.route('/content')
def content(student_id):
    '''内容管理 — 按原型重写（5类入口）'''
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    settings = dict_from_row(db.execute(
        "SELECT * FROM student_settings WHERE student_id=?",
        (student_id,)).fetchone()) or {}
    semester = settings.get('semester', '未设置')
    current_lesson = settings.get('current_lesson', 1)
    return render_template('content.html', student=student,
        semester=semester, current_lesson=current_lesson)

@chinese_bp.route('/content/overview')
def content_overview(student_id):
    if not _require_parent():
        return {'error': 'unauthorized'}, 401
    db = get_db()
    chars_by_sem = dicts_from_rows(db.execute(
        "SELECT semester, recog, write_count FROM ("
        "  SELECT semester, "
        "    SUM(CASE WHEN recognition_type='recognize' THEN 1 ELSE 0 END) as recog, "
        "    SUM(CASE WHEN recognition_type='write' THEN 1 ELSE 0 END) as write_count "
        "  FROM chinese_chars WHERE student_id=? GROUP BY semester"
        ") ORDER BY semester", (student_id,)).fetchall())
    words_by_sem = dicts_from_rows(db.execute(
        "SELECT semester, COUNT(*) as cnt FROM chinese_words "
        "WHERE student_id=? GROUP BY semester ORDER BY semester",
        (student_id,)).fetchall())
    lessons = dicts_from_rows(db.execute(
        "SELECT tl.*, tu.unit_name FROM textbook_lessons tl "
        "LEFT JOIN textbook_units tu ON tl.unit_id = tu.id "
        "WHERE tl.student_id=? ORDER BY tl.semester, tl.lesson_number",
        (student_id,)).fetchall())
    return {'chars_by_sem': chars_by_sem,
            'words_by_sem': words_by_sem,
            'lessons': lessons}

# ---- 字/词语详情（新建 v5 原型） ----
@chinese_bp.route('/vocab-detail')
def vocab_detail(student_id):
    '''字词管理页 — Tab切换+搜索+三态状态'''
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()

    # 字数据：chinese_chars + 练习/错误统计
    chars = dicts_from_rows(db.execute("""
        SELECT cc.id, cc.char, cc.pinyin, cc.recognition_type,
               cc.semester, cw.lesson,
               COALESCE(pr.total_p, 0) as practice_count,
               COALESCE(wq.wrong_c, 0) as wrong_count
        FROM chinese_chars cc
        LEFT JOIN chinese_words cw ON cc.student_id=cw.student_id AND cc.char=SUBSTR(cw.word,1,1)
        LEFT JOIN (SELECT question_id, COUNT(*) as total_p FROM practice_records
                   WHERE student_id=? GROUP BY question_id) pr
            ON cc.id = pr.question_id
        LEFT JOIN (SELECT question_id, COUNT(*) as wrong_c FROM practice_records
                   WHERE student_id=? AND is_correct=0 GROUP BY question_id) wq
            ON cc.id = wq.question_id
        WHERE cc.student_id=?
        GROUP BY cc.id ORDER BY cc.created_at DESC
    """, (student_id, student_id, student_id)).fetchall())

    for c in chars:
        p = c['practice_count'] or 0
        w = c['wrong_count'] or 0
        if p == 0:
            c['status'] = 'not-started'
            c['status_label'] = '未练习'
        elif w == 0 and p >= 3:
            c['status'] = 'mastered'
            c['status_label'] = '已掌握'
        else:
            c['status'] = 'learning'
            c['status_label'] = '学习中'

    # 词语数据：chinese_words + 练习/错误统计
    words = dicts_from_rows(db.execute("""
        SELECT cw.id, cw.word, cw.pinyin, cw.lesson,
               cw.semester,
               COALESCE(pr.total_p, 0) as practice_count,
               COALESCE(wq.wrong_c, 0) as wrong_count
        FROM chinese_words cw
        LEFT JOIN (SELECT question_id, COUNT(*) as total_p FROM practice_records
                   WHERE student_id=? GROUP BY question_id) pr
            ON cw.id = pr.question_id
        LEFT JOIN (SELECT question_id, COUNT(*) as wrong_c FROM practice_records
                   WHERE student_id=? AND is_correct=0 GROUP BY question_id) wq
            ON cw.id = wq.question_id
        WHERE cw.student_id=?
        ORDER BY cw.lesson, cw.word
    """, (student_id, student_id, student_id)).fetchall())

    for w in words:
        p = w['practice_count'] or 0
        wc = w['wrong_count'] or 0
        if p == 0:
            w['status'] = 'not-started'
            w['status_label'] = '未练习'
        elif wc == 0 and p >= 3:
            w['status'] = 'mastered'
            w['status_label'] = '已掌握'
        else:
            w['status'] = 'learning'
            w['status_label'] = '学习中'

    return render_template('vocab_detail.html',
        student=student, chars=chars, words=words,
        total_chars=len(chars), total_words=len(words))

# ---- 题库审查 ----
@chinese_bp.route('/question-bank')
def question_bank(student_id):
    '''题库审查 — 按原型增强'''
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    qtype = request.args.get('type', '')
    source_filter = request.args.get('source', '')
    status = request.args.get('status', '')
    difficulty = request.args.get('difficulty', '')
    page = int(request.args.get('page', 1))
    per_page = 20
    where = ["student_id=? AND subject='chinese'"]
    params = [student_id]
    if qtype:
        where.append("question_type=?")
        params.append(qtype)
    if source_filter == 'regular':
        where.append("source IS NULL OR source='' OR source='ai_generated'")
    elif source_filter == 'ai':
        where.append("source='exam' OR source='exercise'")
    if status:
        where.append("status=?")
        params.append(status)
    if difficulty:
        if difficulty.isdigit():
            where.append("difficulty_assigned=?")
            params.append(int(difficulty))
    where_clause = " AND ".join(where)

    # 统计
    qb_total = db.execute(
        "SELECT COUNT(*) as c FROM question_bank WHERE student_id=? AND subject='chinese'",
        (student_id,)).fetchone()['c']
    regular_count = db.execute(
        "SELECT COUNT(*) as c FROM question_bank WHERE student_id=? AND subject='chinese' "
        "AND (source IS NULL OR source='' OR source='ai_generated')",
        (student_id,)).fetchone()['c']
    ai_count = qb_total - regular_count

    total = db.execute(
        f"SELECT COUNT(*) as c FROM question_bank WHERE {where_clause}",
        params).fetchone()['c']
    questions = dicts_from_rows(db.execute(f"""
        SELECT * FROM question_bank WHERE {where_clause}
        ORDER BY created_at DESC LIMIT ? OFFSET ?
    """, params + [per_page, (page - 1) * per_page]).fetchall())
    for q in questions:
        if q.get('choices'):
            q['choices'] = json.loads(q['choices'])
        if q.get('coverage'):
            q['coverage'] = json.loads(q['coverage'])
    type_stats = dicts_from_rows(db.execute(
        "SELECT question_type, COUNT(*) as cnt FROM question_bank "
        "WHERE student_id=? AND subject='chinese' GROUP BY question_type ORDER BY cnt DESC",
        (student_id,)).fetchall())
    total_pages = max(1, (total + per_page - 1) // per_page)
    
    # 题型中文标签映射
    type_labels = {
        'pinyin_to_word': '看拼音写词语',
        'choose_pinyin': '会认字选读音', 
        'fill_blank': '课文填空',
        'write_char': '写汉字',
        'sentence_form': '组词造句',
        'choice': '选择题',
        'reading_comp': '阅读理解',
        'write_word': '写词语',
        'word_comp': '组词',
    }

    return render_template('question_bank.html',
        student=student, questions=questions,
        type_stats=type_stats, total=total,
        qb_total=qb_total, regular_count=regular_count, ai_count=ai_count,
        page=page, total_pages=total_pages, type_labels=type_labels,
        filters={'qtype': qtype, 'source': source_filter, 'status': status, 'difficulty': difficulty})

@chinese_bp.route('/question-bank/<int:qid>/delete', methods=['POST'])
def question_bank_delete(student_id, qid):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    db = get_db()
    db.execute("UPDATE question_bank SET status='deleted' WHERE id=? AND student_id=?",
               (qid, student_id))
    db.commit()
    flash('题目已删除', 'success')
    return redirect(url_for('chinese.question_bank', student_id=student_id))

# ---- 练习卷管理 ----
@chinese_bp.route('/papers')
def papers(student_id):
    '''练习卷管理 — 按原型增强'''
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()

    libraries = dicts_from_rows(db.execute("""
        SELECT pl.*,
          (SELECT COUNT(*) FROM practice_library_questions WHERE library_id=pl.id) as actual_questions,
          (SELECT COUNT(*) FROM practice_schedule WHERE library_id=pl.id) as schedule_count
        FROM practice_library pl
        WHERE pl.student_id=? AND pl.subject='chinese'
        ORDER BY pl.created_at DESC
    """, (student_id,)).fetchall())

    # 分类统计
    type_counts = {}
    for lib in libraries:
        t = lib['practice_type'] or 'other'
        type_counts[t] = type_counts.get(t, 0) + 1
    total = len(libraries)

    # 为每个库补充完成数据
    from datetime import date
    today = date.today().isoformat()
    for lib in libraries:
        cov = lib.get('coverage')
        lib['coverage'] = json.loads(cov) if cov and cov.startswith('{') else cov
        # 完成情况
        scheds = dicts_from_rows(db.execute(
            "SELECT status FROM practice_schedule WHERE library_id=?",
            (lib['id'],)).fetchall())
        total_sched = len(scheds)
        done_sched = sum(1 for s in scheds if s['status'] == 'completed')
        lib['total_sched'] = total_sched
        lib['done_sched'] = done_sched
        lib['progress_pct'] = round(done_sched / total_sched * 100) if total_sched > 0 else 0
        lib['is_all_done'] = done_sched == total_sched and total_sched > 0

    # 题型可用数量（添加 Modal 用）
    question_types = dicts_from_rows(db.execute(
        "SELECT question_type, COUNT(*) as cnt FROM question_bank "
        "WHERE student_id=? AND subject='chinese' AND status='active' "
        "GROUP BY question_type ORDER BY cnt DESC",
        (student_id,)).fetchall())

    return render_template('papers.html', student=student,
        libraries=libraries, total=total,
        type_counts=type_counts,
        question_types=question_types,
        today=today)

@chinese_bp.route('/papers/<int:lib_id>')
def papers_detail(student_id, lib_id):
    '''练习卷详情 — 支持 ?ajax=1 返回 JSON'''
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    library = dict_from_row(db.execute(
        "SELECT * FROM practice_library WHERE id=? AND student_id=? AND subject='chinese'",
        (lib_id, student_id)).fetchone())
    if not library:
        flash('练习卷不存在', 'error')
        return redirect(url_for('chinese.papers', student_id=student_id))
    cov = library.get('coverage')
    library['coverage'] = json.loads(cov) if cov and cov.startswith('{') else cov
    questions = dicts_from_rows(db.execute("""
        SELECT plq.sort_order, qb.id, qb.question_type, qb.question_text,
               qb.answer, qb.difficulty_assigned, qb.knowledge_point
        FROM practice_library_questions plq
        JOIN question_bank qb ON plq.question_id = qb.id
        WHERE plq.library_id=?
        ORDER BY plq.sort_order
    """, (lib_id,)).fetchall())
    for q in questions:
        if q.get('choices'):
            q['choices'] = json.loads(q['choices'])

    # AJAX 模式：返回 JSON
    if request.args.get('ajax') == '1':
        return {'title': library['title'], 'questions': [{
            'question_type': q['question_type'],
            'question_text': q['question_text'],
            'answer': q['answer'],
            'difficulty_assigned': q['difficulty_assigned'],
            'knowledge_point': q['knowledge_point'],
        } for q in questions]}

    schedules = dicts_from_rows(db.execute(
        "SELECT * FROM practice_schedule WHERE library_id=? ORDER BY schedule_date",
        (lib_id,)).fetchall())
    return render_template('papers_detail.html',
                           student=student, library=library,
                           questions=questions, schedules=schedules)

@chinese_bp.route('/papers/<int:lib_id>/delete', methods=['POST'])
def papers_delete(student_id, lib_id):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    db = get_db()
    pending = db.execute(
        "SELECT COUNT(*) as c FROM practice_schedule WHERE library_id=? AND status!='completed'",
        (lib_id,)).fetchone()['c']
    if pending > 0:
        flash(f'\u8be5\u7ec3\u4e60\u5377\u4e0b\u6709 {pending} \u4e2a\u672a\u5b8c\u6210\u7684\u7ec3\u4e60\u8ba1\u5212\uff0c\u8bf7\u5148\u5904\u7406', 'warning')
        return redirect(url_for('chinese.papers', student_id=student_id))
    db.execute("DELETE FROM practice_library_questions WHERE library_id=?", (lib_id,))
    db.execute("DELETE FROM practice_schedule WHERE library_id=?", (lib_id,))
    db.execute("DELETE FROM practice_library WHERE id=?", (lib_id,))
    db.commit()
    flash('练习卷已删除', 'success')
    return redirect(url_for('chinese.papers', student_id=student_id))

# ---- 古诗/课文详情（按原型06新建） ----
@chinese_bp.route('/poem-text')
def poem_text(student_id):
    """古诗 · 课文详情 — 双Tab+列表+Modal弹窗"""
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    
    # 所有课文 + 古诗（从 textbook_lessons + textbook_lesson_texts 读取）
    lessons = dicts_from_rows(db.execute("""
        SELECT tl.id, tl.lesson_number, tl.lesson_title,
               tu.unit_number, tu.unit_name,
               (SELECT COUNT(*) FROM textbook_chars WHERE lesson_id=tl.id) as char_count,
               (SELECT COUNT(*) FROM textbook_words WHERE lesson_id=tl.id) as word_count
        FROM textbook_lessons tl
        LEFT JOIN textbook_units tu ON tl.unit_id = tu.id
        WHERE tl.student_id=?
        ORDER BY tl.lesson_number
    """, (student_id,)).fetchall())
    
    # 读取课文内容（textbook_lesson_texts 没有 sort_order 列）
    texts = dicts_from_rows(db.execute("""
        SELECT tlt.*, tl.lesson_number, tl.lesson_title
        FROM textbook_lesson_texts tlt
        JOIN textbook_lessons tl ON tlt.lesson_id = tl.id
        WHERE tl.student_id=?
        ORDER BY tl.lesson_number, tlt.id
    """, (student_id,)).fetchall())
    for t in texts:
        # 用 lesson_title 作为标题，source_text 作为内容
        t['title'] = t['lesson_title'] or f"第{t['lesson_number']}课"
        t['content'] = t['source_text'] or ''
    
    # 古诗数据 — 目前还没有独立古诗表，使用固定古诗列表
    poems_list = [
        {'title': '元日', 'author': '王安石·宋', 'dynasty': '宋', 'lesson': '第9课',
         'content': '爆竹声中一岁除\n春风送暖入屠苏\n千门万户曈曈日\n总把新桃换旧符'},
        {'title': '清明', 'author': '杜牧·唐', 'dynasty': '唐', 'lesson': '第9课',
         'content': '清明时节雨纷纷\n路上行人欲断魂\n借问酒家何处有\n牧童遥指杏花村'},
        {'title': '九月九日忆山东兄弟', 'author': '王维·唐', 'dynasty': '唐', 'lesson': '第9课',
         'content': '独在异乡为异客\n每逢佳节倍思亲\n遥知兄弟登高处\n遍插茱萸少一人'},
        {'title': '滁州西涧', 'author': '韦应物·唐', 'dynasty': '唐', 'lesson': '第4课',
         'content': '独怜幽草涧边生\n上有黄鹂深树鸣\n春潮带雨晚来急\n野渡无人舟自横'},
    ]
    
    return render_template('poem_text.html',
                           student=student,
                           poems=poems_list,
                           texts=texts,
                           lessons=lessons,
                           total_poems=len(poems_list),
                           total_texts=len(texts))


# ---- 拍照导入（按原型重构） ----
@chinese_bp.route('/photo-import')
def photo_import(student_id):
    """拍照导入内容 — 继承parent-theme风格"""
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    students = dicts_from_rows(db.execute(
        "SELECT * FROM students WHERE is_active=1"
    ).fetchall())
    semesters_list = [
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
    return render_template('photo_import.html',
                           students=students,
                           semesters=semesters_list,
                           student_id=student_id,
                           student_name=student['name'])


# ---- 练习计划管理 ----
@chinese_bp.route('/plans')
def plans(student_id):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    today = date.today()
    if not year: year = today.year
    if not month: month = today.month
    first_day = date(year, month, 1)
    if month == 12:
        last_day = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(year, month + 1, 1) - timedelta(days=1)
    month_start = first_day.isoformat()
    month_end = last_day.isoformat()
    schedules = dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.question_count
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.student_id=? AND pl.subject='chinese'
          AND ps.schedule_date >= ? AND ps.schedule_date <= ?
        ORDER BY ps.schedule_date
    """, (student_id, month_start, month_end)).fetchall())
    sched_by_date = {}
    for s in schedules:
        d = s['schedule_date']
        if d not in sched_by_date:
            sched_by_date[d] = []
        sched_by_date[d].append(s)
    available_libs = dicts_from_rows(db.execute(
        "SELECT * FROM practice_library "
        "WHERE student_id=? AND subject='chinese' AND status='active'",
        (student_id,)).fetchall())
    calendar = []
    weekday = first_day.weekday()
    for _ in range(weekday):
        calendar.append(None)
    day = first_day
    while day <= last_day:
        ds = day.isoformat()
        calendar.append({
            'date': ds, 'day': day.day,
            'is_today': ds == today.isoformat(),
            'is_past': ds < today.isoformat(),
            'schedules': sched_by_date.get(ds, []),
            'count': len(sched_by_date.get(ds, [])),
        })
        day += timedelta(days=1)
    while len(calendar) % 7 != 0:
        calendar.append(None)
    return render_template('plans.html',
                           student=student, calendar=calendar,
                           year=year, month=month, today=today,
                           first_day=first_day, last_day=last_day,
                           available_libs=available_libs, schedules=schedules)

@chinese_bp.route('/plans/add', methods=['POST'])
def plans_add(student_id):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    library_id = request.form.get('library_id', type=int)
    schedule_date = request.form.get('schedule_date')
    if not library_id or not schedule_date:
        flash('请选择练习卷和日期', 'warning')
        return redirect(url_for('chinese.plans', student_id=student_id))
    db = get_db()
    lib = db.execute(
        "SELECT id FROM practice_library WHERE id=? AND student_id=? AND subject='chinese'",
        (library_id, student_id)).fetchone()
    if not lib:
        flash('练习卷不存在', 'error')
        return redirect(url_for('chinese.plans', student_id=student_id))
    existing = db.execute(
        "SELECT id FROM practice_schedule WHERE library_id=? AND schedule_date=?",
        (library_id, schedule_date)).fetchone()
    if existing:
        flash('该日期已有此练习卷', 'warning')
        return redirect(url_for('chinese.plans', student_id=student_id))
    db.execute(
        "INSERT INTO practice_schedule (student_id, library_id, schedule_date, status) "
        "VALUES (?, ?, ?, 'assigned')",
        (student_id, library_id, schedule_date))
    db.commit()
    flash('练习计划已创建', 'success')
    return redirect(url_for('chinese.plans', student_id=student_id))

@chinese_bp.route('/plans/<int:sched_id>/delete', methods=['POST'])
def plans_delete(student_id, sched_id):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    db = get_db()
    sched = db.execute(
        "SELECT status FROM practice_schedule WHERE id=? AND student_id=?",
        (sched_id, student_id)).fetchone()
    if not sched:
        flash('计划不存在', 'error')
        return redirect(url_for('chinese.plans', student_id=student_id))
    if sched['status'] == 'in_progress':
        flash('进行中的练习无法删除', 'warning')
        return redirect(url_for('chinese.plans', student_id=student_id))
    db.execute("DELETE FROM practice_schedule WHERE id=?", (sched_id,))
    db.commit()
    flash('练习计划已删除', 'success')
    return redirect(url_for('chinese.plans', student_id=student_id))

# ---- 出题设置 ----
@chinese_bp.route('/settings', methods=['GET', 'POST'])
def settings(student_id):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    if request.method == 'POST':
        semester = request.form.get('semester', '')
        current_lesson = request.form.get('current_lesson', type=int, default=0)
        difficulty_pref = request.form.get('difficulty_pref', 'medium')
        existing = db.execute(
            "SELECT id FROM student_settings WHERE student_id=?",
            (student_id,)).fetchone()
        if existing:
            db.execute(
                "UPDATE student_settings SET semester=?, current_lesson=?, "
                "difficulty_pref=? WHERE student_id=?",
                (semester, current_lesson, difficulty_pref, student_id))
        else:
            db.execute(
                "INSERT INTO student_settings (student_id, semester, current_lesson, difficulty_pref) "
                "VALUES (?, ?, ?, ?)",
                (student_id, semester, current_lesson, difficulty_pref))
        db.commit()
        flash('设置已保存', 'success')
        return redirect(url_for('chinese.settings', student_id=student_id))
    settings_row = db.execute(
        "SELECT * FROM student_settings WHERE student_id=?",
        (student_id,)).fetchone()
    semesters_list = dicts_from_rows(db.execute(
        "SELECT DISTINCT semester FROM chinese_chars WHERE student_id=? "
        "AND semester IS NOT NULL AND semester != \'\' ORDER BY semester",
        (student_id,)).fetchall())
    return render_template('settings.html',
                           student=student,
                           settings=dict_from_row(settings_row) if settings_row else None,
                           semesters=semesters_list)


@chinese_bp.route('/reports')
def reports(student_id):
    if not _require_parent():
        return redirect(url_for('auth.parent_login'))
    student = _get_student(student_id)
    if not student:
        return redirect(url_for('parent.dashboard'))
    db = get_db()
    end_date = date.today()
    start_date = end_date - timedelta(days=7)
    daily_stats = []
    d = start_date
    while d <= end_date:
        ds = d.isoformat()
        row = db.execute("""
            SELECT COUNT(*) as total,
                   SUM(CASE WHEN pr.is_correct=1 THEN 1 ELSE 0 END) as correct
            FROM practice_records pr
            JOIN practice_schedule ps ON pr.schedule_id = ps.id
            JOIN practice_library pl ON ps.library_id = pl.id
            WHERE pr.student_id=? AND pl.subject='chinese'
              AND ps.schedule_date=?
        """, (student_id, ds)).fetchone()
        daily_stats.append({
            'date': ds, 'day_label': d.strftime('%%m/%%d'),
            'total': row['total'] or 0, 'correct': row['correct'] or 0,
        })
        d += timedelta(days=1)
    total_practiced = db.execute("""
        SELECT COUNT(*) as c FROM practice_records pr
        JOIN practice_schedule ps ON pr.schedule_id = ps.id
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE pr.student_id=? AND pl.subject='chinese'
    """, (student_id,)).fetchone()['c']
    total_correct = db.execute("""
        SELECT COUNT(*) as c FROM practice_records pr
        JOIN practice_schedule ps ON pr.schedule_id = ps.id
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE pr.student_id=? AND pl.subject='chinese' AND pr.is_correct=1
    """, (student_id,)).fetchone()['c']
    accuracy = round(total_correct / total_practiced * 100, 1) if total_practiced > 0 else 0
    type_accuracy = dicts_from_rows(db.execute("""
        SELECT pr.question_type,
               COUNT(*) as total,
               SUM(CASE WHEN pr.is_correct=1 THEN 1 ELSE 0 END) as correct
        FROM practice_records pr
        JOIN practice_schedule ps ON pr.schedule_id = ps.id
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE pr.student_id=? AND pl.subject='chinese'
        GROUP BY pr.question_type ORDER BY total DESC
    """, (student_id,)).fetchall())
    for ta in type_accuracy:
        ta['accuracy'] = round(ta['correct'] / ta['total'] * 100, 1) if ta['total'] > 0 else 0

    # 按课掌握情况 — 通过 practice_library.coverage 中的课号关联
    lesson_mastery = dicts_from_rows(db.execute("""
        SELECT 
          COALESCE(qb.lesson_number, 0) as lesson_num,
          COUNT(*) as total,
          SUM(CASE WHEN pr.is_correct=1 THEN 1 ELSE 0 END) as correct
        FROM practice_records pr
        JOIN practice_schedule ps ON pr.schedule_id = ps.id
        JOIN practice_library pl ON ps.library_id = pl.id
        LEFT JOIN question_bank qb ON pr.question_id = qb.id
        WHERE pr.student_id=? AND pl.subject='chinese' AND qb.lesson_number IS NOT NULL
        GROUP BY qb.lesson_number
        ORDER BY qb.lesson_number
    """, (student_id,)).fetchall())
    for lm in lesson_mastery:
        lm['accuracy'] = round(lm['correct'] / lm['total'] * 100, 1) if lm['total'] > 0 else 0
        lm['lesson_label'] = f"第{lm['lesson_num']}课"

    # 近期错题（最近20题）
    wrong_questions = dicts_from_rows(db.execute("""
        SELECT pr.question_text, pr.user_answer, pr.correct_answer, pr.question_type,
               ps.schedule_date
        FROM practice_records pr
        JOIN practice_schedule ps ON pr.schedule_id = ps.id
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE pr.student_id=? AND pl.subject='chinese' AND pr.is_correct=0
        ORDER BY pr.id DESC LIMIT 20
    """, (student_id,)).fetchall())

    # AI综合评估
    ai_assessment = None
    if total_practiced > 0:
        weakness_types = [ta for ta in type_accuracy if ta['accuracy'] < 70]
        weak_lessons = [lm for lm in lesson_mastery if lm['accuracy'] < 70]
        overall = f"共 {total_practiced} 题，正确率 {accuracy}%"
        if accuracy >= 80:
            overall += "，整体表现良好。"
        elif accuracy >= 60:
            overall += "，处于中等水平，有提升空间。"
        else:
            overall += "，需要加强基础练习。"
        weakness = f"薄弱题型：{', '.join([t['question_type'] for t in weakness_types[:3]])}" if weakness_types else "无明显薄弱题型"
        if weak_lessons:
            weakness += f"；薄弱课次：{', '.join([l['lesson_label'] for l in weak_lessons[:3]])}"
        suggestion = "建议每天保持15-20分钟练习，重点复习错题中的知识点"
        if wrong_questions:
            suggestion += f"，尤其注意「{wrong_questions[0]['question_type']}」类题型的解题技巧"
        suggestion += "。"
        ai_assessment = {'overall': overall, 'weakness': weakness, 'suggestion': suggestion}
    
    return render_template('reports.html',
                           student=student, daily_stats=daily_stats,
                           total_practiced=total_practiced,
                           total_correct=total_correct, accuracy=accuracy,
                           type_accuracy=type_accuracy,
                           lesson_mastery=lesson_mastery,
                           wrong_questions=wrong_questions,
                           ai_assessment=ai_assessment)
