
import sqlite3, json, re

db = sqlite3.connect('instance/tutor.db')

# ===================== 构建字→拼音映射 =====================
chars_map = {}
rows = db.execute("SELECT char, pinyin FROM chinese_chars").fetchall()
for c, p in rows:
    p = (p or '').strip()
    if p:
        # 取第一个拼音（如 "mò, rǎn" 取 "mò"）
        p = p.split(',')[0].split('，')[0].strip()
        chars_map[c] = p

def word_to_pinyin(word):
    """将汉字词转为带音调拼音，以空格分隔"""
    parts = []
    for ch in word:
        if ch in chars_map:
            parts.append(chars_map[ch])
        else:
            parts.append(ch)
    return ' '.join(parts)

# ===================== 修复 1: pinyin_to_word 显示汉字的问题 =====================
fix1_rows = db.execute("""
    SELECT id, question_text, answer FROM question_bank 
    WHERE question_type='pinyin_to_word' AND question_text GLOB '*：*'
""").fetchall()

fix1_count = 0
for r in fix1_rows:
    qid, qtext, answer = r
    after_colon = qtext.split('：', 1)[1]
    has_chinese = bool(re.search(r'[\u4e00-\u9fff]', after_colon))
    if has_chinese:
        # 查 answer 字段并转成拼音
        pinyin_text = word_to_pinyin(answer)
        new_text = f'看拼音写词语：{pinyin_text}'
        db.execute("UPDATE question_bank SET question_text=? WHERE id=?", (new_text, qid))
        fix1_count += 1
        if fix1_count <= 3:
            print(f'  ID={qid}: "{qtext}" → "{new_text}"')

print(f'[修复1] 汉字→拼音: {fix1_count} 题')

# ===================== 修复 2: pinyin_to_word 无音调的问题 =====================
tone_chars = set('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ')
def needs_tone(pinyin_part):
    """检查拼音是否缺少音调"""
    for ch in pinyin_part:
        if ch in tone_chars:
            return False
    return True

fix2_rows = db.execute("""
    SELECT id, question_text, answer FROM question_bank 
    WHERE question_type='pinyin_to_word' AND question_text GLOB '*：*'
""").fetchall()

fix2_count = 0
for r in fix2_rows:
    qid, qtext, answer = r
    after_colon = qtext.split('：', 1)[1]
    # if no Chinese chars but missing tones
    has_chinese = bool(re.search(r'[\u4e00-\u9fff]', after_colon))
    if not has_chinese and needs_tone(after_colon):
        # 从 answer 字段反向找拼音
        pinyin_text = word_to_pinyin(answer)
        new_text = f'看拼音写词语：{pinyin_text}'
        if new_text != qtext:
            db.execute("UPDATE question_bank SET question_text=? WHERE id=?", (new_text, qid))
            fix2_count += 1
            if fix2_count <= 3:
                print(f'  ID={qid}: "{qtext}" → "{new_text}"')

print(f'[修复2] 无音调→有音调: {fix2_count} 题')

# ===================== 修复 3: choose_pinyin 无音调 =====================
# 构建 char→pinyin 的带音调映射
char_tone_map = {}
for c, p in rows:
    p = (p or '').strip()
    if p:
        p = p.split(',')[0].split('，')[0].strip()
        char_tone_map[c] = p

fix3_rows = db.execute("""
    SELECT id, question_text, choices, answer FROM question_bank 
    WHERE question_type='choose_pinyin'
""").fetchall()

def add_tone_to_pinyin(py_text, target_char):
    """给无音调拼音加上音调"""
    # 尝试从 chinese_chars 表找对应拼音
    known_pinyin = char_tone_map.get(target_char, '')
    if known_pinyin:
        # 检查是否匹配（忽略音调）
        py_base = re.sub(r'[āáǎà]', 'a', py_text)
        py_base = re.sub(r'[ēéěè]', 'e', py_base)
        py_base = re.sub(r'[īíǐì]', 'i', py_base)
        py_base = re.sub(r'[ōóǒò]', 'o', py_base)
        py_base = re.sub(r'[ūúǔù]', 'u', py_base)
        py_base = re.sub(r'[ǖǘǚǜ]', 'ü', py_base)
        known_base = re.sub(r'[āáǎà]', 'a', known_pinyin)
        known_base = re.sub(r'[ēéěè]', 'e', known_base)
        known_base = re.sub(r'[īíǐì]', 'i', known_base)
        known_base = re.sub(r'[ōóǒò]', 'o', known_base)
        known_base = re.sub(r'[ūúǔù]', 'u', known_base)
        known_base = re.sub(r'[ǖǘǚǜ]', 'ü', known_base)
        if py_base == known_base:
            return known_pinyin
    return py_text

fix3_count = 0
for r in fix3_rows:
    qid, qtext, choices_json, answer = r
    # 从 question_text 提取目标汉字
    char_match = re.search(r'给[""]([^""]+)[""]', qtext)
    if not char_match:
        continue
    target_char = char_match.group(1)
    
    choices = json.loads(choices_json) if choices_json else []
    needs_fix = False
    new_choices = []
    for c in choices:
        tone_c = chars_map.get(c) if not any(ch in tone_chars for ch in c) else c
        # 检查是否真实缺少音调
        if not any(ch in tone_chars for ch in c):
            # 尝试从 answer 推断
            if c == answer and target_char in char_tone_map:
                tone_ans = char_tone_map[target_char]
                new_choices.append(tone_ans)
            elif c != answer:
                # 对于干扰项，保持原样（或者也尝试加音调但保持不同）
                # 加音调太复杂，暂时跳过干扰项
                new_choices.append(c)
            needs_fix = True
        else:
            new_choices.append(c)
    
    # Fix answer too
    new_answer = answer
    if target_char in char_tone_map and not any(ch in tone_chars for ch in answer):
        new_answer = add_tone_to_pinyin(answer, target_char)
        needs_fix = True
    
    if needs_fix:
        db.execute("UPDATE question_bank SET choices=?, answer=? WHERE id=?", 
                   (json.dumps(new_choices, ensure_ascii=False), new_answer, qid))
        fix3_count += 1
        if fix3_count <= 3:
            print(f'  ID={qid}: {target_char} → choices={new_choices}, answer={new_answer}')

print(f'[修复3] choose_pinyin 加音调: {fix3_count} 题')

db.commit()
db.close()
print('\n=== 全部修复完成 ===')
