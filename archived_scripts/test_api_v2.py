import requests, sqlite3

BASE = 'http://localhost:5003'
s = requests.Session()

# 1. Login
r = s.post(BASE + '/', data={'student_id': 1, 'pin': '0000', 'action': 'student'},
           allow_redirects=False)
loc = r.headers.get('Location', '(none)')
print('1. Login:', r.status_code, '->', loc)
print('   Cookies:', list(s.cookies.keys()))

# 2. Home
r = s.get(BASE + '/student/home')
ok = '今日练习' in r.text
print('2. Home:', r.status_code, len(r.text), 'has_schedule:', ok)

# 3. Start schedule
r = s.get(BASE + '/student/practice/schedule/1', allow_redirects=True)
print('3. Start:', r.status_code, '->', r.url)

# 4. Question 0
r = s.get(BASE + '/student/practice/schedule/1/q/0')
choice = 'radio' in r.text or 'choice' in r.text.lower()
hw = 'hw-cell' in r.text or 'canvas' in r.text
print('4. Q0:', r.status_code, len(r.text), 'choice:', choice, 'hw:', hw)

# 5. Submit
r = s.post(BASE + '/student/practice/schedule/1/answer',
           data={'question_id': 1, 'answer': '7', 'index': 0},
           allow_redirects=False)
loc = r.headers.get('Location', '(none)')
print('5. Submit:', r.status_code, '->', loc)

# 6. Result page
r = s.get(BASE + '/student/practice/schedule/1/result')
score_ok = '正确率' in r.text
print('6. Result:', r.status_code, len(r.text), 'has_score:', score_ok)

# 7. Check DB
db = sqlite3.connect('instance/tutor.db')
db.row_factory = sqlite3.Row
recs = db.execute('SELECT COUNT(*) as c FROM practice_records WHERE schedule_id=1').fetchone()
sched = db.execute('SELECT * FROM practice_schedule WHERE id=1').fetchone()
print('7. DB records:', recs['c'], ' schedule status:', sched['status'])

print('\nDONE')
