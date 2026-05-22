"""Add lesson_number column to question_bank and backfill existing data."""
import sqlite3, re, sys

DB = 'instance/tutor.db'

def get_db():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def add_column():
    """Add lesson_number column to question_bank if not exists."""
    db = get_db()
    cols = [r[1] for r in db.execute("PRAGMA table_info(question_bank)").fetchall()]
    if 'lesson_number' not in cols:
        db.execute("ALTER TABLE question_bank ADD COLUMN lesson_number INTEGER")
        print("✅ Added lesson_number column to question_bank")
    else:
        print("ℹ️  lesson_number column already exists")
    db.commit()
    db.close()

def find_lesson_for_word(word, db):
    """Find lesson number for a given word."""
    # Try chinese_words
    w = db.execute("SELECT lesson FROM chinese_words WHERE word = ?", (word,)).fetchone()
    if w and w['lesson']:
        return w['lesson']
    # Try textbook_words
    w2 = db.execute("""
        SELECT tl.lesson_number FROM textbook_words tw
        JOIN textbook_lessons tl ON tw.lesson_id = tl.id
        WHERE tw.word = ?
    """, (word,)).fetchone()
    if w2:
        return w2['lesson_number']
    # Try matching first char in chinese_chars or textbook_chars
    fc = word[0] if word else ''
    c = db.execute("""
        SELECT DISTINCT tl.lesson_number FROM textbook_chars tc
        JOIN textbook_lessons tl ON tc.lesson_id = tl.id
        WHERE tc.char = ?
        LIMIT 1
    """, (fc,)).fetchone()
    if c:
        return c['lesson_number']
    return None

def find_lesson_for_char(char, db):
    """Find lesson number for a single character."""
    # Try textbook_chars
    c = db.execute("""
        SELECT DISTINCT tl.lesson_number FROM textbook_chars tc
        JOIN textbook_lessons tl ON tc.lesson_id = tl.id
        WHERE tc.char = ?
        LIMIT 1
    """, (char,)).fetchone()
    if c:
        return c['lesson_number']
    return None

def backfill():
    """Backfill lesson_number for all questions in libraries 3 and 5."""
    db = get_db()
    
    # Get all question IDs in libraries 3 and 5
    qids = db.execute("""
        SELECT DISTINCT qb.id, qb.question_type, qb.question_text, qb.answer
        FROM practice_library_questions plq
        JOIN question_bank qb ON plq.question_id = qb.id
        WHERE plq.library_id IN (3, 5)
        ORDER BY qb.id
    """).fetchall()
    
    updated = 0
    skip = 0
    for r in qids:
        qid = r['id']
        qtype = r['question_type']
        
        # Skip if already has lesson_number
        existing = db.execute("SELECT lesson_number FROM question_bank WHERE id = ?", (qid,)).fetchone()
        if existing and existing['lesson_number']:
            skip += 1
            continue
        
        lesson = None
        if qtype == 'pinyin_to_word':
            lesson = find_lesson_for_word(r['answer'], db)
        elif qtype == 'choose_pinyin':
            m = re.search(r"['\"](.)['\"]", r['question_text'])
            char = m.group(1) if m else ''
            if char:
                lesson = find_lesson_for_char(char, db)
        elif qtype == 'fill_blank':
            # For fill_blank, derive from nearby lessons or words in the answer
            for word in r['answer'].split():
                lesson = find_lesson_for_word(word, db)
                if lesson:
                    break
            if not lesson:
                # Try matching chars in answer
                for ch in r['answer']:
                    lesson = find_lesson_for_char(ch, db)
                    if lesson:
                        break
        
        if lesson:
            db.execute("UPDATE question_bank SET lesson_number = ? WHERE id = ?", (lesson, qid))
            updated += 1
            print(f"  Q{qid} [{qtype:15s}] → l{lesson}")
        else:
            print(f"  Q{qid} [{qtype:15s}] → ? (unmapped)")
    
    db.commit()
    print(f"\n✅ Updated {updated} questions, {skip} already had lesson_number")
    db.close()

if __name__ == '__main__':
    add_column()
    backfill()
