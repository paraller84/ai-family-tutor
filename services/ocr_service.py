"""AI家庭教师 — OCR视觉识别服务

使用 Qwen-VL-OCR (阿里云百炼) 进行快速识别，
失败时回退到本地 qwen3-vl:8b (Ollama)。

支持三种导入模式：英文单词、会写字、会认字 + 拍照批改。

Design:
  - compress_image() → 压缩图片到1200px
  - call_ollama_vision() → 调用 qwen3-vl:8b (本地回退)
  - _call_qwen_vl_ocr() → 调用阿里云百炼 (主通道)
  - parse_result() → 按类型解析结构化输出
  - recognize() → 入口函数：照片导入字词
  - correct() → 入口函数：拍照批改作业
"""
import base64, json, os, re, io, urllib.request
from datetime import datetime
from typing import Optional
from PIL import Image

# ── 云端 OCR 配置 (阿里云百炼 Qwen-VL-OCR) ──
CLOUD_OCR_ENABLED = True
DASHSCOPE_API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
if not DASHSCOPE_API_KEY:
    # Fallback: read from .bashrc
    bashrc = os.path.expanduser("~/.bashrc")
    if os.path.exists(bashrc):
        import re
        with open(bashrc) as f:
            for line in f:
                m = re.search(r'DASHSCOPE_API_KEY=["\']?([^"\'\\n]+)', line)
                if m:
                    DASHSCOPE_API_KEY = m.group(1)
                    break
CLOUD_MODEL_NAME = "qwen-vl-ocr-latest"
CLOUD_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
CLOUD_TIMEOUT = 60

# ── 本地 Ollama 回退配置 ──
OLLAMA_URL = "http://localhost:11434/api/chat"
VISION_MODEL = "qwen3-vl:8b"
MAX_WIDTH = 800
JPEG_QUALITY = 70
LOCAL_TIMEOUT = 120

# ── Qwen3-VL-Plus 彩底检测配置 ──
VL_PLUS_MODEL = "qwen3-vl-plus"
VL_PLUS_TIMEOUT = 30
VL_PLUS_MAX_PIXELS = 28 * 28 * 2048  # 更高分辨率，确保看清彩底


def compress_image(image_path: str, max_width: int = MAX_WIDTH,
                   quality: int = JPEG_QUALITY) -> bytes:
    """压缩图片到指定宽度以内，返回 JPEG bytes"""
    img = Image.open(image_path)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    w, h = img.size
    if w > max_width:
        ratio = max_width / w
        img = img.resize((max_width, int(h * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def _call_qwen_vl_ocr(image_base64: str, prompt: str) -> Optional[str]:
    """调用阿里云百炼 Qwen-VL-OCR API

    返回模型响应文本，失败返回 None
    """
    if not DASHSCOPE_API_KEY:
        return None

    # 对于AI家庭教师，image_base64可能已有 data:image 前缀，也可能没有
    img_data = image_base64
    if not img_data.startswith("data:"):
        img_data = f"data:image/jpeg;base64,{img_data}"

    body = {
        "model": CLOUD_MODEL_NAME,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {
                    "url": img_data,
                    "min_pixels": 32 * 32,
                    "max_pixels": 32 * 32 * 2048,
                }},
            ]
        }],
        "max_tokens": 2048,
        "temperature": 0.1,
    }

    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        CLOUD_BASE_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
        },
        method="POST",
    )

    try:
        resp = urllib.request.urlopen(req, timeout=CLOUD_TIMEOUT)
        result = json.loads(resp.read())
        text = result["choices"][0]["message"]["content"]
        return text.strip() or None
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"云端OCR调用失败: {e}")
        return None


def call_ollama_vision(image_base64: str, prompt: str,
                       system_prompt: str = "") -> dict:
    """调用 qwen3-vl:8b 视觉模型"""
    import urllib.request
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({
        "role": "user",
        "content": prompt,
        "images": [image_base64]
    })
    payload = json.dumps({
        "model": VISION_MODEL,
        "messages": messages,
        "stream": False,
        "options": {}
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL, data=payload,
        headers={"Content-Type": "application/json"}
    )
    resp = urllib.request.urlopen(req, timeout=LOCAL_TIMEOUT)
    result = json.loads(resp.read())
    # 检查message字段
    content = result.get("message", {}).get("content", "")
    if not content:
        # 可能是thinking模型，检查response字段
        content = result.get("response", "")
    if not content and "error" in result:
        raise Exception(result["error"])
    return result


def _call_qwen_vl_plus(image_base64: str, prompt: str,
                        max_tokens: int = 2048,
                        temperature: float = 0.1) -> Optional[str]:
    """调用阿里云百炼 Qwen3-VL-Plus 视觉模型（支持颜色识别）

    与 Qwen-VL-OCR 同一 API 端点，使用 qwen3-vl-plus 模型。
    分辨率更高、支持颜色感知，适合检测彩色底色标记的词语。
    费用：¥0.0017/张

    返回模型响应文本，失败返回 None
    """
    if not DASHSCOPE_API_KEY:
        return None

    img_data = image_base64
    if not img_data.startswith("data:"):
        img_data = f"data:image/jpeg;base64,{img_data}"

    body = {
        "model": VL_PLUS_MODEL,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {
                    "url": img_data,
                    "min_pixels": 28 * 28,
                    "max_pixels": VL_PLUS_MAX_PIXELS,
                }},
            ]
        }],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }

    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        CLOUD_BASE_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
        },
        method="POST",
    )

    try:
        resp = urllib.request.urlopen(req, timeout=VL_PLUS_TIMEOUT)
        result = json.loads(resp.read())
        text = result["choices"][0]["message"]["content"]
        return text.strip() or None
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"VL-Plus调用失败: {e}")
        return None


def detect_colored_words(image_path: str) -> dict:
    """使用 Qwen3-VL-Plus 检测课文页中有彩色底色的词语

    调用专用提示词（PROMPT_CN_HIGHLIGHT_WORDS + 颜色描述增强），
    比标准OCR更准确识别彩色标记词语。

    返回:
        {"success": bool, "data": dict, "warnings": list, "raw_text": str}
    """
    prompt = PROMPT_CN_HIGHLIGHT_WORDS + """

【重要增强】
- 特别注意：课本中有些词语带有彩色底色标记（如红色、橙色、黄色、绿色等底色）
- 彩色底色框线或底色填充的词语/短语都是课文标注的重点词语
- 忽略：黑体加粗文字（没有底色的不算彩色标记）
- 仔细检查课文原文中的所有词语，找出带有色底色的词
- 彩色底色的词可能极少，但必须全部找出

输出JSON格式与上面相同。
"""

    img_bytes = compress_image(image_path, max_width=1200, quality=85)
    b64 = base64.b64encode(img_bytes).decode("utf-8")

    raw_text = _call_qwen_vl_plus(b64, prompt)

    if not raw_text:
        return {"success": False, "error": "VL-Plus无返回内容"}

    parsed = _extract_json(raw_text)
    warnings = []
    if isinstance(parsed, dict):
        warnings = _validate_cn_highlight_words(parsed)

    return {
        "success": True,
        "data": parsed if isinstance(parsed, dict) else {},
        "warnings": warnings,
        "raw_text": raw_text,
    }


# ── 会认字练习提示词（模式A：练习册/课文会认字） ──

PROMPT_CN_RECOG = """你是小学语文会认字提取器，专门从练习册或课文页的"会认字"区域提取汉字。

【任务边界】
- 只提取每行的核心汉字、拼音和组词
- 忽略：章节标题（"语文园地""第一课"等）、页码、插图文字
- 忽略：题号（A①②③等）、选项标记、打分区域
- 忽略：非会认字区域的内容（如后面的选择题）

【提取规则】
1. 核心汉字 = 每行最左侧的单个汉字
2. 拼音 = 核心汉字对应的完整拼音（注意声调）
3. 组词 = 核心汉字右侧列出的所有组词词汇本身（不要拼音）
4. 同一核心汉字的所有组词合并到一条记录
5. 看不清楚或不确定的输出 null

【输出格式】
严格按照以下JSON格式输出，不要用```代码块包裹，直接输出纯JSON字符串。

{"type":"cn_recog","chars":[{"char":"存","pinyin":"cún","words":["生存","存款","保存"]},{"char":"增","pinyin":"zēng","words":["增添","增加","增速"]}]}"""


# ── 生字表/识字表提示词（模式B：课本附录页） ──

PROMPT_SHENGZIBAO = """你是小学语文课本附录提取器，专门提取课本末尾的生字表或识字表。

【任务边界】
- 只提取每课课号及其对应的生字
- 提取每个生字的拼音（如果有）
- 忽略：页码、"生字表""识字表"等页标题
- 忽略：底部统计文字（如"共250个生字""共xx个"）

【排版适配】
以下三种排版中，自动识别并处理：
1. 【两行式】每课两行：第一行拼音序列，第二行汉字序列
   → 拼音和汉字按顺序一一对应
2. 【单行式】每课一行：课号+汉字，相邻行可能含拼音
   → 拼音行与汉字行对应
3. 【识字表式】每课一行：课号+汉字(拼音) 或 汉字/拼音穿插
   → 提取每个汉字及其拼音

【关键约束】
- 课号必须准确提取（数字或"语文园地"）
- 每个字单独成条
- 缺拼音的字用 null
- 看不清楚的字输出 null

【输出格式】
直接输出纯JSON字符串，不要用```代码块。

{"type":"shengzibiao","lessons":[{"lesson":25,"chars":[{"char":"缝","pinyin":"féng"},{"char":"箱","pinyin":"xiāng"}]},{"lesson":"语文园地","chars":[{"char":"咳","pinyin":"ké"}]}]}"""


# ── 看拼音写词语提示词（模式C：考试/练习） ──

PROMPT_CISHU = """你是小学语文试卷提取器，专门提取"看拼音写词语"题型中的词语。

【任务边界】
- 只提取每个词语及其完整拼音
- 忽略：题号、页码、其他题型内容
- 忽略：括号、横线等答题标记

【提取规则】
1. 词语 = 完整的中文词语（如"目标""坚持"）
2. 拼音 = 该词语对应的完整拼音（注意声调，如"mùbiāo"）
3. 词语和拼音必须一一对应
4. 一个词语一个条目

【输出格式】
直接输出纯JSON字符串。

{"type":"cishu","entries":[{"word":"目标","pinyin":"mùbiāo"},{"word":"坚持","pinyin":"jiānchí"}]}"""


# ── 会写字表提示词（模式D：课本附录会写字表） ──

PROMPT_CN_WRITE = """你是小学语文课本附录提取器，专门提取课本末尾的"会写字表"（生字表二）。

【任务边界】
- 只提取每课课号及其对应的会写字
- 提取每个字的拼音、部首、结构、笔画数、组词（如果表格中有）
- 忽略：页码、"会写字""生字表"等页标题
- 忽略：底部统计文字（如"共250个生字"）

【排版适配】
自动识别以下排版之一：
1. 【简式】课号+字(拼音)，如"25课 缝(féng) 箱(xiāng)"
2. 【表格式】课号 | 字 | 拼音 | 部首 | 结构 | 笔画 | 组词
3. 【混合式】课号+字+拼音，下方或另页带有部首/结构表格

【提取规则】
1. 课号必须准确提取（数字或"语文园地"）
2. 每个字单独成条
3. 字段规则：
   - char（汉字）：必填
   - pinyin（拼音）：如有声调务必带上
   - radical（部首）：表格中有则提取，无则填 null
   - structure（结构）：左右/上下/半包围/全包围/独体/品字形等，无则 null
   - strokes（笔画数）：数字（如13），无则 null
   - words（组词列表）：表格中有则提取，无则空数组
4. 看不清楚的字或数据输出 null

【输出格式】
直接输出纯JSON字符串，不要用```代码块。

{"type":"cn_write","lessons":[{"lesson":25,"chars":[{"char":"缝","pinyin":"féng","radical":"纟","structure":"左右","strokes":13,"words":["缝补","裂缝"]},{"char":"箱","pinyin":"xiāng","radical":"⺮","structure":"上下","strokes":15,"words":["箱子","木箱"]}]},{"lesson":26,"chars":[{"char":"推","pinyin":"tuī","radical":"扌","structure":"左右","strokes":11,"words":["推动","推广"]}]}]}"""


# ── 课后词语表提示词（模式E：课本附录词语表） ──

PROMPT_CN_WORDS = """你是小学语文课本词语表提取器，专门提取课本附录的"词语表"。

【任务边界】
- 只提取每课的课号及其对应的所有词语
- 为每个词语标注完整拼音（声调格式，如乌黑→wūhēi）
- 忽略：页眉（"词语表"）、页码、页脚装饰
- 忽略：任何排版标记、坐标信息、非正文文字

【提取规则】
1. 课号 = 数字（如 2、3、6、7、10）
2. 词语 = 课号后面的完整中文词语（2-4字不等，含成语）
3. 一课中可能有多行词语，全部合并到该课
4. 词语之间按空格或换行分隔
5. 保持词语的完整性，不要拆分（如"翩翩起舞"保持为一个词）
6. 一课内词语按出现顺序排列
7. 每个词语必须有对应的完整拼音（含声调）

【输出格式】
直接输出纯JSON。不要用```代码块。

{"type":"cn_words","lessons":[{"lesson":2,"words":[{"word":"乌黑","pinyin":"wūhēi"},{"word":"活泼","pinyin":"huópō"},{"word":"春日","pinyin":"chūnrì"},{"word":"轻风","pinyin":"qīngfēng"},{"word":"吹拂","pinyin":"chuīfú"},{"word":"洒落","pinyin":"sǎluò"},{"word":"赶集","pinyin":"gǎnjí"},{"word":"聚拢","pinyin":"jùlǒng"},{"word":"形成","pinyin":"xíngchéng"},{"word":"加入","pinyin":"jiārù"},{"word":"春光","pinyin":"chūnguāng"},{"word":"平添","pinyin":"píngtiān"},{"word":"稻田","pinyin":"dàotián"},{"word":"湖面","pinyin":"húmiàn"},{"word":"闲散","pinyin":"xiánsàn"},{"word":"纤细","pinyin":"xiānxì"}]},{"lesson":3,"words":[{"word":"荷花","pinyin":"héhuā"},{"word":"清香","pinyin":"qīngxiāng"},{"word":"花瓣","pinyin":"huābàn"}]}]}"""


# ── 单字填空提示词（模式F：练习册） ──

PROMPT_WRITE_CHAR = """你是小学语文练习题提取器。这张图片中每行有三个信息：拼音 + 组词提示字 + 需要会写的字（答案）。

【提取规则】
1. 每行格式：拼音 + 组词提示字 + 答案字
2. 答案字 = 学生需要会写的字
3. 提示字 = 和答案字组成词语的那个字
4. 完整词语 = 提示字在前 + 答案字在后，或者反过来
5. 忽略右侧 A1①②③④⑤⑥⑦ 等编号标记
6. 识别错误时以图片实际文字为准

【输出格式】
直接输出纯JSON，不要代码块。
{"type":"write_char","pairs":[{"char":"局","pinyin":"jú","hint":"面","word":"局面"}]}"""


# ── 组词表格提示词（模式G：表格） ──

PROMPT_WORD_COMP = """你是小学语文组词练习表格提取器。
表格格式：一行内包含拼音 + 词语 + 核心字 + 频率编号。

【提取规则】
1. 核心字 = 该条词语中需要会写的那个字
2. 词语 = 完整的二字词语（按阅读顺序提取，不颠倒）
3. 拼音 = 词语中核心字的拼音
4. 忽略频率编号和A1234567等标记

【输出格式】
直接输出纯JSON，不要代码块。
{"type":"word_comp","entries":[{"char":"将","pinyin":"jiāng","word":"将要"},{"char":"政","pinyin":"zhèng","word":"政府"}]}"""


# ── 课文高亮词语提示词（模式H） ──

PROMPT_CN_HIGHLIGHT_WORDS = """你是小学语文课文词语提取器，从给定图片中提取两样内容：
1. 所有被颜色标记/高亮的词语（不区分颜色种类）
2. 该页的完整课文/诗歌全文

【任务边界】
- 只提取高亮标记的词语，忽略无标记文字
- 提取该页的完整课文文本（标点、换行保留）
- 如果页面上有课文标题或课号，一并提取
- 如果页面上有页码，提取页码数字
- 忽略：页眉页脚、插图说明、非课文文字

【提取规则】
1. WORDS：所有被颜色标记的词语，按画面阅读顺序排列，不分颜色种类
2. SOURCE_TEXT：完整课文原文（保留换行\n和标点，多段时分行）
3. LESSON_TITLE：课文标题（有则填字符串，无则填null）
4. LESSON_NUMBER：课号数字（有则填数字，无则填null）
5. PAGE_NUMBER：页码数字（有则填数字，无则填null）

【输出格式】
直接输出纯JSON字符串，不要用```代码块。

{"type":"cn_highlight_words","lesson_title":"溪边","lesson_number":18,"page_number":76,"source_text":"垂柳把溪水当做梳妆的镜子\n山溪像绿玉带一样平静","words":["水墨画","溪边","垂柳","梳妆","钓竿"]}"""


# ── Schema 校验器 ──


def _validate_cn_recog(data: dict) -> list:
    """校验会认字识别结果，返回警告列表"""
    warnings = []
    chars = data.get("chars", [])
    if not chars:
        warnings.append("未识别到任何汉字")
        return warnings
    for i, c in enumerate(chars):
        if not c.get("char") or c["char"] == "null":
            warnings.append(f"第{i+1}项：汉字为空")
        if not c.get("pinyin") or c["pinyin"] == "null":
            warnings.append(f"{c.get('char','?')}：拼音为空")
    return warnings


def _validate_shengzibiao(data: dict) -> list:
    """校验生字表识别结果"""
    warnings = []
    lessons = data.get("lessons", [])
    if not lessons:
        warnings.append("未识别到任何课目")
        return warnings
    for i, lesson in enumerate(lessons):
        chars = lesson.get("chars", [])
        if not chars:
            warnings.append(f"第{i+1}课：未识别到汉字")
        for c in chars:
            if not c.get("char") or c["char"] == "null":
                warnings.append(f"第{i+1}课：含空汉字")
    return warnings


def _validate_cishu(data: dict) -> list:
    """校验看拼音写词语识别结果"""
    warnings = []
    entries = data.get("entries", [])
    if not entries:
        warnings.append("未识别到任何词语")
    return warnings


def _validate_cn_write(data: dict) -> list:
    """校验会写字表识别结果"""
    warnings = []
    lessons = data.get("lessons", [])
    if not lessons:
        warnings.append("未识别到任何课目")
        return warnings
    for i, lesson in enumerate(lessons):
        chars = lesson.get("chars", [])
        if not chars:
            warnings.append(f"第{i+1}课：未识别到汉字")
            continue
        for c in chars:
            char = c.get("char", "")
            if not char or char == "null":
                warnings.append(f"第{i+1}课：含空汉字")
                continue
            if not c.get("pinyin") or c["pinyin"] == "null":
                warnings.append(f"{char}：缺拼音")
    return warnings


def _validate_cn_words(data: dict) -> list:
    """校验课后词语表识别结果"""
    warnings = []
    if isinstance(data, list):
        warnings.append("返回格式异常（预期dict，实际为list）")
        return warnings
    lessons = data.get("lessons", [])
    if not lessons:
        warnings.append("未识别到任何课目")
        return warnings
    for i, lesson in enumerate(lessons):
        words = lesson.get("words", [])
        if not words:
            warnings.append(f"第{i+1}课：没有词语")
    return warnings


def _validate_write_char(data: dict) -> list:
    """校验单字填空识别结果"""
    warnings = []
    pairs = data.get("pairs", []) if isinstance(data, dict) else []
    if not pairs:
        warnings.append("未识别到任何字")
    return warnings


def _validate_cn_highlight_words(data: dict) -> list:
    """校验课文高亮词语识别结果"""
    warnings = []
    if not isinstance(data, dict):
        warnings.append("返回格式异常（预期dict）")
        return warnings
    words = data.get("words", [])
    if not words:
        warnings.append("未识别到任何高亮词语")
    source = data.get("source_text", "")
    if not source or source == "null":
        warnings.append("未识别到课文全文")
    return warnings


def _validate_word_comp(data: dict) -> list:
    """校验组词表格识别结果"""
    warnings = []
    entries = data.get("entries", []) if isinstance(data, dict) else []
    if not entries:
        warnings.append("未识别到任何组词")
    return warnings


def _validate_structure(data: dict) -> list:
    """校验结构类似 shengzibiao 的通用校验"""
    return _validate_shengzibiao(data)


VALIDATORS = {
    "cn_recog": _validate_cn_recog,
    "shengzibiao": _validate_shengzibiao,
    "cishu": _validate_cishu,
    "cn_write": _validate_cn_write,
    "cn_words": _validate_cn_words,
    "write_char": _validate_write_char,
    "word_comp": _validate_word_comp,
    "cn_highlight_words": _validate_cn_highlight_words,
}

# ── 注册表 ──

PROMPT_TEMPLATES = {
    "cn_recog": PROMPT_CN_RECOG,
    "shengzibiao": PROMPT_SHENGZIBAO,
    "cishu": PROMPT_CISHU,
    "cn_write": PROMPT_CN_WRITE,
    "cn_words": PROMPT_CN_WORDS,
    "write_char": PROMPT_WRITE_CHAR,
    "word_comp": PROMPT_WORD_COMP,
    "cn_highlight_words": PROMPT_CN_HIGHLIGHT_WORDS,
}


# ── 入口函数 ──

# 旧提示词（向后兼容：英语单词 + 拍照批改）
SYSTEM_PROMPT_EN = """你是一个英语单词提取器。仔细查看图片中的文字，找出所有英语单词。
必须严格按照以下JSON数组格式输出，不要添加任何解释文字：
[{"word": "blue", "meaning": "蓝色", "phonetic": "/blaʊ/"}]
规则：
1. 从图片中提取所有英语单词
2. 每个单词附带中文释义
3. 只输出JSON数组，不要任何其他文字
4. 如果图片中没有英语单词，输出空数组 []"""

SYSTEM_PROMPT_CORRECT = """你是作业批改专家。分析图片中的作业内容，按学科（数学/语文/英语）识别每道题目的作答是否正确。
输出JSON格式：
{
  "subject": "math",
  "items": [
    {"id": 1, "question": "5+3=", "student_answer": "8", "correct_answer": "8", "is_correct": true},
    ...
  ],
  "summary": {"total": 4, "correct": 3, "wrong": 1},
  "advice": "除法需要加强练习"
}
只输出JSON，不要额外文字。"""


def _extract_json(text: str) -> dict:
    """从LLM输出中提取第一个JSON对象"""
    text = text.strip()
    if text.startswith("{") or text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    m = re.search(r"```(?:json)?\s*\n?(\[.*?\]|{.*?})\s*\n?```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    m = re.search(r"({.*}|\[.*\])", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    return {}


def recognize(image_path: str, vocab_type: str) -> dict:
    """拍照导入字词：识别图片并返回结构化结果

    主通道：云端 Qwen-VL-OCR (~1秒)
    回退：本地 qwen3-vl:8b (~60-120秒)

    支持类型:
    - cn_recog: 会认字练习 → {type, chars[{char, pinyin, words[]}]}
    - shengzibiao: 生字表/识字表 → {type, lessons[{lesson, chars[{char, pinyin}]}]}
    - cishu: 看拼音写词语 → {type, entries[{word, pinyin}]}
    - en: 英语单词 → {words[{word, meaning, phonetic}]}
    """
    # 从新提示词注册表读取，找不到则降级到旧模式
    prompt = PROMPT_TEMPLATES.get(vocab_type)
    validator = VALIDATORS.get(vocab_type)

    # 1. 压缩图片
    img_bytes = compress_image(image_path)
    b64 = base64.b64encode(img_bytes).decode("utf-8")

    raw_text = None

    # 2. 云端 OCR 优先
    if CLOUD_OCR_ENABLED and DASHSCOPE_API_KEY:
        if prompt:
            full_prompt = prompt
        else:
            full_prompt = f"请识别图片中的内容，输出JSON格式。{vocab_type}"
        text = _call_qwen_vl_ocr(b64, full_prompt)
        if text:
            raw_text = text

    # 3. 回退到本地 Ollama（仅旧模式 en/cn_write 支持）
    if not raw_text:
        # 只对支持本地回退的类型尝试
        if vocab_type in ('en', 'correct'):
            try:
                result = call_ollama_vision(
                    b64,
                    "请仔细识别图片中的内容，输出JSON格式。",
                    SYSTEM_PROMPT_EN if vocab_type == 'en' else SYSTEM_PROMPT_CORRECT
                )
                content = result.get("message", {}).get("content", "")
                if content:
                    raw_text = content
            except Exception as e:
                return {"success": False, "error": f"OCR全部通道失败: {e}"}

    if not raw_text:
        return {"success": False, "error": "OCR无返回内容"}

    # 4. 解析JSON
    parsed = _extract_json(raw_text)

    # 处理两种输出格式
    if isinstance(parsed, list):
        if vocab_type == 'en':
            parsed = {'words': parsed}
        elif vocab_type == 'cishu':
            parsed = {'entries': parsed}
        elif prompt:  # 新模式都走 array→chars 转换
            parsed = {'chars': parsed}

    # 5. Schema 校验（仅新模式有）
    warnings = []
    if validator:
        warnings = validator(parsed)

    return {
        "success": True,
        "data": parsed,
        "warnings": warnings,
        "raw_text": raw_text,
    }


def correct(image_path: str, subject: str) -> dict:
    """拍照批改：识别图片中的作业并批改"""
    img_bytes = compress_image(image_path)
    b64 = base64.b64encode(img_bytes).decode("utf-8")

    prompt = f"请批改这张{ {'math':'数学','chinese':'语文','english':'英语'}.get(subject, subject) }作业，识别每道题目的答案并判断对错。"

    try:
        result = call_ollama_vision(b64, prompt, SYSTEM_PROMPT_CORRECT)
    except Exception as e:
        return {"success": False, "error": f"OCR调用失败: {e}"}

    message = result.get("message", {})
    content = message.get("content", "")
    if not content:
        return {"success": False, "error": "OCR无返回内容"}

    parsed = _extract_json(content)
    return {"success": True, "data": parsed, "raw_text": content}
