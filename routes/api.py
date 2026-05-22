"""AI家庭教师 — JSON API 路由（原生sqlite3）"""
import json
from flask import (Blueprint, request, jsonify, session)
from db import get_db, dict_from_row, dicts_from_rows
from services.practice_engine import (get_current_question, submit_answer,
                                        get_session_report)
from services.coin_service import add_coins
from services.report_service import get_student_stats
from datetime import datetime

api_bp = Blueprint('api', __name__)


# ============================================================
# 练习相关 API
# ============================================================

@api_bp.route('/practice/submit', methods=['POST'])
def practice_submit():
    """提交答案"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    data = request.get_json() or {}
    session_id = data.get('session_id')
    question_index = data.get('index', 0)
    user_answer = data.get('answer', '')

    if not session_id:
        return jsonify({'error': '缺少会话ID'}), 400

    result = submit_answer(session_id, question_index, user_answer)
    return jsonify(result)


@api_bp.route('/practice/current', methods=['GET'])
def practice_current():
    """获取当前题目"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    session_id = request.args.get('session_id', type=int)
    index = request.args.get('index', 0, type=int)

    if not session_id:
        return jsonify({'error': '缺少会话ID'}), 400

    q_data = get_current_question(session_id, index)
    if q_data is None:
        return jsonify({'error': '题目不存在', 'done': True}), 404

    return jsonify(q_data)


# ============================================================
# 学生统计 API
# ============================================================

@api_bp.route('/student/stats')
def student_stats():
    """获取学生统计信息"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    stats = get_student_stats(student_id)
    return jsonify(stats)


# ============================================================
# 搜索 API
# ============================================================

@api_bp.route('/search')
def search():
    """搜索字词库"""
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    q = request.args.get('q', '').strip()
    lang = request.args.get('lang', 'en')  # en 或 cn

    if not q or len(q) < 1:
        return jsonify({'results': []})

    db = get_db()

    if lang == 'en':
        results = dicts_from_rows(db.execute(
            "SELECT * FROM english_words WHERE student_id=? "
            "AND (word LIKE ? OR meaning LIKE ?) LIMIT 20",
            (student_id, f'%{q}%', f'%{q}%')
        ).fetchall())

        return jsonify({'results': results})

    elif lang == 'cn':
        results = dicts_from_rows(db.execute(
            "SELECT * FROM chinese_chars WHERE student_id=? "
            "AND (char LIKE ? OR pinyin LIKE ? OR meaning LIKE ?) LIMIT 20",
            (student_id, f'%{q}%', f'%{q}%', f'%{q}%')
        ).fetchall())

        return jsonify({'results': results})

    return jsonify({'results': []})


# ============================================================
# 手写识别 API
# ============================================================

@api_bp.route('/handwriting/recognize', methods=['POST'])
def handwriting_recognize():
    """手写汉字识别 — Canvas base64 → 本地qwen3.5-256k / 云端Qwen-VL-OCR"""
    data = request.get_json() or {}
    image_base64 = data.get('image', '')
    if not image_base64:
        return jsonify({'error': '缺少图片数据', 'text': ''}), 400

    # 处理 base64 格式：Ollama 要裸数据，云端要 data: URI
    raw_b64 = image_base64
    data_uri = image_base64
    if raw_b64.startswith('data:'):
        # 去掉 data:...;base64, 前缀得到裸数据
        raw_b64 = raw_b64.split(',', 1)[-1]
    else:
        # 加上前缀得到 data URI
        data_uri = f'data:image/png;base64,{raw_b64}'

    recognized = ''
    source = ''
    import requests as http_req

    # 1. 云端 Qwen-VL-OCR (阿里云百炼，高精度)
    try:
        import os
        api_key = os.environ.get('DASHSCOPE_API_KEY', '')
        if api_key:
            resp = http_req.post(
                'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json={
                    'model': 'qwen-vl-ocr',
                    'messages': [{
                        'role': 'user',
                        'content': [
                            {'type': 'image_url', 'image_url': {'url': data_uri}},
                            {'type': 'text', 'text': '图中田字格内手写的是什么汉字？判断该字是否书写位置正确（笔画大致在田字格中央，不过于偏左偏右偏上偏下，大小不过分偏小）。只返回JSON格式：{"char":"识别的汉字","position_ok":true/false}'},
                        ],
                    }],
                },
                timeout=10
            )
            if resp.status_code == 200:
                content = resp.json()['choices'][0]['message']['content'].strip()
                # 尝试解析 JSON
                import json as json_mod
                import re
                try:
                    parsed = json_mod.loads(content)
                    recognized = parsed.get('char', '')
                    position_ok = parsed.get('position_ok', True)
                except (json_mod.JSONDecodeError, TypeError):
                    # JSON 解析失败时，用正则提取 char 字段（应对模型输出 ture/fasle 等笔误）
                    m = re.search(r'["\']char["\']\s*:\s*["\']([^"\']+)["\']', content)
                    if m:
                        recognized = m.group(1)
                    else:
                        recognized = content
                    # 同样尝试解析 position_ok
                    m2 = re.search(r'["\']position_ok["\']\s*:\s*(true|false|ture|fasle|True|False)', content, re.IGNORECASE)
                    position_ok = m2.group(1).lower() in ('true', 'ture') if m2 else True
                source = 'cloud'
    except Exception as e:
        print(f'[handwriting] 云端识别失败: {e}')

    # 2. 本地 qwen3-vl:8b 降级
    position_ok = True  # 默认良好
    if not recognized:
        try:
            resp = http_req.post(
                'http://localhost:11434/api/chat',
                json={
                    'model': 'qwen3-vl:8b',
                    'messages': [{
                        'role': 'user',
                        'content': '田字格内写的是什么字？评估位置是否居中（笔画在格子中央、大小合适）。只输出JSON：{"char":"汉字","position_ok":true/false}',
                        'images': [raw_b64],
                    }],
                    'stream': False,
                    'options': {'temperature': 0.1}
                },
                timeout=15
            )
            if resp.status_code == 200:
                content = resp.json()['message']['content'].strip()
                import json as json_mod
                import re
                try:
                    parsed = json_mod.loads(content)
                    recognized = parsed.get('char', '')
                    position_ok = parsed.get('position_ok', True)
                except (json_mod.JSONDecodeError, TypeError):
                    m = re.search(r'["\']char["\']\s*:\s*["\']([^"\']+)["\']', content)
                    if m:
                        recognized = m.group(1)
                    else:
                        recognized = content
                    m2 = re.search(r'["\']position_ok["\']\s*:\s*(true|false|ture|fasle|True|False)', content, re.IGNORECASE)
                    position_ok = m2.group(1).lower() in ('true', 'ture') if m2 else True
                source = 'local'
        except Exception as e:
            print(f'[handwriting] 本地识别失败: {e}')

    return jsonify({'text': recognized, 'source': source, 'position_ok': position_ok})


# ============================================================
# 错题本 API
# ============================================================

@api_bp.route('/wrong-questions/<int:wq_id>/master', methods=['POST'])
def wrong_question_master(wq_id):
    # 将指定错题标记为已掌握
    student_id = session.get('student_id')
    if not student_id:
        return jsonify({'error': '未登录'}), 401

    db = get_db()
    # 先检查该错题是否存在且属于当前学生
    row = db.execute(
        "SELECT id FROM wrong_questions WHERE id=? AND student_id=?", (wq_id, student_id)
    ).fetchone()
    if row is None:
        return jsonify({'error': '错题不存在或无权限'}), 404

    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    db.execute(
        "UPDATE wrong_questions SET mastered=1, mastered_at=? WHERE id=?", (now_str, wq_id)
    )
    db.commit()
    return jsonify({'success': True, 'message': '已标记为掌握'})
