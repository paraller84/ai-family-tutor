"""AI家庭教师 v5.0 数据库迁移 — 新增13张表"""
import sqlite3, os, sys

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance', 'tutor.db')
ALT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'tutor.db')

for path in [DB_PATH, ALT_PATH]:
    if os.path.exists(path):
        DB_PATH = path
        break

print(f"📁 数据库路径: {DB_PATH}")
conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys=ON")
conn.row_factory = sqlite3.Row
db = conn

SQL = """
-- ============================================================
-- L1 内容源 — 课本库
-- ============================================================

CREATE TABLE IF NOT EXISTS textbook_units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    semester TEXT NOT NULL,
    unit_number INTEGER NOT NULL,
    unit_name TEXT DEFAULT '',
    UNIQUE(student_id, semester, unit_number)
);

CREATE TABLE IF NOT EXISTS textbook_lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    unit_id INTEGER REFERENCES textbook_units(id),
    semester TEXT NOT NULL DEFAULT '',
    lesson_number INTEGER NOT NULL,
    lesson_title TEXT DEFAULT '',
    recog_chars TEXT DEFAULT '',       -- 会认字，逗号分隔
    write_chars TEXT DEFAULT '',       -- 会写字，逗号分隔
    UNIQUE(student_id, semester, lesson_number)
);

CREATE TABLE IF NOT EXISTS textbook_chars (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    lesson_id INTEGER REFERENCES textbook_lessons(id),
    semester TEXT NOT NULL DEFAULT '',
    char TEXT NOT NULL,
    pinyin TEXT DEFAULT '',
    char_type TEXT DEFAULT 'write',     -- 'recog' 会认 / 'write' 会写
    strokes INTEGER,
    radical TEXT DEFAULT '',
    structure TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tb_chars_sem ON textbook_chars(student_id, semester, char);

CREATE TABLE IF NOT EXISTS textbook_words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    lesson_id INTEGER REFERENCES textbook_lessons(id),
    semester TEXT NOT NULL DEFAULT '',
    word TEXT NOT NULL,
    pinyin TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tb_words_sem ON textbook_words(student_id, semester, word);

CREATE TABLE IF NOT EXISTS textbook_lesson_texts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    lesson_id INTEGER REFERENCES textbook_lessons(id),
    semester TEXT NOT NULL DEFAULT '',
    lesson_number INTEGER,
    source_text TEXT NOT NULL,           -- 原始课文全文
    chinese_meaning TEXT DEFAULT ''      -- 中文释义（文言文等）
);

-- ============================================================
-- L1 内容源 — 试卷分析
-- ============================================================

CREATE TABLE IF NOT EXISTS exam_papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    semester TEXT NOT NULL DEFAULT '',
    title TEXT DEFAULT '',
    exam_date TEXT,
    total_score INTEGER DEFAULT 100,
    score_earned INTEGER,
    question_count INTEGER DEFAULT 0,
    raw_ocr_text TEXT,              -- OCR原始文本
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS exam_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL REFERENCES exam_papers(id),
    question_number INTEGER,
    question_type TEXT NOT NULL,      -- 'choice','fill','writing','calc',etc
    question_text TEXT NOT NULL,
    student_answer TEXT,
    correct_answer TEXT,
    score INTEGER DEFAULT 1,
    is_correct INTEGER DEFAULT 0,
    knowledge_point TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS exam_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL REFERENCES exam_papers(id),
    student_id INTEGER NOT NULL REFERENCES students(id),
    semantic_version TEXT DEFAULT 'v1.0',
    analysis_data TEXT NOT NULL,       -- JSON: 题型分布/知识点覆盖/难度评估/出题规律/样本
    created_at TEXT DEFAULT (datetime('now'))
);

-- ============================================================
-- L2 题库
-- ============================================================

CREATE TABLE IF NOT EXISTS question_bank (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    subject TEXT NOT NULL,              -- 'chinese','math','english'
    question_type TEXT NOT NULL,        -- 'choice','fill','writing','calc','spell',etc
    difficulty_assigned INTEGER DEFAULT 1,  -- LLM初始难度 1-5
    difficulty_effective REAL DEFAULT 1.0,  -- 校准后难度
    question_text TEXT NOT NULL,
    choices TEXT,                        -- JSON array for choice questions
    answer TEXT NOT NULL,
    explanation TEXT DEFAULT '',
    knowledge_point TEXT DEFAULT '',
    source TEXT DEFAULT 'ai_generated',  -- 'ai_generated','exam_import','manual'
    status TEXT DEFAULT 'pending',       -- pending→active→dormant_too_easy/dormant_too_hard→archived
    total_attempts INTEGER DEFAULT 0,
    correct_attempts INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')),
    last_used_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_qb_status ON question_bank(student_id, subject, status);
CREATE INDEX IF NOT EXISTS idx_qb_kp ON question_bank(student_id, subject, knowledge_point);

-- ============================================================
-- L3 练习库
-- ============================================================

CREATE TABLE IF NOT EXISTS practice_library (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    practice_type TEXT NOT NULL,        -- 'daily','big_practice','challenge','unit_test'
    title TEXT NOT NULL,
    subject TEXT NOT NULL DEFAULT 'chinese',
    question_count INTEGER DEFAULT 15,
    coverage JSON,                       -- 覆盖范围: {units:[1,2], lessons:[1-4], chars_count:20}
    status TEXT DEFAULT 'active',        -- active/archived
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS practice_library_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    library_id INTEGER NOT NULL REFERENCES practice_library(id),
    question_id INTEGER NOT NULL REFERENCES question_bank(id),
    sort_order INTEGER DEFAULT 0,
    UNIQUE(library_id, question_id)
);

-- ============================================================
-- L4 练习计划 + 执行
-- ============================================================

CREATE TABLE IF NOT EXISTS practice_schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    library_id INTEGER NOT NULL REFERENCES practice_library(id),
    schedule_date TEXT NOT NULL,
    status TEXT DEFAULT 'assigned',      -- assigned→in_progress→completed
    started_at TEXT,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_ps_student ON practice_schedule(student_id, schedule_date);

CREATE TABLE IF NOT EXISTS practice_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    schedule_id INTEGER NOT NULL REFERENCES practice_schedule(id),
    question_id INTEGER REFERENCES question_bank(id),
    question_type TEXT,
    question_text TEXT,
    user_answer TEXT,
    correct_answer TEXT,
    is_correct INTEGER DEFAULT 0,
    attempt_number INTEGER DEFAULT 1,
    response_seconds INTEGER DEFAULT 0,
    answered_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_pr_schedule ON practice_records(schedule_id);
CREATE INDEX IF NOT EXISTS idx_pr_student ON practice_records(student_id);

-- 旧 questions 表数据迁移到 question_bank
INSERT OR IGNORE INTO question_bank 
    (student_id, subject, question_type, difficulty_assigned, difficulty_effective, 
     question_text, choices, answer, explanation, knowledge_point, source, status, 
     total_attempts, correct_attempts, created_at)
SELECT 
    1, subject, question_type, 
    CASE difficulty WHEN 'basic' THEN 1 WHEN 'advanced' THEN 3 WHEN 'challenge' THEN 5 ELSE 2 END,
    CASE difficulty WHEN 'basic' THEN 1.0 WHEN 'advanced' THEN 3.0 WHEN 'challenge' THEN 5.0 ELSE 2.0 END,
    question_text, choices, answer, explanation, knowledge_point, 'manual', 'active',
    0, 0, created_at
FROM questions WHERE is_active=1;
"""

# Split and execute
statements = [s.strip() for s in SQL.split(';') if s.strip()]
executed = 0
errors = []
for stmt in statements:
    try:
        db.executescript(stmt + ';')
        executed += 1
    except Exception as e:
        if 'already exists' not in str(e):
            errors.append(f"{stmt[:80]}... → {e}")

conn.commit()
print(f"✅ 执行 {executed} 条语句, {len(errors)} 个错误")
for e in errors:
    print(f"  ⚠️  {e}")

# Verify
tables = [r['name'] for r in db.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
).fetchall()]
print(f"\n📋 现有 {len(tables)} 张表:")
for t in tables:
    cols = [c[1] for c in db.execute(f"PRAGMA table_info({t})").fetchall()]
    print(f"  {t}: {len(cols)} 字段")

# Count migrated questions
count = db.execute("SELECT COUNT(*) as c FROM question_bank").fetchone()['c']
print(f"\n📊 question_bank 初始数据: {count} 题")
conn.close()
