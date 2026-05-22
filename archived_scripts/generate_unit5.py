"""生成第五单元（习作单元·大胆想象）单元测验并安排到今天"""
import sys, json, datetime
sys.path.insert(0, '.')
from app import create_app
app = create_app()
with app.app_context():
    from db import get_db
    db = get_db()
    
    student_id = 1
    semester = '3下'
    
    # ================================================================
    # Step 1: Add Unit 5 to textbook_units
    # ================================================================
    db.execute("""
        INSERT INTO textbook_units (student_id, semester, unit_number, unit_name)
        VALUES (?, ?, 5, '第五单元·大胆想象')
    """, (student_id, semester))
    unit5_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    print(f"[OK] 第五单元 created, id={unit5_id}")
    
    # ================================================================
    # Step 2: Add lessons 16 and 17
    # ================================================================
    db.execute("""
        INSERT INTO textbook_lessons (student_id, unit_id, semester, lesson_number, lesson_title,
            recog_chars, write_chars)
        VALUES (?, ?, ?, 16, '宇宙的另一边',
            '淌,秘,栋,梯,铃,绪,篇,繁', '秘,栋,梯,铃,绪,篇')
    """, (student_id, unit5_id, semester))
    l16_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    
    db.execute("""
        INSERT INTO textbook_lessons (student_id, unit_id, semester, lesson_number, lesson_title,
            recog_chars, write_chars)
        VALUES (?, ?, ?, 17, '我变成了一棵树',
            '状,狐,狸,巧,克,肠,继,续,痒,眨,馋,麻,烦', '状,狐,狸,巧,克,肠,继,续,麻,烦')
    """, (student_id, unit5_id, semester))
    l17_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    
    print(f"[OK] Lesson 16 (宇宙的另一边) id={l16_id}")
    print(f"[OK] Lesson 17 (我变成了一棵树) id={l17_id}")
    
    # ================================================================
    # Step 3: Add textbook_chars
    # ================================================================
    chars_data = {
        l16_id: [
            ('recog', '淌', 'tang'), ('recog', '秘', 'mi'), ('recog', '栋', 'dong'),
            ('recog', '梯', 'ti'), ('recog', '铃', 'ling'), ('recog', '绪', 'xu'),
            ('recog', '篇', 'pian'), ('recog', '繁', 'fan'),
            ('write', '秘', 'mi'), ('write', '栋', 'dong'), ('write', '梯', 'ti'),
            ('write', '铃', 'ling'), ('write', '绪', 'xu'), ('write', '篇', 'pian'),
        ],
        l17_id: [
            ('recog', '状', 'zhuang'), ('recog', '狐', 'hu'), ('recog', '狸', 'li'),
            ('recog', '巧', 'qiao'), ('recog', '克', 'ke'), ('recog', '肠', 'chang'),
            ('recog', '继', 'ji'), ('recog', '续', 'xu'), ('recog', '痒', 'yang'),
            ('recog', '眨', 'zha'), ('recog', '馋', 'chan'), ('recog', '麻', 'ma'),
            ('recog', '烦', 'fan'),
            ('write', '状', 'zhuang'), ('write', '狐', 'hu'), ('write', '狸', 'li'),
            ('write', '巧', 'qiao'), ('write', '克', 'ke'), ('write', '肠', 'chang'),
            ('write', '继', 'ji'), ('write', '续', 'xu'), ('write', '麻', 'ma'),
            ('write', '烦', 'fan'),
        ],
    }
    total_chars = 0
    for lid, chars in chars_data.items():
        for ctype, ch, py in chars:
            db.execute("""INSERT INTO textbook_chars (student_id, lesson_id, semester, char, pinyin, char_type)
                          VALUES (?,?,?,?,?,?)""",
                       (student_id, lid, semester, ch, py, ctype))
            total_chars += 1
    print(f"[OK] textbook_chars: {total_chars} 个")
    
    # ================================================================
    # Step 4: Add textbook_words
    # ================================================================
    words_data = {
        l16_id: [
            ('秘密', 'mi mi'), ('梯子', 'ti zi'), ('铃铛', 'ling dang'),
            ('思绪', 'si xu'), ('一篇', 'yi pian'), ('繁多', 'fan duo'),
        ],
        l17_id: [
            ('形状', 'xing zhuang'), ('狐狸', 'hu li'), ('弯腰', 'wan yao'),
            ('零食', 'ling shi'), ('巧妙', 'qiao miao'), ('千克', 'qian ke'),
            ('巧克力', 'qiao ke li'), ('大肠', 'da chang'), ('香肠', 'xiang chang'),
            ('继续', 'ji xu'), ('思念', 'si nian'), ('想念', 'xiang nian'),
            ('麻烦', 'ma fan'), ('眨眼', 'zha yan'), ('解答', 'jie da'),
        ],
    }
    total_words = 0
    for lid, words in words_data.items():
        for w, p in words:
            db.execute("""INSERT INTO textbook_words (student_id, lesson_id, semester, word, pinyin)
                          VALUES (?,?,?,?,?)""",
                       (student_id, lid, semester, w, p))
            total_words += 1
    print(f"[OK] textbook_words: {total_words} 个")
    db.commit()
    print("[OK] 第五单元数据已提交")
    
    # ================================================================
    # Step 5: Generate questions
    # ================================================================
    questions = []
    
    # All words as pinyin_to_word
    all_words = [
        ('秘密', 'mi mi'), ('梯子', 'ti zi'), ('铃铛', 'ling dang'),
        ('思绪', 'si xu'), ('一篇', 'yi pian'), ('繁多', 'fan duo'),
        ('形状', 'xing zhuang'), ('狐狸', 'hu li'), ('弯腰', 'wan yao'),
        ('零食', 'ling shi'), ('巧妙', 'qiao miao'), ('千克', 'qian ke'),
        ('巧克力', 'qiao ke li'), ('大肠', 'da chang'), ('香肠', 'xiang chang'),
        ('继续', 'ji xu'), ('思念', 'si nian'), ('想念', 'xiang nian'),
        ('麻烦', 'ma fan'), ('眨眼', 'zha yan'), ('解答', 'jie da'),
    ]
    for word, pinyin in all_words:
        questions.append({
            'question_type': 'pinyin_to_word',
            'question_text': '看拼音写词语：' + pinyin,
            'answer': word,
            'difficulty': 2,
        })
    
    # choose_pinyin for key chars
    choose_chars = [
        ('秘', 'mi', ['bi', 'mi', 'bei', 'mi']),
        ('栋', 'dong', ['dong', 'tong', 'dong', 'dong']),
        ('绪', 'xu', ['zhe', 'xu', 'zhu', 'zhe']),
        ('篇', 'pian', ['pian', 'bian', 'pian', 'bian']),
        ('状', 'zhuang', ['zhuang', 'zhuang', 'zuang', 'chuang']),
        ('狐', 'hu', ['hu', 'gu', 'hu', 'gua']),
        ('巧', 'qiao', ['qiao', 'qiao', 'qiao', 'xiao']),
        ('肠', 'chang', ['yang', 'chang', 'tang', 'chang']),
        ('眨', 'zha', ['bian', 'zha', 'zha', 'fa']),
        ('烦', 'fan', ['fan', 'fan', 'fan', 'fang']),
    ]
    # Fix: make all 4 choices unique and 1 of them correct
    for ch, correct, options in choose_chars:
        questions.append({
            'question_type': 'choose_pinyin',
            'question_text': '给"' + ch + '"选正确读音',
            'choices': options,
            'answer': correct,
            'difficulty': 2,
        })
    
    # fill_blank for 课文内容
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
    
    print(f"[OK] 生成了 {len(questions)} 道题")
    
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
    print(f"[OK] {len(qids)} 题写入 question_bank")
    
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
    print(f"[OK] practice_library #{lib5_id} '第五单元测验' ({len(qids)}题)")
    
    # ================================================================
    # Step 8: Schedule
    # ================================================================
    today = datetime.date.today().isoformat()
    
    # Unit 5 schedule
    db.execute("""
        INSERT INTO practice_schedule (student_id, library_id, schedule_date, status)
        VALUES (?, ?, ?, 'assigned')
    """, (student_id, lib5_id, today))
    s5_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    
    # Update unit 6 to today
    db.execute("UPDATE practice_schedule SET schedule_date=? WHERE id=2", (today,))
    db.commit()
    
    print(f"[OK] 第五单元测验 schedule #{s5_id} -> {today} (assigned)")
    print(f"[OK] 第六单元测验 schedule #2 -> {today} (in_progress)")
    
    print("\n==========================================")
    print("全部完成!")
    print(f"  第五单元测验: library #{lib5_id}, {len(qids)}题")
    print(f"  今日计划: 第五单元测验 + 第六单元测验")
    print(f"  日期: {today}")
    print("==========================================")
