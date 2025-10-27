
import os, json, sqlite3, asyncio, logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler
from keep_alive import keep_alive

TOKEN = os.getenv("TOKEN", "").strip()
if not TOKEN:
    raise ValueError("TOKEN environment variable is required. Please set your Telegram bot token.")
ADMIN_ID = int(os.getenv("ADMIN_ID", 458427250))
AI_USER_ID = 999999999  # شناسه ثابت برای هوش مصنوعی

logging.basicConfig(level=logging.INFO)
conn = sqlite3.connect("bot.db", check_same_thread=False)

# Conversation states
WAITING_QUESTION, WAITING_OPTIONS, WAITING_MSG_USER_ID, WAITING_MSG_TEXT = range(4)

def init_db():
    conn.execute("""CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, chat_id INTEGER)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT, options TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS matches(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user1_id INTEGER, user2_id INTEGER, curr_q INTEGER DEFAULT 1)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS answers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INTEGER, user_id INTEGER,
        question_id INTEGER, selected INTEGER, custom_answer TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS pending_custom(
        user_id INTEGER PRIMARY KEY, match_id INTEGER, question_id INTEGER)""")
    conn.commit()
    
    # ثبت کاربر هوش مصنوعی
    conn.execute("INSERT OR IGNORE INTO users VALUES(?,?,?,?)",
                 (AI_USER_ID, "AI_Assistant", "🤖 هوش مصنوعی", 0))
    conn.commit()
init_db()

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat_id = update.effective_chat.id
    conn.execute("INSERT OR IGNORE INTO users VALUES(?,?,?,?)",
                 (user.id, user.username, user.first_name, chat_id))
    conn.commit()
    
    if ctx.args and ctx.args[0].startswith("user_"):
        inviter_id = int(ctx.args[0].replace("user_", ""))
        if inviter_id == user.id:
            await update.message.reply_text("❌ نمی‌تونید با خودتان جفت بشید!")
            return
        
        inviter = conn.execute("SELECT first_name FROM users WHERE user_id=?", (inviter_id,)).fetchone()
        if not inviter:
            await update.message.reply_text("❌ کاربر دعوت‌کننده پیدا نشد!")
            return
        
        existing = conn.execute(
            "SELECT id FROM matches WHERE (user1_id=? AND user2_id=?) OR (user1_id=? AND user2_id=?)",
            (inviter_id, user.id, user.id, inviter_id)
        ).fetchone()
        
        if existing:
            await update.message.reply_text("✅ شما قبلاً با این کاربر جفت شدید!")
            return
        
        cursor = conn.execute("INSERT INTO matches(user1_id, user2_id, curr_q) VALUES(?,?,1)",
                             (inviter_id, user.id))
        conn.commit()
        match_id = cursor.lastrowid
        
        await update.message.reply_text(
            f"✅ شما با {inviter[0]} جفت شدید!\n\n"
            "الان سوالات رو برای هر دوتون می‌فرستم و بعد نتیجه رو نشون می‌دم."
        )
        
        await ctx.bot.send_message(
            inviter_id,
            f"✅ {user.first_name} لینک شما رو قبول کرد!\n\n"
            "الان سوالات رو برای هر دوتون می‌فرستم."
        )
        
        await send_next_question(ctx.bot, match_id, inviter_id, user.id)
        return
    
    welcome_msg = f"سلام {user.first_name}! 👋\n\n"
    welcome_msg += "این ربات برای پیدا کردن علایق مشترک بین دو نفر طراحی شده است.\n\n"
    welcome_msg += "🎯 با پاسخ دادن به سوالات مختلف، می‌تونید بفهمید چقدر با دوستتون همخوانی دارید!\n\n"
    welcome_msg += "یکی از گزینه‌های زیر رو انتخاب کنید:"
    
    kb = [[InlineKeyboardButton("🔗 لینک دعوت", callback_data="invite")],
          [InlineKeyboardButton("🤖 دعوت هوش مصنوعی", callback_data="invite_ai")],
          [InlineKeyboardButton("🎲 جفت‌سازی تصادفی", callback_data="random")]]
    await update.message.reply_text(welcome_msg, reply_markup=InlineKeyboardMarkup(kb))

def get_admin_keyboard():
    keyboard = [
        [KeyboardButton("➕ افزودن سوال"), KeyboardButton("👥 لیست کاربران")],
        [KeyboardButton("✉️ پیام به کاربر"), KeyboardButton("❌ بستن منو")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    await update.message.reply_text(
        "🔧 پنل مدیریت:\n\nیکی از گزینه‌های زیر را انتخاب کنید:",
        reply_markup=get_admin_keyboard()
    )

async def add_q(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    text = update.message.text.replace("/add_question", "").strip()
    if "؟" not in text or "|" not in text:
        await update.message.reply_text("فرمت:\n/add_question سوال؟گزینه۱|گزینه۲|گزینه۳|گزینه۴")
        return
    q, opts = text.split("؟", 1)
    opts = json.dumps(opts.split("|"))
    conn.execute("INSERT INTO questions(question,options) VALUES(?,?)", (q, opts))
    conn.commit()
    await update.message.reply_text("✅ سوال اضافه شد.")

async def handle_add_question(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return ConversationHandler.END
    await update.message.reply_text(
        "📝 لطفاً سوال خود را بنویسید:\n\n"
        "مثال: غذای مورد علاقت چیه؟",
        reply_markup=ReplyKeyboardRemove()
    )
    return WAITING_QUESTION

async def receive_question(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return ConversationHandler.END
    ctx.user_data['new_question'] = update.message.text
    await update.message.reply_text(
        "✅ سوال دریافت شد!\n\n"
        "حالا گزینه‌ها را بنویسید (با | جدا کنید):\n\n"
        "مثال: پیتزا|کباب|غذای دریایی|سالاد"
    )
    return WAITING_OPTIONS

async def receive_options(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return ConversationHandler.END
    question = ctx.user_data.get('new_question')
    options = update.message.text.split("|")
    
    if len(options) < 2:
        await update.message.reply_text("❌ حداقل ۲ گزینه وارد کنید!")
        return WAITING_OPTIONS
    
    opts_json = json.dumps(options)
    conn.execute("INSERT INTO questions(question,options) VALUES(?,?)", (question, opts_json))
    conn.commit()
    
    await update.message.reply_text(
        f"✅ سوال با موفقیت اضافه شد!\n\n"
        f"سوال: {question}؟\n"
        f"گزینه‌ها: {', '.join(options)}",
        reply_markup=get_admin_keyboard()
    )
    return ConversationHandler.END

async def handle_list_users(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    rows = conn.execute("SELECT user_id,username,first_name FROM users").fetchall()
    if not rows:
        await update.message.reply_text("📭 هنوز کاربری ثبت نشده است.")
        return
    
    msg = "👥 لیست کاربران:\n\n"
    for r in rows:
        msg += f"🆔 {r[0]}\n"
        msg += f"👤 {r[2]}\n"
        msg += f"📱 @{r[1] or 'بدون یوزرنیم'}\n\n"
    await update.message.reply_text(msg)

async def handle_msg_to_user(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return ConversationHandler.END
    await update.message.reply_text(
        "🆔 لطفاً ID کاربر را وارد کنید:",
        reply_markup=ReplyKeyboardRemove()
    )
    return WAITING_MSG_USER_ID

async def receive_user_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return ConversationHandler.END
    try:
        user_id = int(update.message.text)
        ctx.user_data['target_user_id'] = user_id
        await update.message.reply_text("📝 حالا پیام خود را بنویسید:")
        return WAITING_MSG_TEXT
    except ValueError:
        await update.message.reply_text("❌ ID باید عدد باشد! دوباره تلاش کنید:")
        return WAITING_MSG_USER_ID

async def receive_message_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return ConversationHandler.END
    target_id = ctx.user_data.get('target_user_id')
    message_text = update.message.text
    
    try:
        await ctx.bot.send_message(target_id, f"📨 پیام از ادمین:\n\n{message_text}")
        await update.message.reply_text(
            "✅ پیام با موفقیت ارسال شد!",
            reply_markup=get_admin_keyboard()
        )
    except Exception as e:
        await update.message.reply_text(
            f"❌ خطا در ارسال پیام:\n{str(e)}",
            reply_markup=get_admin_keyboard()
        )
    return ConversationHandler.END

async def handle_close_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    await update.message.reply_text(
        "✅ منو بسته شد.",
        reply_markup=ReplyKeyboardRemove()
    )

async def cancel_conversation(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❌ عملیات لغو شد.",
        reply_markup=get_admin_keyboard() if update.effective_user.id == ADMIN_ID else ReplyKeyboardRemove()
    )
    return ConversationHandler.END

async def list_u(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    rows = conn.execute("SELECT user_id,username,first_name FROM users").fetchall()
    msg = "\n".join([f"{r[0]} - @{r[1] or '-'} {r[2]}" for r in rows])
    await update.message.reply_text(msg or "کاربری نیست.")

async def msg_u(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    try:
        uid, txt = int(ctx.args[0]), " ".join(ctx.args[1:])
        await ctx.bot.send_message(uid, txt)
        await update.message.reply_text("✅ فرستادم.")
    except:
        await update.message.reply_text("❌ خطا.")

async def generate_ai_answer(question_text, options):
    """تولید پاسخ تصادفی هوش مصنوعی"""
    import random
    # هوش مصنوعی به صورت تصادفی یکی از گزینه‌ها رو انتخاب می‌کنه
    return random.randint(0, len(options) - 1)

async def check_answers_and_continue(bot, match_id, question_id):
    answers = conn.execute(
        "SELECT user_id, selected, custom_answer FROM answers WHERE match_id=? AND question_id=?",
        (match_id, question_id)
    ).fetchall()
    
    match_info = conn.execute(
        "SELECT user1_id, user2_id FROM matches WHERE id=?", (match_id,)
    ).fetchone()
    
    if len(answers) == 2:
        ans1_user, ans1_selected, ans1_custom = answers[0][0], answers[0][1], answers[0][2]
        ans2_user, ans2_selected, ans2_custom = answers[1][0], answers[1][1], answers[1][2]
        
        user1_info = conn.execute("SELECT first_name FROM users WHERE user_id=?", (ans1_user,)).fetchone()
        user2_info = conn.execute("SELECT first_name FROM users WHERE user_id=?", (ans2_user,)).fetchone()
        
        question_data = conn.execute("SELECT question, options FROM questions WHERE id=?", (question_id,)).fetchone()
        question_text, options_json = question_data
        options = json.loads(options_json)
        
        is_same = False
        ans1_text = ""
        ans2_text = ""
        
        if ans1_custom and ans2_custom:
            is_same = ans1_custom.strip().lower() == ans2_custom.strip().lower()
            ans1_text = f"\"{ans1_custom}\""
            ans2_text = f"\"{ans2_custom}\""
            if is_same:
                await bot.send_message(match_info[0], f"🎉 هر دوتون جواب یکسانی نوشتید: \"{ans1_custom}\"")
                await bot.send_message(match_info[1], f"🎉 هر دوتون جواب یکسانی نوشتید: \"{ans2_custom}\"")
        elif ans1_selected is not None and ans2_selected is not None and not ans1_custom and not ans2_custom:
            is_same = ans1_selected == ans2_selected
            ans1_text = options[ans1_selected]
            ans2_text = options[ans2_selected]
            if is_same:
                await bot.send_message(match_info[0], "🎉 هر دوتون گزینه یکسانی انتخاب کردید!")
                await bot.send_message(match_info[1], "🎉 هر دوتون گزینه یکسانی انتخاب کردید!")
        elif (ans1_custom and not ans2_custom) or (not ans1_custom and ans2_custom):
            if ans1_custom:
                ans1_text = f"\"{ans1_custom}\""
                ans2_text = options[ans2_selected]
            else:
                ans1_text = options[ans1_selected]
                ans2_text = f"\"{ans2_custom}\""
        
        status_emoji = "✅" if is_same else "❌"
        report = f"{status_emoji} گزارش جواب:\n\n"
        report += f"سوال: {question_text}؟\n\n"
        report += f"{user1_info[0]}: {ans1_text}\n"
        report += f"{user2_info[0]}: {ans2_text}\n\n"
        report += f"نتیجه: {'یکسان ✅' if is_same else 'متفاوت ❌'}"
        await bot.send_message(ADMIN_ID, report)

async def send_next_question_with_ai(bot, match_id, user_id):
    """ارسال سوال و پاسخ خودکار هوش مصنوعی"""
    match = conn.execute("SELECT curr_q FROM matches WHERE id=?", (match_id,)).fetchone()
    if not match:
        return
    
    curr_q = match[0]
    question = conn.execute("SELECT id, question, options FROM questions WHERE id=?", (curr_q,)).fetchone()
    
    if not question:
        await bot.send_message(user_id, "❌ هنوز سوالی اضافه نشده. لطفاً از ادمین بخواهید سوالات رو اضافه کنه.")
        return
    
    q_id, q_text, q_opts = question
    options = json.loads(q_opts)
    
    # ارسال سوال به کاربر
    kb = []
    for i, opt in enumerate(options):
        kb.append([InlineKeyboardButton(opt, callback_data=f"ans_{match_id}_{q_id}_{i}")])
    kb.append([InlineKeyboardButton("✍️ نوشتن جواب خودم", callback_data=f"custom_{match_id}_{q_id}")])
    
    await bot.send_message(user_id, f"❓ {q_text}؟", reply_markup=InlineKeyboardMarkup(kb))
    
    # هوش مصنوعی به صورت خودکار جواب می‌ده
    ai_answer = await generate_ai_answer(q_text, options)
    conn.execute(
        "INSERT INTO answers(match_id, user_id, question_id, selected, custom_answer) VALUES(?,?,?,?,?)",
        (match_id, AI_USER_ID, q_id, ai_answer, None)
    )
    conn.commit()
    
    await bot.send_message(user_id, f"🤖 هوش مصنوعی پاسخ داد: {options[ai_answer]}")

async def send_next_question(bot, match_id, user1_id, user2_id):
    match = conn.execute("SELECT curr_q FROM matches WHERE id=?", (match_id,)).fetchone()
    if not match:
        return
    
    curr_q = match[0]
    question = conn.execute("SELECT id, question, options FROM questions WHERE id=?", (curr_q,)).fetchone()
    
    if not question:
        await bot.send_message(user1_id, "❌ هنوز سوالی اضافه نشده. لطفاً از ادمین بخواهید سوالات رو اضافه کنه.")
        await bot.send_message(user2_id, "❌ هنوز سوالی اضافه نشده. لطفاً از ادمین بخواهید سوالات رو اضافه کنه.")
        return
    
    q_id, q_text, q_opts = question
    options = json.loads(q_opts)
    
    kb = []
    for i, opt in enumerate(options):
        kb.append([InlineKeyboardButton(opt, callback_data=f"ans_{match_id}_{q_id}_{i}")])
    kb.append([InlineKeyboardButton("✍️ نوشتن جواب خودم", callback_data=f"custom_{match_id}_{q_id}")])
    
    await bot.send_message(user1_id, f"❓ {q_text}؟", reply_markup=InlineKeyboardMarkup(kb))
    await bot.send_message(user2_id, f"❓ {q_text}؟", reply_markup=InlineKeyboardMarkup(kb))

async def cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    
    if q.data == "invite":
        user_id = update.effective_user.id
        invite_link = f"https://t.me/{ctx.bot.username}?start=user_{user_id}"
        msg = f"🔗 لینک دعوت شما:\n\n{invite_link}\n\n"
        msg += "این لینک رو برای دوستتون بفرستید تا با هم جفت بشید و سوالات رو جواب بدید!"
        await q.edit_message_text(msg)
    
    elif q.data == "invite_ai":
        user_id = update.effective_user.id
        user = update.effective_user
        
        # بررسی جفت شدن قبلی با AI
        existing = conn.execute(
            "SELECT id FROM matches WHERE (user1_id=? AND user2_id=?) OR (user1_id=? AND user2_id=?)",
            (user_id, AI_USER_ID, AI_USER_ID, user_id)
        ).fetchone()
        
        if existing:
            await q.edit_message_text("✅ شما قبلاً با هوش مصنوعی جفت شدید!")
            return
        
        # ایجاد جفت جدید
        cursor = conn.execute("INSERT INTO matches(user1_id, user2_id, curr_q) VALUES(?,?,1)",
                             (user_id, AI_USER_ID))
        conn.commit()
        match_id = cursor.lastrowid
        
        await q.edit_message_text(
            "✅ شما با هوش مصنوعی جفت شدید! 🤖\n\n"
            "الان سوالات رو براتون می‌فرستم. هوش مصنوعی به صورت خودکار جواب می‌ده!"
        )
        
        # شروع ارسال سوالات
        await send_next_question_with_ai(ctx.bot, match_id, user_id)
        return
    
    elif q.data == "random":
        await q.edit_message_text("به‌زودی …")
    
    elif q.data.startswith("custom_"):
        parts = q.data.split("_")
        match_id, question_id = int(parts[1]), int(parts[2])
        user_id = update.effective_user.id
        
        existing = conn.execute(
            "SELECT id FROM answers WHERE match_id=? AND user_id=? AND question_id=?",
            (match_id, user_id, question_id)
        ).fetchone()
        
        if existing:
            await q.edit_message_text("✅ شما قبلاً به این سوال جواب دادید!")
            return
        
        conn.execute("INSERT OR REPLACE INTO pending_custom VALUES(?,?,?)",
                    (user_id, match_id, question_id))
        conn.commit()
        await q.edit_message_text("✍️ جواب خودتون رو تایپ کنید و بفرستید:")
    
    elif q.data.startswith("ans_"):
        parts = q.data.split("_")
        match_id, question_id, selected = int(parts[1]), int(parts[2]), int(parts[3])
        user_id = update.effective_user.id
        
        existing = conn.execute(
            "SELECT id FROM answers WHERE match_id=? AND user_id=? AND question_id=?",
            (match_id, user_id, question_id)
        ).fetchone()
        
        if existing:
            await q.edit_message_text("✅ شما قبلاً به این سوال جواب دادید!")
            return
        
        conn.execute(
            "INSERT INTO answers(match_id, user_id, question_id, selected, custom_answer) VALUES(?,?,?,?,?)",
            (match_id, user_id, question_id, selected, None)
        )
        conn.commit()
        
        await q.edit_message_text("✅ جواب شما ثبت شد!")
        
        both_answered = conn.execute(
            "SELECT COUNT(DISTINCT user_id) FROM answers WHERE match_id=? AND question_id=?",
            (match_id, question_id)
        ).fetchone()[0]
        
        if both_answered == 2:
            await check_answers_and_continue(ctx.bot, match_id, question_id)
            
            next_q_id = conn.execute(
                "SELECT id FROM questions WHERE id > ? ORDER BY id LIMIT 1", (question_id,)
            ).fetchone()
            
            if next_q_id:
                conn.execute("UPDATE matches SET curr_q=? WHERE id=?", (next_q_id[0], match_id))
                conn.commit()
                
                match_info = conn.execute(
                    "SELECT user1_id, user2_id FROM matches WHERE id=?", (match_id,)
                ).fetchone()
                
                # بررسی اینکه آیا یکی از طرفین AI هست
                if match_info[1] == AI_USER_ID:
                    await send_next_question_with_ai(ctx.bot, match_id, match_info[0])
                elif match_info[0] == AI_USER_ID:
                    await send_next_question_with_ai(ctx.bot, match_id, match_info[1])
                else:
                    await send_next_question(ctx.bot, match_id, match_info[0], match_info[1])
            else:
                match_info = conn.execute(
                    "SELECT user1_id, user2_id FROM matches WHERE id=?", (match_id,)
                ).fetchone()
                
                total = conn.execute(
                    "SELECT COUNT(DISTINCT question_id) FROM answers WHERE match_id=?", (match_id,)
                ).fetchone()[0]
                
                same = 0
                questions_answered = conn.execute(
                    "SELECT DISTINCT question_id FROM answers WHERE match_id=?", (match_id,)
                ).fetchall()
                
                for (q_id,) in questions_answered:
                    q_answers = conn.execute(
                        "SELECT selected, custom_answer FROM answers WHERE match_id=? AND question_id=?",
                        (match_id, q_id)
                    ).fetchall()
                    
                    if len(q_answers) == 2:
                        a1_sel, a1_cust = q_answers[0]
                        a2_sel, a2_cust = q_answers[1]
                        
                        if a1_cust and a2_cust:
                            if a1_cust.strip().lower() == a2_cust.strip().lower():
                                same += 1
                        elif a1_sel is not None and a2_sel is not None and not a1_cust and not a2_cust:
                            if a1_sel == a2_sel:
                                same += 1
                
                percentage = int((same / total) * 100) if total > 0 else 0
                result_msg = f"🎯 نتیجه نهایی:\n\n"
                result_msg += f"تعداد سوالات: {total}\n"
                result_msg += f"جواب‌های یکسان: {same}\n"
                result_msg += f"همخوانی: {percentage}%"
                
                await ctx.bot.send_message(match_info[0], result_msg)
                await ctx.bot.send_message(match_info[1], result_msg)

async def handle_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    
    pending = conn.execute(
        "SELECT match_id, question_id FROM pending_custom WHERE user_id=?", (user_id,)
    ).fetchone()
    
    if not pending:
        return
    
    match_id, question_id = pending
    
    conn.execute(
        "INSERT INTO answers(match_id, user_id, question_id, selected, custom_answer) VALUES(?,?,?,?,?)",
        (match_id, user_id, question_id, None, text)
    )
    conn.execute("DELETE FROM pending_custom WHERE user_id=?", (user_id,))
    conn.commit()
    
    await update.message.reply_text(f"✅ جواب شما ثبت شد: \"{text}\"")
    
    both_answered = conn.execute(
        "SELECT COUNT(DISTINCT user_id) FROM answers WHERE match_id=? AND question_id=?",
        (match_id, question_id)
    ).fetchone()[0]
    
    if both_answered == 2:
        await check_answers_and_continue(ctx.bot, match_id, question_id)
        
        next_q_id = conn.execute(
            "SELECT id FROM questions WHERE id > ? ORDER BY id LIMIT 1", (question_id,)
        ).fetchone()
        
        if next_q_id:
            conn.execute("UPDATE matches SET curr_q=? WHERE id=?", (next_q_id[0], match_id))
            conn.commit()
            
            match_info = conn.execute(
                "SELECT user1_id, user2_id FROM matches WHERE id=?", (match_id,)
            ).fetchone()
            await send_next_question(ctx.bot, match_id, match_info[0], match_info[1])
        else:
            match_info = conn.execute(
                "SELECT user1_id, user2_id FROM matches WHERE id=?", (match_id,)
            ).fetchone()
            
            total = conn.execute(
                "SELECT COUNT(DISTINCT question_id) FROM answers WHERE match_id=?", (match_id,)
            ).fetchone()[0]
            
            same = 0
            questions_answered = conn.execute(
                "SELECT DISTINCT question_id FROM answers WHERE match_id=?", (match_id,)
            ).fetchall()
            
            for (q_id,) in questions_answered:
                q_answers = conn.execute(
                    "SELECT selected, custom_answer FROM answers WHERE match_id=? AND question_id=?",
                    (match_id, q_id)
                ).fetchall()
                
                if len(q_answers) == 2:
                    a1_sel, a1_cust = q_answers[0]
                    a2_sel, a2_cust = q_answers[1]
                    
                    if a1_cust and a2_cust:
                        if a1_cust.strip().lower() == a2_cust.strip().lower():
                            same += 1
                    elif a1_sel is not None and a2_sel is not None and not a1_cust and not a2_cust:
                        if a1_sel == a2_sel:
                            same += 1
            
            percentage = int((same / total) * 100) if total > 0 else 0
            result_msg = f"🎯 نتیجه نهایی:\n\n"
            result_msg += f"تعداد سوالات: {total}\n"
            result_msg += f"جواب‌های یکسان: {same}\n"
            result_msg += f"همخوانی: {percentage}%"
            
            await ctx.bot.send_message(match_info[0], result_msg)
            await ctx.bot.send_message(match_info[1], result_msg)

def main():
    keep_alive()
    app = Application.builder().token(TOKEN).build()
    
    add_question_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^➕ افزودن سوال$"), handle_add_question)],
        states={
            WAITING_QUESTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_question)],
            WAITING_OPTIONS: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_options)],
        },
        fallbacks=[CommandHandler("cancel", cancel_conversation)],
    )
    
    msg_user_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^✉️ پیام به کاربر$"), handle_msg_to_user)],
        states={
            WAITING_MSG_USER_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_user_id)],
            WAITING_MSG_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_message_text)],
        },
        fallbacks=[CommandHandler("cancel", cancel_conversation)],
    )
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("add_question", add_q))
    app.add_handler(CommandHandler("list_users", list_u))
    app.add_handler(CommandHandler("msg_to_user", msg_u))
    app.add_handler(add_question_conv)
    app.add_handler(msg_user_conv)
    app.add_handler(MessageHandler(filters.Regex("^👥 لیست کاربران$"), handle_list_users))
    app.add_handler(MessageHandler(filters.Regex("^❌ بستن منو$"), handle_close_menu))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.run_polling()

if __name__ == "__main__":
    main()
