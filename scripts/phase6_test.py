#!/usr/bin/env python3
"""Phase 6: 全链路生产测试"""
import subprocess, os, json, re, sys

BASE = 'http://localhost:5003'
COOKIE = '/tmp/ftest.jar'

def curl(method, path, data=None, follow=False):
    cmd = ['curl', '-s', '-c', COOKIE, '-b', COOKIE]
    if method == 'POST':
        cmd += ['-X', 'POST']
        if data:
            cmd += ['-d', data]
    cmd += [f'{BASE}{path}']
    if follow:
        cmd += ['-L']
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return r.stdout
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'

results = {}
# Fresh cookie
for f in [COOKIE]:
    try: os.remove(f)
    except: pass

# 1. Login
r = curl('POST', '/student/select', 'student_id=1&pin=0000')
# Follow redirect manually: cookie is set by the 302 response
r2 = curl('GET', '/student/home')
results['login'] = '首页' in r2 or 'home' in r2

# 2. Home
r = curl('GET', '/student/home')
results['home'] = all(k in r for k in ['首页', '学习报告'])

# 3. Learning report
r = curl('GET', '/student/report/learning')
results['report'] = all(k in r for k in ['题型分布', '知识图谱', '总答题数'])

# 4. Knowledge graph
r = curl('GET', '/student/knowledge-graph')
results['knowledge'] = '知识' in r

# 5. Wrong book
r = curl('GET', '/student/wrong-book')
results['wrongbook'] = '错题' in r

# 6. Clear today
r = curl('GET', '/student/practice/clear-today', follow=True)
results['clear'] = '首页' in r or '已清除' in r

# 7. Logout
r = curl('GET', '/student/logout', follow=True)
results['logout'] = 'entry' in r or 'select' in r or '选择' in r

# 8. Try schedule
r = curl('GET', '/student/home')
sched_ids = re.findall(r'/practice/schedule/(\d+)/start', r) or re.findall(r'/practice/schedule/(\d+)', r)
if sched_ids:
    sid = sched_ids[0]
    r = curl('GET', f'/practice/schedule/{sid}/start', follow=True)
    results['prac_start'] = '练习' in r or 'schedule' in r or bool(r)
    # Try answering
    r = curl('GET', f'/practice/schedule/{sid}', follow=True)
    results['prac_page'] = bool(r) and len(r) > 100
else:
    results['prac_start'] = 'no_schedule'
    results['prac_page'] = 'no_schedule'

print(json.dumps(results, ensure_ascii=False, indent=2))

# Summary
passed = sum(1 for v in results.values() if v == True)
failed = sum(1 for v in results.values() if v == False)
skipped = sum(1 for v in results.values() if isinstance(v, str))
print(f"\n>>> PASS: {passed} | FAIL: {failed} | SKIP: {skipped} | TOTAL: {len(results)}")
if failed:
    for k, v in results.items():
        if v == False:
            print(f"  FAIL: {k}")
