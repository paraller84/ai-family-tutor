"""生成 P0.2 写汉字 + P0.3 组词造句 题型数据"""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db import get_db
from app import create_app

app = create_app()
with app.app_context():
    db = get_db()

    # ============================================================
    # Part 1: 写汉字 (write_char) — 从 textbook_chars 生成
    # ============================================================
    print("=" * 60)
    print("Part 1: 生成写汉字 (write_char) 题型")
    print("=" * 60)
    
    chars = db.execute("""
        SELECT tc.char, tc.pinyin, tc.char_type, tl.lesson_number, tl.lesson_title
        FROM textbook_chars tc
        JOIN textbook_lessons tl ON tc.lesson_id = tl.id
        WHERE tc.char_type = 'write'
        ORDER BY tl.lesson_number, tc.id
    """).fetchall()
    
    print(f"可用会写字（会写）: {len(chars)} 个")
    
    new_write = 0
    skip_write = 0
    for c in chars:
        char = c['char']
        pinyin = c['pinyin'] or ''
        lesson_num = c['lesson_number']
        
        # 去重：检查是否已有该字的 write_char 题型
        exists = db.execute(
            "SELECT id FROM question_bank WHERE question_type='write_char' AND answer=? AND lesson_number=?",
            (char, lesson_num)
        ).fetchone()
        if exists:
            skip_write += 1
            continue
        
        db.execute(
            "INSERT INTO question_bank (student_id, subject, question_type, question_text, answer, "
            "lesson_number, difficulty_assigned, status, knowledge_point, created_at) "
            "VALUES (1, 'chinese', 'write_char', ?, ?, ?, 2, 'active', ?, datetime('now'))",
            (f"写汉字：{pinyin}", char, lesson_num, f"会写字·第{lesson_num}课")
        )
        new_write += 1
    
    db.commit()
    print(f"新增 write_char: {new_write} 题, 跳过(已存在): {skip_write} 题")

    # ============================================================
    # Part 2: 组词造句 (sentence_form) — 从 chinese_words 生成
    # ============================================================
    print("\n" + "=" * 60)
    print("Part 2: 生成组词造句 (sentence_form) 题型")
    print("=" * 60)
    
    words = db.execute("""
        SELECT DISTINCT cw.word, cw.lesson FROM chinese_words cw
        WHERE cw.word IS NOT NULL AND cw.word != ''
        ORDER BY cw.lesson, cw.id
    """).fetchall()
    
    print(f"可用词语: {len(words)} 个")
    
    new_sent = 0
    skip_sent = 0
    for w in words:
        word = w['word'].strip()
        lesson_num = w['lesson'] or 0
        if len(word) < 2:
            skip_sent += 1
            continue
        
        # 去重
        exists = db.execute(
            "SELECT id FROM question_bank WHERE question_type='sentence_form' AND answer=? AND lesson_number=?",
            (word, lesson_num)
        ).fetchone()
        if exists:
            skip_sent += 1
            continue
        
        db.execute(
            "INSERT INTO question_bank (student_id, subject, question_type, question_text, answer, "
            "lesson_number, difficulty_assigned, status, knowledge_point, created_at) "
            "VALUES (1, 'chinese', 'sentence_form', ?, ?, ?, 3, 'active', ?, datetime('now'))",
            (f"用「{word}」造句", word, lesson_num, f"组词造句·第{lesson_num}课")
        )
        new_sent += 1
    
    db.commit()
    print(f"新增 sentence_form: {new_sent} 题, 跳过(已存在/过短): {skip_sent} 题")

    # ============================================================
    # Part 3: 统计结果
    # ============================================================
    print("\n" + "=" * 60)
    print("统计结果")
    print("=" * 60)
    stats = db.execute("""
        SELECT question_type, COUNT(*) as cnt FROM question_bank
        WHERE subject='chinese' AND status='active'
        GROUP BY question_type ORDER BY cnt DESC
    """).fetchall()
    for s in stats:
        print(f"  {s['question_type']}: {s['cnt']} 题")

    print("\n✅ 生成完成！")
