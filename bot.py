import os, json, sqlite3, asyncio, logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("TOKEN", "").strip()
if not TOKEN:
    raise ValueError("TOKEN environment variable is required. Please set your Telegram bot token.")
ADMIN_ID = int(os.getenv("ADMIN_ID", 458427250))

logging.basicConfig(level=logging.INFO)
conn = sqlite3.connect("bot.db", check_same_thread=False)

def init_db():
    conn.execute("""CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, chat_id INTEGER)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT, options TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS matches(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user1_id INTEGER, user2_id INTEGER, curr_q INTEGER DEFAULT 1)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS answers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INTEGER, user_id INTEGER,
        question_id INTEGER, selected INTEGER)""")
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
          [InlineKeyboardButton("🎲 جفت‌سازی تصادفی", callback_data="random")]]
    await update.message.reply_text(welcome_msg, reply_markup=InlineKeyboardMarkup(kb))

async def admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    await update.message.reply_text("پنل ادمین:\n/add_question\n/del_question\n/list_users\n/msg_to_user ID TEXT")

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
    
    kb = [[InlineKeyboardButton(opt, callback_data=f"ans_{match_id}_{q_id}_{i}")]
          for i, opt in enumerate(options)]
    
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
    
    elif q.data == "random":
        await q.edit_message_text("به‌زودی …")
    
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
            "INSERT INTO answers(match_id, user_id, question_id, selected) VALUES(?,?,?,?)",
            (match_id, user_id, question_id, selected)
        )
        conn.commit()
        
        await q.edit_message_text("✅ جواب شما ثبت شد!")
        
        both_answered = conn.execute(
            "SELECT COUNT(DISTINCT user_id) FROM answers WHERE match_id=? AND question_id=?",
            (match_id, question_id)
        ).fetchone()[0]
        
        if both_answered == 2:
            answers = conn.execute(
                "SELECT user_id, selected FROM answers WHERE match_id=? AND question_id=?",
                (match_id, question_id)
            ).fetchall()
            
            if answers[0][1] == answers[1][1]:
                match_info = conn.execute(
                    "SELECT user1_id, user2_id FROM matches WHERE id=?", (match_id,)
                ).fetchone()
                
                await ctx.bot.send_message(match_info[0], "🎉 هر دوتون جواب یکسانی دادید!")
                await ctx.bot.send_message(match_info[1], "🎉 هر دوتون جواب یکسانی دادید!")
            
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
                
                same = conn.execute(
                    """SELECT COUNT(*) FROM (
                        SELECT question_id FROM answers WHERE match_id=? 
                        GROUP BY question_id 
                        HAVING COUNT(DISTINCT selected)=1
                    )""", (match_id,)
                ).fetchone()[0]
                
                percentage = int((same / total) * 100) if total > 0 else 0
                result_msg = f"🎯 نتیجه نهایی:\n\n"
                result_msg += f"تعداد سوالات: {total}\n"
                result_msg += f"جواب‌های یکسان: {same}\n"
                result_msg += f"همخوانی: {percentage}%"
                
                await ctx.bot.send_message(match_info[0], result_msg)
                await ctx.bot.send_message(match_info[1], result_msg)

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("add_question", add_q))
    app.add_handler(CommandHandler("list_users", list_u))
    app.add_handler(CommandHandler("msg_to_user", msg_u))
    app.add_handler(CallbackQueryHandler(cb))
    app.run_polling()

if __name__ == "__main__":
    main()
  
