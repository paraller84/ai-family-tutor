#!/usr/bin/env python3
"""
Import Unit 6-7 content into AI Family Tutor textbook_* tables.
Student: 叶宇凡 (id=1), Semester: 3下
"""

import sqlite3
import os

DB = '/home/openclaw/edu-hub/ai-family-tutor/instance/tutor.db'
STUDENT_ID = 1
SEMESTER = '3下'

conn = sqlite3.connect(DB)
cur = conn.cursor()

def log(msg):
    print(f"  {msg}")

def insert_unit(unit_num, unit_name):
    cur.execute("""
        INSERT OR IGNORE INTO textbook_units (student_id, semester, unit_number, unit_name)
        VALUES (?, ?, ?, ?)
    """, (STUDENT_ID, SEMESTER, unit_num, unit_name))
    unit_id = cur.execute(
        "SELECT id FROM textbook_units WHERE student_id=? AND semester=? AND unit_number=?",
        (STUDENT_ID, SEMESTER, unit_num)
    ).fetchone()[0]
    return unit_id

def insert_lesson(unit_id, lesson_num, title, recog_chars, write_chars):
    cur.execute("""
        INSERT OR IGNORE INTO textbook_lessons
            (student_id, unit_id, semester, lesson_number, lesson_title, recog_chars, write_chars)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (STUDENT_ID, unit_id, SEMESTER, lesson_num, title, recog_chars, write_chars))
    lesson_id = cur.execute(
        "SELECT id FROM textbook_lessons WHERE student_id=? AND semester=? AND lesson_number=?",
        (STUDENT_ID, SEMESTER, lesson_num)
    ).fetchone()[0]
    return lesson_id

def insert_chars(lesson_id, chars_with_pinyin, char_type):
    """char: (char, pinyin)"""
    for ch, py in chars_with_pinyin:
        cur.execute("""
            INSERT OR IGNORE INTO textbook_chars
                (student_id, lesson_id, semester, char, pinyin, char_type)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (STUDENT_ID, lesson_id, SEMESTER, ch, py, char_type))

def insert_words(lesson_id, words_with_pinyin):
    """words: (word, pinyin)"""
    for w, py in words_with_pinyin:
        cur.execute("""
            INSERT OR IGNORE INTO textbook_words
                (student_id, lesson_id, semester, word, pinyin)
            VALUES (?, ?, ?, ?, ?)
        """, (STUDENT_ID, lesson_id, SEMESTER, w, py))

def insert_lesson_text(lesson_id, lesson_num, text):
    cur.execute("""
        INSERT OR IGNORE INTO textbook_lesson_texts
            (student_id, lesson_id, semester, lesson_number, source_text)
        VALUES (?, ?, ?, ?, ?)
    """, (STUDENT_ID, lesson_id, SEMESTER, lesson_num, text))

def insert_page_map(page_s, page_e, lesson_num, title):
    cur.execute("""
        INSERT OR IGNORE INTO page_lesson_map
            (student_id, semester, page_start, page_end, lesson_number, lesson_title)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (STUDENT_ID, SEMESTER, page_s, page_e, lesson_num, title))


# ============================================================
# Step 1: Create Unit 6 - 多彩童年
# ============================================================
print("=== Step 1: Creating Unit 6 (多彩童年) ===")
u6 = insert_unit(6, '第六单元·多彩童年')

l18 = insert_lesson(u6, 18, '童年的水墨画',
    '墨,梳,染,竿,碎,拨,浪,溅,葫,爽,蘑,菇',
    '墨,染,碎,浪,溅,葫,爽,蘑,菇')

insert_chars(l18, [
    ('墨','mò'),('梳','shū'),('染','rǎn'),('竿','gān'),('碎','suì'),
    ('拨','bō'),('浪','làng'),('溅','jiàn'),('葫','hú'),('爽','shuǎng'),
    ('蘑','mó'),('菇','gū'),
], 'recog')
insert_chars(l18, [
    ('墨','mò'),('染','rǎn'),('碎','suì'),('浪','làng'),('溅','jiàn'),
    ('葫','hú'),('爽','shuǎng'),('蘑','mó'),('菇','gū'),
], 'write')
insert_words(l18, [
    ('墨水','mò'),('梳子','shū'),('染料','rǎn'),('爽快','shuǎng'),
    ('破碎','suì'),('拨开','bō'),('浪花','làng'),('蘑菇','mó'),
    ('葫芦','hú'),('溅起','jiàn'),
])

l19 = insert_lesson(u6, 19, '剃头大师',
    '剃,执,否,骂,仇,贯,刑,厘,摸',
    '表,胆,骂,仇,惯,差,刑,付,倍,虽,厘,糟,式,鬼,件')

insert_chars(l19, [
    ('剃','tì'),('执','zhí'),('否','fǒu'),('骂','mà'),('仇','chóu'),
    ('贯','guàn'),('刑','xíng'),('厘','lí'),('摸','mō'),
], 'recog')
insert_chars(l19, [
    ('表','biǎo'),('胆','dǎn'),('骂','mà'),('仇','chóu'),('惯','guàn'),
    ('差','chà'),('刑','xíng'),('付','fù'),('倍','bèi'),('虽','suī'),
    ('厘','lí'),('糟','zāo'),('式','shì'),('鬼','guǐ'),('件','jiàn'),
], 'write')
insert_words(l19, [
    ('手表','biǎo'),('胆子','dǎn'),('骂人','mà'),('仇人','chóu'),
    ('习惯','guàn'),('刑法','xíng'),('付钱','fù'),('加倍','bèi'),
    ('虽然','suī'),('厘米','lí'),('糟糕','zāo'),('功夫','gōng'),
    ('鬼魂','guǐ'),('一件','jiàn'),
])

l20 = insert_lesson(u6, 20, '肥皂泡',
    '廊,若,娇,颤,巅,影,婴',
    '皂,泡,廊,碗,若,透,娇,扯,仰,串,越,婴,希')

insert_chars(l20, [
    ('廊','láng'),('若','ruò'),('娇','jiāo'),('颤','chàn'),
    ('巅','diān'),('影','yǐng'),('婴','yīng'),
], 'recog')
insert_chars(l20, [
    ('皂','zào'),('泡','pào'),('廊','láng'),('碗','wǎn'),('若','ruò'),
    ('透','tòu'),('娇','jiāo'),('扯','chě'),('仰','yǎng'),
    ('串','chuàn'),('越','yuè'),('婴','yīng'),('希','xī'),
], 'write')
insert_words(l20, [
    ('肥皂','zào'),('泡泡','pào'),('饭碗','wǎn'),('若是','ruò'),
    ('娇气','jiāo'),('扯下','chě'),('一串','chuàn'),('仰望','yǎng'),
    ('婴儿','yīng'),('透明','tòu'),('希望','xī'),
])

l21 = insert_lesson(u6, 21, '我不能失信',
    '庆,盼,叠,歉',
    '庆,盼,叠,歉')

insert_chars(l21, [
    ('庆','qìng'),('盼','pàn'),('叠','dié'),('歉','qiàn'),
], 'recog')
insert_chars(l21, [
    ('庆','qìng'),('盼','pàn'),('叠','dié'),('歉','qiàn'),
], 'write')
insert_words(l21, [
    ('庆祝','qìng'),('盼望','pàn'),('重叠','dié'),('歉意','qiàn'),
])
log("Unit 6 lessons 18-21 done.")

# ============================================================
# Step 2: Create Unit 7 - 奇妙的世界
# ============================================================
print("\n=== Step 2: Creating Unit 7 (奇妙的世界) ===")
u7 = insert_unit(7, '第七单元·奇妙的世界')

l22 = insert_lesson(u7, 22, '我们奇妙的世界',
    '呈,蔚,雕,幻,辉,芒,劲,剑,型',
    '珍,呈,降,射,幻,诱,润,辉,芒,振,翔,冰,剑,普,模,型')

insert_chars(l22, [
    ('呈','chéng'),('蔚','wèi'),('雕','diāo'),('幻','huàn'),
    ('辉','huī'),('芒','máng'),('劲','jìng'),('剑','jiàn'),('型','xíng'),
], 'recog')
insert_chars(l22, [
    ('珍','zhēn'),('呈','chéng'),('降','jiàng'),('射','shè'),('幻','huàn'),
    ('诱','yòu'),('润','rùn'),('辉','huī'),('芒','máng'),('振','zhèn'),
    ('翔','xiáng'),('冰','bīng'),('剑','jiàn'),('普','pǔ'),
    ('模','mó'),('型','xíng'),
], 'write')
insert_words(l22, [
    ('珍珠','zhēn'),('呈现','chéng'),('降落','jiàng'),('射击','shè'),
    ('诱人','yòu'),('润色','rùn'),('光辉','huī'),('光芒','máng'),
    ('振翅','zhèn'),('飞翔','xiáng'),('冰剑','bīng'),('普通','pǔ'),
    ('模型','mó'),
])

l23 = insert_lesson(u7, 23, '海底世界',
    '窃,私,警,肌,差,达,胞,煤,储,属',
    '官,否,窃,私,汪,肌,缩,攻,推,退,轮,达,胞,铁,陆')

insert_chars(l23, [
    ('窃','qiè'),('私','sī'),('警','jǐng'),('肌','jī'),('差','chà'),
    ('达','dá'),('胞','bāo'),('煤','méi'),('储','chǔ'),('属','shǔ'),
], 'recog')
insert_chars(l23, [
    ('官','guān'),('否','fǒu'),('窃','qiè'),('私','sī'),('汪','wāng'),
    ('肌','jī'),('缩','suō'),('攻','gōng'),('推','tuī'),('退','tuì'),
    ('轮','lún'),('达','dá'),('胞','bāo'),('铁','tiě'),('陆','lù'),
], 'write')
insert_words(l23, [
    ('窃窃私语','qiè'),('私人','sī'),('汪汪','wāng'),('肌肉','jī'),
    ('缩放','suō'),('攻击','gōng'),('推人','tuī'),('后退','hòu'),
    ('轮子','lún'),('达人','dá'),('细胞','bāo'),('钢铁','gāng'),
    ('陆地','lù'),('长官','guān'),('是否','fǒu'),
])

l24 = insert_lesson(u7, 24, '火烧云',
    '喂,盈,彤,跪,庙,模,镇,揉',
    '盈,必,彤,灿,葡,萄,骑,腿,脖,凶,庙,威,武,镇,揉')

insert_chars(l24, [
    ('喂','wèi'),('盈','yíng'),('彤','tóng'),('跪','guì'),
    ('庙','miào'),('模','mú'),('镇','zhèn'),('揉','róu'),
], 'recog')
insert_chars(l24, [
    ('盈','yíng'),('必','bì'),('彤','tóng'),('灿','càn'),
    ('葡','pú'),('萄','táo'),('骑','qí'),('腿','tuǐ'),
    ('脖','bó'),('凶','xiōng'),('庙','miào'),('威','wēi'),
    ('武','wǔ'),('镇','zhèn'),('揉','róu'),
], 'write')
insert_words(l24, [
    ('红彤彤','tóng'),('金灿灿','càn'),('葡萄灰','pú'),('茄子紫','qié'),
    ('半紫半黄',''),('半灰半百合色',''),('喂食','wèi'),
    ('威武','wēi'),('凶猛','xiōng'),('镇静','zhèn'),('庙门','miào'),
    ('揉眼睛','róu'),
])
log("Unit 7 lessons 22-24 done.")

# ============================================================
# Step 3: Insert lesson texts
# ============================================================
print("\n=== Step 3: Inserting lesson texts ===")

l22_text = """这是一个奇妙的世界,一切看上去都是有生命的。

你看天空的珍藏——
清晨,太阳升起,带来新的一天。开始,天空呈现粉红色,慢慢地变成了蔚蓝色,太阳就像一个大火球一样升起来了。
有时,云彩在蓝色的天空中飞行,如同经过雕饰一样,呈现出各种奇妙的形状,告诉我们许多奇妙的故事……
当云彩变得又黑又重时,雨点就会噼噼啪啪地降落到大地上。
雨后,我们会看到地上有许多水洼,就像有趣的镜子,映射着我们的脸。
一天结束了,落日的余晖不时变幻着颜色,好像有谁在天空涂上了金色、红色和紫色。
黑夜降临了,我们看见夜空中群星闪烁,就像千千万万支极小的蜡烛在发光。

再看大地的珍藏——
我们能看到植物生长的奇迹——极小的一粒种子种到地里,生根,发芽,不久就开花了,花很漂亮。
我们能看到各种颜色诱人的水果,圆润的鲜红色的樱桃,深紫色的李子,浅黄色的梨。
夏日,在大树下乘凉,我们会感叹,大树带来这么多绿荫。
秋天带着金黄色的光辉神奇地到来了,那时,道路上好像洒满了光芒。蝴蝶张开漂亮的翅膀在空中翩翩起舞。
鸟儿为了建造它们的房子,衔着泥土振翅飞翔。
我们领略秋风的劲吹——树枝颤动,树叶飘落。
冬天,我们看到了房檐上垂下的冰柱,它们好像一把把锋利的刀剑在阳光下闪耀。等到积雪融化时,从房檐上落下的小水滴,就像一颗颗珍珠。
只要我们仔细地观察,寻找,就能从极普通的事物中找到美——各种形状的卵石,三桅小船的模型,颜色各异的羽毛。
是的,世界上存在的奇妙的事物是无穷的,只要我们去寻找。"""

l23_text = """你可知道,大海的深处是怎样的？

海面上波涛澎湃的时候,海底依然很宁静。最大的风浪,也只能影响到海面以下几十米深。阳光很难射进深海,水越深光线越暗,五百米以下就全黑了。在这一片黑暗的深海里,却有许多光点像闪烁的星星,那是有发光器官的深水鱼在游动。

海底是否没有一点儿声音呢？不是的。海底的动物常常在窃窃私语。你用水中听音器一听,就能听见各种声音：有的像蜜蜂一样嗡嗡,有的像小鸟一样啾啾,有的像小狗一样汪汪,还有的好像在打鼾……它们吃东西的时候发出一种声音,行进的时候发出另一种声音,遇到危险还会发出警报。

海里的动物,各有各的活动方法。海参靠肌肉伸缩爬行,每小时只能前进四米。有一种鱼身体像梭子,每小时能游几十千米,攻击其他动物的时候,比普通的火车还快。乌贼和章鱼能突然向前方喷水,利用水的反推力迅速后退。还有些贝类自己不动,却能巴在轮船底下作免费的长途旅行。

海底的植物差异也很大。它们的色彩多种多样,有褐色的,有紫色的,还有红色的。最大的海藻长达二三百米。最小的单细胞海藻,要用显微镜才能看清楚。

海底蕴藏着丰富的煤、铁、石油和天然气,还有陆地上储量很少的稀有金属。

海底真是个景色奇异、物产丰富的世界。"""

l24_text = """霞光照得小孩子的脸红红的。大白狗变成红的了,红公鸡变成金的了,黑母鸡变成紫檀色的了。喂猪的老头儿在墙根靠着,笑盈盈地看着他的两头小白猪变成小金猪了。他刚想说:"你们也变了……"旁边走来个乘凉的人对他说:"您老人家必要高寿,您老是金胡子了。"

天上的云从西边一直烧到东边,红彤彤的,好像是天空着了火。

这地方的火烧云变化极多,一会儿红彤彤的,一会儿金灿灿的,一会儿半紫半黄,一会儿半灰半百合色。葡萄灰、梨黄、茄子紫,这些颜色天空都有。还有些说也说不出来、见也没见过的颜色。

一会儿,天空出现一匹马,马头向南,马尾向西。马是跪着的,像等人骑上它的背,它才站起来似的。过了两三秒钟,那匹马大起来了,腿伸开了,脖子也长了,尾巴可不见了。看的人正在寻找马尾巴,那匹马变模糊了。

忽然又来了一条大狗。那条狗十分凶猛,在向前跑,后边似乎还跟着好几条小狗。跑着跑着,小狗不知哪里去了,大狗也不见了。

接着又来了一头大狮子,跟庙门前的石头狮子一模一样,也那么大,也那样蹲着,很威武很镇静地蹲着。可是一转眼就变了,再也找不着了。

一时恍恍惚惚的,天空里又像这个又像那个,其实什么也不像,什么也看不清了。必须低下头,揉一揉眼睛,沉静一会儿再看。可是天空偏偏不等待那些爱好它的孩子。一会儿工夫,火烧云就下去了。"""

# Insert lesson texts
l22_id = cur.execute("SELECT id FROM textbook_lessons WHERE student_id=? AND lesson_number=22 AND semester=?", (STUDENT_ID, SEMESTER)).fetchone()
l23_id = cur.execute("SELECT id FROM textbook_lessons WHERE student_id=? AND lesson_number=23 AND semester=?", (STUDENT_ID, SEMESTER)).fetchone()
l24_id = cur.execute("SELECT id FROM textbook_lessons WHERE student_id=? AND lesson_number=24 AND semester=?", (STUDENT_ID, SEMESTER)).fetchone()

if l22_id:
    insert_lesson_text(l22_id[0], 22, l22_text)
    log("L22 lesson text inserted.")
if l23_id:
    insert_lesson_text(l23_id[0], 23, l23_text)
    log("L23 lesson text inserted.")
if l24_id:
    insert_lesson_text(l24_id[0], 24, l24_text)
    log("L24 lesson text inserted.")

# ============================================================
# Step 4: Insert page mappings
# ============================================================
print("\n=== Step 4: Inserting page mappings ===")

page_maps = [
    (70, 72, 18, '童年的水墨画'),
    (73, 73, 18, '童年的水墨画-课后'),
    (74, 76, 19, '剃头大师'),
    (77, 79, 20, '肥皂泡'),
    (80, 81, 21, '我不能失信'),
    (82, 82, 0, '习作-身边那些有特点的人'),
    (83, 83, 0, '语文园地六'),
    (84, 86, 22, '我们奇妙的世界'),
    (87, 89, 23, '海底世界'),
    (90, 91, 23, '海底世界-课后'),
    (92, 92, 24, '火烧云'),
    (93, 93, 0, '口语交际-劝告'),
    (94, 94, 0, '练习/作业'),
    (95, 97, 0, '语文园地七'),
]
for ps, pe, ln, title in page_maps:
    insert_page_map(ps, pe, ln, title)
log(f"{len(page_maps)} page mappings inserted.")

# ============================================================
# Step 5: Verify
# ============================================================
print("\n=== Step 5: Verification ===")
for tbl in ['textbook_units','textbook_lessons','textbook_chars','textbook_words','textbook_lesson_texts','page_lesson_map']:
    cnt = cur.execute(f'SELECT COUNT(*) FROM {tbl}').fetchone()[0]
    print(f"  {tbl}: {cnt} rows")

# Show details
print("\n--- Units ---")
for r in cur.execute('SELECT * FROM textbook_units').fetchall():
    print(f"  Unit {r[3]}: {r[4]}")

print("\n--- Lessons ---")
for r in cur.execute('SELECT lesson_number, lesson_title, recog_chars, write_chars FROM textbook_lessons ORDER BY lesson_number').fetchall():
    recog = r[2] if r[2] else '(none)'
    write = r[3] if r[3] else '(none)'
    print(f"  L{r[0]}: {r[1]} | 会认: {recog} | 会写: {write}")

print("\n--- Page Map ---")
for r in cur.execute('SELECT page_start, page_end, lesson_number, lesson_title FROM page_lesson_map ORDER BY page_start').fetchall():
    print(f"  p{r[0]}-{r[1]}: L{r[2]} {r[3]}")

# Update existing chinese_chars/chinese_words with lesson info where missing
print("\n=== Step 6: Updating old tables with lesson info ===")
# chinese_chars already has data - no lesson field, skip
# chinese_words has lesson field but some entries are lesson=0
updated = cur.execute(
    "UPDATE chinese_words SET lesson=22 WHERE word IN ('珍珠','呈现','降落','诱人','光芒','振翅','飞翔','模型','普通') AND lesson=0 AND semester='3下'"
).rowcount
updated += cur.execute(
    "UPDATE chinese_words SET lesson=23 WHERE word IN ('窃窃私语','肌肉','攻击','后退','钢铁','细胞','长官','是否') AND lesson=0 AND semester='3下'"
).rowcount
updated += cur.execute(
    "UPDATE chinese_words SET lesson=24 WHERE word IN ('红彤彤','金灿灿','喂食','威武','凶猛','镇静') AND lesson=0 AND semester='3下'"
).rowcount
log(f"Updated {updated} chinese_words with lesson info")

conn.commit()
conn.close()

print("\n=== IMPORT COMPLETE ===")
