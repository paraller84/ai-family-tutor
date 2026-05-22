"""为16-20课补齐缺失词语 + 创建每课一练"""
import sys, json, datetime
sys.path.insert(0, '.')
from app import create_app
app = create_app()
with app.app_context():
    from db import get_db
    db = get_db()
    student_id = 1
    today = datetime.date.today()
    
    # ================================================================
    # 1. 补齐缺失的看拼音写词语
    # ================================================================
    missing_words = [
        (18, '墨水', 'mò shuǐ'), (18, '梳子', 'shū zi'), (18, '染料', 'rǎn liào'),
        (18, '爽快', 'shuǎng kuài'), (18, '破碎', 'pò suì'), (18, '拨开', 'bō kāi'),
        (18, '溅起', 'jiàn qǐ'), (18, '凉爽', 'liáng shuǎng'),
        (19, '手表', 'shǒu biǎo'), (19, '胆子', 'dǎn zi'), (19, '刑法', 'xíng fǎ'),
        (19, '加倍', 'jiā bèi'), (19, '功夫', 'gōng fu'), (19, '公式', 'gōng shì'),
        (20, '肥皂', 'féi zào'), (20, '泡泡', 'pào pào'), (20, '透明', 'tòu míng'),
        (20, '希望', 'xī wàng'),
    ]
    
    for ln, word, pinyin_str in missing_words:
        db.execute("""
            INSERT INTO question_bank
            (student_id, subject, question_type, question_text, answer,
             difficulty_assigned, source, status, lesson_number, created_at)
            VALUES (?, 'chinese', 'pinyin_to_word', ?, ?, 2, 'agent_generated', 'active', ?, datetime('now'))
        """, (student_id, f'看拼音写词语：{pinyin_str}', word, ln))
    
    db.commit()
    print(f"[OK] 已写入 {len(missing_words)} 个缺失词语")
    
    # ================================================================
    # 2. 查询各课所有已标记的看拼音写词语
    # ================================================================
    lesson_words = {}
    for ln in range(16, 21):
        rows = db.execute("""
            SELECT DISTINCT answer FROM question_bank 
            WHERE lesson_number=? AND question_type='pinyin_to_word'
              AND subject='chinese' AND status='active'
            ORDER BY answer
        """, (ln,)).fetchall()
        lesson_words[ln] = [r[0] for r in rows]
        print(f"  [第{ln}课] {len(lesson_words[ln])} 个词语: {', '.join(lesson_words[ln])}")
    
    # ================================================================
    # 3. 为每课创建 choose_pinyin 和 fill_blank
    # ================================================================
    lesson_info = {
        16: {'title': '宇宙的另一边', 'choose': [
            ('梯', 'tī', ['tī','dì','tì','tí']),
            ('铃', 'líng', ['líng','lín','lǐng','lìng']),
        ], 'fills': [
            ('第16课·宇宙的另一边：在宇宙的另一边，________是冬天的。', '春天'),
            ('第16课·宇宙的另一边：我趴在窗台上，________。', '看着浩瀚的星空'),
        ]},
        17: {'title': '我变成了一棵树', 'choose': [
            ('狸', 'lí', ['lí','lǐ','mái','lí']),
            ('克', 'kè', ['kè','kē','kě','gè']),
            ('继', 'jì', ['jì','xù','jī','jǐ']),
            ('续', 'xù', ['xù','xú','jì','xù']),
            ('麻', 'má', ['má','mó','fēi','mā']),
        ], 'fills': [
            ('第17课·我变成了一棵树：我变成了一棵________。', '树'),
            ('第17课·我变成了一棵树：妈妈把________分给了小动物们。', '零食'),
        ]},
        18: {'title': '童年的水墨画', 'choose': [
            ('墨', 'mò', ['mò','mó','hēi','héi']),
            ('染', 'rǎn', ['rǎn','rán','yǎn','rǎng']),
            ('碎', 'suì', ['suì','cuì','zuì','suī']),
            ('浪', 'làng', ['làng','láng','liàng','làn']),
            ('溅', 'jiàn', ['jiàn','jiǎn','jiān','zàn']),
            ('爽', 'shuǎng', ['shuǎng','shuàng','shǎng','suǎng']),
            ('菇', 'gū', ['gū','gǔ','mó','gù']),
        ], 'fills': [
            ('第18课·童年的水墨画：垂柳把溪水当做________的镜子。', '梳妆'),
            ('第18课·童年的水墨画：________像绿玉带一样平静。', '溪水'),
        ]},
        19: {'title': '剃头大师', 'choose': [
            ('表', 'biǎo', ['biǎo','biāo','piǎo','biào']),
            ('胆', 'dǎn', ['dǎn','dàn','tǎn','dǎn']),
            ('惯', 'guàn', ['guàn','guǎn','guān','guàng']),
            ('刑', 'xíng', ['xíng','xín','xǐng','kāi']),
            ('付', 'fù', ['fù','fǔ','fú','hù']),
            ('倍', 'bèi', ['bèi','bēi','péi','bái']),
            ('厘', 'lí', ['lí','lǐ','mái','lī']),
            ('糟', 'zāo', ['zāo','cāo','zào','zhāo']),
            ('鬼', 'guǐ', ['guǐ','guì','kuǐ','wéi']),
        ], 'fills': [
            ('第19课·剃头大师：这一会儿痛一会儿痒的，跟________一样。', '受刑'),
        ]},
        20: {'title': '肥皂泡', 'choose': [
            ('皂', 'zào', ['zào','zhào','zāo','cào']),
            ('泡', 'pào', ['pào','bāo','pāo','bào']),
            ('碗', 'wǎn', ['wǎn','wān','wán','wàn']),
            ('透', 'tòu', ['tòu','xiù','tōu','tòu']),
            ('仰', 'yǎng', ['yǎng','yáng','yǎng','yǎng']),
            ('串', 'chuàn', ['chuàn','chuān','cuàn','chuán']),
            ('婴', 'yīng', ['yīng','yīn','yīng','yìng']),
            ('希', 'xī', ['xī','xī','xié','qī']),
        ], 'fills': [
            ('第20课·肥皂泡：那一个个轻清脆丽的小球，像一串________飞在空中。', '美丽的梦'),
            ('第20课·肥皂泡：________的浮光，在那轻清透明的球面上乱转。', '五色'),
        ]},
    }
    
    # ================================================================
    # 4. 为每课创建 practice_library + schedule
    # ================================================================
    for ln in range(16, 21):
        info = lesson_info[ln]
        lesson_title = info['title']
        
        # 收集本课所有题目的 qid
        qids = []
        
        # 看拼音写词语
        rows = db.execute("""
            SELECT id FROM question_bank 
            WHERE lesson_number=? AND question_type='pinyin_to_word'
              AND subject='chinese' AND status='active'
            ORDER BY answer
        """, (ln,)).fetchall()
        for r in rows:
            qids.append(r[0])
        
        # choose_pinyin
        for ch, correct, options in info['choose']:
            # Check if already exists
            existing = db.execute("""
                SELECT id FROM question_bank 
                WHERE lesson_number=? AND question_type='choose_pinyin'
                  AND answer=? AND subject='chinese'
            """, (ln, correct)).fetchone()
            if existing:
                qids.append(existing[0])
            else:
                cursor = db.execute("""
                    INSERT INTO question_bank (student_id, subject, question_type, question_text,
                        choices, answer, difficulty_assigned, source, status, lesson_number, created_at)
                    VALUES (?, 'chinese', 'choose_pinyin', ?, ?, ?, 2, 'agent_generated', 'active', ?, datetime('now'))
                """, (student_id, f'给"{ch}"选正确读音',
                      json.dumps(options, ensure_ascii=False), correct, ln))
                qids.append(cursor.lastrowid)
        
        # fill_blank
        for text, answer in info['fills']:
            existing = db.execute("""
                SELECT id FROM question_bank 
                WHERE lesson_number=? AND question_type='fill_blank'
                  AND answer=? AND subject='chinese'
            """, (ln, answer)).fetchone()
            if existing:
                qids.append(existing[0])
            else:
                cursor = db.execute("""
                    INSERT INTO question_bank (student_id, subject, question_type, question_text,
                        answer, difficulty_assigned, source, status, lesson_number, created_at)
                    VALUES (?, 'chinese', 'fill_blank', ?, ?, 3, 'agent_generated', 'active', ?, datetime('now'))
                """, (student_id, text, answer, ln))
                qids.append(cursor.lastrowid)
        
        # 创建 practice_library
        lib_cursor = db.execute("""
            INSERT INTO practice_library 
            (student_id, practice_type, title, subject, question_count, coverage, status, created_at)
            VALUES (?, 'lesson_test', ?, 'chinese', ?, ?, 'active', datetime('now'))
        """, (student_id, f'第{ln}课·{lesson_title}', len(qids),
              json.dumps({'lesson': ln, 'lesson_name': f'第{ln}课·{lesson_title}'}, ensure_ascii=False)))
        lib_id = lib_cursor.lastrowid
        
        for i, qid in enumerate(qids):
            db.execute("INSERT INTO practice_library_questions (library_id, question_id, sort_order) VALUES (?,?,?)",
                       (lib_id, qid, i))
        
        # 安排日程（从今天开始逐课）
        sdate = today + datetime.timedelta(days=ln - 16)
        db.execute("""
            INSERT INTO practice_schedule (student_id, library_id, schedule_date, status)
            VALUES (?, ?, ?, 'assigned')
        """, (student_id, lib_id, sdate.isoformat()))
        sched_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        
        print(f"\n  [第{ln}课·{lesson_title}]")
        print(f"    library #{lib_id} → {len(qids)} 题 (pinyin_to_word:{len(rows)} + choose:{len(info['choose'])} + fill:{len(info['fills'])})")
        print(f"    schedule #{sched_id} → {sdate.isoformat()}")
    
    db.commit()
    print(f"\n{'='*50}")
    print("全部完成！")
