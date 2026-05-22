"""试卷管理服务 — OCR导入→题库映射→错题同步→分析"""
from db import get_db, dict_from_row, dicts_from_rows
import json
import datetime


def import_exam(student_id, semester, title, exam_date, questions_data,
                score_earned=None, total_score=100):
    """导入一份完整的试卷（包括逐题数据）
    
    questions_data: [{
        'qnum': int,           # 题号
        'qtype': str,          # 题型 pinyin_to_word/choice/fill_blank/sentence_form/reading_comp
        'question_text': str,  # 题干
        'student_answer': str, # 学生答案
        'correct_answer': str, # 正确答案
        'score': int,          # 分值
        'is_correct': int,     # 0/1
        'knowledge_point': str,# 知识点(可选)
        'choices': str or None # 选择题选项JSON
    }]
    """
    db = get_db()
    now = datetime.datetime.now().isoformat()
    
    # 1. 创建 exam_paper
    cursor = db.execute(
        """INSERT INTO exam_papers 
           (student_id, semester, title, exam_date, total_score, score_earned, question_count, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (student_id, semester, title, exam_date, total_score,
         score_earned or 0, len(questions_data), now)
    )
    paper_id = cursor.lastrowid
    
    # 2. 插入逐题
    wrong_count = 0
    for q in questions_data:
        db.execute(
            """INSERT INTO exam_questions
               (paper_id, question_number, question_type, question_text,
                student_answer, correct_answer, score, is_correct, knowledge_point)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (paper_id, q['qnum'], q['qtype'], q['question_text'],
             q.get('student_answer', ''), q.get('correct_answer', ''),
             q.get('score', 1), q.get('is_correct', 0),
             q.get('knowledge_point', ''))
        )
        if not q.get('is_correct'):
            wrong_count += 1
        
        # 3. 同步到 question_bank
        _sync_to_question_bank(db, paper_id, student_id, q)
        
        # 4. 错题同步到 wrong_questions
        if not q.get('is_correct'):
            _sync_to_wrong_questions(db, student_id, q)
    
    db.commit()
    return {
        'paper_id': paper_id,
        'total_questions': len(questions_data),
        'wrong_count': wrong_count,
        'score_earned': score_earned or 0
    }


def _sync_to_question_bank(db, paper_id, student_id, q):
    """试卷题目写入 question_bank"""
    existing = db.execute(
        "SELECT id FROM question_bank WHERE source=? AND question_text=? AND student_id=?",
        (f'exam:{paper_id}', q['question_text'], student_id)
    ).fetchone()
    if existing:
        return existing['id']
    
    # 题型映射
    qtype_map = {
        '看拼音写词语': 'pinyin_to_word',
        '选择题': 'choice',
        '课文填空': 'fill_blank',
        '修改病句': 'sentence_form',
        '改写句子': 'sentence_form',
        '阅读理解': 'reading_comp',
    }
    bank_type = qtype_map.get(q['qtype'], q['qtype'])
    
    cursor = db.execute(
        """INSERT INTO question_bank
           (student_id, subject, question_type, question_text, choices,
            answer, knowledge_point, source, difficulty_assigned, status, created_at)
           VALUES (?, 'chinese', ?, ?, ?, ?, ?, ?, 3, 'active', datetime('now'))""",
        (student_id, bank_type, q['question_text'],
         json.dumps(q.get('choices', []), ensure_ascii=False) if q.get('choices') else None,
         q.get('correct_answer', ''), q.get('knowledge_point', ''),
         f'exam:{paper_id}')
    )

    # ── 质量门禁：pinyin_to_word 数据契约校验（非阻断） ──
    if bank_type == 'pinyin_to_word':
        try:
            from services.question_quality import check_data_contract
            contract = check_data_contract(
                bank_type,
                q['question_text'],
                q.get('correct_answer', ''),
                q.get('choices'),
            )
            if not contract['valid']:
                detail = contract['checks'].get('syllable_count_matches', {})
                print(
                    f'[quality_gate] pinyin_to_word #{cursor.lastrowid} 格式警告: '
                    f'{detail.get("detail", "未知")}'
                )
        except ImportError:
            pass  # question_quality 不存在时不阻断

    return cursor.lastrowid


def _sync_to_wrong_questions(db, student_id, q):
    """错题同步到 wrong_questions 表"""
    text = q.get('question_text', '')
    existing = db.execute(
        "SELECT id, wrong_count FROM wrong_questions "
        "WHERE student_id=? AND question_text=? AND correct_answer=?",
        (student_id, text, q.get('correct_answer', ''))
    ).fetchone()
    
    if existing:
        db.execute(
            "UPDATE wrong_questions SET wrong_count=wrong_count+1, last_wrong_at=datetime('now') WHERE id=?",
            (existing['id'],)
        )
    else:
        db.execute(
            """INSERT INTO wrong_questions
               (student_id, subject, question_text, correct_answer, user_answer,
                knowledge_point, wrong_count, last_wrong_at)
               VALUES (?, 'chinese', ?, ?, ?, ?, 1, datetime('now'))""",
            (student_id, text, q.get('correct_answer', ''),
             q.get('student_answer', ''), q.get('knowledge_point', ''))
        )


def get_exam_list(student_id):
    """获取学生的考试列表（含分析状态）"""
    db = get_db()
    rows = dicts_from_rows(db.execute(
        """SELECT ep.*,
                  (SELECT COUNT(*) FROM exam_questions eq WHERE eq.paper_id=ep.id AND eq.is_correct=0) as wrong_count,
                  (SELECT 1 FROM exam_analysis ea WHERE ea.paper_id=ep.id LIMIT 1) as has_analysis
           FROM exam_papers ep
           WHERE ep.student_id=?
           ORDER BY ep.exam_date DESC, ep.created_at DESC""",
        (student_id,)
    ).fetchall())
    return rows


def get_exam_detail(paper_id):
    """获取试卷详情（含逐题数据）"""
    db = get_db()
    paper = dict_from_row(db.execute(
        "SELECT * FROM exam_papers WHERE id=?", (paper_id,)
    ).fetchone())
    if not paper:
        return None
    
    questions = dicts_from_rows(db.execute(
        "SELECT * FROM exam_questions WHERE paper_id=? ORDER BY question_number",
        (paper_id,)
    ).fetchall())
    
    for q in questions:
        if q.get('choices'):
            try:
                q['choices'] = json.loads(q['choices'])
            except (json.JSONDecodeError, TypeError):
                pass
    
    analysis = None
    an_row = dict_from_row(db.execute(
        "SELECT * FROM exam_analysis WHERE paper_id=? ORDER BY created_at DESC LIMIT 1",
        (paper_id,)
    ).fetchone())
    if an_row and an_row.get('analysis_data'):
        try:
            analysis = json.loads(an_row['analysis_data'])
        except (json.JSONDecodeError, TypeError):
            analysis = an_row['analysis_data']
    
    return {
        'paper': paper,
        'questions': questions,
        'analysis': analysis
    }


def get_student_exam_wrong_questions(student_id):
    """获取学生试卷来源的错题列表（用于错题本筛选）"""
    db = get_db()
    rows = dicts_from_rows(db.execute(
        """SELECT wq.* FROM wrong_questions wq
           WHERE wq.student_id=? AND wq.subject='chinese'
             AND EXISTS (
               SELECT 1 FROM exam_questions eq
               WHERE eq.question_text = wq.question_text
             )
           ORDER BY wq.last_wrong_at DESC""",
        (student_id,)
    ).fetchall())
    return rows


def generate_practice_from_exam_wrong(student_id, paper_id, question_type=None, knowledge_point=None):
    """基于试卷错题/题型生成专项练习
    
    返回: practice_library_id 或 None（错题不足）
    """
    db = get_db()
    
    # 获取试卷中符合筛选条件的错题
    conditions = ["eq.paper_id=? AND eq.is_correct=0"]
    params = [paper_id]
    if question_type:
        conditions.append("eq.question_type=?")
        params.append(question_type)
    if knowledge_point:
        conditions.append("eq.knowledge_point like ?")
        params.append(f"%{knowledge_point}%")
    
    wrong_questions = dicts_from_rows(db.execute(
        f"""SELECT eq.*, qb.id as qb_id
            FROM exam_questions eq
            LEFT JOIN question_bank qb ON qb.question_text=eq.question_text AND qb.source LIKE 'exam:%'
            WHERE {' AND '.join(conditions)}
            ORDER BY eq.question_number""",
        tuple(params)
    ).fetchall())
    
    if not wrong_questions:
        return None
    
    # 如果有 question_bank 的题，用 qb_id；否则从 exam_questions 重建临时题
    qb_ids = []
    for q in wrong_questions:
        qid = q.get('qb_id')
        if not qid:
            # 重建到 question_bank
            qid = _sync_to_question_bank(db, paper_id, student_id, {
                'qnum': q['question_number'],
                'qtype': q['question_type'],
                'question_text': q['question_text'],
                'student_answer': q['student_answer'],
                'correct_answer': q.get('correct_answer', ''),
                'score': q.get('score', 1),
                'is_correct': q.get('is_correct', 0),
                'knowledge_point': q.get('knowledge_point', ''),
                'choices': q.get('choices'),
            })
        qb_ids.append(qid)
    
    # 创建 practice_library
    paper_title = db.execute("SELECT title FROM exam_papers WHERE id=?", (paper_id,)).fetchone()['title']
    title_part = f"·{question_type}" if question_type else "·错题"
    title = f"试卷专项 {paper_title}{title_part}"
    
    cursor = db.execute(
        """INSERT INTO practice_library
           (student_id, practice_type, title, subject, question_count, coverage, status, created_at)
           VALUES (?, 'challenge', ?, 'chinese', ?, ?, 'active', datetime('now'))""",
        (student_id, title, len(qb_ids),
         json.dumps({"paper_id": paper_id, "exam_title": paper_title, "source": "exam"}, ensure_ascii=False))
    )
    lib_id = cursor.lastrowid
    
    # 建立映射
    for i, qid in enumerate(qb_ids):
        db.execute(
            "INSERT INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?, ?, ?)",
            (lib_id, qid, i + 1)
        )
    
    # 创建 practice_schedule
    today = datetime.date.today().isoformat()
    db.execute(
        """INSERT INTO practice_schedule (student_id, library_id, schedule_date, status)
           VALUES (?, ?, ?, 'assigned')""",
        (student_id, lib_id, today)
    )
    
    db.commit()
    return lib_id
