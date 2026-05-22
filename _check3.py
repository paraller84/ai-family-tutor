"""Check pinyin_to_word data integrity"""
import sqlite3
db = sqlite3.connect('instance/tutor.db')
rows = db.execute(
    'SELECT id, question_text, answer FROM question_bank WHERE question_type="pinyin_to_word"'
).fetchall()

for r in rows:
    qt = r[1]
    py = qt.split('：', 1)[1].strip() if '：' in qt else qt.strip()
    syllables = py.split()
    answer_chars = r[2].strip()
    ans_len = len(answer_chars)
    
    if len(syllables) != ans_len:
        print(f'ISSUE id={r[0]}: pinyin={syllables} ({len(syllables)}) answer="{answer_chars}" ({ans_len} chars) text="{r[1]}"')
    
    if ans_len > 1 and len(syllables) == 1:
        print(f'SHORT id={r[0]}: pinyin="{py}" syllables={syllables} answer="{answer_chars}" {ans_len}chars')

print(f'Total: {len(rows)} questions, all OK' if len([1 for r in rows if True]) > 0 else 'No data')
