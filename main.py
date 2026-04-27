import sqlite3
import os
import logging
from telegram import (
Update,
InlineKeyboardButton,
InlineKeyboardMarkup,
)
from telegram.ext import (
Application,
CommandHandler,
CallbackQueryHandler,
MessageHandler,
filters,
ContextTypes,
)

# ─────────────────────────────────────────────

# CONFIGURATION  ← Edit these values

# ─────────────────────────────────────────────

BOT_TOKEN = "8427401587:AAHYUksS4JJ7RovlcH2bpCoomqnnfxPNi58"
OWNER_ID = 7929296544          # Your Telegram ID
BOT_USERNAME = "dreamy_bot"   # ← Replace with your bot's @username (no @)
REFERRALS_NEEDED = 5          # Number of referrals required for Task 2

# ─────────────────────────────────────────────

# DATABASE SETUP

# ─────────────────────────────────────────────

DB_PATH = "dreamy_bot.db"

def init_db():
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("""
CREATE TABLE IF NOT EXISTS users (
user_id     INTEGER PRIMARY KEY,
username    TEXT,
full_name   TEXT,
referred_by INTEGER,          – user_id of referrer (NULL if none)
task1_done  INTEGER DEFAULT 0,
task2_done  INTEGER DEFAULT 0,
task3_done  INTEGER DEFAULT 0,
joined_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")
c.execute("""
CREATE TABLE IF NOT EXISTS referrals (
referrer_id INTEGER,
referred_id INTEGER,
PRIMARY KEY (referrer_id, referred_id)
)
""")
conn.commit()
conn.close()

def get_user(user_id):
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
row = c.fetchone()
conn.close()
return row

def upsert_user(user_id, username, full_name, referred_by=None):
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("""
INSERT INTO users (user_id, username, full_name, referred_by)
VALUES (?, ?, ?, ?)
ON CONFLICT(user_id) DO NOTHING
""", (user_id, username, full_name, referred_by))
conn.commit()
conn.close()

def set_task(user_id, task_num):
col = f"task{task_num}_done"
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute(f"UPDATE users SET {col} = 1 WHERE user_id = ?", (user_id,))
conn.commit()
conn.close()

def get_referral_count(user_id):
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id = ?", (user_id,))
count = c.fetchone()[0]
conn.close()
return count

def add_referral(referrer_id, referred_id):
"""Returns True if this referral is new."""
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
try:
c.execute(
"INSERT INTO referrals (referrer_id, referred_id) VALUES (?, ?)",
(referrer_id, referred_id),
)
conn.commit()
inserted = True
except sqlite3.IntegrityError:
inserted = False
conn.close()
return inserted

# ─────────────────────────────────────────────

# HELPERS

# ─────────────────────────────────────────────

def ref_link(user_id):
return f"https://t.me/{BOT_USERNAME}?start=ref_{user_id}"

def task1_kb():
return InlineKeyboardMarkup([[InlineKeyboardButton("✅ I have signed up", callback_data="task1_signed")]])

def task2_kb():
return InlineKeyboardMarkup([[InlineKeyboardButton("📊 Check my referrals", callback_data="task2_check")]])

def task3_kb():
return InlineKeyboardMarkup([[InlineKeyboardButton("✅ I have traded", callback_data="task3_done")]])

# ─────────────────────────────────────────────

# /start  HANDLER

# ─────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
user = update.effective_user
args = context.args  # text after /start
referred_by = None
ref_message = ""

# Check if user arrived via a referral link
if args and args[0].startswith("ref_"):
    try:
        referrer_id = int(args[0].split("_")[1])
        if referrer_id != user.id:  # can't refer yourself
            referred_by = referrer_id
            ref_message = (
                "🔗 *You joined via a referral link!*\n"
                "Your friend will get credit once you complete Task 1.\n\n"
            )
    except (ValueError, IndexError):
        pass

# Save user to DB (won't overwrite if already exists)
upsert_user(user.id, user.username, user.full_name, referred_by)

# Credit referral if valid
if referred_by:
    is_new = add_referral(referred_by, user.id)
    if is_new:
        count = get_referral_count(referred_by)
        remaining = max(0, REFERRALS_NEEDED - count)
        try:
            if remaining == 0:
                await context.bot.send_message(
                    chat_id=referred_by,
                    text=(
                        f"🎉 *Your referral of {user.full_name} was counted!*\n"
                        f"✅ You now have *{count}/{REFERRALS_NEEDED}* referrals — Task 2 complete!\n"
                        "Head back to the bot to continue to Task 3. 🚀"
                    ),
                    parse_mode="Markdown",
                )
            else:
                await context.bot.send_message(
                    chat_id=referred_by,
                    text=(
                        f"🔔 *New referral!* {user.full_name} joined via your link.\n"
                        f"You now have *{count}/{REFERRALS_NEEDED}* referrals.\n"
                        f"⏳ *{remaining} more* to go!"
                    ),
                    parse_mode="Markdown",
                )
        except Exception:
            pass  # referrer may have blocked bot

await show_main_menu(update, context, ref_message)

async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, extra=""):
user = update.effective_user
text = (
f"{extra}"
f"👋 Welcome to *Dreamy Bot*, {user.first_name}!\n\n"
"🎯 *Complete 3 tasks and earn ₦5,000!*\n\n"
"📋 *Your Tasks:*\n"
"1️⃣ Download CardCosmic & sign up\n"
"2️⃣ Refer 5 friends to this bot\n"
"3️⃣ Trade on CardCosmic → earn extra ₦5,000 bonus!\n\n"
"💰 *Total possible reward: ₦10,000*\n\n"
"Tap below to begin 👇"
)
kb = InlineKeyboardMarkup([[InlineKeyboardButton("🚀 Start Task 1", callback_data="goto_task1")]])
await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)

# ─────────────────────────────────────────────

# TASK 1

# ─────────────────────────────────────────────

async def show_task1(update: Update, context: ContextTypes.DEFAULT_TYPE):
query = update.callback_query
await query.answer()
text = (
"📱 *Task 1 — Download CardCosmic*\n\n"
"1. Download the *CardCosmic* app:\n"
"   • [Google Play Store](https://play.google.com/store/search?q=cardcosmic)\n"
"   • [Apple App Store](https://apps.apple.com/search?term=cardcosmic)\n\n"
"2. Sign up using invitation code:\n"
"   🔑 `JSEXD8`\n\n"
"Once you've signed up, tap the button below ✅"
)
await query.edit_message_text(text, parse_mode="Markdown", reply_markup=task1_kb(), disable_web_page_preview=True)

async def task1_signed(update: Update, context: ContextTypes.DEFAULT_TYPE):
query = update.callback_query
await query.answer()
await query.edit_message_text(
"📸 *Great!* Please send a *screenshot* of your CardCosmic sign-up screen as proof.\n\n"
"Our team will verify it and you'll move on to Task 2!",
parse_mode="Markdown",
)
context.user_data["awaiting_screenshot"] = True

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
user = update.effective_user
db_user = get_user(user.id)
if not db_user:
    await update.message.reply_text("Please start the bot first with /start.")
    return

task1_done = db_user[4]

if context.user_data.get("awaiting_screenshot") and not task1_done:
    # Forward screenshot to owner
    caption = (
        f"📸 *Screenshot from Task 1*\n"
        f"👤 User: {user.full_name} (@{user.username})\n"
        f"🆔 ID: `{user.id}`"
    )
    await context.bot.forward_message(
        chat_id=OWNER_ID,
        from_chat_id=update.effective_chat.id,
        message_id=update.message.message_id,
    )
    await context.bot.send_message(chat_id=OWNER_ID, text=caption, parse_mode="Markdown")

    # Mark task 1 done
    set_task(user.id, 1)
    context.user_data["awaiting_screenshot"] = False

    await update.message.reply_text(
        "✅ *Screenshot received!* Our team has been notified.\n\n"
        "👉 Let's move on to *Task 2*!",
        parse_mode="Markdown",

reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➡️ Go to Task 2", callback_data="goto_task2")]]),
    )
else:
    await update.message.reply_text("Thanks for the photo! Use /start to navigate the bot.")

# ─────────────────────────────────────────────

# TASK 2

# ─────────────────────────────────────────────

async def show_task2(update: Update, context: ContextTypes.DEFAULT_TYPE):
query = update.callback_query
user = update.effective_user
await query.answer()
db_user = get_user(user.id)
if db_user and not db_user[4]:  # task1_done == 0
    await query.edit_message_text(
        "⚠️ Please complete *Task 1* first before moving to Task 2.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Back to Task 1", callback_data="goto_task1")]]),
    )
    return

count = get_referral_count(user.id)
remaining = max(0, REFERRALS_NEEDED - count)
link = ref_link(user.id)

text = (
    f"👥 *Task 2 — Refer 5 Friends*\n\n"
    f"Share your unique link below with friends and family:\n\n"
    f"🔗 `{link}`\n\n"
    f"📊 Progress: *{count}/{REFERRALS_NEEDED}* referrals\n"
    f"⏳ *{remaining} more* to complete this task\n\n"
    f"You'll get a notification each time someone joins via your link! 🔔"
)

if remaining == 0:
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🎉 Claim Task 2 & go to Task 3", callback_data="goto_task3")]])
else:
    kb = task2_kb()

await query.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

async def task2_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
query = update.callback_query
user = update.effective_user
await query.answer()
count = get_referral_count(user.id)
remaining = max(0, REFERRALS_NEEDED - count)
link = ref_link(user.id)

if remaining == 0:
    text = (
        f"🎉 *Task 2 Complete!*\n"
        f"You have *{count}/{REFERRALS_NEEDED}* referrals — well done!\n\n"
        "Tap below to go to Task 3 👇"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("➡️ Go to Task 3", callback_data="goto_task3")]])
else:
    text = (
        f"📊 *Referral Progress: {count}/{REFERRALS_NEEDED}*\n"
        f"⏳ *{remaining} more* friends needed!\n\n"
        f"Your link:\n🔗 `{link}`\n\n"
        "Keep sharing! 💪"
    )
    kb = task2_kb()

await query.edit_message_text(text, parse_mode="Markdown", reply_markup=kb)

# ─────────────────────────────────────────────

# TASK 3

# ─────────────────────────────────────────────

async def show_task3(update: Update, context: ContextTypes.DEFAULT_TYPE):
query = update.callback_query
user = update.effective_user
await query.answer()
# Check task 2 done (enough referrals)
count = get_referral_count(user.id)
if count < REFERRALS_NEEDED:
    await query.edit_message_text(
        f"⚠️ You need *{REFERRALS_NEEDED} referrals* to unlock Task 3.\n"
        f"You currently have *{count}/{REFERRALS_NEEDED}*.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Back to Task 2", callback_data="goto_task2")]]),
    )
    return

set_task(user.id, 2)

text = (
    "💹 *Task 3 — Trade on CardCosmic*\n\n"
    "Make a trade on the CardCosmic app to unlock your *₦5,000 bonus*!\n\n"
    "🏆 *Reward breakdown:*\n"
    "• Task 1 + 2 completion → ₦5,000\n"
    "• Trading bonus → ₦5,000\n"
    "💰 *Total: ₦10,000!*\n\n"
    "Once you've made a trade, tap below ✅"
)
await query.edit_message_text(text, parse_mode="Markdown", reply_markup=task3_kb())

async def task3_done_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
query = update.callback_query
await query.answer("🎉 Task recorded!", show_alert=False)
set_task(query.from_user.id, 3)
await query.edit_message_text(
"🎊 *Congratulations!* You've completed all 3 tasks!\n\n"
"✅ Task 1 — CardCosmic sign-up\n"
"✅ Task 2 — 5 Referrals\n"
"✅ Task 3 — Trade on CardCosmic\n\n"
"💰 *Total reward: ₦10,000*\n\n"
"Our team will process your reward shortly. Thank you for participating! 🙏",
parse_mode="Markdown",

reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Task Completed", callback_data="task3_done")]]),
)

# ─────────────────────────────────────────────

# CALLBACK ROUTER

# ─────────────────────────────────────────────

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
data = update.callback_query.data
if data == "goto_task1":
await show_task1(update, context)
elif data == "task1_signed":
await task1_signed(update, context)
elif data == "goto_task2":
await show_task2(update, context)
elif data == "task2_check":
await task2_check(update, context)
elif data == "goto_task3":
await show_task3(update, context)
elif data == "task3_done":
await task3_done_cb(update, context)

# ─────────────────────────────────────────────

# MAIN

# ─────────────────────────────────────────────

def main():
logging.basicConfig(level=logging.INFO)
init_db()
app = Application.builder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(callback_router))
app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

print("🌙 Dreamy Bot is running...")
app.run_polling()

if __name__ == "__main__":
main()
