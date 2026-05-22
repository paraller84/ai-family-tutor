"""AI家庭教师 — Flask应用入口"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, make_response, redirect, url_for, session
from config import Config
from db import init_db, init_app as init_db_app


def create_app(config_class=Config, instance_path=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)
    if instance_path:
        app.instance_path = instance_path
    os.makedirs(app.instance_path, exist_ok=True)

    # 初始化数据库
    init_db_app(app)
    with app.app_context():
        init_db()
        from db import get_db
        db = get_db()
        # 创建默认家庭
        row = db.execute("SELECT id FROM families LIMIT 1").fetchone()
        if not row:
            from werkzeug.security import generate_password_hash
            db.execute("INSERT INTO families (pin_hash) VALUES (?)",
                       (generate_password_hash('123456'),))
            db.commit()

    # 注册蓝图
    from routes.auth import auth_bp
    from routes.student import student_bp
    from routes.parent import parent_bp
    from routes.parent_chinese import chinese_bp
    from routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(parent_bp)
    app.register_blueprint(chinese_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    @app.route('/', methods=['GET', 'POST'])
    def index():
        if request.method == 'POST':
            # 将 POST 请求转发到 auth.entry
            from routes.auth import auth_bp
            return auth_bp.view_functions['auth.entry']()
        return redirect(url_for('auth.entry'))

    @app.context_processor
    def inject_globals():
        ctx = {}
        student_id = session.get('student_id')
        if student_id:
            from db import get_db
            db = get_db()
            row = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
            if row:
                ctx['current_student'] = dict(row)
        ctx['is_parent'] = session.get('parent_logged_in', False)
        return ctx

    @app.after_request
    def add_no_cache(response):
        """禁止浏览器缓存HTML页面"""
        if response.content_type and 'text/html' in response.content_type:
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, private'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
        return response

    return app


if __name__ == '__main__':
    app = create_app()
    port = int(os.environ.get('PORT', 5003))
    app.run(host='0.0.0.0', port=port, debug=True)
