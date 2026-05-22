# AI家庭教师 家长端 V7 深色科技风 · 系统架构师评估报告

> 评估基准：当前运行系统（parent.py + parent_chinese.py）vs P0 原型集（12份自包含HTML）
> 评估日期：2026-05-22

---

## 一、技术实施策略建议

**1. 建议三阶段分期实施，每期2-3周，总工期8-10周**

- P1（3周）：CSS主题迁移 + 内容管理一体化 + 基础交互升级，不动数据层。先完成 parent-theme.css → `parent-theme-v7.css` 全量替换，同步改造 dashboard、chinese/dashboard、content 三个核心页面的 Jinja2 模板。
- **风险**：CSS替换期间旧页面不可用，需使用 feature flag 或蓝绿部署。建议 `/parent?theme=v7` query string 先行引流，逐步切换。
- P2（3周）：拍照批改家长端 + 练习卷管理重构 + 题库管理升级。复用 student 端已有 `ocr_service.correct()`，新增 `/parent/photo/correction` 路由和配套模板。
- **风险**：OCR 服务当前仅部署在 student 端，需确认阿里云 DashScope API 并发额度是否够家长端分流。建议 QPS 上限设为 5/s，超出排队。
- P3（2-4周）：未覆盖的6项功能（学生管理、总报告、总计划、词汇总索引、题库批量导入）按优先级补齐 + 深色 Modal/Toast 组件库落地 + 2层Blueprint重构评估。

**2. 迁移路径：渐进增强而非一次性重写**

- 保留 Flask Jinja2 服务端渲染为主路径，在内容管理、题库管理两个高交互页面增量引入 JS DOM 渲染（HTMX 或 Alpine.js 替代 React），不引入 SPA 框架。
- 原型中的 Modal 导航模式（底部弹出 sheet）转化为 Jinja2 macro 组件，`macros/modals.html` 统一管理，避免每个页面手写 Modal HTML。
- 数据绑定保持 Flask → Jinja2 渲染，不迁移到纯客户端渲染。原型中的 JS 模拟数据通过 Flask API endpoint 替换，保持一致性。

**3. 风险优先级排序**

- **最高**：CSS 全量替换 → 旧页面兼容性。解决方案：`.parent-theme` 保留为 legacy 类，新增 `.parent-theme-v7` 并行存在，逐步迁移。
- **高**：源码级 CSS 类名冲突（`pg-card`、`stat-card` 等共用在多个模板中）。需先在 P1 做一次全面的类名审计。
- **中**：OCR correct() 函数当前仅支持 Ollama 本地回退，云端前置失败率较高。建议 P2 前升级到阿里云百炼 Qwen-VL-OCR 正式通道。

**4. 注册蓝图调整**

- 待 P3 评估是否需要将 `parent_chinese.py` 拆分为 `chinese_vocab`、`chinese_exam`、`chinese_content` 三个子 Blueprint。当前 799 行已趋近单文件复杂度上限（建议 ≤600 行/文件）。
- 当前 URL 模式 `/parent/chinese/<int:student_id>/...` 便于路由分组，但 student_id 作为 URL 参数在 Modal 导航模式下增加前端传递复杂度。建议新增 `/api/parent/chinese/...` API 子 Blueprint 供 JS 调用。

---

## 二、CSS架构迁移方案

**1. parent-theme.css → parent-theme-v7.css 映射表**

| 当前色值 | 原型色值 | 全局替换影响 |
|---------|---------|------------|
| `#f0f7ff` (背景) | `#111827` (背景) | 28个模板中的 body 背景 |
| `#ffffff` (卡片) | `#1a1f2e` (卡片) | 所有 pg-card / stat-card / lib-card |
| `#0284c7` (主色) | `#3b82f6` (主色) | 按钮、链接、active tab |
| `#dbeafe` (渐亮) | `#1e3a5f` (渐亮) | hero / ai-comment / content-mgmt-btn |
| `#e0edf8` (tab) | `#1a1f2e` (tab) | 所有 tab-bar 背景 |
| `#1e293b` (文字) | `#e2e8f0` (文字) | 全局文字颜色反转 |
| `#64748b` (次要) | `#6b7280` (次要) | 保持接近但微调 |

**2. 替换策略：CSS变量 + 覆盖层**

- 在 `parent-theme-v7.css` 顶部定义 CSS 自定义属性（`--bg-primary: #111827` 等），所有组件引用变量，未来换肤仅需修变量。
- 将 `.parent-theme` 改造为 `.parent-theme-v7` 并行存在，使用 `body_class` 变量选择：
  ```
  <!-- 旧 --> <body class="parent-theme">
  <!-- 新 --> <body class="parent-theme-v7">
  ```
- 原型中的渐变（如 `linear-gradient(135deg, #1e3a5f, #2d1b4e)`）和阴影（`0 20px 60px rgba(0,0,0,.6)`）保留为硬编码，不纳入变量体系（标准化收益低）。

**3. 新增CSS动画和交互类**

- 原型中有 4 种关键动画：`@keyframes fadeIn`（展开/Modal）、hover 上移（`translateY(-2px)`）、按钮 active 缩放（`scale(.97)`）、深色模式下 `border-color` 过渡。
- 提炼为通用类：`.anim-fade-in`（`{opacity:0→1, transform:translateY(6px→0)}`）、`.anim-scale-down`（`transform:scale(.97)` on active）。
- 原型 Modal 样式不统一：`position:fixed` + `align-items:center`（全屏 Modal）vs `align-items:flex-end`（底部 sheet）。建议统一为底部弹出 sheet，参考 `.modal.show{display:flex; align-items:flex-end}` + `.modal-box{border-radius:16px 16px 0 0}`.

**4. 防回归清单**

- P1 每改完一个模板，需确认：(a) 所有 `.parent-theme .xxx` 选择器在 `.parent-theme-v7` 下有对应定义 (b) 深色模式下文字与背景对比度 ≥4.5:1 (c) 交互态（hover/active/focus）有视觉反馈。
- 建议使用 `style.css` 中已定义的 `.pg-btn`、`.pg-card` 等基础类保持，CSS 文件仅更换色值，不重构 HTML 结构。

---

## 三、路由架构设计建议

**1. Blueprint 架构：保持3层，P3 评估是否扩展为5层**

```
当前（2层）:
  parent_bp  (/parent/)
    ├── dashboard, reports, plans, coin, settings, vocab, question_bank
    └── chinese_bp (/parent/chinese/<sid>/)
         ├── dashboard, content, vocab-detail, question-bank, papers, photo-import, plans, settings, reports

建议（3层，P1实施）:
  parent_bp  (/parent/)
    ├── dashboard, settings, vocab, coin (跨学科内容)
    ├── chinese_bp (/parent/chinese/<sid>/)  (仅语文特有路由)
    └── api_parent_bp (/api/parent/)  (新增)
         ├── /content/overview, /vocab/by-semester, /photo/correction
         └── JSON endpoints for Modal-loaded content

P3 评估扩展（5层）:
    将 chinese_bp 拆分为 chinese_vocab_bp, chinese_exam_bp, chinese_content_bp
    每个 sub-blueprint 的 url_prefix 保持 /parent/chinese/<sid>/xxx
```

**2. URL 模式变更表**

| 功能 | 当前URL | 建议URL（V7） |
|-----|--------|--------------|
| 仪表盘 | `/parent/dashboard` | 不变 |
| 积分总览 | `/parent/coin-overview` | 不变 |
| 积分审批 | `/parent/coin-approvals` | 不变 |
| 学生管理 | `/parent/students` | 不变 |
| 总报告 | `/parent/reports` | 不变 |
| 总计划 | `/parent/plans` | 不变 |
| 语文管理 | `/parent/chinese/<sid>/` | 不变 |
| 内容管理 | `/parent/chinese/<sid>/content` | 不变（页面重构） |
| 拍照批改 | **新增** | `/parent/chinese/<sid>/photo-correction` |
| 练习卷管理 | `/parent/chinese/<sid>/papers` | 不变 |
| API-内容概览 | `/parent/chinese/<sid>/content/overview` | 不变 |
| API-拍照批改 | **新增** | `/api/parent/photo/correction` |

**3. Modal 导航模式下的路由策略**

- 原型使用 Modal 层层弹出（试卷列表→题型选择→题目详情），替代页面跳转。实现方式：每个 Modal 层级对应一个独立的 Flask API endpoint（返回 JSON），由前端 JS fetch → 填充 Modal DOM。
- 每个页面加载时预取第一层数据（如试卷列表），后续 Modal 弹窗按需请求。
- 保持 URL 可访问性：Modal 打开时通过 `history.pushState` 更新 URL hash（如 `#paper/12/type/3`），支持直接 URL 访问对应 Modal 层级。

**4. 新功能路由（P2）**

```
parent_photo.py (新增，或并入 parent_chinese.py):
  GET  /parent/chinese/<sid>/photo-correction    → 拍照批改页面
  POST /api/parent/photo/upload                  → 上传+OCR识别+批改
  POST /api/parent/photo/confirm                 → 确认结果入库
  GET  /api/parent/photo/history                 → 历史批改记录

parent_content.py (新增拆分):
  GET  /parent/chinese/<sid>/content/import/text   → 文本导入
  POST /parent/chinese/<sid>/content/import/text   → 文本导入提交
  POST /parent/chinese/<sid>/content/import/photo  → 拍照导入
  POST /parent/chinese/<sid>/content/import/voice  → 语音导入 (预留)
```

---

## 四、数据模型/API变更评估

**1. 拍照批改（家长端）— 后端修改评估**

- **现状**：student 端已有 `ocr_service.correct(image_path, subject)` 返回批改 JSON。parent 端 photo_import 已有 OCR 识别功能，但仅支持词库导入（shengzibiao/cn_recog 等），没有批改功能。
- **所需修改**：在 `parent_chinese.py` 新增 `photo-correction` 路由，调用已有的 `ocr_service.correct()`。复用 student 端 `photo_correction.html` 中3步骤流程（拍照上传→AI批改→确认入库）的 JS 逻辑。
- **数据表**：需新增 `photo_correction_records` 表（`id, student_id, subject, image_path, result_json, status, created_at`），当前 student 端通过 `save_photo_correction` 直接存 JSON，建议统一。
- **预估工作量**：2-3天（路由 0.5天 + 适配模板 1天 + 测试 0.5天）

**2. 内容管理一体化 — 后端修改评估**

- **现状**：5类入口（字/词语/古诗课文/试卷/题库）+ 3种导入方式（拍照/文本/上传）分散在 `parent_chinese.py` 不同路由中，每个路由独立实现渲染。
- **所需修改**：将 `content.html` 模板改为入口页（5类 entry grid），点击后展开对应 Tab 区域（使用 `content/overview` API 获取概览数据）。拍照/文本/上传三个导入 mode 合并到同一个 `<div class="import-methods">` 区块。
- **API 变更**：`content/overview` 已有 JSON endpoint，可直接复用。需新增 `content/import` 统一入口接收不同类型（通过 `import_type` 参数区分）。
- **预估工作量**：3-4天（模板重构 2天 + 统一导入路由 1天 + 测试 1天）

**3. 提示词编辑 — 现有架构支持评估**

- 原型中内容管理页包含“提示词编辑”输入框（`.prompt-text`），允许家长自定义 AI 出题提示模板。
- **当前系统**：提示词在 `parent_chinese.py` 和 `practice_engine.py` 中硬编码，无数据库存储。
- **需要新增**：`ai_prompts` 表（`id, student_id, subject, prompt_type, template_text, updated_at`）+ `/api/parent/prompts` CRUD 路由。

**4. 数据层无架构级变更**

- 三层的 v5.0 数据架构（question_bank→practice_library→practice_schedule）完全支持新功能，无需迁移。
- `library_service` 只读模式以及 Agent/App 职责分离设计不受影响。
- 唯一新增数据需求：`photo_correction_records` 表（拍照批改历史）+ `ai_prompts` 表（提示词编辑）。

---

## 五、未覆盖6项功能的实现估算

**1. 学生管理（`/parent/students`）— 2天**

- 当前已有路由 `parent.students` 和 `students/add`、`students/<id>/edit`，仅需深色 CSS 改造。
- 原型中无对应页面，按现有页面直接迁移到 `parent-theme-v7` CSS。

**2. 总报告（`/parent/reports`）— 3天**

- 当前路由 `parent.reports` 已有完整数据统计（7天趋势、题型正确率、课掌握率、错题列表、AI评估）。
- 原型无对应页面（只有 chinese/reports），需按 dashboard 中的 `ai-comment` + `record-stats` 卡片风格重新设计模板。
- 新增：科目切换 Tab（语文/数学/英语），当前只有语文统计。

**3. 总计划（`/parent/plans`）— 2天**

- 当前路由 `parent.plans` + `plans/update`（POST）已有每周计划管理界面。
- 原型无对应页面，迁移到深色 CSS 即可。

**4. 词汇总索引（`/parent/vocab`）— 3天**

- 当前分散在 4 个路由：`vocab_en`、`vocab_cn_write`、`vocab_cn_recognize`、`vocab_photo_import`，每个独立页面。
- 原型无对应页面（只有 chinese/vocab-detail 按学期查看）。建议：保留独立页面，v7 CSS 改造 + 增加学期筛选器和快速跳转。
- 如要合并为总索引（类似原型字/词/古诗/课文切换 Tab），需新增 `parent/vocab_index_v2.html` 模板，预估多 2 天。

**5. 题库批量导入（`/parent/question_bank/batch_import`）— 2天**

- 当前路由 `parent.question_bank` 仅支持单题添加。
- 已有 `parent/question_bank/batch_import.html` 模板（老版本），需检查是否可用。
- 如果要用原型标准（`.upload-area` 拖拽上传 + 解析预览 + 确认入库），需增加前端 JS + 后端 parser。

**6. 设置页（`/parent/settings`）— 1天**

- 当前路由 `parent.settings` 已有完整表单（当前课号、难度偏好、学期）。
- 原型无对应页面，CSS 迁移即可。

**总计：13天（约3周）**

---

## 六、预估总工期和分期建议

**总工期：8-10周（含测试和回归）**

| 阶段 | 内容 | 工期 | 交付物 |
|------|-----|------|-------|
| **P1** | CSS主题迁移 | 1周 | `parent-theme-v7.css` + 修改 28个模板的 body_class + 验证所有页面 |
| **P1** | 内容管理一体化 | 1周 | `content.html` 重写为5类入口+3种导入方式的统一页面 |
| **P1** | Modal 组件库 + Toast 动画 | 0.5周 | `macros/modals.html` + `macros/toast.html` + CSS 通用动画类 |
| **P1** | Dashboard + 语文主页重构 | 0.5周 | 按原型设计重写仪表盘和语文主页模板 |
| **P2** | 拍照批改家长端 | 1周 | `photo-correction` 路由 + 模板 + 适配 ocr_service |
| **P2** | 练习卷管理 + 题库升级 | 1周 | 原型风格练习卷列表 + 题库分类标签 + Modal 调整面板 |
| **P2** | 字/词语/古诗详情页 | 1周 | 3个详情页按原型重构（Tab切换+搜索+三态状态） |
| **P3** | 6项未覆盖功能 | 3周 | 按优先级排序分2个 sprint（学生管理/总报告/总计划/词汇/批量导入/设置） |
| **P3** | Blueprint 拆分评审 | 0.5周 | 代码组织审计 + 按需拆分 parent_chinese.py |
| **P3** | API 子 Blueprint | 0.5周 | 新增 `/api/parent/` 路由，供 Modal 动态加载 |
| **全局** | 集成测试 + 回归测试 | 1周 | 验证所有路由 + 深色主题下的功能性 |

**注意里程碑**

- **P1 完成**：深色 CSS 覆盖 100% 现有页面，内容管理一体化可用，可上线小规模试用（feature flag）。
- **P2 完成**：拍照批改家长端上线，练习卷/题库/详情页全面升级，可全量替换。
- **P3 完成**：6项补全功能交付，Blueprint 审计完成，系统进入维护模式。

---

## 附：关键决策记录

1. **CSS 架构**：选择 CSS 变量 + `.parent-theme-v7` 类作用域，非 tailwind/utility-first。原因：现有 389 行 parent-theme.css 采用传统作用域模式，全量迁移到 utility-first 成本过高。
2. **数据绑定**：保持 Flask Jinja2 服务端渲染，不引入 React/Vue。在内容管理和题库管理中增量引入 Alpine.js（~7KB）管理组件状态，无需构建工具链。
3. **Modal 导航**：统一为底部弹出 sheet（`align-items:flex-end`），通过 `history.pushState` 管理 URL hash。无需前端路由库。
4. **OCR 路径**：家长端拍照批改直接复用 student 端 `ocr_service.correct()`，避免重复实现。P2 前确认阿里云 DashScope QPS 配额。
