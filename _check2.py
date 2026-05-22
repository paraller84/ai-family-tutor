import sqlite3
db = sqlite3.connect('instance/tutor.db')

# Check schedule 2
sched = db.execute('SELECT * FROM practice_schedule WHERE id=2').fetchone()
cols = [c[1] for c in db.execute('PRAGMA table_info(practice_schedule)').fetchall()]
if sched:
    sched_dict = dict(zip(cols, sched))
    print('Schedule 2:', sched_dict)
    lib_id = sched_dict.get('library_id', 0) if sched_dict else 0
    if lib_id:
        lib = db.execute('SELECT * FROM practice_library WHERE id=?', (lib_id,)).fetchone()
        lib_cols = [c[1] for c in db.execute('PRAGMA table_info(practice_library)').fetchall()]
        if lib:
            lib_dict = dict(zip(lib_cols, lib))
            print('Library:', lib_dict)
        # Check questions
        qids = [r[0] for r in db.execute('SELECT question_id FROM practice_library_questions WHERE library_id=?', (lib_id,)).fetchall()]
        print(f'Question IDs ({len(qids)}): {qids[:5]}...')
        if qids:
            types = db.execute('SELECT question_type, COUNT(*) FROM question_bank WHERE id IN ({}) GROUP BY question_type'.format(
                ','.join('?' * len(qids))), qids).fetchall()
            for t, c in types:
                print(f'  {t}: {c}')
            # Show first pinyin_to_word
            sample = db.execute('SELECT id, question_text, answer FROM question_bank WHERE id IN ({}) AND question_type="pinyin_to_word" LIMIT 1'.format(
                ','.join('?' * len(qids))), qids).fetchone()
            if sample:
                print(f'Sample pinyin_to_word: id={sample[0]} text="{sample[1]}" answer="{sample[2]}"')
else:
    print('Schedule 2 not found')
