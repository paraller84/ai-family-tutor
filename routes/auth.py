"""AI家庭教师 — 认证与入口路由（原生sqlite3）"""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from db import get_db, dict_from_row, dicts_from_rows
from services.auth_service import verify_pin, get_student_by_pin

auth_bp = Blueprint('auth', __name__, url_prefix='')


@auth_bp.route('/', methods=['GET', 'POST'])
def entry():
    """系统入口：学生选人/家长入口"""
    if request.method == 'POST':
        action = request.form.get('action', '')

        if action == 'parent':
            # 跳转到家长登录页
            return redirect(url_for('auth.parent_login'))
        elif action == 'student':
            # 学生选择：跳转到学生主页需要先确认身份
            student_id = request.form.get('student_id', type=int)
            student_pin = request.form.get('pin', '')

            if student_id:
                db = get_db()
                row = db.execute(
                    "SELECT * FROM students WHERE id=? AND is_active=1",
                    (student_id,)
                ).fetchone()
                student = dict_from_row(row)
                if student:
                    if student['pin'] == student_pin:
                        session['student_id'] = student['id']
                        session['student_name'] = student['name']
                        session.pop('parent_logged_in', None)
                        return redirect(url_for('student.home'))
                    else:
                        flash('PIN码错误，请重试', 'error')
                else:
                    flash('该学生不存在或已停用', 'error')

    # GET: 显示入口页面，列出所有活跃学生
    db = get_db()
    rows = db.execute(
        "SELECT * FROM students WHERE is_active=1 ORDER BY id"
    ).fetchall()
    students = dicts_from_rows(rows)
    return render_template('student/entry.html',
                           students=students,
                           parent_logged_in=session.get('parent_logged_in'))


@auth_bp.route('/parent/login', methods=['GET', 'POST'])
def parent_login():
    """家长PIN验证"""
    if request.method == 'POST':
        pin = request.form.get('pin', '')
        if verify_pin(pin):
            session['parent_logged_in'] = True
            session.pop('student_id', None)
            session.pop('student_name', None)
            return redirect(url_for('parent.dashboard'))
        else:
            flash('PIN码错误，请重试', 'error')

    return render_template('parent/pin_verify.html')


@auth_bp.route('/parent/logout', methods=['POST'])
def parent_logout():
    """家长退出"""
    session.pop('parent_logged_in', None)
    session.pop('student_id', None)
    session.pop('student_name', None)
    return redirect(url_for('auth.entry'))


@auth_bp.route('/student/select', methods=['POST'])
def student_select():
    """学生选择（从家长端为学生选择账号后跳转）"""
    student_id = request.form.get('student_id', type=int)
    if student_id:
        db = get_db()
        row = db.execute(
            "SELECT * FROM students WHERE id=? AND is_active=1",
            (student_id,)
        ).fetchone()
        student = dict_from_row(row)
        if student:
            session['student_id'] = student['id']
            session['student_name'] = student['name']
            session.pop('parent_logged_in', None)
            return redirect(url_for('student.home'))

    flash('请选择一个学生', 'error')
    return redirect(url_for('auth.entry'))


@auth_bp.route('/student/logout')
def student_logout():
    """学生退出"""
    session.pop('student_id', None)
    session.pop('student_name', None)
    return redirect(url_for('auth.entry'))
