import sys; sys.path.insert(0, '.')
from app import create_app
app = create_app()
app.config['WTF_CSRF_ENABLED'] = False

with app.test_client() as c:
    # Login
    with c.session_transaction() as sess:
        sess['student_id'] = 1
        sess['student_name'] = '小明'
    
    # Test basic pages
    basic_tests = [
        '/',
        '/student/home',
        '/student/wrong-book',
        '/student/history',
    ]
    
    print('=== 基础页面 ===')
    for url in basic_tests:
        resp = c.get(url)
        status = resp.status_code
        has_pad = b'pg-layout' in resp.data
        has_sidebar = b'sidebar' in resp.data
        err = b'BuildError' in resp.data or b'Error' in resp.data
        mark = 'PAD' if has_pad else '---'
        err_mark = ' ❌ERROR' if err else ''
        print(f'  {status}  {url:35s} | {mark} | {has_sidebar}{err_mark}')
    
    # Try to find schedule result pages
    print()
    print('=== 练习/结果页 ===')
    # Try to access schedule practice
    for sid in [2, 3, 4, 5]:
        resp = c.get(f'/student/practice/schedule/{sid}')
        if resp.status_code == 200:
            has_pad = b'pg-layout' in resp.data
            print(f'  {resp.status_code}  /student/practice/schedule/{sid:2d} | {"PAD" if has_pad else "---"}')
        elif resp.status_code in [301, 302, 303]:
            print(f'  {resp.status_code}  /student/practice/schedule/{sid:2d} | REDIRECT')
    
    # Try v2 report (new route /report)
    for sid in [2, 3, 4, 5]:
        resp = c.get(f'/student/schedule/{sid}/report')
        status = resp.status_code
        if status == 200:
            has_pad = b'pg-layout' in resp.data
            err = b'BuildError' in resp.data or b'Error' in resp.data
            err_mark = ' ❌ERROR' if err else ''
            print(f'  {status}  /student/schedule/{sid:2d}/report     | {"PAD" if has_pad else "---"}{err_mark}')
        else:
            print(f'  {status}  /student/schedule/{sid:2d}/report     | {"NOT FOUND" if status==404 else ""}')
    
    # Try schedule result (old)
    for sid in [2, 3, 4, 5]:
        resp = c.get(f'/student/practice/schedule/{sid}/result')
        if resp.status_code == 200:
            has_pad = b'pg-layout' in resp.data
            print(f'  {resp.status_code}  /student/practice/schedule/{sid:2d}/result | {"PAD" if has_pad else "---"}')
        elif resp.status_code in [301, 302, 303]:
            loc = resp.headers.get('Location', '')
            print(f'  {resp.status_code}  /student/practice/schedule/{sid:2d}/result | REDIRECT -> {loc}')
