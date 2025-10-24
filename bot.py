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

async def cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "invite":
        await q.edit_message_text(f"https://t.me/{ctx.bot.username}?start=ref123")
    elif q.data == "random":
        await q.edit_message_text("به‌زودی …")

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
  
