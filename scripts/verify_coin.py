"""验证积分管理页面渲染"""
from app import create_app
app = create_app()
with app.test_client() as c:
    with c.session_transaction() as sess:
        sess['parent_logged_in'] = True
    resp = c.get('/parent/coin-overview')
    html = resp.data.decode('utf-8')
    print(f'Status: {resp.status_code}, Size: {len(html)} bytes')
    keys = [
        '大数字区', 'coin-hero',
        '流水Tab', '流水',
        '奖励Tab', '奖励',
        '审批Tab', '审批',
        'Tab切换', 'switchTab',
        '奖励表单', 'name="amount"',
        '返回按钮', '回',
    ]
    for label, keyword in zip(keys[::2], keys[1::2]):
        ok = keyword in html
        mark = '+' if ok else '-'
        print(f'  [{mark}] {label}: {ok}')
