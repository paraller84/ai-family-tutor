"""AI家庭教师 — 应用配置"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'ai-family-tutor-secret-key-2026')

    # 家长PIN码（可修改）
    PARENT_PIN = os.environ.get('PARENT_PIN', '123456')
    # PIN输错锁定阈值
    PIN_MAX_ATTEMPTS = 5
    PIN_LOCK_MINUTES = 15

    # 积分规则
    COIN_PER_BASIC = 2       # 答对基础题
    COIN_PER_ADVANCED = 3    # 答对进阶题
    COIN_PER_CHALLENGE = 5   # 答对挑战题
    COIN_STREAK_BONUS_MAX = 5  # 连续答对额外加分上限
    COIN_DAILY_LIMIT = 100  # 每日获得上限
    COIN_SUBJECT_LIMIT = {'math': 40, 'english': 30, 'chinese': 30}

    # 等级体系
    LEVELS = [
        {'name': '青铜', 'icon': '🥉', 'min_exp': 0, 'max_exp': 300},
        {'name': '白银', 'icon': '🥈', 'min_exp': 301, 'max_exp': 600, 'bonus': 50},
        {'name': '黄金', 'icon': '🥇', 'min_exp': 601, 'max_exp': 1200, 'bonus': 100},
        {'name': '钻石', 'icon': '💎', 'min_exp': 1201, 'max_exp': float('inf'), 'bonus': 200},
    ]

    # 练习模式
    PRACTICE_MODES = {
        'daily': {'name': '每日练习', 'questions': 10},
        'challenge': {'name': '大挑战', 'questions': 20, 'time_limit': 30},
        'exam': {'name': '试卷模式', 'questions': 15, 'time_limit': 45},
    }

    # OLLAMA
    OLLAMA_HOST = os.environ.get('OLLAMA_HOST', 'http://localhost:11434')
    VISION_MODEL = 'qwen3.5-256k:latest'

    # 阿里云百炼 OCR
    DASHSCOPE_API_KEY = os.environ.get('DASHSCOPE_API_KEY', '')
    CLOUD_OCR_ENABLED = True
