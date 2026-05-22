"""AI家庭教师 — 常量定义"""
# 注意：所有数据库模型已迁移到原生 sqlite3 (db.py)
# 此文件仅包含应用级常量定义

# ============================================================
# 称号定义（内置常量）
# ============================================================

TITLES = {
    # 学识类（按累计答题数）
    'scholar_beginner': {'name': '学堂新手', 'icon': '🏅', 'category': '学识', 'condition': '累计答对100题'},
    'scholar_bronze': {'name': '青铜学者', 'icon': '🥉', 'category': '学识', 'condition': '累计答对500题'},
    'scholar_silver': {'name': '白银学士', 'icon': '🥈', 'category': '学识', 'condition': '累计答对1500题'},
    'scholar_gold': {'name': '黄金大师', 'icon': '🥇', 'category': '学识', 'condition': '累计答对3000题'},
    'scholar_diamond': {'name': '钻石学尊', 'icon': '💎', 'category': '学识', 'condition': '累计答对5000题'},
    # 坚持类（连续打卡）
    'persist_sprout': {'name': '新芽', 'icon': '🌱', 'category': '坚持', 'condition': '连续打卡3天'},
    'persist_seedling': {'name': '幼苗', 'icon': '🌿', 'category': '坚持', 'condition': '连续打卡7天'},
    'persist_tree': {'name': '小树', 'icon': '🌳', 'category': '坚持', 'condition': '连续打卡14天'},
    'persist_pine': {'name': '青松', 'icon': '🌲', 'category': '坚持', 'condition': '连续打卡21天'},
    'persist_star': {'name': '坚持之星', 'icon': '🌟', 'category': '坚持', 'condition': '连续打卡30天'},
    'persist_flame': {'name': '火焰', 'icon': '🔥', 'category': '坚持', 'condition': '连续打卡100天'},
    # 实力类
    'power_math': {'name': '数学小达人', 'icon': '🧮', 'category': '实力', 'condition': '数学正确率≥80%且50题'},
    'power_eng': {'name': '英语小达人', 'icon': '📖', 'category': '实力', 'condition': '英语正确率≥80%且50题'},
    'power_cn': {'name': '语文小达人', 'icon': '📝', 'category': '实力', 'condition': '语文正确率≥80%且50题'},
    'power_allround': {'name': '三科全能', 'icon': '🎯', 'category': '实力', 'condition': '三科同时获得单科称号'},
    # 突破类
    'break_challenger': {'name': '无畏挑战者', 'icon': '🧗', 'category': '突破', 'condition': '累计做对50道挑战题'},
    'break_buster': {'name': '错题克星', 'icon': '💪', 'category': '突破', 'condition': '累计消灭100道错题'},
    'break_comeback': {'name': '逆袭王者', 'icon': '🦸', 'category': '突破', 'condition': '从薄弱到精通3个知识点'},
    'break_speed': {'name': '速度之星', 'icon': '⚡', 'category': '突破', 'condition': '10分钟15题正确率≥80%'},
}

# 积分规则常量
COIN_REWARDS = {
    'basic_correct': 2,
    'advanced_correct': 3,
    'challenge_correct': 5,
    'streak_bonus': 1,       # 连续答对3题起，每多1题+1
    'checkin': 2,
    'perfect_score': 5,
    'first_title': 20,
    'level_up_silver': 50,
    'level_up_gold': 100,
    'level_up_diamond': 200,
    'streak_3days': 5,
    'streak_7days': 15,
    'streak_14days': 40,
    'streak_30days': 100,
}

# 积分消费
COIN_SPEND = {
    'game_30min': 200,
    'homework_pass': 300,
}
