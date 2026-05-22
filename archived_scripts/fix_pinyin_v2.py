import sqlite3, json, re
from pypinyin import pinyin, Style

db = sqlite3.connect('instance/tutor.db')

def word_to_pinyin_with_tones(word):
    """将汉字词转为带声调的拼音，空格分隔"""
    result = pinyin(word, style=Style.TONE)
    parts = [p[0] for p in result]
    return ' '.join(parts)

print("=== 测试 pypinyin ===")
for test in ["水墨画", "染绿", "钓竿", "秘密", "剃头大师", "清清爽爽"]:
    print(f'  {test} → {word_to_pinyin_with_tones(test)}')
print()

# ==================== 修复1: pinyin_to_word 中显示汉字的 ====================
rows = db.execute("""
    SELECT id, question_text, answer FROM question_bank 
    WHERE question_type='pinyin_to_word'
""").fetchall()

fix1_count = 0
for r in rows:
    qid, qtext, answer = r
    after_colon = qtext.split('：', 1)[1] if '：' in qtext else qtext
    has_chinese = bool(re.search(r'[\u4e00-\u9fff]', after_colon))
    if has_chinese:
        pinyin_text = word_to_pinyin_with_tones(answer)
        new_text = f'看拼音写词语：{pinyin_text}'
        db.execute("UPDATE question_bank SET question_text=? WHERE id=?", (new_text, qid))
        fix1_count += 1
        if fix1_count <= 3:
            print(f'  ID={qid}: {after_colon[:10]}... → {pinyin_text}')

print(f'\n[修复1] 汉字→拼音: {fix1_count} 题')

# ==================== 修复2: pinyin_to_word 中拼音无音调的 ====================
tone_chars = set('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ')
def needs_tone(s):
    return not any(ch in tone_chars for ch in s)

fix2_count = 0
for r in rows:
    qid, qtext, answer = r
    after_colon = qtext.split('：', 1)[1] if '：' in qtext else qtext
    has_chinese = bool(re.search(r'[\u4e00-\u9fff]', after_colon))
    if not has_chinese and needs_tone(after_colon):
        pinyin_text = word_to_pinyin_with_tones(answer)
        new_text = f'看拼音写词语：{pinyin_text}'
        if new_text != qtext:
            db.execute("UPDATE question_bank SET question_text=? WHERE id=?", (new_text, qid))
            fix2_count += 1
            if fix2_count <= 3:
                print(f'  ID={qid}: {after_colon} → {pinyin_text}')

print(f'[修复2] 无音调→有音调: {fix2_count} 题')

# ==================== 修复3: choose_pinyin ====================
tone_rows = db.execute("""
    SELECT id, question_text, choices, answer FROM question_bank 
    WHERE question_type='choose_pinyin'
""").fetchall()

fix3_count = 0
for r in tone_rows:
    qid, qtext, choices_json, answer = r
    char_match = re.search(r'给["\u201c]([^"\u201d]+)["\u201d"]', qtext)
    if not char_match:
        continue
    target_char = char_match.group(1)
    
    choices = json.loads(choices_json) if choices_json else []
    correct_pinyin = pinyin(target_char, style=Style.TONE)[0][0]
    
    needs_fix = False
    new_choices = []
    for c in choices:
        if not needs_tone(c):
            new_choices.append(c)
        else:
            if c == answer:
                new_choices.append(correct_pinyin)
                needs_fix = True
            else:
                new_choices.append(c)
    
    new_answer = correct_pinyin if needs_tone(answer) else answer
    
    if needs_fix or correct_pinyin != answer:
        db.execute("UPDATE question_bank SET choices=?, answer=? WHERE id=?", 
                   (json.dumps(new_choices, ensure_ascii=False), new_answer, qid))
        fix3_count += 1
        if fix3_count <= 3:
            print(f'  ID={qid}: {target_char} → answer={correct_pinyin}')
            old_choices = json.loads(choices_json)
            for i, (oc, nc) in enumerate(zip(old_choices, new_choices)):
                if oc != nc:
                    print(f'    选项{i}: {oc} → {nc}')

print(f'[修复3] choose_pinyin 加音调: {fix3_count} 题')

db.commit()
db.close()
print('\n=== 全部修复完成 ===')
