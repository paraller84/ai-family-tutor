"""AI家庭教师 — 数据库工具（原生sqlite3，无需SQLAlchemy）"""
import sqlite3
import os
from datetime import datetime, date
from flask import current_app, g


def get_db():
    """获取数据库连接（每个请求一个）"""
    if 'tutor_db' not in g:
        db_path = os.path.join(current_app.instance_path, 'tutor.db')
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        g.tutor_db = sqlite3.connect(db_path)
        g.tutor_db.row_factory = sqlite3.Row
        g.tutor_db.execute("PRAGMA journal_mode=WAL")
        g.tutor_db.execute("PRAGMA foreign_keys=ON")
    return g.tutor_db


def close_db(e=None):
    db = g.pop('tutor_db', None)
    if db is not None:
        db.close()


def init_db():
    """初始化数据库表"""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS families (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pin_hash TEXT NOT NULL,
            pin_attempts INTEGER DEFAULT 0,
            pin_locked_until TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            family_id INTEGER NOT NULL REFERENCES families(id),
            name TEXT NOT NULL,
            avatar TEXT DEFAULT '😊',
            pin TEXT NOT NULL,
            grade TEXT DEFAULT '三年级',
            created_at TEXT DEFAULT (datetime('now')),
            is_active INTEGER DEFAULT 1,
            coins INTEGER DEFAULT 0,
            exp INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS student_titles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title_id TEXT NOT NULL,
            earned_at TEXT DEFAULT (datetime('now')),
            is_first INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS practice_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            mode TEXT NOT NULL,
            started_at TEXT DEFAULT (datetime('now')),
            ended_at TEXT,
            total_questions INTEGER DEFAULT 0,
            correct_count INTEGER DEFAULT 0,
            total_coins_earned INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS practice_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES practice_sessions(id),
            question_id INTEGER,
            question_type TEXT,
            question_text TEXT,
            correct_answer TEXT,
            user_answer TEXT,
            is_correct INTEGER DEFAULT 0,
            answered_at TEXT DEFAULT (datetime('now')),
            response_seconds INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS wrong_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            question_text TEXT,
            correct_answer TEXT,
            user_answer TEXT,
            knowledge_point TEXT,
            wrong_count INTEGER DEFAULT 1,
            last_wrong_at TEXT DEFAULT (datetime('now')),
            mastered INTEGER DEFAULT 0,
            mastered_at TEXT
        );
        CREATE TABLE IF NOT EXISTS knowledge_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            kp_name TEXT NOT NULL,
            total_attempts INTEGER DEFAULT 0,
            correct_attempts INTEGER DEFAULT 0,
            mastery_level REAL DEFAULT 0.0
        );
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            question_type TEXT NOT NULL,
            difficulty TEXT DEFAULT 'basic',
            question_text TEXT NOT NULL,
            choices TEXT,
            answer TEXT NOT NULL,
            explanation TEXT,
            knowledge_point TEXT,
            source TEXT DEFAULT 'manual',
            created_at TEXT DEFAULT (datetime('now')),
            is_active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS coin_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            amount INTEGER NOT NULL,
            balance_after INTEGER NOT NULL,
            reason TEXT NOT NULL,
            subject TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS coin_approvals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            item_name TEXT NOT NULL,
            cost INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT (datetime('now')),
            processed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS daily_checkins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            checkin_date TEXT NOT NULL,
            subject TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(student_id, checkin_date)
        );
        CREATE TABLE IF NOT EXISTS learning_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            daily_goal INTEGER DEFAULT 10,
            enabled INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(student_id, subject)
        );
        CREATE TABLE IF NOT EXISTS english_words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            word TEXT NOT NULL,
            meaning TEXT,
            phonetic TEXT,
            example TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS chinese_chars (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            char TEXT NOT NULL,
            pinyin TEXT,
            meaning TEXT,
            recognition_type TEXT DEFAULT 'write',
            semester TEXT DEFAULT '',
            strokes INTEGER,
            radical TEXT DEFAULT '',
            structure TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_chinese_chars_semester ON chinese_chars(student_id, semester, char);

        CREATE TABLE IF NOT EXISTS chinese_words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            word TEXT NOT NULL,
            pinyin TEXT DEFAULT '',
            lesson INTEGER,
            semester TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_chinese_words_lesson ON chinese_words(student_id, semester, lesson, word);

        -- 课文资料库：存储拍照导入的课文全文
        CREATE TABLE IF NOT EXISTS lesson_texts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            semester TEXT NOT NULL DEFAULT '',
            lesson_number INTEGER,
            lesson_title TEXT DEFAULT '',
            page_number INTEGER,
            source_text TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_lesson_texts_semester ON lesson_texts(student_id, semester, lesson_number);

        -- 页码→课文映射表：根据页码自动匹配课文
        CREATE TABLE IF NOT EXISTS page_lesson_map (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            semester TEXT NOT NULL,
            page_start INTEGER NOT NULL,
            page_end INTEGER NOT NULL,
            lesson_number INTEGER NOT NULL,
            lesson_title TEXT DEFAULT '',
            UNIQUE(student_id, semester, lesson_number)
        );
        CREATE INDEX IF NOT EXISTS idx_page_lesson_map_page ON page_lesson_map(student_id, semester, page_start, page_end);

        CREATE INDEX IF NOT EXISTS idx_practice_sessions_student ON practice_sessions(student_id);
        CREATE INDEX IF NOT EXISTS idx_coin_transactions_student ON coin_transactions(student_id);
        CREATE INDEX IF NOT EXISTS idx_wrong_questions_student ON wrong_questions(student_id);
        CREATE INDEX IF NOT EXISTS idx_knowledge_points_student ON knowledge_points(student_id);
    """)
    # 迁移：为已有数据库补字段（忽略重复列错误）
    for col in ['radical', 'structure']:
        try:
            db.execute(f"ALTER TABLE chinese_chars ADD COLUMN {col} TEXT DEFAULT ''")
            db.commit()
        except Exception:
            pass
    db.commit()

    # 创建v5.0新增表
    db.executescript("""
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
            recog_chars TEXT DEFAULT '',
            write_chars TEXT DEFAULT '',
            UNIQUE(student_id, semester, lesson_number)
        );
        CREATE TABLE IF NOT EXISTS textbook_chars (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            lesson_id INTEGER REFERENCES textbook_lessons(id),
            semester TEXT NOT NULL DEFAULT '',
            char TEXT NOT NULL,
            pinyin TEXT DEFAULT '',
            char_type TEXT DEFAULT 'write',
            strokes INTEGER,
            radical TEXT DEFAULT '',
            structure TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_tb_chars_sem_v5 ON textbook_chars(student_id, semester, char);
        CREATE TABLE IF NOT EXISTS textbook_words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            lesson_id INTEGER REFERENCES textbook_lessons(id),
            semester TEXT NOT NULL DEFAULT '',
            word TEXT NOT NULL,
            pinyin TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_tb_words_sem_v5 ON textbook_words(student_id, semester, word);
        CREATE TABLE IF NOT EXISTS textbook_lesson_texts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            lesson_id INTEGER REFERENCES textbook_lessons(id),
            semester TEXT NOT NULL DEFAULT '',
            lesson_number INTEGER,
            source_text TEXT NOT NULL,
            chinese_meaning TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS exam_papers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            semester TEXT NOT NULL DEFAULT '',
            title TEXT DEFAULT '',
            exam_date TEXT,
            total_score INTEGER DEFAULT 100,
            score_earned INTEGER,
            question_count INTEGER DEFAULT 0,
            raw_ocr_text TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS exam_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_id INTEGER NOT NULL REFERENCES exam_papers(id),
            question_number INTEGER,
            question_type TEXT NOT NULL,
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
            analysis_data TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS question_bank (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            question_type TEXT NOT NULL,
            difficulty_assigned INTEGER DEFAULT 1,
            difficulty_effective REAL DEFAULT 1.0,
            question_text TEXT NOT NULL,
            choices TEXT,
            answer TEXT NOT NULL,
            explanation TEXT DEFAULT '',
            knowledge_point TEXT DEFAULT '',
            source TEXT DEFAULT 'ai_generated',
            status TEXT DEFAULT 'pending',
            total_attempts INTEGER DEFAULT 0,
            correct_attempts INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            last_used_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_qb_status_v5 ON question_bank(student_id, subject, status);
        CREATE TABLE IF NOT EXISTS practice_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            practice_type TEXT NOT NULL,
            title TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT 'chinese',
            question_count INTEGER DEFAULT 15,
            coverage TEXT,
            status TEXT DEFAULT 'active',
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS practice_library_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            library_id INTEGER NOT NULL REFERENCES practice_library(id),
            question_id INTEGER NOT NULL REFERENCES question_bank(id),
            sort_order INTEGER DEFAULT 0,
            UNIQUE(library_id, question_id)
        );
        CREATE TABLE IF NOT EXISTS practice_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id),
            library_id INTEGER NOT NULL REFERENCES practice_library(id),
            schedule_date TEXT NOT NULL,
            status TEXT DEFAULT 'assigned',
            started_at TEXT,
            completed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_ps_student_v5 ON practice_schedule(student_id, schedule_date);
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
        CREATE INDEX IF NOT EXISTS idx_pr_schedule_v5 ON practice_records(schedule_id);
    """)
    db.commit()

    # 迁移：为 practice_schedule 添加 agent_analysis 字段
    try:
        db.execute("ALTER TABLE practice_schedule ADD COLUMN agent_analysis TEXT DEFAULT ''")
        db.commit()
    except Exception:
        pass

    # 创建 student_settings 表
    db.executescript("""
        CREATE TABLE IF NOT EXISTS student_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL UNIQUE REFERENCES students(id),
            current_lesson INTEGER DEFAULT 0,
            difficulty_pref INTEGER DEFAULT 3,
            semester TEXT DEFAULT '3下',
            updated_at TEXT DEFAULT (datetime('now'))
        );
    """)
    db.commit()
    db.commit()


def dict_from_row(row):
    """将 sqlite3.Row 转为 dict"""
    if row is None:
        return None
    return dict(row)


def dicts_from_rows(rows):
    """将 sqlite3.Row 列表转为 dict 列表"""
    return [dict(r) for r in rows]


def init_app(app):
    """注册数据库关闭"""
    app.teardown_appcontext(close_db)
