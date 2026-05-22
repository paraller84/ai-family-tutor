"""端到端测试：API 调用"""
import requests, re

BASE = 'http://localhost:5003'
s = requests.Session()

# 1. Get entry page
r = s.get(f'{BASE}/student/entry')
print(f'1. Entry page: {r.status_code} ({len(r.text)} bytes)')

# 2. Login as student 1
r = s.post(f'{BASE}/student/login', data={'student_id': 1}, allow_redirects=True)
print(f'2. Login: {r.status_code} -> {r.url}')

# 3. Home page - should show today's schedules
r = s.get(f'{BASE}/student/home')
has_schedule = '今日练习' in r.text or 'practice_schedule' in r.text.lower()
print(f'3. Home: {r.status_code} ({len(r.text)} bytes) has_schedule={has_schedule}')

# 4. Start schedule practice
r = s.get(f'{BASE}/student/practice/schedule/1', allow_redirects=True)
print(f'4. Start schedule: {r.status_code} -> {r.url}')

# 5. Get question 0
r = s.get(f'{BASE}/student/practice/schedule/1/q/0')
print(f'5. Question 0: {r.status_code} ({len(r.text)} bytes)')
has_form = 'form' in r.text and ('submit' in r.text or '提交' in r.text)
print(f'   Has form: {has_form}')

# 6. Submit answer (choice question = question 0)
# We need to figure out which question is at index 0. But let's first check.
import html as h
# Let's check what type of question we got
if 'choice' in r.text or '选择题' in r.text or 'radio' in r.text:
    print('   Type: choice')
elif 'fill' in r.text or 'hw-cell' in r.text or 'canvas' in r.text:
    print('   Type: fill/handwriting')
elif 'canvas' in r.text:
    print('   Type: handwriting')

# 7. Submit with form data
r = s.post(f'{BASE}/student/practice/schedule/1/answer', data={
    'question_id': 1,
    'answer': '7',
    'index': 0
})
print(f'7. Submit answer: {r.status_code} -> {r.url}')

# 8. Result page
r = s.get(f'{BASE}/student/practice/schedule/1/result')
print(f'8. Result: {r.status_code} ({len(r.text)} bytes)')
has_score = 'score' in r.text.lower() or '正确' in r.text or 'correct' in r.text.lower()
print(f'   Has score: {has_score}')

print('\n✅ 测试完成')
