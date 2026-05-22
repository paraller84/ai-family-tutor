#!/bin/bash
# AI家庭教师 — 每周出题管线（cron wrapper）
# 每周日20:00 生成下周7天计划

cd /home/openclaw/edu-hub/ai-family-tutor || exit 1

export DASHSCOPE_API_KEY=$(grep DASHSCOPE_API_KEY ~/.bashrc | head -1 | cut -d= -f2- | tr -d '"')
export TUTOR_DB_PATH="/home/openclaw/edu-hub/ai-family-tutor/instance/tutor.db"

python scripts/agent_pipeline.py --student-id 1 --generate 7 2>&1
