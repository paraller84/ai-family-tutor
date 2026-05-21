# 学生端 v1.3 架构方案

## 核心变更

| # | 页面 | 类型 | 说明 |
|:-:|:----|:----|:------|
| 1 | 🏠 首页 | **改造** | 月视图打卡日历+拍照批改入口+学习日历入口+学科卡片+积分 |
| 2 | 📚 语文学科页 | **新增** | 4卡片入口(每日练习/课程练习/单元练习/错题本) |
| 3 | 📝 每日练习页 | **新增** | 完成弹窗+往期分组+进度显示 |
| 4 | 📖 课程练习页 | **新增** | 单元Tab+课程列表+进度条+3态标记 |
| 5 | 📊 单元练习页 | **新增** | 单元卡片+状态标记 |
| 6 | 📝 答题页 | **增强** | 120×120px手写格+点击全屏提示 |
| 7 | 📅 学习日历页 | **新增** | 月视图+点击日期看详情 |
| 8 | 📸 拍照批改页 | **新增** | 拍照/相册+选学科+OCR+历史 |

## 修改文件清单

### routes/student.py — 新增路由
- `/student/home` — 增强首页数据（月日历数据+学科称号统计）
- `/student/chinese` — 语文学科页（4卡片）
- `/student/daily-practice` — 每日练习列表
- `/student/course-practice` — 课程练习列表
- `/student/unit-practice` — 单元练习列表
- `/student/calendar` — 学习日历页
- `/student/calendar/<year>/<month>` — 日历数据API
- `/student/photo-correction` — 拍照批改页
- `/student/photo-correction/upload` — 拍照上传+OCR

### 新服务函数 (可放在 routes/student.py 或 services/)
- `get_monthly_checkins(student_id, year, month)` — 月打卡+练习数据
- `get_chinese_lessons(student_id)` — 语文课程列表按单元分组
- `get_daily_practices(student_id)` — 每日练习列表含往期
- `get_calendar_day_detail(student_id, date)` — 点击日历日期的详情

### 模板
- `templates/student/home.html` — **改造**：月视图日历+图文入口
- `templates/student/chinese.html` — **新建**：语文学科页
- `templates/student/daily_practice.html` — **新建**：每日练习列表
- `templates/student/course_practice.html` — **新建**：课程练习列表
- `templates/student/unit_practice.html` — **新建**：单元练习列表
- `templates/student/learning_calendar.html` — **新建**：学习日历
- `templates/student/photo_correction.html` — **新建**：拍照批改
- `templates/student/schedule_practice.html` — **增强**：120px手写格

## 数据流

### 首页月日历
```
get_monthly_checkins(student_id, year, month)
  → 查询 daily_checkins (打卡)
  → 查询 practice_schedule + practice_records (有练习的天数)
  → 返回 {days: [{day, checked, has_practice}], total, done}
```

### 语文学科页
```
get_chinese_stats(student_id)
  → 查询 practice_schedule WHERE pl.subject='chinese'
  → 按 daily/lesson/unit 分类统计
  → 错题本 count from wrong_questions WHERE subject='chinese' AND mastered=0
```

### 课程练习
```
get_course_lessons(student_id, semester)
  → 查询 textbook_lessons WHERE semester=?
  → JOIN practice_records/question_bank 统计每课练习次数+正确率
```

### 学习日历
```
复用 get_monthly_checkins() 数据
→ 点击日期 → get_calendar_day_detail(student_id, date)
  → 查询该日所有 practice_schedule 记录
```

### 拍照批改
```
upload → subject selection → ocr_service.correct()
→ 比对答案 → 写 wrong_questions → 返回修正结果
```

## 设计要点

1. **首页月日历**：类家长端配色，绿色=已做，红色=未做，蓝色=今日高亮，灰色=未来
2. **语文学科页**：4张卡片，每张显示已做次数+状态徽标
3. **答题页**：手写格从80px改为120px，底部提示「点击格子弹出全屏手写板」
4. **拍照批改**：先选学科→后可拍照/相册→OCR→对错标记→错题入wrong_questions
