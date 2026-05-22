"""AI家庭教师 — Agent出题管线 v1.0

调用流程:
  1. 读取学生设置（当前课号/学期/难度）
  2. 读取课本字词库
  3. 组装7模块上下文包
  4. 调用DeepSeek/qwen-turbo生成题目
  5. 校验JSON输出
  6. 写入question_bank + practice_library + practice_schedule

用法:
  python scripts/agent_pipeline.py --student-id 1 [--dry-run]

Cron（每周日20:00生成下周7天计划）:
  0 20 * * 0 cd /home/openclaw/edu-hub/ai-family-tutor && \
    python scripts/agent_pipeline.py --student-id 1 --generate 7
"""
import json, sys, os, argparse, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 导入Flask应用以获取数据库连接
from app import create_app

from db import get_db, dict_from_row, dicts_from_rows
from services.settings_service import get_student_settings


# ============================================================
# 配置
# ============================================================
DASHSCOPE_API_KEY = os.environ.get('DASHSCOPE_API_KEY', '')
DASHSCOPE_BASE = 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions'
DEFAULT_MODEL = 'qwen-turbo'  # 文本生成用qwen-turbo（便宜，¥0.002/1K tokens）


# ============================================================
# L1: 读取内容源
# ============================================================

def get_student(student_id):
    db = get_db()
    row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    return dict_from_row(row) if row else None


def get_active_words(student_id, semester, lesson_numbers=None):
    """获取当前学期指定课号的生字词（从chinese_chars/chinese_words读取）"""
    db = get_db()

    chars = dicts_from_rows(db.execute(
        "SELECT *, 'char' as source FROM chinese_chars WHERE semester=? AND student_id=? ORDER BY id",
        (semester, student_id)
    ).fetchall())

    if lesson_numbers:
        placeholders = ','.join('?' for _ in lesson_numbers)
        words = dicts_from_rows(db.execute(
            f"SELECT *, 'word' as source FROM chinese_words WHERE semester=? AND student_id=? AND lesson IN ({placeholders}) ORDER BY id",
            (semester, student_id, *lesson_numbers)
        ).fetchall())
    else:
        words = dicts_from_rows(db.execute(
            "SELECT *, 'word' as source FROM chinese_words WHERE semester=? AND student_id=? ORDER BY id",
            (semester, student_id)
        ).fetchall())

    return chars, words


def get_past_words(student_id, semester, limit=10):
    """获取往期学期的字词"""
    db = get_db()
    # 解析学期数字以推算前一个学期
    sem_num = float(semester.replace('下', '.5').replace('上', '.0'))
    prev_num = sem_num - 1.0
    prev_sem = f"{int(prev_num)}上" if prev_num % 1 < 0.3 else f"{int(prev_num)}下"

    chars = dicts_from_rows(db.execute(
        "SELECT * FROM chinese_chars WHERE semester=? AND student_id=? ORDER BY id LIMIT ?",
        (prev_sem, student_id, limit)
    ).fetchall())
    words = dicts_from_rows(db.execute(
        "SELECT * FROM chinese_words WHERE semester=? AND student_id=? ORDER BY id LIMIT ?",
        (prev_sem, student_id, limit)
    ).fetchall())
    return chars, words


def get_recent_questions(student_id, days=7):
    """获取最近N天出的题目（用于避重）"""
    db = get_db()
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    rows = dicts_from_rows(db.execute("""
        SELECT qb.id, qb.question_text, qb.question_type,
               pl.subject, pl.practice_type, ps.schedule_date
        FROM question_bank qb
        JOIN practice_library_questions plq ON qb.id = plq.question_id
        JOIN practice_library pl ON plq.library_id = pl.id
        JOIN practice_schedule ps ON ps.library_id = pl.id
        WHERE ps.student_id=? AND ps.schedule_date >= ?
        ORDER BY ps.schedule_date DESC
    """, (student_id, cutoff)).fetchall())
    return rows


def get_weak_areas(student_id, days=14):
    """获取薄弱知识点（最近错题分析）"""
    db = get_db()
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    wrong = dicts_from_rows(db.execute("""
        SELECT pr.question_text, pr.correct_answer, pr.user_answer,
               pr.question_type, ps.schedule_date
        FROM practice_records pr
        JOIN practice_schedule ps ON pr.schedule_id = ps.id
        WHERE pr.student_id=? AND pr.is_correct=0 AND ps.schedule_date >= ?
        ORDER BY ps.schedule_date DESC
        LIMIT 20
    """, (student_id, cutoff)).fetchall())
    return wrong


# ============================================================
# L2: 组装上下文包
# ============================================================

def build_context_package(student, settings, chars, words, past_chars, past_words,
                          recent_questions, weak_areas, target_count=15):
    """组装7模块上下文包"""
    semester = settings.get('semester', '3下')
    lesson = settings.get('current_lesson', 1)

    # 模块1: 出题指令
    instruction = f"""你是AI家庭教师的出题引擎。请为三年级小学生生成语文练习题。

【重要约束】
1. 题目必须基于课本实际生字词，不可自创生僻字
2. 看拼音写词语：给出拼音，让学生写词语（含当课和跨期）
3. 会认字选读音：给出汉字，让学生选正确拼音
4. 组词/造句/诗词等综合题型穿插其中
5. 每题必须标注lesson_number
6. 7天内相同字+相同题型不能重复出
7. 如果生字库为空，则只出标注题"""
    # 实际出题时使用
    # end of instruction

    # 模块2: 课本字词
    textbook_content = "【课本字词】\n"
    if chars:
        textbook_content += "=== 会认字/会写字 ===\n"
        for c in chars:
            char_type = c.get('recognition_type', '会认字')
            pinyin = c.get('pinyin', '')
            lesson_label = f"课{c.get('lesson', 0)}"
            textbook_content += f"  {lesson_label}: {c['char']} ({pinyin}) [{char_type}]\n"
    if words:
        textbook_content += "\n=== 词语 ===\n"
        for w in words:
            textbook_content += f"  课{w.get('lesson', 0)}: {w['word']} ({w.get('pinyin', '')})\n"
    if not chars and not words:
        textbook_content += "  （当前课号暂无生字词数据）\n"

    # 模块3: 往期候选
    past_content = "【往期学期候选字词】\n"
    if past_chars:
        for c in past_chars:
            lesson_label = f"课{c.get('lesson', 0)}" if 'lesson' in c else ''
            past_content += f"  {c['semester']}{lesson_label}: {c['char']} ({c.get('pinyin','')})\n"
        past_content += "(以上字词按会写字标准出题)\n"
    if past_words:
        for w in past_words:
            past_content += f"  {w['semester']}课{w.get('lesson', 0)}: {w['word']} ({w.get('pinyin','')})\n"

    # 模块4: 跨期候选
    cross_period = "【跨期候选字词】\n"
    cross_period += "（当前课程范围内无跨期数据）\n"

    # 模块5: 避重清单
    avoid_list = "【避重清单（7天内已出过的字+题型）】\n"
    if recent_questions:
        for rq in recent_questions:
            avoid_list += f"  {rq['schedule_date']}: {rq['question_text'][:30]} [{rq['question_type']}]\n"
    else:
        avoid_list += "  （近期无题目记录）\n"

    # 模块6: 薄弱清单
    weak_list = "【薄弱知识点（近期错题）】\n"
    if weak_areas:
        for wa in weak_areas:
            weak_list += f"  {wa['schedule_date']}: {wa['question_text'][:30]} → 正确答案: {wa['correct_answer']} (你答: {wa['user_answer']})\n"
    else:
        weak_list += "  （无近期错题记录）\n"

    # 模块7: 输出Schema
    schema = """【输出格式】
请生成一个JSON数组，格式如下:
[
  {
    "question_type": "choice | fill | write",
    "question_text": "题目标题（含拼音时用括号标注拼音）",
    "choices": ["选项A", "选项B", "选项C", "选项D"],
    "answer": "正确答案",
    "difficulty": 1-5（整数，从易到难）,
    "lesson_number": 对应课号,
    "coverage": ["字1", "字2"]
  }
]
choice题型必须有4个选项且answer在选项中
fill题型answer为填空内容
write题型为书写题，answer为正确写法
生成后，在数组末尾附加一个注释字段:
"_summary": {"total": 题目数, "core_count": 核心题数, "comprehensive_count": 综合题数}"""

    return {
        'instruction': instruction,
        'textbook': textbook_content,
        'past': past_content,
        'cross_period': cross_period,
        'avoid': avoid_list,
        'weak': weak_list,
        'schema': schema,
    }


# ============================================================
# L3: 调用LLM
# ============================================================

def call_llm(context_package, model=DEFAULT_MODEL):
    """调用阿里云百炼生成题目"""
    import urllib.request

    # 组装完整提示词
    parts = [
        context_package['instruction'],
        context_package['textbook'],
        context_package['past'],
        context_package['cross_period'],
        context_package['avoid'],
        context_package['weak'],
        context_package['schema'],
    ]
    prompt = '\n\n'.join(parts)

    payload = {
        'model': model,
        'messages': [
            {'role': 'user', 'content': prompt},
        ],
        'temperature': 0.7,
        'max_tokens': 4096,
    }

    headers = {
        'Authorization': f'Bearer {DASHSCOPE_API_KEY}',
        'Content-Type': 'application/json',
    }

    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(DASHSCOPE_BASE, data=data, headers=headers, method='POST')

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            content = result['choices'][0]['message']['content']

            # 提取JSON（可能被```json包裹）
            content = content.strip()
            if content.startswith('```'):
                lines = content.split('\n')
                content = '\n'.join(lines[1:-1]) if len(lines) > 2 else '\n'.join(lines[1:])
            content = content.strip()
            if content.startswith('```json'):
                content = content[7:].strip()
            if content.endswith('```'):
                content = content[:-3].strip()

            return json.loads(content)
    except Exception as e:
        print(f"[ERROR] LLM调用失败: {e}", file=sys.stderr)
        return None


def validate_questions(questions):
    """校验题目输出"""
    if not isinstance(questions, list):
        print("[ERROR] 输出不是数组", file=sys.stderr)
        return None

    valid = []
    for i, q in enumerate(questions):
        if '_summary' in q:
            continue  # 跳过汇总注释
        if 'question_text' not in q or 'answer' not in q:
            print(f"[WARN] 第{i+1}题缺少必要字段，跳过", file=sys.stderr)
            continue
        if q.get('question_type') not in ('choice', 'fill', 'write'):
            q['question_type'] = 'fill'
        if q['question_type'] == 'choice' and (not q.get('choices') or len(q['choices']) < 2):
            print(f"[WARN] 第{i+1}题choice类型但选项不足，跳过", file=sys.stderr)
            continue
        valid.append(q)

    return valid if valid else None


# ============================================================
# L4: 入库
# ============================================================

def save_questions_to_bank(student_id, semester, questions, subject='chinese'):
    """将题目写入question_bank"""
    db = get_db()
    inserted_ids = []

    for q in questions:
        lesson = q.get('lesson_number', 0)
        coverage = json.dumps(q.get('coverage', []), ensure_ascii=False)

        try:
            choices_json = json.dumps(q.get('choices', []), ensure_ascii=False) if q.get('choices') else ''
            cursor = db.execute("""
                INSERT INTO question_bank
                (subject, question_type, question_text, choices, answer,
                 difficulty_assigned, lesson_number, semester, source, coverage,
                 status, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,'active',datetime('now'))
            """, (
                subject,
                q['question_type'],
                q['question_text'],
                choices_json,
                q['answer'],
                q.get('difficulty', 3),
                lesson,
                semester,
                'agent_generated',
                coverage,
            ))
            inserted_ids.append(cursor.lastrowid)
        except Exception as e:
            print(f"[WARN] 入库失败: {q.get('question_text','')[:20]} - {e}", file=sys.stderr)

    db.commit()
    return inserted_ids


def create_practice_library(student_id, subject, practice_type, title,
                             question_ids, coverage=None):
    """创建practice_library并关联题目"""
    db = get_db()
    coverage_json = json.dumps(coverage or [], ensure_ascii=False)

    cursor = db.execute("""
        INSERT INTO practice_library
        (title, practice_type, subject, question_count, coverage, created_at, status)
        VALUES (?,?,?,?,?,datetime('now'),'active')
    """, (title, practice_type, subject, len(question_ids), coverage_json))

    library_id = cursor.lastrowid

    for i, qid in enumerate(question_ids):
        db.execute("""
            INSERT INTO practice_library_questions (library_id, question_id, sort_order)
            VALUES (?,?,?)
        """, (library_id, qid, i))

    db.commit()
    return library_id


def create_schedule(student_id, library_id, date_str):
    """创建practice_schedule"""
    db = get_db()
    db.execute("""
        INSERT INTO practice_schedule
        (student_id, library_id, schedule_date, status, created_at)
        VALUES (?,?,?,'assigned',datetime('now'))
    """, (student_id, library_id, date_str))
    db.commit()


# ============================================================
# 主流程
# ============================================================

def run_pipeline(student_id, target_count=15, dry_run=False):
    """执行完整出题管线"""

    print(f"\n{'='*50}")
    print(f"[AI家庭教师 出题管线] 学生ID={student_id} {'(DRY RUN)' if dry_run else ''}")
    print(f"{'='*50}\n")

    # Step 1: 读取学生信息
    student = get_student(student_id)
    if not student:
        print("[ERROR] 学生不存在", file=sys.stderr)
        return False
    settings = get_student_settings(student_id)
    semester = settings.get('semester', '3下')
    lesson = settings.get('current_lesson', 1)
    print(f"[学生] {student['name']} | 学期={semester} | 当前课={lesson} | 难度={settings.get('difficulty_pref', 3)}")

    # Step 2: 读取字词库
    lesson_range = [lesson-1, lesson, lesson+1]
    chars, words = get_active_words(student_id, semester, lesson_range)
    print(f"[课本] 当前学期 {semester} 课{lesson-1}~{lesson+1}: {len(chars)}字 {len(words)}词")

    # Step 3: 读取往期
    past_chars, past_words = get_past_words(student_id, semester)
    print(f"[往期] {len(past_chars)}字 {len(past_words)}词")

    # Step 4: 读取避重
    recent = get_recent_questions(student_id)
    print(f"[避重] 近期 {len(recent)} 条题目记录")

    # Step 5: 读取薄弱
    weak = get_weak_areas(student_id)
    print(f"[薄弱] {len(weak)} 条错题记录")

    # Step 6: 组装上下文
    context = build_context_package(
        student, settings, chars, words, past_chars, past_words,
        recent, weak, target_count,
    )
    print(f"[上下文] 7模块组装完成")
    print(f"         课本: {len(chars)}字+{len(words)}词")
    print(f"         往期: {len(past_chars)+len(past_words)}项")

    if dry_run:
        print("\n[DRY RUN] 停止，未调用LLM\n")
        return True

    # Step 7: 调用LLM
    print(f"\n[LLM] 调用 {DEFAULT_MODEL} 生成 {target_count} 题...")
    result = call_llm(context)
    if not result:
        print("[ERROR] LLM返回空结果", file=sys.stderr)
        return False

    # Step 8: 校验
    questions = validate_questions(result)
    if not questions:
        print("[ERROR] 校验失败，无有效题目", file=sys.stderr)
        return False
    print(f"[校验] {len(questions)} 题通过校验")

    # Step 9: 入库
    qids = save_questions_to_bank(student_id, semester, questions)
    print(f"[入库] {len(qids)} 题写入 question_bank")

    # Step 10: 创建练习库
    title = f"第{lesson}课 每日练习 ({datetime.date.today().strftime('%m/%d')})"
    lib_id = create_practice_library(
        student_id, 'chinese', 'daily', title, qids,
        coverage={'lessons': lesson_range, 'char_count': len(chars), 'word_count': len(words)}
    )
    print(f"[练习库] #{lib_id} '{title}' ({len(qids)}题)")

    # Step 11: 创建计划
    today = datetime.date.today()
    create_schedule(student_id, lib_id, today.isoformat())
    print(f"[计划] 已安排到 {today}")
    print(f"\n{'='*50}")
    print("[完成] 出题管线执行成功!")
    print(f"{'='*50}\n")
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='AI家庭教师 Agent出题管线')
    parser.add_argument('--student-id', type=int, required=True, help='学生ID')
    parser.add_argument('--count', type=int, default=15, help='目标题数')
    parser.add_argument('--dry-run', action='store_true', help='仅预览，不调用LLM')
    parser.add_argument('--generate', type=int, metavar='DAYS', help='生成未来N天的计划')

    args = parser.parse_args()

    # 确保API Key可用
    if not DASHSCOPE_API_KEY:
        print("[ERROR] DASHSCOPE_API_KEY 未设置", file=sys.stderr)
        sys.exit(1)

    # 验证DB路径
    db_path = os.environ.get('TUTOR_DB_PATH', '')
    if not db_path:
        os.environ['TUTOR_DB_PATH'] = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'instance', 'tutor.db'
        )

    # 创建Flask应用上下文
    app = create_app()
    with app.app_context():
        if args.generate:
            # 批量模式：生成N天的计划
            for day_offset in range(args.generate):
                date = datetime.date.today() + datetime.timedelta(days=day_offset)
                print(f"\n--- 生成 {date} 的计划 ---")
                success = run_pipeline(args.student_id, args.count, args.dry_run)
                if not success:
                    print(f"[ERROR] 第{day_offset+1}天生成失败", file=sys.stderr)
                    sys.exit(1)
        else:
            success = run_pipeline(args.student_id, args.count, args.dry_run)
            if not success:
                sys.exit(1)
