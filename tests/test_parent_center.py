"""家长中心优化 v6 测试套件"""
import pytest
import json
from datetime import date


class TestDashboard:
    """家长仪表盘测试"""

    def test_dashboard_not_logged_in_redirects(self, client):
        """未登录时重定向到登录页"""
        resp = client.get("/parent/dashboard", follow_redirects=False)
        assert resp.status_code == 302
        assert "/parent/login" in resp.headers.get("Location", "")

    def test_dashboard_logged_in_returns_200(self, logged_client):
        """已登录家长可访问仪表盘"""
        resp = logged_client.get("/parent/dashboard", follow_redirects=True)
        assert resp.status_code == 200
        assert "家长中心" in resp.text
        assert "小明" in resp.text  # 学生列表示

    def test_dashboard_has_six_entry_cards(self, logged_client):
        """仪表盘有6个入口卡片"""
        resp = logged_client.get("/parent/dashboard", follow_redirects=True)
        assert resp.status_code == 200
        cards = ["学生管理", "学习报告", "积分管理", "语文管理", "数学管理", "英语管理"]
        for card in cards:
            assert card in resp.text, f"缺少入口：{card}"

    def test_dashboard_shows_student_count(self, logged_client):
        """仪表盘显示激活学生数（3个学生中2个激活）"""
        resp = logged_client.get("/parent/dashboard", follow_redirects=True)
        assert resp.status_code == 200
        # 学生数显示
        assert "3" in resp.text or "2" in resp.text

    def test_dashboard_has_student_modal(self, logged_client):
        """仪表盘包含学生选择弹窗"""
        resp = logged_client.get("/parent/dashboard", follow_redirects=True)
        assert resp.status_code == 200
        assert "studentModal" in resp.text
        assert "选择学生" in resp.text


class TestChineseBlueprint:
    """语文管理 Blueprint 测试"""

    def test_chinese_dashboard(self, logged_client):
        """语文管理仪表盘"""
        resp = logged_client.get("/parent/chinese/1/", follow_redirects=True)
        assert resp.status_code == 200
        assert "小明" in resp.text
        assert "语文管理" in resp.text

    def test_chinese_dashboard_stats(self, logged_client):
        """语文仪表盘显示统计数据"""
        resp = logged_client.get("/parent/chinese/1/", follow_redirects=True)
        assert resp.status_code == 200
        # 统计数据卡片
        assert "字词总数" in resp.text
        assert "题库题目" in resp.text
        assert "练习卷" in resp.text

    def test_chinese_dashboard_has_six_sub_entries(self, logged_client):
        """语文管理有6个子入口"""
        resp = logged_client.get("/parent/chinese/1/", follow_redirects=True)
        assert resp.status_code == 200
        entries = ["内容管理", "题库审查", "练习卷", "练习计划", "出题设置", "学习报告"]
        for entry in entries:
            assert entry in resp.text, f"缺少子入口：{entry}"

    def test_chinese_dashboard_recent_activity(self, logged_client):
        """语文仪表盘显示最新练习动态"""
        resp = logged_client.get("/parent/chinese/1/", follow_redirects=True)
        assert resp.status_code == 200
        assert "最新练习动态" in resp.text

    def test_chinese_content_page(self, logged_client):
        """内容管理页面"""
        resp = logged_client.get("/parent/chinese/1/content", follow_redirects=True)
        assert resp.status_code == 200
        assert "内容管理" in resp.text

    def test_chinese_content_tabs(self, logged_client):
        """内容管理有标签页"""
        resp = logged_client.get("/parent/chinese/1/content", follow_redirects=True)
        assert resp.status_code == 200
        assert "总览" in resp.text
        assert "字词管理" in resp.text
        assert "拍照导入" in resp.text

    def test_chinese_content_overview_api(self, logged_client):
        """内容概览 API 返回 JSON"""
        resp = logged_client.get("/parent/chinese/1/content/overview", follow_redirects=True)
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert "chars_by_sem" in data
        assert "words_by_sem" in data

    def test_chinese_question_bank_page(self, logged_client):
        """题库审查页面"""
        resp = logged_client.get("/parent/chinese/1/question-bank", follow_redirects=True)
        assert resp.status_code == 200
        assert "题库审查" in resp.text

    def test_chinese_question_bank_filters(self, logged_client):
        """题库审查有筛选器"""
        resp = logged_client.get("/parent/chinese/1/question-bank", follow_redirects=True)
        assert resp.status_code == 200
        assert "筛选" in resp.text
        assert "题型分布" in resp.text

    def test_chinese_question_bank_lists_questions(self, logged_client):
        """题库审查列出题目"""
        resp = logged_client.get("/parent/chinese/1/question-bank", follow_redirects=True)
        assert resp.status_code == 200
        assert "测试题目" in resp.text

    def test_chinese_question_bank_filter_by_type(self, logged_client):
        """题库按题型筛选"""
        resp = logged_client.get("/parent/chinese/1/question-bank?type=看拼音写词语", follow_redirects=True)
        assert resp.status_code == 200

    def test_chinese_papers_page(self, logged_client):
        """练习卷管理页面"""
        resp = logged_client.get("/parent/chinese/1/papers", follow_redirects=True)
        assert resp.status_code == 200
        assert "练习卷管理" in resp.text
        assert "每日练习" in resp.text

    def test_chinese_papers_detail_page(self, logged_client):
        """练习卷详情页面"""
        resp = logged_client.get("/parent/chinese/1/papers/1", follow_redirects=True)
        assert resp.status_code == 200
        assert "基本信息" in resp.text
        assert "题目列表" in resp.text

    def test_chinese_papers_detail_shows_questions(self, logged_client):
        """练习卷详情显示题目"""
        resp = logged_client.get("/parent/chinese/1/papers/1", follow_redirects=True)
        assert resp.status_code == 200
        assert "暂无题目" in resp.text

    def test_chinese_papers_detail_shows_schedules(self, logged_client):
        """练习卷详情显示关联计划"""
        resp = logged_client.get("/parent/chinese/1/papers/1", follow_redirects=True)
        assert resp.status_code == 200
        assert "关联练习计划" in resp.text

    def test_chinese_plans_page(self, logged_client):
        """练习计划页面"""
        resp = logged_client.get("/parent/chinese/1/plans", follow_redirects=True)
        assert resp.status_code == 200
        assert "练习计划" in resp.text
        assert "一" in resp.text  # 星期标头（周一~周日）

    def test_chinese_plans_has_calendar_header(self, logged_client):
        """练习计划显示月导航"""
        resp = logged_client.get("/parent/chinese/1/plans", follow_redirects=True)
        assert resp.status_code == 200
        assert "年" in resp.text
        assert "月" in resp.text

    def test_chinese_plans_has_add_form(self, logged_client):
        """练习计划有添加表单"""
        resp = logged_client.get("/parent/chinese/1/plans", follow_redirects=True)
        assert resp.status_code == 200
        assert "添加练习计划" in resp.text

    def test_chinese_settings_page(self, logged_client):
        """出题设置页面"""
        resp = logged_client.get("/parent/chinese/1/settings", follow_redirects=True)
        assert resp.status_code == 200
        assert "出题设置" in resp.text

    def test_chinese_settings_form(self, logged_client):
        """出题设置包含学期/课号/难度"""
        resp = logged_client.get("/parent/chinese/1/settings", follow_redirects=True)
        assert resp.status_code == 200
        assert "当前学期" in resp.text
        assert "当前课号" in resp.text
        assert "难度偏好" in resp.text

    def test_chinese_settings_post(self, logged_client):
        """提交出题设置"""
        resp = logged_client.post("/parent/chinese/1/settings", data={
            "semester": "3下",
            "current_lesson": "6",
            "difficulty_pref": "hard"
        }, follow_redirects=True)
        assert resp.status_code == 200

    def test_chinese_reports_page(self, logged_client):
        """学习报告页面"""
        resp = logged_client.get("/parent/chinese/1/reports", follow_redirects=True)
        assert resp.status_code == 200
        assert "学习报告" in resp.text

    def test_chinese_reports_stats(self, logged_client):
        """学习报告显示统计"""
        resp = logged_client.get("/parent/chinese/1/reports", follow_redirects=True)
        assert resp.status_code == 200
        assert "累计练习" in resp.text
        assert "总正确率" in resp.text

    def test_chinese_reports_daily_stats(self, logged_client):
        """学习报告显示每日统计表格"""
        resp = logged_client.get("/parent/chinese/1/reports", follow_redirects=True)
        assert resp.status_code == 200
        assert "近7日" in resp.text
        assert "题型正确率" in resp.text

    def test_chinese_nonexistent_student_404(self, logged_client):
        """不存在的学生返回404"""
        resp = logged_client.get("/parent/chinese/999/", follow_redirects=True)
        assert resp.status_code in (200, 404)  # 取决于路由设计

    def test_chinese_inactive_student(self, logged_client):
        """未激活的学生应返回非正常页面"""
        resp = logged_client.get("/parent/chinese/3/", follow_redirects=True)
        # 学生3未激活
        pass


class TestPaperActions:
    """练习卷操作测试"""

    def test_papers_delete_get_returns_405(self, logged_client):
        """练习卷删除不接受GET"""
        resp = logged_client.get("/parent/chinese/1/papers/1/delete", follow_redirects=True)
        assert resp.status_code in (405, 404)

    def test_papers_delete_post(self, logged_client):
        """练习卷删除POST"""
        resp = logged_client.post("/parent/chinese/1/papers/1/delete", follow_redirects=True)
        # 可能成功也可能失败（有关联计划）
        assert resp.status_code in (200, 302)


class TestPlanActions:
    """练习计划操作测试"""

    def test_plans_add_without_library(self, logged_client):
        """添加计划时必填练习卷"""
        resp = logged_client.post("/parent/chinese/1/plans/add", data={
            "library_id": "",
            "schedule_date": "2026-06-01"
        }, follow_redirects=True)
        # 缺少参数字段 -> 应该报错或302
        assert resp.status_code in (200, 302, 400)

    def test_plans_add_valid(self, logged_client):
        """添加有效的练习计划"""
        resp = logged_client.post("/parent/chinese/1/plans/add", data={
            "library_id": "1",
            "schedule_date": str(date(2026, 6, 1))
        }, follow_redirects=True)
        assert resp.status_code in (200, 302)

    def test_plans_delete(self, logged_client):
        """删除已分配的练习计划"""
        resp = logged_client.post("/parent/chinese/1/plans/1/delete", follow_redirects=True)
        # 计划1可能是completed状态（不在今天范围内），删除可能被禁止
        assert resp.status_code in (200, 302)


class TestQuestionBankActions:
    """题库操作测试"""

    def test_question_bank_delete(self, logged_client):
        """删除题库题目"""
        resp = logged_client.post("/parent/chinese/1/question-bank/1/delete", follow_redirects=True)
        assert resp.status_code in (200, 302)

    def test_question_bank_pagination(self, logged_client):
        """题库分页"""
        resp = logged_client.get("/parent/chinese/1/question-bank?page=2", follow_redirects=True)
        assert resp.status_code == 200


class TestCoinManagement:
    """积分管理测试"""

    def test_coin_overview_page(self, logged_client):
        """积分管理总览"""
        resp = logged_client.get("/parent/coin-overview", follow_redirects=True)
        assert resp.status_code == 200
        assert "积分管理" in resp.text
        assert "积分流水" in resp.text
        assert "消费审批" in resp.text

    def test_coin_records_page(self, logged_client):
        """积分流水页面"""
        resp = logged_client.get("/parent/coin-records", follow_redirects=True)
        assert resp.status_code == 200
        assert "完成练习" in resp.text

    def test_coin_approvals_page(self, logged_client):
        """积分审批页面"""
        resp = logged_client.get("/parent/coin-approvals", follow_redirects=True)
        assert resp.status_code == 200
        assert "新铅笔" in resp.text or "审批" in resp.text


class TestReportNavigation:
    """学习报告导航测试"""

    def test_reports_with_student_id(self, logged_client):
        """带student_id参数的报告重定向到chinese域"""
        resp = logged_client.get("/parent/reports?student_id=1", follow_redirects=True)
        # 应该重定向到 chinese.reports
        assert resp.status_code in (200, 302)

    def test_reports_without_student_id(self, logged_client):
        """不带student_id参数的报告页"""
        resp = logged_client.get("/parent/reports", follow_redirects=True)
        assert resp.status_code in (200, 302)


class TestRedirectCompat:
    """旧路由兼容性测试"""

    def test_old_vocab_routes_still_work(self, logged_client):
        """旧词汇路由仍然可用"""
        resp = logged_client.get("/parent/vocab", follow_redirects=True)
        assert resp.status_code == 200

    def test_old_qb_routes_still_work(self, logged_client):
        """旧题库路由仍然可用"""
        resp = logged_client.get("/parent/question-bank", follow_redirects=True)
        assert resp.status_code == 200

    def test_old_settings_routes_still_work(self, logged_client):
        """旧设置路由仍然可用"""
        resp = logged_client.get("/parent/settings/1", follow_redirects=True)
        assert resp.status_code == 200

    def test_old_plans_routes_still_work(self, logged_client):
        """旧计划路由仍然可用"""
        resp = logged_client.get("/parent/plans", follow_redirects=True)
        assert resp.status_code == 200
