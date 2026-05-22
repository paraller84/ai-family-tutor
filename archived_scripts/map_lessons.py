import sqlite3, re

db = sqlite3.connect('instance/tutor.db')
db.row_factory = sqlite3.Row

print("=== pinyin_to_word → lesson mapping ===")
for lib_id in [5, 3]:
    name = "第五单元" if lib_id == 5 else "第六单元"
    print(f"\n--- {name} ---")
    for r in db.execute("""
        SELECT qb.id, qb.question_text, qb.answer
        FROM practice_library_questions plq
        JOIN question_bank qb ON plq.question_id = qb.id
        WHERE plq.library_id = ? AND qb.question_type = 'pinyin_to_word'
        ORDER BY plq.sort_order
    """, (lib_id,)):
        ans = r['answer']
        qid = r['id']
        lesson_found = None
        
        # Try chinese_words
        w = db.execute("SELECT lesson FROM chinese_words WHERE word = ?", (ans,)).fetchone()
        if w: lesson_found = w['lesson']
        
        # Try textbook_words
        if not lesson_found:
            w2 = db.execute("""
                SELECT tl.lesson_number FROM textbook_words tw
                JOIN textbook_lessons tl ON tw.lesson_id = tl.id
                WHERE tw.word = ?
            """, (ans,)).fetchone()
            if w2: lesson_found = w2['lesson_number']
        
        # Try matching first char
        if not lesson_found:
            fc = ans[0] if ans else ''
            c = db.execute("SELECT lesson FROM chinese_chars WHERE char = ? AND lesson BETWEEN 16 AND 21", (fc,)).fetchone()
            if c: lesson_found = c['lesson']
        
        status = f"l{lesson_found}" if lesson_found else "?"
        print(f"  Q{qid:>3} [{status}] {ans:<10}")

print("\n=== choose_pinyin mapping ===")
for lib_id in [5, 3]:
    name = "U5" if lib_id == 5 else "U6"
    for r in db.execute("""
        SELECT qb.id, qb.question_text, qb.answer
        FROM practice_library_questions plq
        JOIN question_bank qb ON plq.question_id = qb.id
        WHERE plq.library_id = ? AND qb.question_type = 'choose_pinyin'
        ORDER BY plq.sort_order
    """, (lib_id,)):
        m = re.search(r"['\"](.)['\"]", r['question_text'])
        char = m.group(1) if m else ''
        lesson_found = None
        c = db.execute("SELECT lesson FROM chinese_chars WHERE char = ?", (char,)).fetchone()
        if c: lesson_found = c['lesson']
        if not lesson_found:
            c2 = db.execute("""
                SELECT tl.lesson_number FROM textbook_chars tc
                JOIN textbook_lessons tl ON tc.lesson_id = tl.id
                WHERE tc.char = ?
            """, (char,)).fetchone()
            if c2: lesson_found = c2['lesson_number']
        status = f"l{lesson_found}" if lesson_found else "?"
        print(f"  Q{r['id']:>3} [{status}] 给'{char}'选读音")

db.close()
