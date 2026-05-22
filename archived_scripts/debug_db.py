import sqlite3, json
db = sqlite3.connect('instance/tutor.db')
db.row_factory = sqlite3.Row

s = db.execute('SELECT * FROM practice_schedule WHERE id=1').fetchone()
if s:
    d = dict(s)
    print('Schedule 1:', d)
else:
    print('Schedule 1: None')

l = db.execute('SELECT * FROM practice_library WHERE id=1').fetchone()
if l:
    print('Library 1:', dict(l))
else:
    print('Library 1: None')

plq = db.execute('SELECT * FROM practice_library_questions WHERE library_id=1').fetchall()
print('Library questions count:', len(plq))
for p in plq[:3]:
    print('  ', dict(p))

qb = db.execute("SELECT id, question_text, answer FROM question_bank WHERE status='active' LIMIT 5").fetchall()
print('Questions:', [(q[0], q[1][:30], q[2]) for q in qb])
