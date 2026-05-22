import sqlite3
db = sqlite3.connect('instance/tutor.db')
rows = db.execute('SELECT id, question_text, answer FROM question_bank WHERE question_type="pinyin_to_word" LIMIT 20').fetchall()
for r in rows:
    print(f'  id={r[0]:3d}  text="{r[1]}"  answer="{r[2]}"')
total = db.execute('SELECT COUNT(*) FROM question_bank WHERE question_type="pinyin_to_word"').fetchone()[0]
print(f'--- Total: {total} pinyin_to_word questions')
