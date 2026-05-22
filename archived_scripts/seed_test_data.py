"""创建测试数据：题库 + 练习库 + 练习计划"""
import sqlite3, json, datetime as dt

db = sqlite3.connect('instance/tutor.db')
db.row_factory = sqlite3.Row

stu = db.execute('SELECT id FROM students LIMIT 1').fetchone()
if not stu:
    print("ERROR: no student")
    exit(1)
sid = stu['id']

db.execute("UPDATE question_bank SET status='active' WHERE student_id=? AND status='pending'", (sid,))
existing = db.execute("SELECT COUNT(*) as c FROM question_bank WHERE student_id=? AND status='active'", (sid,)).fetchone()
if existing['c'] >= 15:
    print(f"已经有{existing['c']}道题，跳过创建")
else:
    questions = [
        (sid, 'chinese', 'fill', 1, '看拼音写词语: péng yǒu', None, '朋友'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: lǎo shī', None, '老师'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: xué xí', None, '学习'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: kuài lè', None, '快乐'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: měi hǎo', None, '美好'),
        (sid, 'chinese', 'choice', 2, '"明"字的部首是什么？', json.dumps(['日','月','明','木']), '日'),
        (sid, 'chinese', 'fill', 1, '填入合适的字: 自（ ）', None, '己'),
        (sid, 'chinese', 'choice', 2, '下列哪个是整体认读音节？', json.dumps(['zhī','yi','shì','sī']), 'yi'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: huā duǒ', None, '花朵'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: shù yè', None, '树叶'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: tiān kōng', None, '天空'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: fēi jī', None, '飞机'),
        (sid, 'chinese', 'fill', 1, '看拼音写词语: dà xiàng', None, '大象'),
        (sid, 'chinese', 'choice', 2, '"还"字有几画？', json.dumps(['6','7','8','9']), '7'),
        (sid, 'chinese', 'choice', 2, '"长"字的笔顺规则？', json.dumps(['先横后竖','先撇后捺','先上后下','先左后右']), '先撇后捺'),
    ]
    for q in questions:
        db.execute("""INSERT OR IGNORE INTO question_bank 
            (student_id, subject, question_type, difficulty_assigned, question_text, choices, answer, knowledge_point, status)
            VALUES (?,?,?,?,?,?,?,'语文','active')""", q)
    db.commit()
    print(f"创建了{len(questions)}道题")

# Get active question IDs
qids = [r['id'] for r in db.execute(
    "SELECT id FROM question_bank WHERE student_id=? AND status='active' LIMIT 15", (sid,)).fetchall()]
print(f"可用题目数: {len(qids)}")

# Create library
lib = db.execute("SELECT id FROM practice_library WHERE student_id=? LIMIT 1", (sid,)).fetchone()
if lib:
    lib_id = lib['id']
    print(f"已有练习库 id={lib_id}")
else:
    db.execute("""INSERT INTO practice_library 
        (student_id, practice_type, title, subject, question_count, coverage)
        VALUES (?,'daily','每日练习','chinese',?,'第一课-第四课')""", (sid, len(qids)))
    lib_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    print(f"创建练习库 id={lib_id}")

# Link questions
for i, qid in enumerate(qids[:15]):
    db.execute("INSERT OR IGNORE INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?,?,?)",
               (lib_id, qid, i))
db.commit()
count = db.execute("SELECT COUNT(*) as c FROM practice_library_questions WHERE library_id=?", (lib_id,)).fetchone()
print(f"练习库关联题目: {count['c']}题")

# Create schedule for today
today = dt.date.today().isoformat()
sched = db.execute("SELECT id FROM practice_schedule WHERE student_id=? AND schedule_date=?", (sid, today)).fetchone()
if sched:
    print(f"已有今日计划 id={sched['id']}")
else:
    db.execute("""INSERT INTO practice_schedule (student_id, library_id, schedule_date, status)
        VALUES (?,?,?,'assigned')""", (sid, lib_id, today))
    sched_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    print(f"创建今日计划 id={sched_id}, date={today}")

db.commit()
print("DONE")
