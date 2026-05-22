"""验证练习卷管理页面"""
from app import create_app
app = create_app()
with app.test_client() as c:
    with c.session_transaction() as sess:
        sess['parent_logged_in'] = True
    resp = c.get('/parent/chinese/1/papers')
    html = resp.data.decode('utf-8')
    print(f'Status: {resp.status_code}, Size: {len(html)} bytes')
    keys = [('分类标签','cat-tab'),('全局JS','filterCat'),('添加Modal','addModal'),('查看Modal','viewModal'),('进度条','progress-bar'),('back-link','回'),('返回','语文管理'),('练习卷标题','练习卷')]
    for label, kw in keys:
        ok = kw in html
        print(f'  [+] {label}' if ok else f'  [-] {label}')
    # Test AJAX endpoint
    resp2 = c.get('/parent/chinese/1/papers/1?ajax=1')
    import json
    try:
        data = json.loads(resp2.data)
        print(f'  [+] AJAX OK: {data.get("title","?")} ({len(data.get("questions",[]))}题)')
    except:
        print(f'  [-] AJAX FAILED: {resp2.data[:200]}')
