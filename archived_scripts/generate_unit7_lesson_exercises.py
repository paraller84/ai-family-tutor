"""为第七单元（22-24课）生成每课一练的练习题"""
import sys, json, datetime
sys.path.insert(0, '.')
from app import create_app
app = create_app()
with app.app_context():
    from db import get_db
    db = get_db()

    student_id = 1
    semester = '3下'
    today = datetime.date.today().isoformat()

    # ================================================================
    # 各课词语表（基于 textbook_words + chinese_words 整理）
    # ================================================================
    lessons_data = {
        22: {
            'title': '我们奇妙的世界',
            'words': [
                ('珍珠', 'zhēn zhū'), ('呈现', 'chéng xiàn'), ('降落', 'jiàng luò'),
                ('射击', 'shè jī'), ('诱人', 'yòu rén'), ('润色', 'rùn sè'),
                ('光辉', 'guāng huī'), ('光芒', 'guāng máng'), ('振翅', 'zhèn chì'),
                ('飞翔', 'fēi xiáng'), ('冰剑', 'bīng jiàn'), ('普通', 'pǔ tōng'),
                ('模型', 'mó xíng'), ('蔚蓝', 'wèi lán'), ('雕饰', 'diāo shì'),
                ('梦幻', 'mèng huàn'), ('余晖', 'yú huī'), ('劲风', 'jìng fēng'),
                ('刀剑', 'dāo jiàn'), ('翅膀', 'chì bǎng'), ('翩翩起舞', 'piān piān qǐ wǔ'),
                ('乘凉', 'chéng liáng'), ('绿荫', 'lǜ yīn'),
            ],
            'write_chars': ['珍','呈','幻','诱','润','辉','芒','剑','普','模','型','振','翔','冰'],
            'choose_chars': [
                ('呈', 'chéng', ['chéng','céng','chén','chěng']),
                ('幻', 'huàn', ['huàn','yòu','hái','gōu']),
                ('辉', 'huī', ['huī','jūn','guāng','hún']),
                ('芒', 'máng', ['máng','wáng','māng','wàng']),
                ('型', 'xíng', ['xíng','xín','xǐng','jīng']),
                ('剑', 'jiàn', ['jiàn','liǎn','qián','jiān']),
            ],
            'text_fills': [
                ('第22课·我们奇妙的世界：这是一个________的世界。', '奇妙'),
                ('第22课·我们奇妙的世界：清晨，我们看到了________。', '日出'),
            ],
        },
        23: {
            'title': '海底世界',
            'words': [
                ('宁静', 'níng jìng'), ('器官', 'qì guān'), ('汪汪', 'wāng wāng'),
                ('危险', 'wēi xiǎn'), ('攻击', 'gōng jī'), ('推动', 'tuī dòng'),
                ('迅速', 'xùn sù'), ('速度', 'sù dù'), ('铁锚', 'tiě máo'),
                ('海参', 'hǎi shēn'), ('乌贼', 'wū zéi'), ('后退', 'hòu tuì'),
                ('窃窃私语', 'qiè qiè sī yǔ'), ('肌肉', 'jī ròu'),
                ('伸缩', 'shēn suō'), ('细胞', 'xì bāo'), ('钢铁', 'gāng tiě'),
                ('陆地', 'lù dì'), ('是否', 'shì fǒu'),
            ],
            'write_chars': ['官','窃','私','汪','肌','缩','推','退','轮','达','胞','铁','陆'],
            'choose_chars': [
                ('窃', 'qiè', ['qiè','qiē','qiě','què']),
                ('私', 'sī', ['sī','shī','shí','shì']),
                ('缩', 'suō', ['suō','sù','shuō','sōu']),
                ('推', 'tuī', ['tuī','túr','duī','zuī']),
                ('达', 'dá', ['dá','tà','dā','dà']),
                ('胞', 'bāo', ['bāo','pāo','báo','pào']),
            ],
            'text_fills': [
                ('第23课·海底世界：海底的动物常常在________。', '窃窃私语'),
                ('第23课·海底世界：海面上波涛澎湃的时候，海底依然很________。', '宁静'),
            ],
        },
        24: {
            'title': '火烧云',
            'words': [
                ('红彤彤', 'hóng tóng tóng'), ('金灿灿', 'jīn càn càn'), ('葡萄灰', 'pú tao huī'),
                ('茄子紫', 'qié zi zǐ'), ('喂食', 'wèi shí'), ('威武', 'wēi wǔ'),
                ('凶猛', 'xiōng měng'), ('镇静', 'zhèn jìng'), ('庙门', 'miào mén'),
                ('揉眼睛', 'róu yǎn jīng'), ('胡子', 'hú zǐ'), ('骑马', 'qí mǎ'),
                ('模糊', 'mó hu'), ('恍恍惚惚', 'huǎng huǎng hū hū'),
                ('梨黄', 'lí huáng'), ('紫檀色', 'zǐ tán sè'),
                ('模样', 'mú yàng'), ('必须', 'bì xū'),
            ],
            'write_chars': ['盈','必','彤','灿','骑','腿','凶','庙','威','武','镇','揉'],
            'choose_chars': [
                ('彤', 'tóng', ['tóng','dān','tóng','tòng']),
                ('灿', 'càn', ['càn','chàn','shān','zàn']),
                ('骑', 'qí', ['qí','jì','yǐ','qǐ']),
                ('庙', 'miào', ['miào','miáo','mào','máo']),
                ('武', 'wǔ', ['wǔ','wú','fù','dài']),
                ('镇', 'zhèn', ['zhèn','zhěn','zhèng','zhèng']),
            ],
            'text_fills': [
                ('第24课·火烧云：天上的云从西边一直烧到东边，________的。', '红彤彤'),
                ('第24课·火烧云：这地方的火烧云变化极多，一会儿________的，一会儿________的。', '红彤彤'),
            ],
        },
    }

    # ================================================================
    # 为每课生成练习题并创建练习库
    # ================================================================
    lib_ids = []
    for lesson_num in [22, 23, 24]:
        ld = lessons_data[lesson_num]
        lesson_title = ld['title']
        print(f"\n{'='*50}")
        print(f"生成 第{lesson_num}课·{lesson_title} 练习题...")

        questions = []

        # ----- 看拼音写词语（pinyin_to_word）~10题 -----
        words = ld['words']
        p2w_count = min(len(words), 10)
        for i in range(p2w_count):
            word, pinyin = words[i]
            questions.append({
                'question_type': 'pinyin_to_word',
                'question_text': f'看拼音写词语：{pinyin}',
                'answer': word,
                'difficulty': 2,
                'lesson_number': lesson_num,
            })

        # ----- 选读音（choose_pinyin）~4题 -----
        choose_chars = ld['choose_chars']
        for ch, correct, options in choose_chars:
            questions.append({
                'question_type': 'choose_pinyin',
                'question_text': f'给"{ch}"选正确读音',
                'choices': options,
                'answer': correct,
                'difficulty': 2,
                'lesson_number': lesson_num,
            })

        # ----- 课文填空（fill_blank）~2题 -----
        for text, answer in ld['text_fills']:
            questions.append({
                'question_type': 'fill_blank',
                'question_text': text,
                'answer': answer,
                'difficulty': 3,
                'lesson_number': lesson_num,
            })

        print(f"  生成了 {len(questions)} 道题")

        # ----- 写入 question_bank -----
        qids = []
        for q in questions:
            cursor = db.execute("""
                INSERT INTO question_bank
                (student_id, subject, question_type, question_text, choices, answer,
                 difficulty_assigned, source, status, lesson_number, created_at)
                VALUES (?, 'chinese', ?, ?, ?, ?, ?, 'agent_generated', 'active', ?, datetime('now'))
            """, (
                student_id,
                q['question_type'],
                q['question_text'],
                json.dumps(q.get('choices', []), ensure_ascii=False),
                q['answer'],
                q['difficulty'],
                q['lesson_number'],
            ))
            qids.append(cursor.lastrowid)
        print(f"  {len(qids)} 题写入 question_bank (lesson_number={lesson_num})")

        # ----- 创建 practice_library -----
        lib_cursor = db.execute("""
            INSERT INTO practice_library
            (student_id, practice_type, title, subject, question_count, coverage, status, created_at)
            VALUES (?, 'lesson_test', ?, 'chinese', ?, ?, 'active', datetime('now'))
        """, (
            student_id,
            f'第{lesson_num}课·{lesson_title}',
            len(qids),
            json.dumps({'lesson': lesson_num, 'lesson_name': f'第{lesson_num}课·{lesson_title}'}, ensure_ascii=False),
        ))
        lib_id = lib_cursor.lastrowid
        lib_ids.append(lib_id)

        # ----- 关联题目到练习库 -----
        for i, qid in enumerate(qids):
            db.execute("INSERT INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?,?,?)",
                       (lib_id, qid, i))

        print(f"  practice_library #{lib_id} '第{lesson_num}课·{lesson_title}' ({len(qids)}题)")

        # ----- 安排日程（不同日期）-----
        if lesson_num == 22:
            sdate = datetime.date.today()  # 今天
        elif lesson_num == 23:
            sdate = datetime.date.today() + datetime.timedelta(days=1)  # 明天
        else:
            sdate = datetime.date.today() + datetime.timedelta(days=2)  # 后天

        db.execute("""
            INSERT INTO practice_schedule (student_id, library_id, schedule_date, status)
            VALUES (?, ?, ?, 'assigned')
        """, (student_id, lib_id, sdate.isoformat()))
        sched_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        print(f"  schedule #{sched_id} -> {sdate.isoformat()} (assigned)")

    db.commit()
    print(f"\n{'='*50}")
    print("全部完成！")
    print(f"  新建练习库: {', '.join([str(i) for i in lib_ids])}")
    print(f"  22课 -> 今天")
    print(f"  23课 -> 明天")
    print(f"  24课 -> 后天")
    print(f"{'='*50}")
