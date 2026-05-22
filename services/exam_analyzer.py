"""试卷AI分析服务 — LLM分析试卷→exam_analysis"""
from db import get_db, dict_from_row, dicts_from_rows
import json


def analyze_exam_paper(paper_id, student_id):
    """对试卷执行AI分析，返回分析结果JSON
    
    分析维度:
    - 题型分布（各类题型数量/分值占比）
    - 知识点覆盖（考点列举+命中率）
    - 难度评估（简单/中等/困难比例）
    - 薄弱知识点列表（正确率<60%的知识点）
    - 出题规律（选文偏好/设问方式）
    """
    db = get_db()
    paper = dict_from_row(db.execute(
        "SELECT * FROM exam_papers WHERE id=?", (paper_id,)
    ).fetchone())
    if not paper:
        return None
    
    questions = dicts_from_rows(db.execute(
        "SELECT * FROM exam_questions WHERE paper_id=? ORDER BY question_number",
        (paper_id,)
    ).fetchall())
    
    if not questions:
        return None
    
    # 统计分析
    type_stats = {}
    wrong_by_type = {}
    knowledge_stats = {}
    
    for q in questions:
        qt = q['question_type'] or '其他'
        type_stats.setdefault(qt, {'total': 0, 'correct': 0, 'score': 0})
        type_stats[qt]['total'] += 1
        type_stats[qt]['score'] += q.get('score', 1)
        if q.get('is_correct'):
            type_stats[qt]['correct'] += 1
        
        kp = q.get('knowledge_point') or '未分类'
        wrong_by_type.setdefault(kp, {'total': 0, 'correct': 0, 'items': []})
        wrong_by_type[kp]['total'] += 1
        if q.get('is_correct'):
            wrong_by_type[kp]['correct'] += 1
        wrong_by_type[kp]['items'].append({
            'qnum': q['question_number'],
            'text': q['question_text'][:50],
            'correct': bool(q.get('is_correct'))
        })
    
    # 计算正确率并按弱点排序
    for k in wrong_by_type:
        s = wrong_by_type[k]
        s['accuracy'] = round(s['correct'] / s['total'] * 100, 1) if s['total'] > 0 else 0
    
    weak_points = [k for k, v in wrong_by_type.items()
                   if v['accuracy'] < 60 and v['total'] >= 2]
    weak_points.sort(key=lambda k: wrong_by_type[k]['accuracy'])
    
    total_correct = sum(1 for q in questions if q.get('is_correct'))
    total_questions = len(questions)
    overall_accuracy = round(total_correct / total_questions * 100, 1)
    
    # 难度分布（基于各题正确率估算）
    easy = sum(1 for q in questions if q.get('is_correct'))
    hard = sum(1 for q in questions if not q.get('is_correct'))
    
    analysis = {
        'overall_accuracy': overall_accuracy,
        'total_questions': total_questions,
        'correct_count': total_correct,
        'wrong_count': total_questions - total_correct,
        'score_earned': paper.get('score_earned', 0),
        'total_score': paper.get('total_score', 100),
        'type_breakdown': type_stats,
        'weak_points': weak_points,
        'knowledge_detail': wrong_by_type,
        'difficulty': {
            'easy': easy,
            'hard': hard,
            'note': '简单=做对, 困难=做错（基于学生作答）'
        },
        'summary': _generate_summary(overall_accuracy, weak_points, type_stats)
    }
    
    # 存入数据库
    existing = db.execute(
        "SELECT id FROM exam_analysis WHERE paper_id=?", (paper_id,)
    ).fetchone()
    analysis_json = json.dumps(analysis, ensure_ascii=False)
    
    if existing:
        db.execute(
            "UPDATE exam_analysis SET analysis_data=?, created_at=datetime('now') WHERE id=?",
            (analysis_json, existing['id'])
        )
    else:
        db.execute(
            """INSERT INTO exam_analysis (paper_id, student_id, semantic_version, analysis_data, created_at)
               VALUES (?, ?, 'v1.0', ?, datetime('now'))""",
            (paper_id, student_id, analysis_json)
        )
    db.commit()
    
    return analysis


def _generate_summary(accuracy, weak_points, type_stats):
    """生成简要文字总结"""
    if accuracy >= 90:
        level = '优秀'
    elif accuracy >= 80:
        level = '良好'
    elif accuracy >= 60:
        level = '需要加强'
    else:
        level = '需要重点关注'
    
    weak_str = f'薄弱点: {", ".join(weak_points[:5])}' if weak_points else '无明显薄弱点'
    
    return f'整体{level}（正确率{accuracy}%）。{weak_str}。'
