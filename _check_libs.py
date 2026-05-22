import sqlite3, json
db = sqlite3.connect('/home/openclaw/edu-hub/ai-family-tutor/instance/tutor.db')
db.row_factory = sqlite3.Row

# Check practice libraries and their schedules
print("=== practice_library ===")
rows = db.execute("SELECT id, title, practice_type, subject, question_count, coverage FROM practice_library").fetchall()
for r in rows:
    d = dict(r)
    print(f"  lib={d['id']} | title={d['title']} | type={d['practice_type']} | coverage={d['coverage']}")

print("\n=== practice_schedule linkage ===")
rows = db.execute("SELECT ps.id, ps.library_id, ps.student_id, ps.schedule_date, ps.status, pl.title, pl.question_count FROM practice_schedule ps JOIN practice_library pl ON ps.library_id=pl.id ORDER BY pl.id").fetchall()
for r in rows:
    d = dict(r)
    print(f"  sched={d['id']} | lib={d['library_id']} | '{d['title']}' | {d['schedule_date']} | {d['status']} | {d['question_count']}题")
print("\n=== practice_library_questions sample for lib 6 ===")
rows = db.execute("""
    SELECT plq.library_id, plq.question_id, plq.sort_order, qb.question_type, qb.question_text, qb.lesson_number
    FROM practice_library_questions plq 
    JOIN question_bank qb ON plq.question_id = qb.id
    WHERE plq.library_id = (SELECT library_id FROM practice_schedule WHERE id=5)
    LIMIT 5
""").fetchall()
for r in rows:
    d = dict(r)
    print(f"  lib={d['library_id']} | qid={d['question_id']} | sort={d['sort_order']} | type={d['question_type']} | text={d['question_text'][:40]} | lesson={d['lesson_number']}")
