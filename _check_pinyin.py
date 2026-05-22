import sqlite3, json
db = sqlite3.connect('/home/openclaw/edu-hub/ai-family-tutor/instance/tutor.db')
db.row_factory = sqlite3.Row

# 查看所有pinyin_to_word的text格式
rows = db.execute("SELECT question_type, question_text, answer FROM question_bank WHERE question_type='pinyin_to_word'").fetchall()
print(f"Total pinyin_to_word questions: {len(rows)}")
for r in rows[:10]:
    d = dict(r)
    t = d['question_text']
    # 提取拼音部分
    if '：' in t:
        pinyin_part = t.split('：', 1)[1]
    else:
        pinyin_part = t
    syllables = pinyin_part.split()
    answer_chars = d['answer']
    print(f"  pinyin='{pinyin_part}' chars='{answer_chars}' syl_count={len(syllables)} char_count={len(answer_chars)}")

# 检查practice_schedule中今天或未完成的
print("\n=== practice_schedule ===")
rows = db.execute("SELECT id, library_id, student_id, schedule_date, status FROM practice_schedule ORDER BY schedule_date").fetchall()
for r in rows:
    d = dict(r)
    print(f"  id={d['id']} | lib={d['library_id']} | student={d['student_id']} | date={d['schedule_date']} | status={d['status']}")

# 查看一道pinyin_to_word题目完整的practice_records数据
print("\n=== sample question from library ===")
row = db.execute("""
    SELECT plq.library_id, qb.id, qb.question_type, qb.question_text, qb.answer
    FROM practice_library_questions plq
    JOIN question_bank qb ON plq.question_id = qb.id
    WHERE qb.question_type='pinyin_to_word'
    LIMIT 3
""").fetchone()
if row:
    d = dict(row)
    print(f"  library_id={d['library_id']} | qid={d['id']} | text={d['question_text']} | answer={d['answer']}")
