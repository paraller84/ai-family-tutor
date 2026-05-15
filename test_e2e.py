#!/usr/bin/env python3
"""AI家庭教师 — E2E 烟雾测试
覆盖：登录 → 三科练习 → 所有学生页面 → 退出

用法：
    python test_e2e.py                          # 全量测试
    python test_e2e.py --quick                  # 仅核心链路（登录+三科答题）
    python test_e2e.py --url http://10.0.0.1:5003  # 指定URL

退出码：0=全部通过  1=有失败
"""
import sys, requests, re, os

BASE = os.environ.get("TEST_URL", "http://127.0.0.1:5003")
QUICK = "--quick" in sys.argv
for a in sys.argv[1:]:
    if a.startswith("--url="):
        BASE = a[6:]
    elif a == "--quick":
        QUICK = True

results = []

def check(name, ok, detail=""):
    status = "✅" if ok else "❌"
    print(f"  {status} {name}")
    results.append(ok)
    if not ok and detail:
        print(f"     → {detail}")

def login(session):
    r = session.post(f"{BASE}/", data={"action":"student","student_id":3,"pin":"331913"}, allow_redirects=False)
    return r.status_code == 302 and "/student/home" in r.headers.get("Location","")

# ── 1. Entry ──
r = requests.get(f"{BASE}/", timeout=10)
check("入口页 200", r.status_code == 200)

# ── 2. Login ──
s = requests.Session()
ok = login(s)
check("学生登录", ok)
if not ok:
    print("\n❌ 登录失败，终止测试")
    sys.exit(1)

r = s.get(f"{BASE}/student/home", timeout=10)
check("学生首页 200", r.status_code == 200)
check("首页有打卡入口", "打卡" in r.text or "checkin" in r.text.lower())

# ── 3. Wrong PIN ──
s2 = requests.Session()
r = s2.post(f"{BASE}/", data={"action":"student","student_id":3,"pin":"0000"}, allow_redirects=False)
check("错误PIN不登录", "home" not in r.headers.get("Location",""))

# ── 4. Subject ──
r = s.get(f"{BASE}/student/subject", timeout=10)
check("学科选择 200", r.status_code == 200)

# ── 5-7. Three subjects practice ──
for name, subj in [("数学","math"), ("英语","english"), ("语文","chinese")]:
    s_sub = requests.Session()
    if not login(s_sub):
        check(f"{name}登录", False)
        continue
    r = s_sub.get(f"{BASE}/student/practice/{subj}/daily", allow_redirects=False, timeout=10)
    loc = r.headers.get("Location","")
    check(f"{name}练习启动", r.status_code == 302 and "question" in loc, detail=f"loc={loc}")
    if "question" in loc:
        r2 = s_sub.get(f"{BASE}{loc}", timeout=10)
        check(f"{name}答题页渲染", r2.status_code == 200)
        check(f"{name}有交互元素", "choice" in r2.text or "input" in r2.text or "submit" in r2.text.lower())

# ── 8. All student pages ──
pages = [
    ("/student/knowledge-graph", "知识图谱"),
    ("/student/honor-wall", "荣誉墙"),
    ("/student/honor-list", "荣誉列表"),
    ("/student/coin-rules", "积分规则"),
    ("/student/coin-shop", "积分商城"),
    ("/student/photo-correction", "拍照批改"),
    ("/student/wrong-book", "错题本"),
    ("/student/profile", "个人中心"),
]

if QUICK:
    pages = [("/student/profile", "个人中心")]  # 快速模式只测一个代表性页面

for path, name in pages:
    r = s.get(f"{BASE}{path}", timeout=10)
    check(f"{name}", r.status_code == 200)

# ── 9. Logout ──
r = s.get(f"{BASE}/student/logout", allow_redirects=False)
check("退出重定向", r.status_code == 302)
r = s.get(f"{BASE}/student/home", allow_redirects=False)
check("退出后拦截", r.status_code == 302)

# ── Summary ──
passed = sum(results)
total = len(results)
print(f"\n{'='*40}")
if passed == total:
    print(f"✅ 全部通过 ({passed}/{total})")
    sys.exit(0)
else:
    print(f"❌ {total-passed} 项失败 ({passed}/{total})")
    sys.exit(1)
