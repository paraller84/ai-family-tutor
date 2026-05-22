#!/usr/bin/env python3
"""AI家庭教师 — 题目数据质量校验脚本

批量校验 question_bank 中 pinyin_to_word 题目的格式，
输出汇总结果并设置退出码供 CI/CD 管道使用。

用法：
    python scripts/validate_question_data.py              # 校验全部
    python scripts/validate_question_data.py --student 1  # 指定学生
    python scripts/validate_question_data.py --json       # JSON 格式输出
"""
import sys
import os
import json
import argparse

# 确保能导入 services 模块
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from services.question_quality import (
    validate_question_bank,
    check_db_integrity,
)


def print_separator(char='=', width=60):
    """打印分隔线"""
    print(char * width)


def main():
    parser = argparse.ArgumentParser(
        description='校验 question_bank 中 pinyin_to_word 题目的格式'
    )
    parser.add_argument(
        '--student', type=int, default=None,
        help='指定学生ID（可选，不传则校验所有学生）'
    )
    parser.add_argument(
        '--json', action='store_true',
        help='以 JSON 格式输出结果'
    )
    args = parser.parse_args()

    # ── 数据库完整性检查 ──
    integrity = check_db_integrity()
    if not integrity['ok']:
        print('❌ 数据库完整性检查失败！')
        print(integrity['result'])
        sys.exit(1)

    if args.json:
        print(json.dumps(integrity, ensure_ascii=False, indent=2))

    # ── 题目格式校验 ──
    result = validate_question_bank(student_id=args.student)
    summary = result['summary']
    issues = result['issues']

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result['valid'] else 1)

    # ── 人类可读输出 ──
    print_separator()
    print('  📋 pinyin_to_word 题目质量校验报告')
    print_separator()
    print()
    print(f'  总检查: {summary["total_checked"]} 题')
    print(f'  ✅ 通过: {summary["passed"]} 题')
    print(f'  ❌ 失败: {summary["failed"]} 题')
    print()

    if not issues:
        print('  ✅ 所有 pinyin_to_word 题目通过格式校验！')
    else:
        print_separator('-')
        print('  📝 错误详情（阻断级）')
        print_separator('-')
        print()
        for issue in issues:
            print(f'  ID      : {issue["id"]}')
            print(f'  题目    : {issue["question_text"]}')
            print(f'  答案    : {issue["answer"]}')
            print(f'  音节数  : {issue["syllable_count"]}')
            print(f'  字数    : {issue["char_count"]}')
            for err in issue['errors']:
                print(f'  ❌  {err}')
            print()

    # ── 提醒事项（轻声等，非阻断） ──
    warnings_only = result.get('warnings_only', [])
    if warnings_only:
        print_separator('-')
        print('  ⓘ 提醒事项（非阻断 — 轻声合法）')
        print_separator('-')
        print()
        for item in warnings_only:
            print(f'  ID {item["id"]}: {item["question_text"]} → {item["answer"]}')
            for warn in item.get('warnings', []):
                print(f'    ⓘ  {warn}')
        print(f'\n  共 {len(warnings_only)} 题轻声提醒（标准汉语拼音，合法）\n')

    # ── 课时报告 ──
    if result.get('lesson_report'):
        print_separator('-')
        print('  📊 课时分布')
        print_separator('-')
        print()
        for lesson_num, stats in sorted(result['lesson_report'].items()):
            status = '✅' if stats['failed'] == 0 else '⚠️'
            print(
                f'  {status} 第{lesson_num}课: '
                f'{stats["total"]}题 '
                f'(通过 {stats["passed"]}, 失败 {stats["failed"]})'
            )
        print()

    print_separator()
    if result['valid']:
        print('  ✅ 全部通过！所有 pinyin_to_word 题目格式正确。')
        print_separator()
        return 0
    else:
        print(f'  ❌ 发现 {len(issues)} 个问题，请修复后重新校验。')
        print_separator()
        return 1


if __name__ == '__main__':
    sys.exit(main())
