"""pytest 配置：Flask 测试客户端 + 数据库fixture"""
import pytest
import os, sys, tempfile, sqlite3, json

# 添加项目根到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import create_app


def _seed_data(db):
    """填充测试数据 — 符合真实 schema"""
    from datetime import datetime, date, timedelta

    # 获取已存在的默认家庭
    row = db.execute("SELECT id FROM families LIMIT 1").fetchone()
    family_id = row[0]

    # 学生
    db.execute(
        "INSERT OR IGNORE INTO students (id, family_id, name, grade, pin, is_active) VALUES (1, ?, '小明', '三年级', '123456', 1)",
        (family_id,),
    )

    # 语文生字 (使用正确列名: recognition_type 而非 char_type)
    db.execute(
        "INSERT OR IGNORE INTO chinese_chars (id, student_id, char, pinyin, meaning, recognition_type, semester) "
        "VALUES (1, 1, '春', 'chun', '春天', 'write', '3下')"
    )

    # 题库
    db.execute(
        "INSERT OR IGNORE INTO question_bank (id, student_id, subject, question_type, difficulty_assigned, difficulty_effective, "
        "question_text, choices, answer, status) "
        "VALUES (1, 1, 'chinese', '看拼音写词语', 1, 1.0, '测试题目', '[]', '答案', 'reviewed')"
    )

    # 练习库
    db.execute(
        "INSERT OR IGNORE INTO practice_library (id, student_id, subject, practice_type, title, question_count, status) "
        "VALUES (1, 1, 'chinese', 'daily', '每日练习', 10, 'ready')"
    )

    # 练习计划
    future = (date.today() + timedelta(days=1)).isoformat()
    db.execute(
        "INSERT OR IGNORE INTO practice_schedule (id, student_id, library_id, schedule_date, status) "
        f"VALUES (1, 1, 1, '{future}', 'pending')"
    )

    # 积分类
    db.execute(
        "INSERT OR IGNORE INTO coin_transactions (id, student_id, amount, balance_after, reason) "
        "VALUES (1, 1, 5, 100, '完成练习')"
    )
    db.execute(
        "INSERT OR IGNORE INTO coin_approvals (id, student_id, item_name, cost, status) "
        "VALUES (1, 1, '买玩具', 20, 'pending')"
    )

    db.commit()


@pytest.fixture
def temp_dir():
    """临时目录用于测试数据库"""
    with tempfile.TemporaryDirectory() as tmp:
        yield tmp


@pytest.fixture
def app(temp_dir):
    """创建测试应用（使用临时目录的数据库）"""
    app = create_app(instance_path=temp_dir)
    app.config["TESTING"] = True

    # create_app 已自动 init_db + 创建默认家庭
    with app.app_context():
        from db import get_db
        _seed_data(get_db())

    yield app


@pytest.fixture
def client(app):
    """测试客户端"""
    return app.test_client()


@pytest.fixture
def logged_client(client, app):
    """已登录家长会话"""
    with app.app_context():
        from db import get_db
        db = get_db()
        row = db.execute("SELECT id FROM students LIMIT 1").fetchone()
        student_id = row[0]
    
    with client.session_transaction() as sess:
        sess['parent_logged_in'] = True
        sess['family_id'] = 1
    return client
