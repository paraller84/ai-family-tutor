"""生成第五单元测验（续：从生成题目开始）"""
import sys, json, datetime
sys.path.insert(0, '.')
from app import create_app
app = create_app()
with app.app_context():
    from db import get_db
    db = get_db()
    
    student_id = 1
    
    # 确认第5步开始前的状态
    libs = db.execute("SELECT id, title FROM practice_library ORDER BY id").fetchall()
    print("当前 practice_library:", [dict(l) for l in libs])
    
    q_count_before = db.execute("SELECT COUNT(*) as c FROM question_bank").fetchone()['c']
    print(f"当前 question_bank 题数: {q_count_before}")
    
    # ================================================================
    # Step 5: Generate questions for unit 5
    # ================================================================
    all_words = [
        ('秘密', 'mi mi'), ('梯子', 'ti zi'), ('铃铛', 'ling dang'),
        ('思绪', 'si xu'), ('一篇', 'yi pian'), ('繁多', 'fan duo'),
        ('形状', 'xing zhuang'), ('狐狸', 'hu li'), ('弯腰', 'wan yao'),
        ('零食', 'ling shi'), ('巧妙', 'qiao miao'), ('千克', 'qian ke'),
        ('巧克力', 'qiao ke li'), ('大肠', 'da chang'), ('香肠', 'xiang chang'),
        ('继续', 'ji xu'), ('思念', 'si nian'), ('想念', 'xiang nian'),
        ('麻烦', 'ma fan'), ('眨眼', 'zha yan'), ('解答', 'jie da'),
    ]
    choose_chars = [
        ('秘', 'mi', ['bi', 'mi', 'mei', 'min']),
        ('栋', 'dong', ['dong', 'tong', 'dun', 'den']),
        ('绪', 'xu', ['zhe', 'xu', 'zhu', 'sha']),
        ('篇', 'pian', ['pian', 'bian', 'pan', 'pin']),
        ('状', 'zhuang', ['zhuang', 'zuang', 'chuang', 'zuo']),
        ('狐', 'hu', ['hu', 'gu', 'hua', 'gua']),
        ('巧', 'qiao', ['qiao', 'kao', 'qia', 'xiao']),
        ('肠', 'chang', ['yang', 'chang', 'tang', 'can']),
        ('眨', 'zha', ['bian', 'zha', 'zhan', 'fa']),
        ('烦', 'fan', ['fan', 'pan', 'fang', 'fen']),
    ]
    
    questions = []
    for word, pinyin in all_words:
        questions.append({
            'question_type': 'pinyin_to_word',
            'question_text': '看拼音写词语：' + pinyin,
            'answer': word,
            'difficulty': 2,
        })
    for ch, correct, options in choose_chars:
        if correct in options:
            questions.append({
                'question_type': 'choose_pinyin',
                'question_text': '给"' + ch + '"选正确读音',
                'choices': options,
                'answer': correct,
                'difficulty': 2,
            })
    
    questions.append({
        'question_type': 'fill_blank',
        'question_text': '在宇宙的另一边，________是冬天的。',
        'answer': '春天',
        'difficulty': 3,
    })
    questions.append({
        'question_type': 'fill_blank',
        'question_text': '我变成了一棵________。',
        'answer': '树',
        'difficulty': 1,
    })
    questions.append({
        'question_type': 'fill_blank',
        'question_text': '妈妈把________分给了小动物们。',
        'answer': '零食',
        'difficulty': 2,
    })
    
    print(f"生成了 {len(questions)} 道题")
    
    # ================================================================
    # Step 6: Insert into question_bank
    # ================================================================
    qids = []
    for q in questions:
        cursor = db.execute("""
            INSERT INTO question_bank
            (student_id, subject, question_type, question_text, choices, answer,
             difficulty_assigned, source, status, created_at)
            VALUES (?, 'chinese', ?, ?, ?, ?, ?, 'agent_generated', 'active', datetime('now'))
        """, (
            student_id,
            q['question_type'],
            q['question_text'],
            json.dumps(q.get('choices', []), ensure_ascii=False),
            q['answer'],
            q['difficulty'],
        ))
        qids.append(cursor.lastrowid)
    print(f"{len(qids)} 题写入 question_bank")
    
    # ================================================================
    # Step 7: Create practice_library
    # ================================================================
    lib_cursor = db.execute("""
        INSERT INTO practice_library
        (student_id, practice_type, title, subject, question_count, coverage, status, created_at)
        VALUES (?, 'unit_test', '第五单元测验', 'chinese', ?, ?, 'active', datetime('now'))
    """, (student_id, len(qids),
          json.dumps({'unit': 5, 'lessons': [16, 17], 'unit_name': '第五单元·大胆想象'}, ensure_ascii=False)))
    lib5_id = lib_cursor.lastrowid
    
    for i, qid in enumerate(qids):
        db.execute("INSERT INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?,?,?)",
                   (lib5_id, qid, i))
    print(f"practice_library #{lib5_id} '第五单元测验' ({len(qids)}题)")
    
    # ================================================================
    # Step 8: Schedule both unit 5 and unit 6 for today
    # ================================================================
    today = datetime.date.today().isoformat()
    
    db.execute("""
        INSERT INTO practice_schedule (student_id, library_id, schedule_date, status)
        VALUES (?, ?, ?, 'assigned')
    """, (student_id, lib5_id, today))
    s5_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    
    db.execute("UPDATE practice_schedule SET schedule_date=? WHERE id=2", (today,))
    
    db.commit()
    
    print(f"第五单元测验 schedule #{s5_id} -> {today} (assigned)")
    print(f"第六单元测验 schedule #2 -> {today} (in_progress)")
    print("全部完成!")
    
    # Verify
    print("\n=== 最终状态 ===")
    for r in db.execute("""
        SELECT ps.*, pl.title as lib_title
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        ORDER BY ps.schedule_date
    """).fetchall():
        print(dict(r))
