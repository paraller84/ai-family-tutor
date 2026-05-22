"""检查 textbook_units 和 student_settings 表结构"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import create_app
app = create_app()
with app.app_context():
    from db import get_db
    db = get_db()
    
    print("=== textbook_units ===")
    cols = db.execute('PRAGMA table_info(textbook_units)').fetchall()
    for c in cols:
        print(f"  {dict(c)}")
    rows = db.execute('SELECT * FROM textbook_units').fetchall()
    print(f"  Rows: {len(rows)}")
    for r in rows:
        print(f"  {dict(r)}")
    
    print("\n=== student_settings ===")
    cols = db.execute('PRAGMA table_info(student_settings)').fetchall()
    for c in cols:
        print(f"  {dict(c)}")
    rows = db.execute('SELECT * FROM student_settings').fetchall()
    print(f"  Rows: {len(rows)}")
    for r in rows:
        print(f"  {dict(r)}")
    
    print("\n=== textbook_lessons (sample 5) ===")
    rows = db.execute('SELECT * FROM textbook_lessons LIMIT 5').fetchall()
    for r in rows:
        print(f"  {dict(r)}")
