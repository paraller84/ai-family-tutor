"""Batch B: 旧系统冻结 + 空表清理 + 死模板/脚本归档"""
import sqlite3, os, shutil, sys

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance', 'tutor.db')
PROJECT_DIR = os.path.dirname(os.path.dirname(__file__))

def rename_table(db, old, new):
    db.execute(f"ALTER TABLE \"{old}\" RENAME TO \"{new}\"")
    print(f"  → 重命名: {old} → {new}")

def drop_table(db, name):
    db.execute(f"DROP TABLE IF EXISTS \"{name}\"")
    print(f"  → 删除: {name}")

print("=" * 60)
print("Batch B: 数据库清理")
print("=" * 60)

db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row

# 1. 旧系统表冻结（重命名，非删除）
print("\n【旧系统表冻结】")
old_tables = [
    ('practice_sessions', '_archive_practice_sessions'),
    ('practice_answers', '_archive_practice_answers'),
]
for old, new in old_tables:
    exists = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (old,)).fetchone()
    if exists:
        rename_table(db, old, new)
    else:
        print(f"  → 跳过(不存在): {old}")
db.commit()

# 2. 空表删除
print("\n【空表删除】")
empty_tables = ['exam_papers', 'exam_questions', 'exam_analysis', 'knowledge_points',
                'learning_plans', 'questions', 'coin_approvals', 'student_titles', 'english_words']

for t in empty_tables:
    exists = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    if exists:
        count = db.execute(f"SELECT COUNT(*) as c FROM \"{t}\"").fetchone()['c']
        if count == 0:
            drop_table(db, t)
        else:
            print(f"  → 跳过(非空): {t} ({count}行)")
    else:
        print(f"  → 跳过(不存在): {t}")
db.commit()

# 3. 删除 sqlite_sequence 中的清理掉的表记录
for t in empty_tables + [old for old,_ in old_tables]:
    exists = db.execute("SELECT name FROM sqlite_sequence WHERE name=?", (t,)).fetchone()
    if exists:
        db.execute("DELETE FROM sqlite_sequence WHERE name=?", (t,))
        print(f"  → 清理 sqlite_sequence: {t}")
db.commit()

db.close()

# 4. 死模板归档
print("\n【死模板归档】")
ARCHIVE_DIR = os.path.join(PROJECT_DIR, 'archived_templates')
dead_templates = [
    'templates/student/correct_feedback.html',
    'templates/student/wrong_feedback.html',
    'templates/student/profile.html',
    'templates/student/photo_correction.html',
    'templates/parent/question_bank/add.html',
    'templates/batch_import.html',
]
os.makedirs(ARCHIVE_DIR, exist_ok=True)
for rel_path in dead_templates:
    abs_path = os.path.join(PROJECT_DIR, rel_path)
    if os.path.exists(abs_path):
        dst = os.path.join(ARCHIVE_DIR, os.path.basename(rel_path))
        shutil.move(abs_path, dst)
        print(f"  → 归档: {rel_path} → archived_templates/")
    else:
        print(f"  → 跳过(不存在): {rel_path}")

# 5. 一次性脚本归档
print("\n【一次性脚本归档】")
SCRIPT_ARCHIVE = os.path.join(PROJECT_DIR, 'archived_scripts')
one_shot_scripts = [
    '001_add_v5_tables.py', 'batch_vl_plus.py', 'debug_db.py',
    'fix_choose_tone.py', 'fix_pinyin_tones.py', 'fix_pinyin_v2.py',
    'generate_lessons_16_20.py', 'generate_unit5.py', 'generate_unit5_part2.py',
    'generate_unit7_lesson_exercises.py', 'import_units67.py', 'map_lessons.py',
    'run_pipeline.sh', 'seed_test_data.py', 'test_api.py', 'test_api_v2.py', 'test_pad_layout.py',
    'agent_pipeline.py',
]
os.makedirs(SCRIPT_ARCHIVE, exist_ok=True)
for f in one_shot_scripts:
    abs_path = os.path.join(PROJECT_DIR, 'scripts', f)
    if os.path.exists(abs_path):
        dst = os.path.join(SCRIPT_ARCHIVE, f)
        shutil.move(abs_path, dst)
        print(f"  → 归档: scripts/{f} → archived_scripts/")
    else:
        print(f"  → 跳过(不存在): scripts/{f}")

# 保留的脚本（仍有用）
kept = ['add_lesson_source.py', 'add_new_types_to_libraries.py',
        'audit_tables.py', 'generate_new_question_types.py']
print(f"\n  保留: {', '.join(kept)}")

print("\n" + "=" * 60)
print("Batch B 完成！")
print("=" * 60)
