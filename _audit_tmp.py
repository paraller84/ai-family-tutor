"""审计脚本：输出数据库结构和统计"""
import sqlite3, os

os.chdir('/home/openclaw/edu-hub/ai-family-tutor')
db = sqlite3.connect('instance/tutor.db')
c = db.cursor()

tables = c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
for t in tables:
    name = t[0]
    cols = c.execute("PRAGMA table_info('" + name + "')").fetchall()
    row_count = c.execute("SELECT COUNT(*) FROM \"" + name + "\"").fetchone()[0]
    print(f"  {name}: {len(cols)}列, {row_count}行")
    for col in cols:
        print(f"    {col[1]} ({col[2]})  default={col[4]}")
db.close()
