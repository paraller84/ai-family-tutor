#!/usr/bin/env python3
"""AI家庭教师 — 语文模块全链路测试
覆盖：学生端全部页面 + 家长端语文模块7页面 + 数据库一致性验证
"""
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

def db_check():
    """Return DB connection"""
    db_path = os.path.expanduser("~/edu-hub/ai-family-tutor/instance/tutor.db")
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    return db

# ════════════════════════════════════════════════
# PHASE 1 — 学生端全页面
# ════════════════════════════════════════════════

print("\n" + "=" * 60)
print("📚 PHASE 1: 学生端全页面测试")
print("=" * 60)

s = requests.Session()

# 1.1 入口页
r = s.get(f"{BASE}/", timeout=10)
check("入口页200", r.status_code == 200)
check("入口页含登录表单", "student_id" in r.text and "pin" in r.text)

# 1.2 学生登录
r = s.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": STUDENT_PIN, "action": "student"},
           allow_redirects=False)
login_ok = r.status_code == 302 and "/student/home" in r.headers.get("Location", "")
check("学生登录成功", login_ok, f"status={r.status_code}, location={r.headers.get('Location','')}")

if not login_ok:
    print("❌ 登录失败，中止测试")
    sys.exit(1)

# 1.3 学生首页
r = s.get(f"{BASE}/student/home", timeout=10)
check("学生首页200", r.status_code == 200)
check("首页含今日练习", "今日练习" in r.text or "schedule" in r.text.lower())
check("首页含打卡入口", "打卡" in r.text or "checkin" in r.text.lower())
check("首页含积分显示", "积分" in r.text or "coin" in r.text.lower())

# 1.4 学科选择
r = s.get(f"{BASE}/student/subject", timeout=10)
check("学科选择页200", r.status_code == 200)
check("含语文入口", "语文" in r.text and "chinese" in r.text.lower())
check("含数学入口", "数学" in r.text and "math" in r.text.lower())
check("含英语入口", "英语" in r.text and "english" in r.text.lower())

# 1.5 语文练习模式
r = s.get(f"{BASE}/student/mode/chinese", timeout=10)
check("语文模式选择200", r.status_code == 200)
check("含每日练习入口", "每日练习" in r.text or "daily" in r.text.lower())

# 1.6 启动语文练习
r = s.get(f"{BASE}/student/practice/chinese/daily", allow_redirects=False, timeout=10)
loc = r.headers.get("Location", "")
check("语文练习重定向到schedule", r.status_code == 302 and "schedule" in loc, f"loc={loc}")

# 1.7 复习模式
r = s.get(f"{BASE}/student/practice/chinese/review", allow_redirects=False, timeout=10)
check("语文复习模式200", r.status_code in [200, 302])

# 1.8 知识图谱
r = s.get(f"{BASE}/student/knowledge-graph", timeout=10)
check("知识图谱页200", r.status_code == 200)

# 1.9 荣誉墙
r = s.get(f"{BASE}/student/honor-wall", timeout=10)
check("荣誉墙页200", r.status_code == 200)

# 1.10 荣誉列表
r = s.get(f"{BASE}/student/honor-list", timeout=10)
check("荣誉列表页200", r.status_code == 200)

# 1.11 积分规则
r = s.get(f"{BASE}/student/coin-rules", timeout=10)
check("积分规则页200", r.status_code == 200)

# 1.12 积分商城
r = s.get(f"{BASE}/student/coin-shop", timeout=10)
check("积分商城页200", r.status_code == 200)
check("含商品列表", "兑换" in r.text or "coin" in r.text.lower())

# 1.13 历史记录
r = s.get(f"{BASE}/student/history", timeout=10)
check("历史记录页200", r.status_code == 200)

# 1.14 错题本
r = s.get(f"{BASE}/student/wrong-book", timeout=10)
check("错题本页200", r.status_code == 200)

# 1.15 退出
r = s.get(f"{BASE}/student/logout", allow_redirects=False)
check("退出重定向", r.status_code == 302)
r = s.get(f"{BASE}/student/home", allow_redirects=False)
check("退出后拦截", r.status_code == 302, f"退出后仍可访问home: {r.status_code}")

# ════════════════════════════════════════════════
# PHASE 2 — 学生端练习流程（schedule-based）
# ════════════════════════════════════════════════

print("\n" + "=" * 60)
print("✏️  PHASE 2: 学生端练习全流程测试")
print("=" * 60)

s2 = requests.Session()
s2.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": STUDENT_PIN, "action": "student"},
        allow_redirects=False)

# 2.1 检查所有schedule
db = db_check()
schedules = db.execute("SELECT ps.id, pl.title, ps.status, pl.practice_type, pl.id as lib_id "
                       "FROM practice_schedule ps JOIN practice_library pl ON ps.library_id=pl.id "
                       "WHERE ps.student_id=?", (STUDENT_ID,)).fetchall()
print(f"  📊 共有 {len(schedules)} 个练习计划")

for sc in schedules:
    sched_id = sc['id']
    title = sc['title']
    status = sc['status']
    print(f"  → Schedule #{sched_id}: [{title}] status={status}")

    # 2.2 访问schedule详情页
    r = s2.get(f"{BASE}/student/practice/schedule/{sched_id}", allow_redirects=True, timeout=10)
    check(f"Schedule {sched_id}({title}) 可访问", r.status_code == 200)

    # 2.3 访问第一个题目
    r = s2.get(f"{BASE}/student/practice/schedule/{sched_id}/q/0", timeout=10)
    check(f"Schedule {sched_id} 第一题可渲染", r.status_code == 200,
          f"实际status={r.status_code}")

    # 检查题目组件
    has_choice = 'radio' in r.text or 'choice' in r.text.lower() or '选择' in r.text
    has_handwriting = 'hw-cell' in r.text or 'canvas' in r.text or '手写' in r.text
    has_form = 'form' in r.text or '<input' in r.text
    check(f"Schedule {sched_id} 答题交互可用",
          has_choice or has_handwriting or has_form,
          f"choice={has_choice} hw={has_handwriting} form={has_form}")

    # 2.4 提交答案
    question_ids = db.execute(
        "SELECT plq.question_id FROM practice_library_questions plq "
        "JOIN practice_library pl ON plq.library_id=pl.id "
        "JOIN practice_schedule ps ON ps.library_id=pl.id "
        "WHERE ps.id=? ORDER BY plq.sort_order LIMIT 1",
        (sched_id,)).fetchall()
    if question_ids:
        qid = question_ids[0]['question_id']
        q = db.execute("SELECT answer FROM question_bank WHERE id=?", (qid,)).fetchone()
        answer = q['answer'] if q else '测试答案'

        r = s2.post(f"{BASE}/student/practice/schedule/{sched_id}/answer",
                    data={"question_id": qid, "answer": answer, "index": 0},
                    allow_redirects=False, timeout=10)
        check(f"Schedule {sched_id} 提交答案响应",
              r.status_code in [200, 302],
              f"status={r.status_code}, loc={r.headers.get('Location','')}")

    # 2.5 查看结果页
    r = s2.get(f"{BASE}/student/practice/schedule/{sched_id}/result", timeout=10)
    check(f"Schedule {sched_id} 结果页200", r.status_code == 200)
    has_score = "正确率" in r.text or "正确" in r.text or "score" in r.text.lower()
    check(f"Schedule {sched_id} 含成绩信息", has_score)

    # 2.6 v2报告页
    r = s2.get(f"{BASE}/student/schedule/{sched_id}/report", timeout=10)
    check(f"Schedule {sched_id} v2报告页",
          r.status_code in [200, 302], f"status={r.status_code}")

# 2.7 手写demo页
r = s2.get(f"{BASE}/student/handwriting-demo", timeout=10)
check("手写Demo页200", r.status_code == 200)
check("手写Demo含Canvas", "canvas" in r.text.lower())

# 2.8 练习结果v2
db = db_check()
active_schedules = db.execute(
    "SELECT id FROM practice_schedule WHERE student_id=? AND status!='completed' ORDER BY id LIMIT 1",
    (STUDENT_ID,)).fetchall()
if active_schedules:
    sid = active_schedules[0]['id']
    r = s2.get(f"{BASE}/student/schedule/{sid}/v2/result", timeout=10)
    check(f"v2结果页 (schedule {sid})",
          r.status_code in [200, 302], f"status={r.status_code}")

# ════════════════════════════════════════════════
# PHASE 3 — 家长端语文管理页面
# ════════════════════════════════════════════════

print("\n" + "=" * 60)
print("👨‍👩‍👦 PHASE 3: 家长端语文管理页测试")
print("=" * 60)

sp = requests.Session()
r = sp.post(f"{BASE}/parent/login", data={"pin": PARENT_PIN}, allow_redirects=False)
check("家长登录", r.status_code == 302 and "dashboard" in r.headers.get("Location",""),
      f"status={r.status_code}, loc={r.headers.get('Location','')}")

# 3.1 家长仪表盘
r = sp.get(f"{BASE}/parent/dashboard", timeout=10)
check("家长仪表盘200", r.status_code == 200)
check("仪表盘含学生概览", "叶宇凡" in r.text or "student" in r.text.lower())

# 3.2 语文入口
r = sp.get(f"{BASE}/parent/chinese/", timeout=10)
check("语文管理首页200", r.status_code == 200)
check("语文首页含选择学生", "选择学生" in r.text or "叶宇凡" in r.text or "student" in r.text.lower())

# 3.3 语文内容管理
r = sp.get(f"{BASE}/parent/chinese/content", timeout=10)
check("语文内容管理200", r.status_code == 200)
check("含内容概览", "概览" in r.text or "overview" in r.text.lower() or "content" in r.text.lower())

# 3.4 语文题库
r = sp.get(f"{BASE}/parent/chinese/question-bank", timeout=10)
print(f"  🔍 question_bank status={r.status_code}, len={len(r.text)}")
check("语文题库页200", r.status_code == 200)

# 3.5 练习卷列表
r = sp.get(f"{BASE}/parent/chinese/papers", timeout=10)
check("语文练习卷列表200", r.status_code == 200, f"status={r.status_code}")

# 3.6 练习卷详情
lib_ids = db.execute("SELECT id FROM practice_library LIMIT 3").fetchall()
for lib in lib_ids[:2]:
    r = sp.get(f"{BASE}/parent/chinese/papers/{lib['id']}", timeout=10)
    check(f"练习卷{lib['id']}详情200", r.status_code == 200, f"status={r.status_code}")

# 3.7 学习计划
r = sp.get(f"{BASE}/parent/chinese/plans", timeout=10)
check("语文学习计划页200", r.status_code == 200)
check("含计划列表", schedules is not None and len(schedules) > 0)

# 3.8 学习报告
r = sp.get(f"{BASE}/parent/chinese/reports", timeout=10)
check("语文学习报告页200", r.status_code == 200)

# 3.9 出题设置
r = sp.get(f"{BASE}/parent/chinese/settings", timeout=10)
check("出题设置页200", r.status_code == 200)
check("含当前课号设置", "当前课号" in r.text or "current" in r.text.lower() or "lesson" in r.text.lower())

# 3.10 通用家长页面
r = sp.get(f"{BASE}/parent/students", timeout=10)
check("学生列表页200", r.status_code == 200)
check("含叶宇凡", "叶宇凡" in r.text)

r = sp.get(f"{BASE}/parent/reports", timeout=10)
check("通用报告页200", r.status_code == 200)

r = sp.get(f"{BASE}/parent/settings/{STUDENT_ID}", timeout=10)
check("学生设置页200", r.status_code == 200)

r = sp.get(f"{BASE}/parent/question-bank", timeout=10)
check("通用题库页200", r.status_code == 200)

r = sp.get(f"{BASE}/parent/coin-overview", timeout=10)
check("积分概览页200", r.status_code == 200)

r = sp.get(f"{BASE}/parent/coin-records", timeout=10)
check("积分记录页200", r.status_code == 200)

# ════════════════════════════════════════════════
# PHASE 4 — API层测试
# ════════════════════════════════════════════════

print("\n" + "=" * 60)
print("🔌 PHASE 4: API层测试")
print("=" * 60)

s_api = requests.Session()
s_api.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": STUDENT_PIN, "action": "student"},
           allow_redirects=False)

# 4.1 练习提交API (JSON模式)
r = s_api.post(f"{BASE}/api/practice/submit",
               json={"session_id": 1, "answers": [{"question_id": 1, "answer": "test", "time": 10}]},
               timeout=10)
check("练习提交API", r.status_code in [200, 400, 404], f"status={r.status_code}")

# 4.2 当前练习API
r = s_api.get(f"{BASE}/api/practice/current", timeout=10)
check("当前练习API", r.status_code in [200, 302, 404], f"status={r.status_code}")

# 4.3 学生统计API
r = s_api.get(f"{BASE}/api/student/stats", timeout=10)
check("学生统计API", r.status_code == 200, f"status={r.status_code}")

# 4.4 手写识别API
r = s_api.post(f"{BASE}/api/handwriting/recognize",
               json={"image": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVQI12NgAAIABQABNjN9GQAAAAlwSFlzAAAWJQAAFiUBSVIk8AAAAA0lEQVQI12P4z8BQDwAEgAF/QualCQAAAABJRU5ErkJggg=="},
               timeout=10)
check("手写识别API", r.status_code in [200, 400, 500], f"status={r.status_code}")

# 4.5 错题掌握API
r = s_api.post(f"{BASE}/api/wrong-questions/1/master", timeout=10)
check("错题掌握API", r.status_code in [200, 404], f"status={r.status_code}")

# 4.6 搜索API
r = s_api.get(f"{BASE}/api/search?q=测试", timeout=10)
check("搜索API", r.status_code in [200, 302], f"status={r.status_code}")

# ════════════════════════════════════════════════
# PHASE 5 — 数据库一致性验证
# ════════════════════════════════════════════════

print("\n" + "=" * 60)
print("🗄️  PHASE 5: 数据库一致性验证")
print("=" * 60)

db = db_check()

# 5.1 外键引用完整性
students = db.execute("SELECT COUNT(*) as c FROM students").fetchone()
qbank = db.execute("SELECT COUNT(*) as c FROM question_bank").fetchone()
libraries = db.execute("SELECT COUNT(*) as c FROM practice_library").fetchone()
lib_questions = db.execute("SELECT COUNT(*) as c FROM practice_library_questions").fetchone()
schedules = db.execute("SELECT COUNT(*) as c FROM practice_schedule").fetchone()
records = db.execute("SELECT COUNT(*) as c FROM practice_records").fetchone()

check(f"有学生记录 ({students['c']})", students['c'] > 0)
check(f"题库有题 ({qbank['c']})", qbank['c'] > 0, f"实际={qbank['c']}题")
check(f"练习库包 ({libraries['c']})", libraries['c'] > 0)
check(f"练习库-题目映射正常 ({lib_questions['c']})", lib_questions['c'] > 0)
check(f"练习计划正常 ({schedules['c']})", schedules['c'] > 0)

# 5.2 每个library的question数 = 映射表计数
libs = db.execute("SELECT id, title, question_count FROM practice_library").fetchall()
for lib in libs:
    actual = db.execute("SELECT COUNT(*) as c FROM practice_library_questions WHERE library_id=?",
                        (lib['id'],)).fetchone()['c']
    check(f"练习卷{lib['id']} ({lib['title']}) 题量一致: 声明{lib['question_count']} vs 实际{actual}",
          actual == lib['question_count'],
          f"声明={lib['question_count']}, 实际={actual}")

# 5.3 practice_records.question_id 引用 question_bank
orphan_records = db.execute("""
    SELECT COUNT(*) as c FROM practice_records pr
    WHERE pr.question_id IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM question_bank qb WHERE qb.id = pr.question_id)
""").fetchone()['c']
check(f"答题记录无孤立引用 (pr→qb={orphan_records})", orphan_records == 0)

# 5.4 practice_schedule.library_id 引用 practice_library
orphan_schedules = db.execute("""
    SELECT COUNT(*) as c FROM practice_schedule ps
    WHERE NOT EXISTS (SELECT 1 FROM practice_library pl WHERE pl.id = ps.library_id)
""").fetchone()['c']
check(f"练习计划无孤立引用 (ps→pl={orphan_schedules})", orphan_schedules == 0)

# 5.5 question_bank有chinese学科数据
chinese_questions = db.execute(
    "SELECT COUNT(*) as c FROM question_bank WHERE subject='chinese' AND status='active'"
).fetchone()['c']
check(f"语文题库活跃题数 ({chinese_questions})", chinese_questions > 0)

# 5.6 内容源层有数据
chars = db.execute("SELECT COUNT(*) as c FROM textbook_chars").fetchone()['c']
words = db.execute("SELECT COUNT(*) as c FROM textbook_words").fetchone()['c']
lessons = db.execute("SELECT COUNT(*) as c FROM textbook_lessons").fetchone()['c']
units = db.execute("SELECT COUNT(*) as c FROM textbook_units").fetchone()['c']
check(f"课文生字 ({chars})", chars > 0)
check(f"课文词语 ({words})", words > 0)
check(f"课时定义 ({lessons})", lessons > 0)
check(f"单元定义 ({units})", units > 0)

# 5.7 兼容层(chinese_chars/words)也有数据
old_chars = db.execute("SELECT COUNT(*) as c FROM chinese_chars").fetchone()['c']
old_words = db.execute("SELECT COUNT(*) as c FROM chinese_words").fetchone()['c']
check(f"旧chinese_chars ({old_chars})", old_chars > 0)
check(f"旧chinese_words ({old_words})", old_words > 0)

# 5.8 student_settings存在
settings = db.execute("SELECT * FROM student_settings WHERE student_id=?", (STUDENT_ID,)).fetchone()
check(f"有学生设置 ({settings is not None})", settings is not None)
if settings:
    check(f"设置含当前课号 (lesson={settings['current_lesson']})", settings['current_lesson'] > 0)
    check(f"设置含学期 (semester={settings['semester']})", bool(settings['semester']))
    check(f"设置含难度偏好 (difficulty={settings['difficulty_pref']})", settings['difficulty_pref'] > 0)

db.close()

# ════════════════════════════════════════════════
# PHASE 6 — 边界条件测试
# ════════════════════════════════════════════════

print("\n" + "=" * 60)
print("🔴 PHASE 6: 边界条件测试")
print("=" * 60)

# 6.1 不存在的schedule
r = s2.get(f"{BASE}/student/practice/schedule/9999", allow_redirects=True, timeout=10)
check("不存在的schedule→404或重定向",
      r.status_code in [302, 404, 200], f"status={r.status_code}")

# 6.2 不存在的题目索引
r = s2.get(f"{BASE}/student/practice/schedule/1/q/999", timeout=10)
check("不存在的题目索引→安全处理",
      r.status_code in [200, 302, 404], f"status={r.status_code}")

# 6.3 未登录访问学生页面
r = requests.get(f"{BASE}/student/home", allow_redirects=False, timeout=10)
check("未登录访问home→302", r.status_code == 302)

# 6.4 错误PIN
s_err = requests.Session()
r = s_err.post(f"{BASE}/", data={"student_id": STUDENT_ID, "pin": "wrong", "action": "student"},
               allow_redirects=False)
check("错误PIN不登录", "home" not in r.headers.get("Location", ""))

# 6.5 家长错误PIN
r = requests.post(f"{BASE}/parent/login", data={"pin": "wrong"}, allow_redirects=False, timeout=10)
check("家长错误PIN不登录",
      r.status_code in [200, 302] and "dashboard" not in r.headers.get("Location", ""),
      f"status={r.status_code}, loc={r.headers.get('Location','')}")

# ════════════════════════════════════════════════
# 汇总
# ════════════════════════════════════════════════

passed = sum(1 for s, _, _ in results if s == "✅")
total = len(results)
print("\n" + "=" * 60)
print(f"📊 汇总: {passed}/{total} 通过")
print("=" * 60)

# 打印失败项
failures = [(n, d) for s, n, d in results if s == "❌"]
if failures:
    print("\n❌ 失败项:")
    for name, detail in failures:
        print(f"  • {name}")
        if detail:
            print(f"    → {detail}")

if passed == total:
    print("\n✅ 全部通过")
    sys.exit(0)
else:
    print(f"\n⚠️  {total-passed} 项失败")
    sys.exit(1)
