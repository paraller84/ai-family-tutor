"""AI家庭教师 — 出题引擎（原生sqlite3）"""
import json
import random
from flask import current_app
from db import get_db, dict_from_row, dicts_from_rows


class QuestionGenerator:
    """根据不同模式生成题目"""

    DAILY_COUNT = 10
    CHALLENGE_COUNT = 20
    EXAM_COUNT = 15

    # 模板题库（当数据库题库为空时使用）
    MATH_TEMPLATES = {
        'choice': [
            {'text': '12 + 15 = ?', 'choices': ['25', '27', '30', '22'], 'answer': '27', 'difficulty': 'basic'},
            {'text': '100 - 36 = ?', 'choices': ['64', '74', '66', '54'], 'answer': '64', 'difficulty': 'basic'},
            {'text': '8 × 7 = ?', 'choices': ['48', '56', '64', '72'], 'answer': '56', 'difficulty': 'basic'},
            {'text': '72 ÷ 8 = ?', 'choices': ['7', '8', '9', '10'], 'answer': '9', 'difficulty': 'basic'},
            {'text': '25 + 36 - 18 = ?', 'choices': ['43', '33', '53', '41'], 'answer': '43', 'difficulty': 'advanced'},
            {'text': '一个三角形有3条边，正方形有几条边？', 'choices': ['3', '4', '5', '6'], 'answer': '4', 'difficulty': 'basic'},
            {'text': '3 × 4 + 5 = ?', 'choices': ['17', '12', '15', '27'], 'answer': '17', 'difficulty': 'advanced'},
            {'text': '1000 - 256 = ?', 'choices': ['744', '754', '846', '844'], 'answer': '744', 'difficulty': 'advanced'},
            {'text': '15 × 6 = ?', 'choices': ['80', '90', '75', '60'], 'answer': '90', 'difficulty': 'advanced'},
            {'text': '下列哪个数是质数？', 'choices': ['15', '21', '17', '27'], 'answer': '17', 'difficulty': 'challenge'},
        ],
        'fill': [
            {'text': '7 × 9 = ___', 'answer': '63', 'difficulty': 'basic'},
            {'text': '56 ÷ 7 = ___', 'answer': '8', 'difficulty': 'basic'},
            {'text': '125 + ___ = 200', 'answer': '75', 'difficulty': 'advanced'},
        ],
        'calc': [
            {'text': '计算：23 + 45 =', 'answer': '68', 'difficulty': 'basic'},
            {'text': '计算：500 - 287 =', 'answer': '213', 'difficulty': 'advanced'},
            {'text': '计算：24 × 3 =', 'answer': '72', 'difficulty': 'advanced'},
        ],
        'word_problem': [
            {'text': '小明有15个苹果，给了小红6个，又买了8个，现在有多少个？', 'answer': '17', 'difficulty': 'basic'},
            {'text': '一本书300页，小红每天看25页，看了5天，还剩多少页？', 'answer': '175', 'difficulty': 'advanced'},
        ],
    }

    ENGLISH_TEMPLATES = {
        'choice': [
            {'text': '"苹果" 的英文是？', 'choices': ['apple', 'banana', 'orange', 'grape'], 'answer': 'apple', 'difficulty': 'basic'},
            {'text': '"猫" 的英文是？', 'choices': ['dog', 'cat', 'bird', 'fish'], 'answer': 'cat', 'difficulty': 'basic'},
            {'text': '"红色" 的英文是？', 'choices': ['blue', 'green', 'red', 'yellow'], 'answer': 'red', 'difficulty': 'basic'},
            {'text': '"大" 的英文是？', 'choices': ['small', 'big', 'tall', 'short'], 'answer': 'big', 'difficulty': 'basic'},
            {'text': '"快乐" 的英文是？', 'choices': ['sad', 'happy', 'angry', 'tired'], 'answer': 'happy', 'difficulty': 'advanced'},
            {'text': '"星期一" 的英文是？', 'choices': ['Sunday', 'Monday', 'Tuesday', 'Wednesday'], 'answer': 'Monday', 'difficulty': 'advanced'},
            {'text': 'What is the meaning of "beautiful"?', 'choices': ['丑陋的', '美丽的', '高大的', '聪明的'], 'answer': '美丽的', 'difficulty': 'advanced'},
            {'text': '"小朋友" 的英文是？', 'choices': ['baby', 'child', 'friend', 'kid'], 'answer': 'child', 'difficulty': 'advanced'},
            {'text': 'Which word means "动物"?', 'choices': ['plant', 'animal', 'flower', 'tree'], 'answer': 'animal', 'difficulty': 'basic'},
            {'text': '"跑" 的英文是？', 'choices': ['walk', 'run', 'jump', 'swim'], 'answer': 'run', 'difficulty': 'basic'},
        ],
        'fill': [
            {'text': 'I ___ a student. (am/is/are)', 'answer': 'am', 'difficulty': 'basic'},
            {'text': 'She ___ to school every day. (go/goes)', 'answer': 'goes', 'difficulty': 'advanced'},
        ],
    }

    CHINESE_TEMPLATES = {
        'choice': [
            {'text': '"明"字的偏旁是什么？', 'choices': ['日', '月', '日字旁', '目'], 'answer': '日', 'difficulty': 'basic'},
            {'text': '"美丽" 的近义词是？', 'choices': ['丑陋', '漂亮', '可爱', '好看'], 'answer': '漂亮', 'difficulty': 'advanced'},
            {'text': '"大" 的反义词是？', 'choices': ['小', '多', '少', '长'], 'answer': '小', 'difficulty': 'basic'},
            {'text': '"开心" 的近义词是？', 'choices': ['难过', '快乐', '生气', '伤心'], 'answer': '快乐', 'difficulty': 'basic'},
            {'text': '下列哪个是象形字？', 'choices': ['明', '日', '休', '信'], 'answer': '日', 'difficulty': 'challenge'},
            {'text': '"春风又绿江南岸" 的作者是？', 'choices': ['李白', '杜甫', '王安石', '苏轼'], 'answer': '王安石', 'difficulty': 'challenge'},
            {'text': '"举头望明月" 的下一句是？', 'choices': ['低头思故乡', '疑是地上霜', '处处闻啼鸟', '春风吹又生'], 'answer': '低头思故乡', 'difficulty': 'advanced'},
            {'text': '"三" 的大写是？', 'choices': ['叁', '参', '弎', '叄'], 'answer': '叁', 'difficulty': 'basic'},
            {'text': '"文具" 包括下列哪个？', 'choices': ['铅笔', '苹果', '椅子', '书包'], 'answer': '铅笔', 'difficulty': 'basic'},
            {'text': '"游"字共有几画？', 'choices': ['10', '11', '12', '13'], 'answer': '12', 'difficulty': 'advanced'},
        ],
        'fill': [
            {'text': '床前明___光，疑是地上霜。', 'answer': '月', 'difficulty': 'basic'},
            {'text': '"远"的反义词是___。', 'answer': '近', 'difficulty': 'basic'},
        ],
    }

    TEMPLATES = {
        'math': MATH_TEMPLATES,
        'english': ENGLISH_TEMPLATES,
        'chinese': CHINESE_TEMPLATES,
    }

    def generate(self, subject, student_id, count, difficulty_pref=None):
        """通用出题方法"""
        db = get_db()
        # 尝试从数据库题库中取题
        if difficulty_pref:
            questions = dicts_from_rows(db.execute(
                "SELECT * FROM questions WHERE subject=? AND is_active=1 AND difficulty=? "
                "ORDER BY RANDOM() LIMIT ?",
                (subject, difficulty_pref, count)
            ).fetchall())
        else:
            questions = dicts_from_rows(db.execute(
                "SELECT * FROM questions WHERE subject=? AND is_active=1 "
                "ORDER BY RANDOM() LIMIT ?",
                (subject, count)
            ).fetchall())

        if len(questions) >= count:
            return [{
                'id': q['id'],
                'type': q['question_type'],
                'text': q['question_text'],
                'choices': json.loads(q['choices']) if q.get('choices') else None,
                'difficulty': q['difficulty'],
                'subject': q['subject'],
                'answer': q.get('answer', ''),
            } for q in questions]

        # 数据库题目不够，用模板补充
        result = []
        for q in questions:
            result.append({
                'id': q['id'],
                'type': q['question_type'],
                'text': q['question_text'],
                'choices': json.loads(q['choices']) if q.get('choices') else None,
                'difficulty': q['difficulty'],
                'subject': q['subject'],
                'answer': q.get('answer', ''),
            })

        # 从模板补充
        templates = self.TEMPLATES.get(subject, {})
        all_templates = []
        for qtype, tlist in templates.items():
            for t in tlist:
                if difficulty_pref is None or t['difficulty'] == difficulty_pref:
                    all_templates.append({'type': qtype, **t})

        random.shuffle(all_templates)
        while len(result) < count and all_templates:
            t = all_templates.pop(0)
            result.append({
                'id': None,
                'type': t['type'],
                'text': t['text'],
                'choices': t.get('choices'),
                'answer': t.get('answer', ''),
                'difficulty': t['difficulty'],
                'subject': subject,
            })

        return result

    def generate_daily(self, subject, student_id, count=None):
        """生成每日练习题目"""
        if count is None:
            count = self.DAILY_COUNT
        basic_count = int(count * 0.7)
        advanced_count = count - basic_count
        basic_qs = self.generate(subject, student_id, basic_count, difficulty_pref='basic')
        advanced_qs = self.generate(subject, student_id, advanced_count, difficulty_pref='advanced')
        questions = basic_qs + advanced_qs
        random.shuffle(questions)
        return questions

    def generate_challenge(self, subject, student_id, count=None):
        """生成挑战模式题目"""
        if count is None:
            count = self.CHALLENGE_COUNT
        advanced_count = int(count * 0.6)
        challenge_count = count - advanced_count
        advanced_qs = self.generate(subject, student_id, advanced_count, difficulty_pref='advanced')
        challenge_qs = self.generate(subject, student_id, challenge_count, difficulty_pref='challenge')
        questions = advanced_qs + challenge_qs
        random.shuffle(questions)
        return questions

    def generate_exam(self, subject, student_id, count=None):
        """生成试卷模式题目"""
        if count is None:
            count = self.EXAM_COUNT
        basic_count = int(count * 0.4)
        advanced_count = int(count * 0.4)
        challenge_count = count - basic_count - advanced_count
        basic_qs = self.generate(subject, student_id, basic_count, difficulty_pref='basic')
        advanced_qs = self.generate(subject, student_id, advanced_count, difficulty_pref='advanced')
        challenge_qs = self.generate(subject, student_id, challenge_count, difficulty_pref='challenge')
        questions = basic_qs + advanced_qs + challenge_qs
        random.shuffle(questions)
        return questions


# ============================================================
# 顶层函数（供路由直接调用）
# ============================================================

_generator = QuestionGenerator()


def start_practice(student_id, subject, mode):
    """开始一次练习会话，返回会话dict"""
    db = get_db()

    gen_count = {
        'daily': QuestionGenerator.DAILY_COUNT,
        'challenge': QuestionGenerator.CHALLENGE_COUNT,
        'exam': QuestionGenerator.EXAM_COUNT,
    }.get(mode, 10)

    # 创建练习会话
    db.execute(
        "INSERT INTO practice_sessions (student_id, subject, mode, total_questions) "
        "VALUES (?,?,?,?)",
        (student_id, subject, mode, gen_count)
    )
    db.commit()
    session_id = db.execute("SELECT last_insert_rowid() as id").fetchone()['id']

    # 生成题目并存入 practice_answers (占位)
    if mode == 'daily':
        questions = _generator.generate_daily(subject, student_id, gen_count)
    elif mode == 'challenge':
        questions = _generator.generate_challenge(subject, student_id, gen_count)
    elif mode == 'exam':
        questions = _generator.generate_exam(subject, student_id, gen_count)
    else:
        questions = _generator.generate(subject, student_id, gen_count)

    # 存入题目文本到 answers（预创建空作答记录）
    for i, q in enumerate(questions):
        db.execute(
            "INSERT INTO practice_answers (session_id, question_id, question_type, "
            "question_text, correct_answer, answer_choices, is_correct, user_answer) "
            "VALUES (?,?,?,?,?,?,0,'')",
            (session_id, q.get('id'), q['type'], q['text'],
             q.get('answer', ''),
             json.dumps(q.get('choices'), ensure_ascii=False) if q.get('choices') else None))
    db.commit()
    db.commit()

    row = db.execute("SELECT * FROM practice_sessions WHERE id=?", (session_id,)).fetchone()
    return dict_from_row(row)


def get_current_question(session_id, index):
    """获取当前题目数据"""
    db = get_db()
    row = db.execute(
        "SELECT * FROM practice_answers WHERE session_id=? ORDER BY id LIMIT 1 OFFSET ?",
        (session_id, index)
    ).fetchone()
    if not row:
        return None
    answer = dict_from_row(row)
    choices = json.loads(answer['answer_choices']) if answer.get('answer_choices') else None
    # Parse pinyin_syllables from question_text for pinyin_to_word type
    pinyin_syllables = None
    qt_text = answer.get('question_text', '')
    if answer.get('question_type') == 'pinyin_to_word':
        if '：' in qt_text:
            pinyin_part = qt_text.split('：', 1)[1]
        else:
            pinyin_part = qt_text
        pinyin_syllables = pinyin_part.split()
    return {
        'id': answer.get('question_id'),
        'type': answer['question_type'],
        'text': answer['question_text'],
        'choices': choices,
        'index': index,
        'answer_id': answer['id'],
        'answer': answer.get('correct_answer', ''),
        'answer_char_count': len(answer.get('correct_answer', '') or ''),
        'pinyin_syllables': pinyin_syllables,
    }


def submit_answer(session_id, question_index, user_answer):
    """提交答案并返回结果"""
    db = get_db()
    row = db.execute(
        "SELECT * FROM practice_answers WHERE session_id=? ORDER BY id LIMIT 1 OFFSET ?",
        (session_id, question_index)
    ).fetchone()
    answer = dict_from_row(row)
    if not answer:
        return {'error': '题目不存在', 'done': True}

    correct_answer = answer['correct_answer'] or ''
    is_correct = 1 if user_answer.strip() == correct_answer.strip() else 0

    db.execute(
        "UPDATE practice_answers SET user_answer=?, is_correct=?, "
        "answered_at=datetime('now') WHERE id=?",
        (user_answer, is_correct, answer['id'])
    )

    # 更新会话统计
    correct_count = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_answers "
        "WHERE session_id=? AND is_correct=1 AND answered_at IS NOT NULL",
        (session_id,)
    ).fetchone()['cnt']

    total_answered = db.execute(
        "SELECT COUNT(*) as cnt FROM practice_answers "
        "WHERE session_id=? AND answered_at IS NOT NULL",
        (session_id,)
    ).fetchone()['cnt']

    session_row = db.execute(
        "SELECT total_questions FROM practice_sessions WHERE id=?",
        (session_id,)
    ).fetchone()
    total_questions = session_row['total_questions']

    # 更新会话统计
    db.execute(
        "UPDATE practice_sessions SET correct_count=? WHERE id=?",
        (correct_count, session_id)
    )

    # 如果所有题都答完，标记结束
    next_index = question_index + 1
    if next_index >= total_questions:
        db.execute(
            "UPDATE practice_sessions SET ended_at=datetime('now') WHERE id=?",
            (session_id,)
        )

    db.commit()

    # 发放积分
    from services.coin_service import add_coins  # 延迟导入避免循环
    session_data = db.execute(
        "SELECT * FROM practice_sessions WHERE id=?",
        (session_id,)
    ).fetchone()
    s = dict_from_row(session_data)
    if s:
        add_coins(s['student_id'], 1 if is_correct else 0,
                  f'{s["subject"]}答题', subject=s['subject'])

    return {
        'is_correct': bool(is_correct),
        'correct_answer': correct_answer,
        'next_index': next_index if next_index < total_questions else None,
        'done': next_index >= total_questions,
    }


def get_session_report(session_id):
    """获取练习报告"""
    db = get_db()
    session_row = db.execute(
        "SELECT * FROM practice_sessions WHERE id=?",
        (session_id,)
    ).fetchone()
    s = dict_from_row(session_row)
    if not s:
        return {}

    answers = dicts_from_rows(db.execute(
        "SELECT * FROM practice_answers WHERE session_id=? ORDER BY id",
        (session_id,)
    ).fetchall())

    total = len(answers)
    correct = sum(1 for a in answers if a['is_correct'])
    wrong_answers = [a for a in answers if not a['is_correct']]

    # 计算用时
    duration_minutes = 0
    if s.get('started_at') and s.get('ended_at'):
        from datetime import datetime
        fmt = '%Y-%m-%d %H:%M:%S'
        try:
            start = datetime.strptime(s['started_at'], fmt)
            end = datetime.strptime(s['ended_at'], fmt)
            duration_minutes = max(1, round((end - start).total_seconds() / 60))
        except (ValueError, TypeError):
            pass

    return {
        'session_id': session_id,
        'subject': s['subject'],
        'mode': s['mode'],
        'total_questions': total,
        'correct_count': correct,
        'wrong_count': total - correct,
        'accuracy': round(correct / total * 100, 1) if total > 0 else 0,
        'answers': answers,
        'wrong_answers': wrong_answers,
        'started_at': s.get('started_at'),
        'ended_at': s.get('ended_at'),
        'total_coins_earned': s.get('total_coins_earned', 0),
        'duration_minutes': duration_minutes,
    }
