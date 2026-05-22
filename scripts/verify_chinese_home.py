"""验证语文管理主页渲染"""
from app import create_app
app = create_app()
with app.test_client() as c:
    with c.session_transaction() as sess:
        sess['parent_logged_in'] = True
    resp = c.get('/parent/chinese/1/')
    html = resp.data.decode('utf-8')
    size = len(html)
    checks = [
        ('7图标区', '整体情况' in html),
        ('字', '>字<' in html or '>字<\/' in html),
        ('词语', '词语' in html),
        ('古诗', '🎋' in html),
        ('课文', '📖' in html),
        ('试卷', '📄' in html),
        ('题库', '📊' in html),
        ('练习卷', '📦' in html),
        ('学期选择器', 'grade-select' in html),
        ('Hero区', 'student-name' in html),
        ('拍照批改', '📸' in html),
        ('内容管理', '📥' in html),
        ('返回按钮', '← 家长中心' in html),
        ('无旧入口', 'pg-grid' not in html),
        ('无旧统计', '完成比' not in html),
    ]
    for name, ok in checks:
        mark = 'PASS' if ok else 'FAIL'
        print(f'  [{mark}] {name}')
    print(f'  Size: {size} bytes')
    if all(ok for _, ok in checks):
        print('\\nALL CHECKS PASSED')
    else:
        failed = [name for name, ok in checks if not ok]
        print(f'\\nFAILED: {failed}')
