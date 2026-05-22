"""AI家庭教师 — 题目质量门禁服务

提供题目格式校验、数据一致性检查、数据库完整性验证等功能，
用于在生成/导入题目后自动验证数据质量。
"""
import re
import sys
import json
import sqlite3
import os
from typing import Optional, Union


# ── 拼音校验正则 ──────────────────────────────────────────────
# 合法拼音字符：a-z、带声调元音、umlaut元音 (ü/ǖ/ǘ/ǚ/ǜ)、冒号、空格
VALID_PINYIN_RE = re.compile(
    r'^[a-zA-ZāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜüÜĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙɅː: ]+$'
)

# 需要声调检查的元音（单字符表示）
TONED_VOWELS = set('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ')


def _extract_pinyin_from_text(question_text: str) -> str:
    """从题目文本中提取拼音部分。

    如果文本包含中文冒号（：），取冒号后面的部分作为拼音；
    否则将整个文本作为拼音处理。
    """
    if '：' in question_text:
        return question_text.split('：', 1)[1].strip()
    return question_text.strip()


def validate_pinyin_format(question_text: str, answer: str):
    """校验拼音→词语题目的格式正确性。

    检查项目：
    1. 拼音音节数是否与答案字数匹配（空格分隔的音节数 == len(answer)）— HARD GATE
    2. 拼音部分只包含合法的拼音字符（字母、声调、ü系列、空格、冒号）— HARD GATE
    3. 拼音部分不应包含中文字符 — HARD GATE
    4. 每个音节是否包含声调标记 — WARNING（轻声合法，仅作提醒，不阻断）

    注：汉语拼音中轻声（neutral tone）音节如 zi/ba/li/tao/fu/de/le/zhe/guo/ma/ne
    是合法的，不标声调。缺失声调标记仅作为提醒而非错误。

    Args:
        question_text: 题目文本，如 "看拼音写词语：hú lú"
        answer: 正确答案，如 "葫芦"

    Returns:
        (is_valid: bool, errors: list[str], warnings: list[str]) 三元组
        is_valid: True 仅当所有 HARD GATE 检查通过
        errors: 硬错误列表（必须修复）
        warnings: 软提醒列表（轻声提示等，不阻断）
    """
    errors: list[str] = []
    warnings: list[str] = []
    pinyin_part = _extract_pinyin_from_text(question_text)

    # ── 检查拼音部分不含中文字符 (HARD GATE) ──
    if re.search(r'[\u4e00-\u9fff]', pinyin_part):
        errors.append(f"拼音部分包含中文字符: '{pinyin_part}'")

    # ── 检查拼音部分格式合法性 (HARD GATE) ──
    if not VALID_PINYIN_RE.match(pinyin_part):
        # 找出非法字符
        illegal_chars = set()
        for ch in pinyin_part:
            if not VALID_PINYIN_RE.match(ch):
                illegal_chars.add(ch)
        errors.append(
            f"拼音部分包含非法字符: {''.join(sorted(illegal_chars))}"
        )

    # ── 音节数与字数匹配检查 (HARD GATE) ──
    syllables = [s for s in pinyin_part.split() if s]
    char_count = len(answer)

    if not syllables:
        errors.append("拼音部分为空或没有有效音节")
    elif len(syllables) != char_count:
        errors.append(
            f"音节数({len(syllables)})与答案字数({char_count})不匹配: "
            f"音节={syllables}, 答案='{answer}'"
        )

    # ── 声调检查 (WARNING — 轻声合法) ──
    for i, syl in enumerate(syllables):
        if not any(ch in TONED_VOWELS for ch in syl):
            warnings.append(
                f"第{i+1}个音节 '{syl}' 缺少声调标记（轻声合法，仅提醒）"
            )

    return len(errors) == 0, errors, warnings


def check_data_contract(
    question_type: str,
    question_text: str,
    answer: str,
    choices: Optional[Union[str, list]] = None,
):
    """检查题目数据契约，按题型执行特定校验规则。

    各题型规则:
      - pinyin_to_word: 拼音音节数与答案字数匹配
      - write_char:      答案应为单字
      - choose_pinyin:   选项数组必须存在且包含正确答案
      - sentence_form:   答案至少2个字符（一句话）
      - fill_blank:      答案不应为空
      - reading_comp:    题目文本应超过50个字符

    Args:
        question_type: 题目类型标识
        question_text: 题目文本
        answer: 正确答案
        choices: 选项（字符串或列表，JSON字符串或None）

    Returns:
        dict: {
            "valid": bool,
            "type": str,
            "checks": {check_name: {"passed": bool, "detail": str}}
        }
    """
    checks = {}

    if question_type == 'pinyin_to_word':
        valid, errors, warnings = validate_pinyin_format(question_text, answer)
        detail_parts = []
        if not valid and errors:
            detail_parts.append(f'格式错误: {"; ".join(errors)}')
        if warnings:
            detail_parts.append(f'提醒: {"; ".join(warnings)}')
        checks['syllable_count_matches'] = {
            'passed': valid,
            'detail': '通过' if (valid and not warnings) else '; '.join(detail_parts),
        }

    elif question_type == 'write_char':
        checks['single_char_answer'] = {
            'passed': len(answer) == 1,
            'detail': (
                f'答案长度为{len(answer)}，应为1个字符'
                if len(answer) != 1
                else '通过'
            ),
        }

    elif question_type == 'choose_pinyin':
        choices_list = _normalize_choices(choices)
        has_choices = choices_list is not None and len(choices_list) > 0
        checks['choices_exist'] = {
            'passed': has_choices,
            'detail': (
                '选项存在' if has_choices else '缺少选项或选项为空'
            ),
        }
        if has_choices:
            checks['answer_in_choices'] = {
                'passed': answer in choices_list,
                'detail': (
                    f"正确答案 '{answer}' 在选项中"
                    if answer in choices_list
                    else f"正确答案 '{answer}' 不在选项中: {choices_list}"
                ),
            }

    elif question_type == 'sentence_form':
        checks['sentence_length'] = {
            'passed': len(answer) >= 2,
            'detail': (
                f'答案长度为{len(answer)}，至少需要2个字符'
                if len(answer) < 2
                else '通过'
            ),
        }

    elif question_type == 'fill_blank':
        checks['answer_not_empty'] = {
            'passed': bool(answer and answer.strip()),
            'detail': '答案不应为空' if not (answer and answer.strip()) else '通过',
        }

    elif question_type == 'reading_comp':
        checks['text_length'] = {
            'passed': len(question_text) > 50,
            'detail': (
                f'题目文本长度为{len(question_text)}，应在50字符以上'
                if len(question_text) <= 50
                else '通过'
            ),
        }

    else:
        checks['unknown_type'] = {
            'passed': False,
            'detail': f"未知题型 '{question_type}'，无契约校验规则",
        }

    all_passed = all(c['passed'] for c in checks.values())
    return {
        'valid': all_passed,
        'type': question_type,
        'checks': checks,
    }


def _normalize_choices(
    choices: Optional[Union[str, list]],
) -> Optional[list]:
    """规范化选项字段为列表"""
    if choices is None:
        return None
    if isinstance(choices, list):
        return choices
    if isinstance(choices, str):
        try:
            parsed = json.loads(choices)
            return parsed if isinstance(parsed, list) else [parsed]
        except (json.JSONDecodeError, TypeError):
            # 尝试按行或逗号分割
            for sep in ['\n', '，', ',', ';']:
                if sep in choices:
                    return [c.strip() for c in choices.split(sep) if c.strip()]
            return [choices]
    return None


def _get_raw_connection(db=None):
    """获取原生的 sqlite3.Connection 对象。

    支持三种模式：
    1. 直接传入 sqlite3.Connection 对象
    2. 从 Flask 应用上下文获取（使用 db.get_db()）
    3. 直接连接 instance/tutor.db

    Args:
        db: 可选的数据库连接对象

    Returns:
        sqlite3.Connection
    """
    if db is not None:
        return db

    # 尝试从 Flask 上下文获取
    try:
        from db import get_db as _flask_get_db
        return _flask_get_db()
    except Exception:
        pass

    # 直接连接
    db_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'instance',
        'tutor.db',
    )
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _dict_from_row(row) -> Optional[dict]:
    """安全地将 sqlite3.Row 转为 dict"""
    if row is None:
        return None
    return dict(row)


def _dicts_from_rows(rows) -> list[dict]:
    """将 sqlite3.Row 列表转为 dict 列表"""
    return [dict(r) for r in rows]


def validate_question_bank(db=None, student_id: Optional[int] = None):
    """全面校验 question_bank 中所有 pinyin_to_word 题目的格式。

    遍历 question_bank 表中 question_type='pinyin_to_word' 的每一条记录，
    使用 validate_pinyin_format() 逐条校验，汇总结果。

    Args:
        db: 可选的数据库连接对象
        student_id: 可选的学生ID过滤

    Returns:
        dict: {
            "valid": bool,
            "summary": {"total_checked": int, "passed": int, "failed": int},
            "issues": [...],
            "lesson_report": {...}
        }
    """
    conn = _get_raw_connection(db)
    result = {
        'valid': True,
        'summary': {'total_checked': 0, 'passed': 0, 'failed': 0},
        'issues': [],
        'warnings_only': [],
        'lesson_report': {},
    }

    try:
        # 查询所有 pinyin_to_word 题目
        if student_id is not None:
            rows = conn.execute(
                """SELECT id, student_id, question_text, answer
                   FROM question_bank
                   WHERE question_type = 'pinyin_to_word'
                     AND student_id = ?
                   ORDER BY id""",
                (student_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT id, student_id, question_text, answer
                   FROM question_bank
                   WHERE question_type = 'pinyin_to_word'
                   ORDER BY id""",
            ).fetchall()

        result['summary']['total_checked'] = len(rows)

        for row in rows:
            d = _dict_from_row(row)
            qid = d['id']
            qtext = d['question_text']
            ans = d['answer']

            valid, errors, warnings = validate_pinyin_format(qtext, ans)

            # 计算音节数
            pinyin_part = _extract_pinyin_from_text(qtext)
            syllables_list = [s for s in pinyin_part.split() if s]

            if not valid:
                result['valid'] = False
                result['summary']['failed'] += 1

                result['issues'].append({
                    'id': qid,
                    'question_text': qtext,
                    'answer': ans,
                    'syllable_count': len(syllables_list),
                    'char_count': len(ans),
                    'errors': errors,
                    'warnings': warnings,
                })
            else:
                result['summary']['passed'] += 1
                # 有提醒但无错误 → 归入 warnings_only
                if warnings:
                    result['warnings_only'].append({
                        'id': qid,
                        'question_text': qtext,
                        'answer': ans,
                        'syllable_count': len(syllables_list),
                        'char_count': len(ans),
                        'errors': [],
                        'warnings': warnings,
                    })

            # 尝试从 knowledge_point 字段提取课时信息
            # 如果 knowledge_point 中包含课时号
            lesson_num = _extract_lesson_number(d.get('knowledge_point', ''))

            if lesson_num is not None:
                lr = result['lesson_report'].setdefault(lesson_num, {
                    'total': 0,
                    'passed': 0,
                    'failed': 0,
                })
                lr['total'] += 1
                if valid:
                    lr['passed'] += 1
                else:
                    lr['failed'] += 1

    finally:
        # 只在是自己创建的连接时才关闭
        if db is None and isinstance(conn, sqlite3.Connection):
            try:
                conn.close()
            except Exception:
                pass

    return result


def _extract_lesson_number(knowledge_point: str) -> Optional[int]:
    """从 knowledge_point 中提取课时号。

    支持格式: '第1课', 'Lesson 3', '1', 'unit2_lesson5'
    """
    if not knowledge_point or not isinstance(knowledge_point, str):
        return None
    m = re.search(r'(?:第|lesson|课)[:\s]*(\d+)', knowledge_point, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m = re.search(r'lesson(\d+)', knowledge_point, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None


def check_db_integrity(db=None):
    """运行 SQLite PRAGMA integrity_check 验证数据库完整性。

    Args:
        db: 可选的数据库连接对象

    Returns:
        dict: {"ok": bool, "result": str}
    """
    conn = _get_raw_connection(db)
    try:
        cursor = conn.execute("PRAGMA integrity_check")
        result_rows = [row[0] for row in cursor.fetchall()]
        result_text = '\n'.join(result_rows)
        is_ok = result_text.strip() == 'ok'
        return {'ok': is_ok, 'result': result_text}
    finally:
        if db is None and isinstance(conn, sqlite3.Connection):
            try:
                conn.close()
            except Exception:
                pass
