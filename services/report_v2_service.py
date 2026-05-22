"""AI家庭教师 — 报告生成服务（含Agent分析触发）"""
import json
from db import get_db, dict_from_row, dicts_from_rows
from datetime import datetime


def get_recent_schedule_history(student_id, limit=10):
    """获取最近完成的练习计划历史"""
    db = get_db()
    rows = dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject, pl.question_count
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.student_id = ? AND ps.status = 'completed'
        ORDER BY ps.completed_at DESC
        LIMIT ?
    """, (student_id, limit)).fetchall())
    return rows


def get_home_recent_schedules(student_id, limit=5):
    """首页历史列表（含未完成）"""
    db = get_db()
    rows = dicts_from_rows(db.execute("""
        SELECT ps.*, pl.title, pl.practice_type, pl.subject, pl.question_count
        FROM practice_schedule ps
        JOIN practice_library pl ON ps.library_id = pl.id
        WHERE ps.student_id = ?
        ORDER BY ps.schedule_date DESC, ps.id DESC
        LIMIT ?
    """, (student_id, limit)).fetchall())
    for r in rows:
        r['is_makeup'] = False
        if r.get('schedule_date'):
            d = r['schedule_date']
            today = datetime.now().strftime('%Y-%m-%d')
            if d < today and r.get('status') != 'completed':
                r['is_makeup'] = True
    return rows


def generate_agent_analysis(schedule_id, student_id):
    """生成Agent分析并保存到 schedule.agent_analysis（暂为统计摘要，Phase4升级为DeepSeek）"""
    from services.library_service import get_schedule_detail
    db = get_db()
    schedule = get_schedule_detail(schedule_id)
    if not schedule:
        return None

    records = dicts_from_rows(db.execute(
        "SELECT * FROM practice_records WHERE schedule_id=? AND student_id=? ORDER BY id",
        (schedule_id, student_id)
    ).fetchall())

    total = len(records)
    correct = sum(1 for r in records if r['is_correct'])
    wrong = [r for r in records if not r['is_correct']]
    accuracy = round(correct / total * 100, 1) if total > 0 else 0

    # 统计各题型正确率
    type_stats = {}
    for r in records:
        qt = r.get('question_type', 'unknown')
        if qt not in type_stats:
            type_stats[qt] = {'total': 0, 'correct': 0}
        type_stats[qt]['total'] += 1
        if r['is_correct']:
            type_stats[qt]['correct'] += 1
    for qt, st in type_stats.items():
        st['accuracy'] = round(st['correct'] / st['total'] * 100, 1) if st['total'] > 0 else 0

    # 分析评价
    if accuracy >= 90:
        evaluation = '优秀！掌握很牢固，继续保持。'
        diff_suggestion = '保持当前难度'
        diff_change = 0
    elif accuracy >= 70:
        evaluation = '良好，大部分掌握，但有几个薄弱点需要巩固。'
        diff_suggestion = '可尝试适当提升难度'
        diff_change = 1
    elif accuracy >= 50:
        evaluation = '需要加强，建议重点复习错题，巩固基础知识。'
        diff_suggestion = '保持或适当降低难度'
        diff_change = 0
    else:
        evaluation = '基础较薄弱，建议降低难度，重新复习单元内容。'
        diff_suggestion = '建议降低难度'
        diff_change = -1

    # 薄弱知识点
    weak_points = []
    if wrong:
        weak_chars = [w.get('question_text', '')[:20] for w in wrong]
        weak_points = weak_chars[:5]

    analysis = {
        'accuracy': accuracy,
        'total': total,
        'correct': correct,
        'wrong_count': len(wrong),
        'evaluation': evaluation,
        'diff_suggestion': diff_suggestion,
        'diff_change': diff_change,
        'weak_points': weak_points,
        'type_stats': type_stats,
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }

    db.execute(
        "UPDATE practice_schedule SET agent_analysis=? WHERE id=?",
        (json.dumps(analysis, ensure_ascii=False), schedule_id)
    )
    db.commit()

    # 更新难度偏好（自动调节）
    if diff_change != 0:
        from services.settings_service import get_student_settings, update_student_settings
        settings = get_student_settings(student_id)
        new_diff = max(1, min(5, settings['difficulty_pref'] + diff_change))
        update_student_settings(student_id, difficulty_pref=new_diff)

    return analysis


def get_schedule_analysis(schedule_id):
    """读取已保存的Agent分析"""
    db = get_db()
    row = db.execute(
        "SELECT agent_analysis FROM practice_schedule WHERE id=?",
        (schedule_id,)
    ).fetchone()
    if row and row['agent_analysis']:
        try:
            return json.loads(row['agent_analysis'])
        except (json.JSONDecodeError, TypeError):
            pass
    return None
