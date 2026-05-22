"""AI家庭教师 — 词汇管理服务（原生sqlite3，学期感知）

核心设计：
- 以 (student_id, semester, char) 为唯一键
- 同一学期内合并数据（补拼音、补组词、升格类型）
- 跨学期分别存储（同一个字在不同学期属性不同）
"""
from db import get_db, dict_from_row, dicts_from_rows

SEMESTER_MAP = {
    "一上": "1上", "一下": "1下",
    "二上": "2上", "二下": "2下",
    "三上": "3上", "三下": "3下",
    "四上": "4上", "四下": "4下",
    "五上": "5上", "五下": "5下",
    "六上": "6上", "六下": "6下",
}


def normalize_semester(s: str) -> str:
    """规范化学期格式，如 '三年级下' → '3下'"""
    s = s.strip()
    if s in SEMESTER_MAP:
        return SEMESTER_MAP[s]
    # 试着解析 "X年级上/下"
    import re
    m = re.match(r"([一二三四五六])\s*年级\s*(上|下)", s)
    if m:
        grade_map = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6"}
        return grade_map[m.group(1)] + m.group(2)
    # 直接传 "3上"、"3下" 格式
    if re.match(r"\d[上下]", s):
        return s
    return s


def upsert_chinese_char(student_id: int, char: str, pinyin: str,
                         recog_type: str, words: list, semester: str,
                         source: str = "photo",
                         radical: str = "", structure: str = "",
                         strokes: int = 0):
    """按 (student_id, semester, char) 合并入库

    Args:
        recog_type: 'recognize' 或 'write'
        words: 组词列表
        radical: 部首（会写字表）
        structure: 结构类型（左右/上下/半包围等）
        strokes: 笔画数
    """
    db = get_db()
    semester_norm = normalize_semester(semester)
    words_str = ",".join(words) if words else ""

    existing = db.execute(
        "SELECT * FROM chinese_chars WHERE student_id=? AND semester=? AND char=?",
        (student_id, semester_norm, char)
    ).fetchone()

    if existing:
        updates = []
        params = []
        if not existing["pinyin"] and pinyin:
            updates.append("pinyin=?")
            params.append(pinyin)
        if words_str and (not existing["meaning"] or words_str not in (existing["meaning"] or "")):
            old_words = (existing["meaning"] or "").split(",")
            new_words = [w for w in words if w not in old_words]
            if new_words:
                merged = ",".join(old_words + new_words)
                updates.append("meaning=?")
                params.append(merged)
        # 部首：只在已有为空且有值时补
        if not existing["radical"] and radical:
            updates.append("radical=?")
            params.append(radical)
        # 结构：只在已有为空且有值时补
        if not existing["structure"] and structure:
            updates.append("structure=?")
            params.append(structure)
        # 笔画：只在已有为空且有值时补
        if (not existing["strokes"] or existing["strokes"] == 0) and strokes > 0:
            updates.append("strokes=?")
            params.append(strokes)
        # 升格
        if existing["recognition_type"] == "recognize" and recog_type == "write":
            updates.append("recognition_type='write'")
        if existing["recognition_type"] != recog_type:
            updates.append("recognition_type=?")
            params.append(recog_type)

        if updates:
            sql = f"UPDATE chinese_chars SET {','.join(updates)} WHERE id=?"
            params.append(existing["id"])
            db.execute(sql, params)
            db.commit()

        row = db.execute("SELECT * FROM chinese_chars WHERE id=?", (existing["id"],)).fetchone()
        return dict_from_row(row)

    # 新增
    db.execute(
        "INSERT INTO chinese_chars (student_id, char, pinyin, meaning, recognition_type, "
        "semester, radical, structure, strokes) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (student_id, char, pinyin, words_str, recog_type, semester_norm,
         radical, structure, strokes if strokes > 0 else None)
    )
    db.commit()
    row = db.execute("SELECT * FROM chinese_chars WHERE id=last_insert_rowid()").fetchone()
    return dict_from_row(row)


def batch_import_shengzibiao(student_id: int, lessons: list, semester: str) -> dict:
    """批量导入生字表结果

    Args:
        lessons: [{"lesson": 25, "chars": [{"char": "缝", "pinyin": "féng"}, ...]}, ...]
        semester: "3下"
    Returns:
        {"success": True, "total": N, "lessons": N, "warnings": [...]}
    """
    total = 0
    warnings = []
    for lesson in lessons:
        lesson_label = lesson.get("lesson", "?")
        chars = lesson.get("chars", [])
        for c in chars:
            char = c.get("char")
            if not char or char == "null":
                continue
            pinyin = c.get("pinyin")
            # 生字表：recog_type='recognize'，无组词
            upsert_chinese_char(
                student_id, char, pinyin or "",
                "recognize", [], semester,
                source=f"shengzibiao_{lesson_label}"
            )
            total += 1
    return {"success": True, "total": total, "lessons": len(lessons), "warnings": warnings}


def batch_import_cn_recog(student_id: int, chars_data: list, semester: str) -> dict:
    """批量导入会认字练习结果

    Args:
        chars_data: [{"char": "存", "pinyin": "cún", "words": ["生存","存款"]}, ...]
    """
    total = 0
    for c in chars_data:
        char = c.get("char")
        if not char or char == "null":
            continue
        upsert_chinese_char(
            student_id, char, c.get("pinyin", ""),
            "recognize", c.get("words", []), semester,
            source="cn_recog"
        )
        total += 1
    return {"success": True, "total": total}


def batch_import_cishu(student_id: int, entries: list, semester: str) -> dict:
    """批量导入看拼音写词语结果

    每个词语拆解到各个字，同时记录完整词语。
    Args:
        entries: [{"word": "目标", "pinyin": "mùbiāo"}, ...]
    """
    total = 0
    word_records = []
    for entry in entries:
        word = entry.get("word", "")
        pinyin = entry.get("pinyin", "")
        if not word:
            continue
        # 拆分词语到每个字
        for char in word:
            upsert_chinese_char(
                student_id, char, "",
                "write", [word], semester,
                source=f"cishu_{word}"
            )
            total += 1
        word_records.append({"word": word, "pinyin": pinyin})

    return {"success": True, "total": total, "words": word_records}


def batch_import_cn_write(student_id: int, lessons: list, semester: str) -> dict:
    """批量导入会写字表结果

    Args:
        lessons: [{"lesson": 25, "chars": [
            {"char": "缝", "pinyin": "féng", "radical": "纟", "structure": "左右", "strokes": 13, "words": ["缝补"]},
            ...
        ]}, ...]
        semester: "3下"
    Returns:
        {"success": True, "total": N, "lessons": N}
    """
    total = 0
    for lesson in lessons:
        lesson_label = lesson.get("lesson", "?")
        chars = lesson.get("chars", [])
        for c in chars:
            char = c.get("char")
            if not char or char == "null":
                continue
            upsert_chinese_char(
                student_id, char, c.get("pinyin", ""),
                "write", c.get("words", []), semester,
                source=f"cn_write_{lesson_label}",
                radical=c.get("radical", ""),
                structure=c.get("structure", ""),
                strokes=c.get("strokes", 0),
            )
            total += 1
    return {"success": True, "total": total, "lessons": len(lessons)}


def batch_import_cn_words(student_id: int, lessons: list, semester: str) -> dict:
    """批量导入课后词语表结果

    Args:
        lessons: [{"lesson": 2, "words": [
            {"word": "乌黑", "pinyin": "wūhēi"},
            {"word": "活泼", "pinyin": "huópō"},
            ...
        ]}, ...]
        semester: "3下"
    Returns:
        {"success": True, "total": N, "lessons": N}
    """
    db = get_db()
    total = 0
    for lesson in lessons:
        lesson_num = lesson.get("lesson", 0)
        words = lesson.get("words", [])
        for w in words:
            # words 可能是 dict 格式 {word, pinyin} 或纯字符串
            if isinstance(w, dict):
                word_text = w.get("word", "").strip()
                word_pinyin = w.get("pinyin", "")
            else:
                word_text = str(w).strip()
                word_pinyin = ""

            if not word_text:
                continue

            existing = db.execute(
                "SELECT id FROM chinese_words WHERE student_id=? AND semester=? AND lesson=? AND word=?",
                (student_id, normalize_semester(semester), lesson_num, word_text)
            ).fetchone()
            if not existing:
                db.execute(
                    "INSERT INTO chinese_words (student_id, word, pinyin, lesson, semester) "
                    "VALUES (?,?,?,?,?)",
                    (student_id, word_text, word_pinyin, lesson_num, normalize_semester(semester))
                )
            elif word_pinyin:
                # 补拼音
                db.execute(
                    "UPDATE chinese_words SET pinyin=? WHERE id=?",
                    (word_pinyin, existing["id"])
                )
            total += 1
    db.commit()
    return {"success": True, "total": total, "lessons": len(lessons)}


def batch_import_write_char(student_id: int, pairs: list, semester: str) -> dict:
    """批量导入单字填空/组词练习结果

    Args:
        pairs: [{"char":"局","pinyin":"jú","hint":"面","word":"局面"}, ...]
        semester: "3下"
    Returns:
        {"success": True, "total": N}
    """
    total = 0
    for p in pairs:
        char = p.get("char", "")
        pinyin = p.get("pinyin", "")
        word = p.get("word", "")
        if not char or char == "null":
            continue
        upsert_chinese_char(
            student_id, char, pinyin,
            "write", [word] if word else [], semester,
            source="write_char",
        )
        total += 1
    return {"success": True, "total": total}


def batch_import_word_comp(student_id: int, entries: list, semester: str) -> dict:
    """批量导入组词表格结果

    Args:
        entries: [{"char":"将","pinyin":"jiāng","word":"将要"}, ...]
        semester: "3下"
    Returns:
        {"success": True, "total": N}
    """
    total = 0
    for e in entries:
        char = e.get("char", "")
        pinyin = e.get("pinyin", "")
        word = e.get("word", "")
        if not char or char == "null":
            continue
        upsert_chinese_char(
            student_id, char, pinyin,
            "write", [word] if word else [], semester,
            source="word_comp",
        )
        total += 1
    return {"success": True, "total": total}


# ── 以下为旧函数的保持兼容 ──


def add_chinese_char(student_id, char, pinyin, meaning, recognition_type='write'):
    """旧接口：不带学期（默认用空字符串）"""
    return upsert_chinese_char(
        student_id, char, pinyin or "",
        recognition_type, [meaning] if meaning else [],
        "", "manual"
    )


def add_english_word(student_id, word, meaning, phonetic=None, example=None):
    """添加英语单词（不变）"""
    db = get_db()
    existing = db.execute(
        "SELECT * FROM english_words WHERE student_id=? AND word=?",
        (student_id, word)
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE english_words SET meaning=COALESCE(?,meaning), "
            "phonetic=COALESCE(?,phonetic), example=COALESCE(?,example) "
            "WHERE id=?",
            (meaning, phonetic, example, existing['id'])
        )
        db.commit()
        row = db.execute("SELECT * FROM english_words WHERE id=?", (existing['id'],)).fetchone()
        return dict_from_row(row)

    db.execute(
        "INSERT INTO english_words (student_id, word, meaning, phonetic, example) "
        "VALUES (?,?,?,?,?)",
        (student_id, word, meaning, phonetic, example)
    )
    db.commit()
    row = db.execute(
        "SELECT * FROM english_words WHERE id=last_insert_rowid()"
    ).fetchone()
    return dict_from_row(row)


def get_chinese_chars(student_id, rtype='write', semester=None):
    """获取中文字词，支持按学期筛选"""
    db = get_db()
    if semester:
        rows = db.execute(
            "SELECT * FROM chinese_chars WHERE student_id=? AND recognition_type=? AND semester=? "
            "ORDER BY semester, char",
            (student_id, rtype, semester)
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM chinese_chars WHERE student_id=? AND recognition_type=? "
            "ORDER BY created_at DESC",
            (student_id, rtype)
        ).fetchall()
    return dicts_from_rows(rows)


def get_semesters(student_id):
    """获取学生已有的学期列表"""
    db = get_db()
    rows = db.execute(
        "SELECT DISTINCT semester FROM chinese_chars WHERE student_id=? AND semester!='' "
        "ORDER BY semester",
        (student_id,)
    ).fetchall()
    return [r["semester"] for r in rows]


def get_english_words(student_id, limit=None):
    """获取学生的英语词汇列表"""
    db = get_db()
    sql = "SELECT * FROM english_words WHERE student_id=? ORDER BY created_at DESC"
    params = [student_id]
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    rows = db.execute(sql, params).fetchall()
    return dicts_from_rows(rows)


def search_vocab(student_id, subject, keyword):
    """搜索词汇"""
    if not keyword:
        return []
    db = get_db()
    results = []
    keyword_lower = keyword.lower()

    if subject == 'english':
        rows = db.execute(
            "SELECT * FROM english_words WHERE student_id=?",
            (student_id,)
        ).fetchall()
        for w in dicts_from_rows(rows):
            if (keyword_lower in w['word'].lower() or
                    (w.get('meaning') and keyword_lower in w['meaning'].lower())):
                w['type'] = 'english'
                results.append(w)
    elif subject == 'chinese':
        rows = db.execute(
            "SELECT * FROM chinese_chars WHERE student_id=?",
            (student_id,)
        ).fetchall()
        for c in dicts_from_rows(rows):
            if (keyword in c['char'] or
                    (c.get('pinyin') and keyword_lower in c['pinyin'].lower()) or
                    (c.get('meaning') and keyword in c['meaning'])):
                c['type'] = 'chinese'
                results.append(c)
    return results


def batch_import(subject, student_id, items):
    """旧接口批量导入（兼容）"""
    success = 0
    fail = 0
    for item in items:
        try:
            if subject == 'english':
                add_english_word(
                    student_id=student_id,
                    word=item['word'],
                    meaning=item.get('meaning', ''),
                    phonetic=item.get('phonetic'),
                    example=item.get('example'),
                )
            elif subject == 'chinese':
                add_chinese_char(
                    student_id=student_id,
                    char=item['char'],
                    pinyin=item.get('pinyin', ''),
                    meaning=item.get('meaning', ''),
                    recognition_type=item.get('recognition_type', 'write'),
                )
            else:
                fail += 1
                continue
            success += 1
        except (KeyError, Exception):
            fail += 1
    return (success, fail)


# ── 会写词语+课文全文（新模式H：cn_highlight_words）──


def batch_import_highlight_words(student_id: int, words: list, semester: str,
                                  lesson_title: str = "", lesson_number: int = None) -> dict:
    """批量导入课文高亮词语到 chinese_words 表

    Args:
        words: 高亮词语列表，如 ["水墨画","溪边","垂柳"]
        lesson_title: 课文标题（有则填）
        lesson_number: 课号（有则填）
    Returns:
        {"success": True, "total": N}
    """
    db = get_db()
    total = 0
    semester_norm = normalize_semester(semester)
    for word_text in words:
        word_text = word_text.strip()
        if not word_text:
            continue
        existing = db.execute(
            "SELECT id FROM chinese_words WHERE student_id=? AND semester=? AND word=?",
            (student_id, semester_norm, word_text)
        ).fetchone()
        if not existing:
            db.execute(
                "INSERT INTO chinese_words (student_id, word, lesson, semester) "
                "VALUES (?,?,?,?)",
                (student_id, word_text, lesson_number, semester_norm)
            )
            total += 1
    db.commit()
    return {"success": True, "total": total}


def save_lesson_text(student_id: int, semester: str, source_text: str,
                     lesson_title: str = "", lesson_number: int = None,
                     page_number: int = None) -> dict:
    """存储课文全文到 lesson_texts 表

    以 (student_id, semester, lesson_number) 去重，后入覆盖。
    """
    if not source_text or not source_text.strip():
        return {"success": False, "total": 0}

    from db import get_db
    db = get_db()
    semester_norm = normalize_semester(semester)

    existing = db.execute(
        "SELECT id FROM lesson_texts WHERE student_id=? AND semester=? AND lesson_number=?",
        (student_id, semester_norm, lesson_number)
    ).fetchone()

    if existing:
        db.execute(
            "UPDATE lesson_texts SET source_text=?, lesson_title=?, page_number=? WHERE id=?",
            (source_text.strip(), lesson_title, page_number, existing["id"])
        )
    else:
        db.execute(
            "INSERT INTO lesson_texts (student_id, semester, lesson_number, lesson_title, page_number, source_text) "
            "VALUES (?,?,?,?,?,?)",
            (student_id, semester_norm, lesson_number, lesson_title, page_number, source_text.strip())
        )
    db.commit()
    return {"success": True}


def get_lesson_by_page(student_id: int, semester: str, page_number: int) -> dict:
    """根据页码查询课文标题和课号

    Args:
        page_number: 页码
    Returns:
        {"lesson_title": "童年的水墨画", "lesson_number": 18} 或 {"lesson_title": None, "lesson_number": None}
    """
    from db import get_db, dict_from_row
    db = get_db()
    row = db.execute(
        "SELECT lesson_number, lesson_title FROM page_lesson_map "
        "WHERE student_id=? AND semester=? AND page_start<=? AND page_end>=?",
        (student_id, normalize_semester(semester), page_number, page_number)
    ).fetchone()
    if row:
        return dict_from_row(row)
    return {"lesson_number": None, "lesson_title": None}


def add_page_lesson_mapping(student_id: int, semester: str,
                            page_start: int, page_end: int,
                            lesson_number: int, lesson_title: str = "") -> dict:
    """添加/更新页码→课文映射"""
    from db import get_db
    db = get_db()
    db.execute(
        "INSERT OR REPLACE INTO page_lesson_map "
        "(student_id, semester, page_start, page_end, lesson_number, lesson_title) "
        "VALUES (?,?,?,?,?,?)",
        (student_id, normalize_semester(semester), page_start, page_end, lesson_number, lesson_title)
    )
    db.commit()
    return {"success": True}
