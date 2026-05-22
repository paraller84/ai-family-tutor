#!/usr/bin/env python3
"""Batch color word detection using Qwen3-VL-Plus"""
import json, os, sys, base64, io, urllib.request, re, time
from PIL import Image

IMAGE_CACHE = '/home/openclaw/.hermes/image_cache'

# Load API Key
with open(os.path.expanduser('~/.bashrc')) as f:
    for line in f:
        if 'DASHSCOPE_API_KEY' in line and 'export' in line:
            key = line.split('=')[1].strip().strip('"').strip("'")
            break
    else:
        key = os.environ.get('DASHSCOPE_API_KEY', '')

if not key:
    print('ERROR: No API key found')
    sys.exit(1)

os.environ['DASHSCOPE_API_KEY'] = key

def is_raw_image(fname):
    """Skip derived files (marked, iso, etc.)"""
    base = fname.replace('.jpg', '').replace('.png', '')
    for skip in ['_iso', '_isolated', '_marked', '_saturated', '_wordmarked']:
        if base.endswith(skip):
            return False
    return True

raw_images = sorted([
    f for f in os.listdir(IMAGE_CACHE)
    if f.startswith('img_') and (f.endswith('.jpg') or f.endswith('.png')) and is_raw_image(f)
])
print(f"Raw images: {len(raw_images)}", file=sys.stderr)

def compress_image(image_path, max_width=1200, quality=85):
    img = Image.open(image_path)
    if img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')
    w, h = img.size
    if w > max_width:
        ratio = max_width / w
        img = img.resize((max_width, int(h * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=quality)
    return buf.getvalue()

def call_vl_plus(image_b64, prompt, max_tokens=2048):
    img_data = image_b64 if image_b64.startswith('data:') else f"data:image/jpeg;base64,{image_b64}"
    body = {
        "model": "qwen3-vl-plus",
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": img_data, "min_pixels": 784, "max_pixels": 28*28*2048}},
        ]}],
        "max_tokens": max_tokens,
        "temperature": 0.1,
    }
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(
        'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions',
        data=data,
        headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {key}'},
        method='POST',
    )
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        result = json.loads(resp.read())
        return result['choices'][0]['message']['content'].strip()
    except Exception as e:
        error_detail = ''
        if hasattr(e, 'read'):
            try: error_detail = e.read().decode()[:500]
            except: pass
        return f'ERROR: {e} {error_detail}'

PROMPT = """You are a Chinese textbook word extractor. Extract from this image:

1. WORDS: all words with colored background highlights (red/orange/yellow/green/pink backgrounds). Ignore bold text without colored background. Return ONLY the colored words.
2. SOURCE_TEXT: complete text content of the page
3. LESSON_TITLE: lesson title
4. LESSON_NUMBER: lesson number (just the number digit)
5. PAGE_NUMBER: page number

Output JSON format (NO markdown wrapping, pure JSON):
{"type":"cn_highlight_words","lesson_title":"","lesson_number":null,"page_number":null,"source_text":"","words":[]}"""

results = {}
total = len(raw_images)
for i, fname in enumerate(raw_images):
    fpath = os.path.join(IMAGE_CACHE, fname)
    file_size = os.path.getsize(fpath)
    
    print(f"[{i+1}/{total}] {fname} ({file_size//1024}KB)...", file=sys.stderr)
    
    img_bytes = compress_image(fpath)
    b64 = base64.b64encode(img_bytes).decode('utf-8')
    
    text = call_vl_plus(b64, PROMPT)
    
    if text.startswith('ERROR'):
        results[fname] = {"type": "cn_highlight_words", "error": text[:200], "source_text": "", "words": []}
        print(f"  ERROR", file=sys.stderr)
        continue
    
    try:
        parsed = json.loads(text)
        results[fname] = parsed if isinstance(parsed, dict) else {"source_text": text, "words": []}
    except json.JSONDecodeError:
        m = re.search(r'```(?:json)?\s*\n?(\{.*?\})\s*\n?```', text, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(1))
                results[fname] = parsed
            except:
                results[fname] = {"source_text": text, "words": []}
        else:
            results[fname] = {"source_text": text, "words": []}
    
    wn = len(results[fname].get('words', []))
    print(f"  L:{results[fname].get('lesson_title','')[:10]} P:{results[fname].get('page_number','')} W:{wn}", file=sys.stderr)
    
    if (i+1) % 5 == 0:
        with open(f'{IMAGE_CACHE}/vl_plus_progress.json', 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"  Saved progress ({i+1}/{total})", file=sys.stderr)
    
    time.sleep(0.3)

output_path = f'{IMAGE_CACHE}/vl_plus_colored_words.json'
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

total_words = sum(len(r.get('words', [])) for r in results.values() if isinstance(r, dict))
pages_with_words = sum(1 for r in results.values() if isinstance(r, dict) and len(r.get('words', [])) > 0)
print(f"\nDone! Total colored words: {total_words}, Pages with words: {pages_with_words}/{total}", file=sys.stderr)
print(f"Saved to: {output_path}", file=sys.stderr)
# Output summary JSON
print(json.dumps({
    "total_images": total, "total_colored_words": total_words,
    "pages_with_words": pages_with_words
}, ensure_ascii=False))
