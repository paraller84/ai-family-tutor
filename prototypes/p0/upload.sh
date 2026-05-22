#!/usr/bin/env python3
"""Upload P0 prototypes to Feishu AI家庭教师 folder"""
import urllib.request, json, os, sys, mimetypes, io

FOLDER_TOKEN = "H04qfCSORlT7FFdNQBdcDANwn8d"
FILES = [
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_entry_pin.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_dashboard.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_coin.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_chinese.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_chars_words.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_poems_texts.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_exams.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_question_bank.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_practice_volumes.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_content_import.html",
    "/home/openclaw/edu-hub/ai-family-tutor/prototypes/p0/prototype_homework_grading.html",
]

def get_token():
    body = json.dumps({
        "app_id": os.environ["FEISHU_APP_ID"],
        "app_secret": os.environ["FEISHU_APP_SECRET"]
    }).encode()
    req = urllib.request.Request(
        "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
        data=body, headers={"Content-Type": "application/json"}
    )
    return json.loads(urllib.request.urlopen(req).read())["tenant_access_token"]

def upload_file(token, path):
    name = os.path.basename(path)
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        data = f.read()

    # Build multipart form manually
    boundary = "----WebKitFormBoundary" + os.urandom(8).hex()
    body = io.BytesIO()
    
    def add_field(name, value):
        body.write(f"--{boundary}\r\n".encode())
        body.write(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        body.write(f"{value}\r\n".encode())
    
    def add_file(name, filename, content):
        body.write(f"--{boundary}\r\n".encode())
        body.write(f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode())
        body.write("Content-Type: text/html\r\n\r\n".encode())
        body.write(content)
        body.write(b"\r\n")
    
    add_field("file_name", name)
    add_field("parent_type", "explorer")
    add_field("parent_node", FOLDER_TOKEN)
    add_field("size", str(size))
    add_file("file", name, data)
    body.write(f"--{boundary}--\r\n".encode())
    
    payload = body.getvalue()
    req = urllib.request.Request(
        "https://open.feishu.cn/open-apis/drive/v1/files/upload_all",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    resp = json.loads(urllib.request.urlopen(req).read())
    if resp.get("code") != 0:
        print(f"❌ {name}: {resp.get('msg', resp)}")
        return None
    ft = resp["data"]["file_token"]
    print(f"✅ {name} → file_token={ft}")
    return ft

token = get_token()
results = []
for f in FILES:
    ft = upload_file(token, f)
    if ft:
        results.append((os.path.basename(f), ft))

print("\n--- Links ---")
for name, ft in results:
    print(f"{name}: https://nofile.feishu.cn/file/{ft}")
