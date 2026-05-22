"""审计数据库：空表、旧系统表、一次性脚本"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db import get_db
from app import create_app

app = create_app()
with app.app_context():
    db = get_db()
    
    tables = db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
    
    print("=" * 60)
    print("表状态审计")
    print("=" * 60)
    
    target_empty = ['exam_papers', 'exam_questions', 'exam_analysis', 'knowledge_points',
                    'learning_plans', 'questions', 'coin_approvals', 'student_titles', 'english_words']
    target_old = ['practice_sessions', 'practice_answers']
    
    for t in tables:
        name = t['name']
        count = db.execute(f"SELECT COUNT(*) as c FROM \"{name}\"").fetchone()['c']
        flag = ''
        if name in target_empty:
            flag = ' ← 目标空表'
        if name in target_old:
            flag = ' ← 旧系统表'
        print(f"  {name:35s} {count:4d} 行{flag}")
    
    print("\n" + "=" * 60)
    print("二次确认：目标空表行数")
    print("=" * 60)
    for name in target_empty:
        count = db.execute(f"SELECT COUNT(*) as c FROM \"{name}\"").fetchone()['c']
        print(f"  {name:25s} {count} 行")
    
    print("\n" + "=" * 60)
    print("旧系统表行数")
    print("=" * 60)
    for name in target_old:
        count = db.execute(f"SELECT COUNT(*) as c FROM \"{name}\"").fetchone()['c']
        print(f"  {name:25s} {count} 行")
