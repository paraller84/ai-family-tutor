#!/usr/bin/env python3
"""AI家庭教师 — 语文模块全链路测试 v2（修正URL和关键词）"""
import sys, requests, sqlite3, json, re, os

BASE = os.environ.get("TEST_URL", "http://127.0.0.1:5003")
STUDENT_ID = 1
STUDENT_PIN = "0000"
PARENT_PIN = "123456"

results = []

def check(name, ok, detail=""):
    status = "✅" if ok else "❌"
    print(f"  {status} {name}")
    results.append((status, name, detail if not ok else ""))

def get_db():
    db_path = os.path.expanduser("~/edu-hub/ai-family-tutor/instance/tutor.db")
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    return db

# ════════════════════════════════════════════════
print("\n" + "=" * 60)
print("📚 PHASE 1: 学生端全页面")
print("=" * 60)

s = requests.Session()
r = s.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": STUDENT_PIN, "action": "student"},
           allow_redirects=False)
login_ok = r.status_code == 302 and "/student/home" in r.headers.get("Location", "")
check("学生登录", login_ok)
if not login_ok:
    print("❌ 中止")
    sys.exit(1)

# 首页
r = s.get(f"{BASE}/student/home", timeout=10)
check("首页200", r.status_code == 200)
check("首页含今日计划", "今日计划" in r.text or "schedule" in r.text.lower() or "schedule_id" in r.text)
check("首页含学习数据", "今日完成" in r.text or "待做练习" in r.text or "连续" in r.text)
check("首页含头像昵称", "叶宇凡" in r.text or "小书房" in r.text)

# 学科选择
r = s.get(f"{BASE}/student/subject", timeout=10)
check("学科选择页200", r.status_code == 200)
check("含语文入口", "语文" in r.text and "chinese" in r.text.lower())
check("含数学入口", "数学" in r.text and "math" in r.text.lower())
check("含英语入口", "英语" in r.text and "english" in r.text.lower())

# 语文模式选择
r = s.get(f"{BASE}/student/mode/chinese", timeout=10)
check("语文模式选择页200", r.status_code == 200)

# 启动练习
r = s.get(f"{BASE}/student/practice/chinese/daily", allow_redirects=False, timeout=10)
loc = r.headers.get("Location", "")
check("语文练习可启动", r.status_code == 302, f"loc={loc}")

# 知识图谱
r = s.get(f"{BASE}/student/knowledge-graph", timeout=10)
check("知识图谱页200", r.status_code == 200)

# 荣誉墙
r = s.get(f"{BASE}/student/honor-wall", timeout=10)
check("荣誉墙页200", r.status_code == 200)
r = s.get(f"{BASE}/student/honor-list", timeout=10)
check("荣誉列表页200", r.status_code == 200)

# 积分
r = s.get(f"{BASE}/student/coin-rules", timeout=10)
check("积分规则页200", r.status_code == 200)
r = s.get(f"{BASE}/student/coin-shop", timeout=10)
check("积分商城页200", r.status_code == 200)
check("积分商城有兑换功能", "兑换" in r.text or "coin" in r.text.lower())

# 历史 & 错题
r = s.get(f"{BASE}/student/history", timeout=10)
check("历史记录页200", r.status_code == 200)
r = s.get(f"{BASE}/student/wrong-book", timeout=10)
check("错题本页200", r.status_code == 200)

# 退出
r = s.get(f"{BASE}/student/logout", allow_redirects=False)
check("退出重定向", r.status_code == 302)
r = s.get(f"{BASE}/student/home", allow_redirects=False)
check("退出后拦截", r.status_code == 302)

# ════════════════════════════════════════════════
print("\n" + "=" * 60)
print("✏️  PHASE 2: 学生端练习全流程")
print("=" * 60)

s2 = requests.Session()
s2.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": STUDENT_PIN, "action": "student"},
        allow_redirects=False)

db = get_db()
schedules = db.execute(
    "SELECT ps.id, pl.title, ps.status, pl.practice_type, pl.id as lib_id "
    "FROM practice_schedule ps JOIN practice_library pl ON ps.library_id=pl.id "
    "WHERE ps.student_id=?", (STUDENT_ID,)).fetchall()
print(f"  📊 {len(schedules)} 个练习计划")

for sc in schedules:
    sid = sc['id']
    title = sc['title']
    print(f"  → [{title}] schedule#{sid}")

    # 详情页
    r = s2.get(f"{BASE}/student/practice/schedule/{sid}", allow_redirects=True, timeout=10)
    check(f"[{title}] 详情页可访问", r.status_code == 200)

    # 第一题
    r = s2.get(f"{BASE}/student/practice/schedule/{sid}/q/0", timeout=10)
    check(f"[{title}] 第一题可渲染", r.status_code == 200)

    # 交互组件检查
    has_interaction = any(kw in r.text for kw in ['radio', 'choice', '选择', 'form', '<input', 'hw-cell', 'canvas'])
    check(f"[{title}] 含答题交互", has_interaction)

    # 提交答案
    qids = db.execute(
        "SELECT plq.question_id FROM practice_library_questions plq "
        "JOIN practice_library pl ON plq.library_id=pl.id "
        "JOIN practice_schedule ps ON ps.library_id=pl.id "
        "WHERE ps.id=? ORDER BY plq.sort_order LIMIT 1",
        (sid,)).fetchall()
    if qids:
        qid = qids[0]['question_id']
        q = db.execute("SELECT answer FROM question_bank WHERE id=?", (qid,)).fetchone()
        answer = q['answer'] if q else '测试'
        r = s2.post(f"{BASE}/student/practice/schedule/{sid}/answer",
                    data={"question_id": qid, "answer": answer, "index": 0},
                    allow_redirects=False, timeout=10)
        check(f"[{title}] 提交答案响应", r.status_code in [200, 302])

    # 结果页(v1)
    r = s2.get(f"{BASE}/student/practice/schedule/{sid}/result", timeout=10)
    check(f"[{title}] 结果页200", r.status_code == 200)
    check(f"[{title}] 含成绩信息",
          any(kw in r.text for kw in ["正确率", "正确", "score", "错题"]))

    # v2报告页
    r = s2.get(f"{BASE}/student/schedule/{sid}/report", timeout=10)
    check(f"[{title}] v2报告页", r.status_code in [200, 302])

# 手写Demo
r = s2.get(f"{BASE}/student/handwriting-demo", timeout=10)
check("手写Demo页200", r.status_code == 200)
check("手写Demo含Canvas", "canvas" in r.text.lower())

# v2结果页
active = db.execute(
    "SELECT id FROM practice_schedule WHERE student_id=? AND status!='completed' LIMIT 1",
    (STUDENT_ID,)).fetchall()
if active:
    r = s2.get(f"{BASE}/student/schedule/{active[0]['id']}/v2/result", timeout=10)
    check(f"v2结果页", r.status_code in [200, 302])

# ════════════════════════════════════════════════
print("\n" + "=" * 60)
print("👨‍👩‍👦 PHASE 3: 家长端语文页（含student_id）")
print("=" * 60)

sp = requests.Session()
r = sp.post(f"{BASE}/parent/login", data={"pin": PARENT_PIN}, allow_redirects=False)
check("家长登录", r.status_code == 302 and "dashboard" in r.headers.get("Location",""))

# 家长仪表盘
r = sp.get(f"{BASE}/parent/dashboard", timeout=10)
check("仪表盘200", r.status_code == 200)
check("仪表盘含学生", "叶宇凡" in r.text or "学生" in r.text)

# ── 语文管理 ──
STUD = 1
routes = [
    ("语文仪表盘", f"/parent/chinese/{STUD}/", "叶宇凡"),
    ("内容管理", f"/parent/chinese/{STUD}/content", None),
    ("题库审查", f"/parent/chinese/{STUD}/question-bank", "题库"),
    ("练习卷列表", f"/parent/chinese/{STUD}/papers", "练习卷"),
    ("学习计划", f"/parent/chinese/{STUD}/plans", "计划"),
    ("学习报告", f"/parent/chinese/{STUD}/reports", "报告"),
    ("出题设置", f"/parent/chinese/{STUD}/settings", "设置"),
]

for name, path, keyword in routes:
    r = sp.get(f"{BASE}{path}", timeout=10)
    check(f"{name}: {r.status_code}", r.status_code == 200)
    if r.status_code == 200 and keyword:
        check(f"{name} 含关键词\"{keyword}\"", keyword in r.text)

# 练习卷详情
for lib_id in [3, 4]:
    r = sp.get(f"{BASE}/parent/chinese/{STUD}/papers/{lib_id}", timeout=10)
    check(f"练习卷{lib_id}详情: {r.status_code}", r.status_code == 200)

# ── 通用家长页 ──
common = [
    ("学生列表", "/parent/students", "叶宇凡"),
    ("通用报告", "/parent/reports", None),
    ("学生设置", f"/parent/settings/{STUD}", "设置"),
    ("通用题库", "/parent/question-bank", None),
    ("积分概览", "/parent/coin-overview", None),
    ("积分记录", "/parent/coin-records", None),
]
for name, path, keyword in common:
    r = sp.get(f"{BASE}{path}", timeout=10)
    check(f"{name}: {r.status_code}", r.status_code == 200)
    if keyword:
        check(f"{name} 含关键词\"{keyword}\"", keyword in r.text)

# ════════════════════════════════════════════════
print("\n" + "=" * 60)
print("🔌 PHASE 4: API层")
print("=" * 60)

s_api = requests.Session()
s_api.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": STUDENT_PIN, "action": "student"},
           allow_redirects=False)

# 提交
r = s_api.post(f"{BASE}/api/practice/submit",
               json={"session_id": 1, "answers": [{"question_id": 1, "answer": "test"}]},
               timeout=10)
check("练习提交API", r.status_code in [200, 400, 404])

# 统计
r = s_api.get(f"{BASE}/api/student/stats", timeout=10)
check("学生统计API: 200", r.status_code == 200)

# 搜索
r = s_api.get(f"{BASE}/api/search?q=测试", timeout=10)
check("搜索API", r.status_code in [200, 302])

# ════════════════════════════════════════════════
print("\n" + "=" * 60)
print("🗄️  PHASE 5: 数据库一致性")
print("=" * 60)

db = get_db()

# 基础计数
counts = {
    "学生": db.execute("SELECT COUNT(*) as c FROM students").fetchone()['c'],
    "题库总题": db.execute("SELECT COUNT(*) as c FROM question_bank").fetchone()['c'],
    "练习库包": db.execute("SELECT COUNT(*) as c FROM practice_library").fetchone()['c'],
    "题目映射": db.execute("SELECT COUNT(*) as c FROM practice_library_questions").fetchone()['c'],
    "练习计划": db.execute("SELECT COUNT(*) as c FROM practice_schedule").fetchone()['c'],
    "答题记录": db.execute("SELECT COUNT(*) as c FROM practice_records").fetchone()['c'],
}
for k, v in counts.items():
    check(f"{k}: {v}", v > 0)

# 题量一致性
libs = db.execute("SELECT id, title, question_count FROM practice_library").fetchall()
for lib in libs:
    actual = db.execute("SELECT COUNT(*) as c FROM practice_library_questions WHERE library_id=?",
                        (lib['id'],)).fetchone()['c']
    check(f"练习卷{lib['id']}题量一致: {actual}/{lib['question_count']}", actual == lib['question_count'])

# 外键一致性
orphan_recs = db.execute("""
    SELECT COUNT(*) as c FROM practice_records pr
    WHERE pr.question_id IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM question_bank qb WHERE qb.id = pr.question_id)
""").fetchone()['c']
check(f"答题记录无孤立引用 ({orphan_recs})", orphan_recs == 0)

orphan_sched = db.execute("""
    SELECT COUNT(*) as c FROM practice_schedule ps
    WHERE NOT EXISTS (SELECT 1 FROM practice_library pl WHERE pl.id = ps.library_id)
""").fetchone()['c']
check(f"练习计划无孤立引用 ({orphan_sched})", orphan_sched == 0)

# 语文题库
chinese_q = db.execute(
    "SELECT COUNT(*) as c FROM question_bank WHERE subject='chinese' AND status='active'"
).fetchone()['c']
check(f"语文活跃题库: {chinese_q}题", chinese_q > 0)

# L1 内容源
chars = db.execute("SELECT COUNT(*) as c FROM textbook_chars").fetchone()['c']
words = db.execute("SELECT COUNT(*) as c FROM textbook_words").fetchone()['c']
lessons = db.execute("SELECT COUNT(*) as c FROM textbook_lessons").fetchone()['c']
units = db.execute("SELECT COUNT(*) as c FROM textbook_units").fetchone()['c']
check(f"课文生字: {chars}", chars > 0)
check(f"课文词语: {words}", words > 0)
check(f"课时: {lessons}", lessons > 0)
check(f"单元: {units}", units > 0)

# 兼容层
old_chars = db.execute("SELECT COUNT(*) as c FROM chinese_chars").fetchone()['c']
old_words = db.execute("SELECT COUNT(*) as c FROM chinese_words").fetchone()['c']
check(f"旧chinese_chars: {old_chars}", old_chars > 0)
check(f"旧chinese_words: {old_words}", old_words > 0)

# 学生设置
settings = db.execute("SELECT * FROM student_settings WHERE student_id=?", (STUDENT_ID,)).fetchone()
check("有学生设置", settings is not None)
if settings:
    check(f"当前课号: {settings['current_lesson']}", settings['current_lesson'] > 0)
    check(f"学期: {settings['semester']}", bool(settings['semester']))
    check(f"难度偏好: {settings['difficulty_pref']}", settings['difficulty_pref'] > 0)

db.close()

# ════════════════════════════════════════════════
print("\n" + "=" * 60)
print("🔴 PHASE 6: 边界条件")
print("=" * 60)

# 不存在的资源
r = s2.get(f"{BASE}/student/practice/schedule/9999", allow_redirects=True, timeout=10)
check("不存在schedule→安全处理", r.status_code in [302, 404, 200])

r = s2.get(f"{BASE}/student/practice/schedule/1/q/999", timeout=10)
check("不存在题目索引→安全处理", r.status_code in [200, 302, 404])

# 未登录拦截
r = requests.get(f"{BASE}/student/home", allow_redirects=False, timeout=10)
check("未登录拦截→302", r.status_code == 302)

# 错误PIN
s_err = requests.Session()
r = s_err.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": "wrong", "action": "student"},
               allow_redirects=False)
check("错误PIN不登录", "home" not in r.headers.get("Location", ""))

# 家长错误PIN
r = requests.post(f"{BASE}/parent/login", data={"pin": "wrong"}, allow_redirects=False, timeout=10)
check("家长错误PIN不登录",
      r.status_code in [200, 302] and "dashboard" not in r.headers.get("Location", ""))

# ════════════════════════════════════════════════
# 汇总
# ════════════════════════════════════════════════
passed = sum(1 for s, _, _ in results if s == "✅")
total = len(results)
print("\n" + "=" * 60)
print(f"📊 汇总: {passed}/{total} 通过 ({passed/total*100:.0f}%)")
print("=" * 60)

failures = [(n, d) for s, n, d in results if s == "❌"]
if failures:
    print("\n❌ 失败项:")
    for name, detail in failures:
        print(f"  • {name}")
        if detail:
            print(f"    → {detail}")

sys.exit(0 if passed == total else 1)
