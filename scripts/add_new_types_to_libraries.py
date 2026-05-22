"""将新题型（write_char + sentence_form）添加到现有练习库"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db import get_db
from app import create_app

app = create_app()
with app.app_context():
    db = get_db()

    # ============================================================
    # 1) 记录已存在的 lesson_test library_id → lesson_number 映射
    # ============================================================
    libs = db.execute("""
        SELECT pl.id, ps.id as schedule_id
        FROM practice_library pl
        JOIN practice_schedule ps ON pl.id = ps.library_id
        WHERE pl.practice_type = 'lesson_test'
        ORDER BY pl.id
    """).fetchall()
    
    print(f"现有 lesson_test 库: {len(libs)} 个")
    
    # 根据 title 推断 lesson_number
    lesson_map = {}  # lesson_number → {library_id, schedule_id}
    for lib in libs:
        lib_id = lib['id']
        sched_id = lib['schedule_id']
        row = db.execute("SELECT title FROM practice_library WHERE id=?", (lib_id,)).fetchone()
        title = row['title'] if row else ''
        # 从 "第X课·XXX" 提取课号
        m = re.search(r'第(\d+)课', title)
        if m:
            ln = int(m.group(1))
            lesson_map[ln] = {'library_id': lib_id, 'schedule_id': sched_id}
    
    print(f"映射到课号: {sorted(lesson_map.keys())}")
    
    # ============================================================
    # 2) 为 lesson 21 创建新库 (缺少的第21课)
    # ============================================================
    if 21 not in lesson_map:
        print("\n21课（我不能失信）缺少练习库，新建中...")
        # 查 lesson 21 的课文名
        les = db.execute("SELECT lesson_title FROM textbook_lessons WHERE lesson_number=21").fetchone()
        title_21 = les['lesson_title'] if les else '我不能失信'
        
        # 获取 lesson 21 的可用数据
        wc_21 = db.execute(
            "SELECT COUNT(*) as c FROM textbook_chars tc JOIN textbook_lessons tl ON tc.lesson_id=tl.id WHERE tl.lesson_number=21"
        ).fetchone()['c']
        sf_21 = db.execute(
            "SELECT COUNT(*) as c FROM question_bank WHERE lesson_number=21 AND question_type='sentence_form'"
        ).fetchone()['c']
        
        # 创建 practice_library
        db.execute(
            "INSERT INTO practice_library (student_id, practice_type, title, subject, question_count, coverage, status) "
            "VALUES (1, 'lesson_test', ?, 'chinese', 0, ?, 'active')",
            (f"第21课·{title_21}", json.dumps({"lesson": 21, "lesson_name": f"第21课·{title_21}"}))
        )
        db.commit()
        new_lib_id = db.execute("SELECT last_insert_rowid() as id").fetchone()['id']
        
        # 创建 practice_schedule
        db.execute(
            "INSERT INTO practice_schedule (student_id, library_id, schedule_date, status) "
            "VALUES (1, ?, date('now', '+1 day'), 'assigned')",
            (new_lib_id,)
        )
        db.commit()
        new_sched_id = db.execute("SELECT last_insert_rowid() as id").fetchone()['id']
        
        lesson_map[21] = {'library_id': new_lib_id, 'schedule_id': new_sched_id}
        print(f"  → 库ID={new_lib_id}, 排期ID={new_sched_id}, 会写字{wc_21}个, 造句{sf_21}个")
    
    # ============================================================
    # 3) 将新题目添加到对应练习库
    # ============================================================
    print("\n" + "=" * 60)
    print("添加题目到练习库")
    print("=" * 60)
    
    total_added = 0
    
    for ln, info in sorted(lesson_map.items()):
        lib_id = info['library_id']
        added = 0
        
        # 获取练习库现有题目的ID（用于去重）
        existing_ids = set()
        existing_rows = db.execute(
            "SELECT question_id FROM practice_library_questions WHERE library_id=?", (lib_id,)
        ).fetchall()
        existing_ids = set(r['question_id'] for r in existing_rows)
        
        # 将 write_char 题加入
        wc_ids = db.execute("""
            SELECT MIN(id) as qid FROM question_bank 
            WHERE question_type='write_char' AND lesson_number=? AND status='active'
            GROUP BY answer
        """, (ln,)).fetchall()
        
        for row in wc_ids:
            qid = row['qid']
            if qid and qid not in existing_ids:
                max_order = db.execute(
                    "SELECT COALESCE(MAX(sort_order), 0) as mx FROM practice_library_questions WHERE library_id=?",
                    (lib_id,)
                ).fetchone()['mx']
                db.execute(
                    "INSERT INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?,?,?)",
                    (lib_id, qid, max_order + 1)
                )
                existing_ids.add(qid)
                added += 1
        
        # 将 sentence_form 题加入
        sf_ids = db.execute("""
            SELECT MIN(id) as qid FROM question_bank 
            WHERE question_type='sentence_form' AND lesson_number=? AND status='active'
            GROUP BY answer
        """, (ln,)).fetchall()
        
        for row in sf_ids:
            qid = row['qid']
            if qid and qid not in existing_ids:
                max_order = db.execute(
                    "SELECT COALESCE(MAX(sort_order), 0) as mx FROM practice_library_questions WHERE library_id=?",
                    (lib_id,)
                ).fetchone()['mx']
                db.execute(
                    "INSERT INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?,?,?)",
                    (lib_id, qid, max_order + 1)
                )
                existing_ids.add(qid)
                added += 1
        
        # 更新 question_count
        new_count = db.execute(
            "SELECT COUNT(*) as c FROM practice_library_questions WHERE library_id=?",
            (lib_id,)
        ).fetchone()['c']
        db.execute(
            "UPDATE practice_library SET question_count=? WHERE id=?",
            (new_count, lib_id)
        )
        
        print(f"  第{ln}课 (库{lib_id}): +{added} 题 → 共{new_count}题")
        total_added += added
    
    db.commit()
    
    print(f"\n✅ 总共新增 {total_added} 题到练习库")
    
    # ============================================================
    # 4) 最终统计
    # ============================================================
    print("\n" + "=" * 60)
    print("最终统计")
    print("=" * 60)
    stats = db.execute("""
        SELECT pl.id, pl.title, COUNT(plq.id) as q_count, 
               GROUP_CONCAT(DISTINCT qb.question_type) as types
        FROM practice_library pl
        LEFT JOIN practice_library_questions plq ON pl.id = plq.library_id
        LEFT JOIN question_bank qb ON plq.question_id = qb.id
        WHERE pl.practice_type = 'lesson_test'
        GROUP BY pl.id ORDER BY pl.id
    """).fetchall()
    for s in stats:
        print(f"  {s['title']}: {s['q_count']}题 [{s['types'] or '空'}]")
