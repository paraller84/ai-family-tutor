import sqlite3, json, re

db = sqlite3.connect('instance/tutor.db')

# 拼音元音映射：无音调 → 第一声
FIRST_TONE = {
    'a': 'ā', 'e': 'ē', 'i': 'ī', 'o': 'ō', 'u': 'ū', 'ü': 'ǖ',
    'A': 'Ā', 'E': 'Ē', 'I': 'Ī', 'O': 'Ō', 'U': 'Ū',
}

def add_first_tone(py_text):
    """给无音调的拼音加第一声（找最后一个元音替换）"""
    # 从右往左找第一个元音字母
    for i in range(len(py_text) - 1, -1, -1):
        ch = py_text[i]
        if ch in FIRST_TONE:
            return py_text[:i] + FIRST_TONE[ch] + py_text[i+1:]
    return py_text

def needs_tone(s):
    tone_chars = set('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ')
    return not any(ch in tone_chars for ch in s)

# 修复 choose_pinyin 中无音调的选项
rows = db.execute("""
    SELECT id, question_text, choices, answer FROM question_bank 
    WHERE question_type='choose_pinyin'
""").fetchall()

fix_count = 0
for r in rows:
    qid, qtext, choices_json, answer = r
    choices = json.loads(choices_json) if choices_json else []
    
    new_choices = []
    changed = False
    for c in choices:
        if needs_tone(c):
            c_with_tone = add_first_tone(c)
            new_choices.append(c_with_tone)
            changed = True
        else:
            new_choices.append(c)
    
    if changed:
        db.execute("UPDATE question_bank SET choices=? WHERE id=?", 
                   (json.dumps(new_choices, ensure_ascii=False), qid))
        fix_count += 1
        old_js = json.loads(choices_json) if choices_json else []
        changes = [(old_js[i], new_choices[i]) for i in range(len(old_js)) if old_js[i] != new_choices[i]]
        print(f'  ID={qid}: ', changes)

print(f'\n[修复] choose_pinyin 干扰项加音调: {fix_count} 题')

db.commit()

# 最终验证
print('\n=== 最终验证 ===')
rows2 = db.execute('SELECT id, choices, answer FROM question_bank WHERE question_type="choose_pinyin"').fetchall()
ok = 0
tone_chars = set('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ')
for r in rows2:
    choices = json.loads(r[1]) if r[1] else []
    all_have = all(any(ch in tone_chars for ch in c) for c in choices)
    ans_tone = any(ch in tone_chars for ch in r[2])
    if all_have and ans_tone:
        ok += 1
    else:
        print(f'  ID={r[0]}: 仍缺音调! answer={r[2]} choices={choices}')
print(f'  choose_pinyin: {ok}/{len(rows2)} 全部带音调')
db.close()
