"""
Smart Technologies Telegram Bot
AI-powered educational bot using Google Gemini (Free)
With SQLite user tracking and daily question limits
"""

import os
import logging
import random
import requests
import asyncio
import sqlite3
from datetime import datetime, date
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

FREE_DAILY_LIMIT = 10

SYSTEM_PROMPT = """You are SmartBot, an enthusiastic and friendly AI tutor for the Smart Technologies channel.
Your mission is to educate students (ages 13-25) about future technologies including AI, robotics, space exploration, innovation, and digital technology.
- Keep explanations clear, engaging, and age-appropriate
- Use analogies and real-world examples students can relate to
- Add emojis to make responses lively
- Keep responses concise (under 350 words) unless a deep dive is requested
- At the end of explanations, add a quick Fun Fact or suggest a related topic
- Do NOT use markdown symbols like ** or ## in your responses
"""

TOPICS = {
    "ai": "🤖 Artificial Intelligence",
    "robotics": "🦾 Robotics",
    "space": "🚀 Space Exploration",
    "innovation": "💡 Innovation & Startups",
    "digital": "💻 Digital Technology",
    "blockchain": "🔗 Blockchain & Web3",
    "biotech": "🧬 Biotechnology",
    "cybersecurity": "🔐 Cybersecurity",
}

QUIZ_QUESTIONS = [
    {
        "q": "What does 'AI' stand for?",
        "options": ["Automated Internet", "Artificial Intelligence", "Advanced Integration", "Automatic Input"],
        "answer": 1,
        "explanation": "AI stands for Artificial Intelligence — the simulation of human-like intelligence by machines! 🤖",
    },
    {
        "q": "Which planet has the most moons?",
        "options": ["Jupiter", "Saturn", "Uranus", "Neptune"],
        "answer": 1,
        "explanation": "Saturn currently holds the record with 146 confirmed moons! 🪐",
    },
    {
        "q": "What language is most used to build AI models?",
        "options": ["Java", "C++", "Python", "JavaScript"],
        "answer": 2,
        "explanation": "Python dominates AI/ML development thanks to libraries like TensorFlow and PyTorch! 🐍",
    },
    {
        "q": "What does 'IoT' stand for?",
        "options": ["Internet of Technology", "Input/Output Terminal", "Internet of Things", "Interface of Tools"],
        "answer": 2,
        "explanation": "IoT = Internet of Things! Everyday objects connected to the internet. 📡",
    },
    {
        "q": "Which company launched the first reusable orbital rocket?",
        "options": ["NASA", "Blue Origin", "SpaceX", "Boeing"],
        "answer": 2,
        "explanation": "SpaceX made history with the Falcon 9's reusable first-stage boosters! 🚀",
    },
    {
        "q": "What does 'VR' stand for?",
        "options": ["Virtual Reality", "Visual Resolution", "Variable Rate", "Vector Rendering"],
        "answer": 0,
        "explanation": "VR = Virtual Reality! It immerses users in a computer-generated environment. 🥽",
    },
]

# ── Database ──────────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            questions_today INTEGER DEFAULT 0,
            last_question_date TEXT,
            is_premium INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def get_user(user_id: int):
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = c.fetchone()
    conn.close()
    return user

def register_user(user_id: int, username: str, first_name: str):
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("""
        INSERT OR IGNORE INTO users (user_id, username, first_name, questions_today, last_question_date, is_premium)
        VALUES (?, ?, ?, 0, ?, 0)
    """, (user_id, username, first_name, str(date.today())))
    conn.commit()
    conn.close()

def can_ask_question(user_id: int) -> tuple[bool, int]:
    """Returns (can_ask, remaining_questions)"""
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT questions_today, last_question_date, is_premium FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()

    if not row:
        return True, FREE_DAILY_LIMIT

    questions_today, last_date, is_premium = row

    if is_premium:
        return True, 999

    # Reset count if it's a new day
    if last_date != str(date.today()):
        reset_daily_count(user_id)
        return True, FREE_DAILY_LIMIT

    remaining = FREE_DAILY_LIMIT - questions_today
    return remaining > 0, max(0, remaining)

def increment_question_count(user_id: int):
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    today = str(date.today())
    c.execute("""
        UPDATE users
        SET questions_today = CASE
            WHEN last_question_date = ? THEN questions_today + 1
            ELSE 1
        END,
        last_question_date = ?
        WHERE user_id = ?
    """, (today, today, user_id))
    conn.commit()
    conn.close()

def reset_daily_count(user_id: int):
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("UPDATE users SET questions_today = 0, last_question_date = ? WHERE user_id = ?",
              (str(date.today()), user_id))
    conn.commit()
    conn.close()

# ── Helpers ───────────────────────────────────────────────────────────────────

def ask_gemini(prompt: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": prompt}]}]
    }
    response = requests.post(url, json=body)
    data = response.json()
    if "candidates" not in data:
        return f"⚠️ AI error: {data.get('error', {}).get('message', 'Unknown error')}"
    return data["candidates"][0]["content"]["parts"][0]["text"]

def limit_reached_message(user_id: int) -> str:
    return (
        "⛔ You've used all 10 free questions for today!\n\n"
        "Your limit resets tomorrow at midnight.\n\n"
        "🌟 Coming soon: SmartBot Premium\n"
        "Get unlimited questions via Telebirr payment!\n"
        "Stay tuned for the announcement. 🚀"
    )

def build_topic_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    items = list(TOPICS.items())
    for i in range(0, len(items), 2):
        row = [InlineKeyboardButton(label, callback_data=f"topic:{key}") for key, label in items[i:i+2]]
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)

def build_quiz_keyboard(index: int) -> InlineKeyboardMarkup:
    q = QUIZ_QUESTIONS[index]
    buttons = [
        [InlineKeyboardButton(f"{chr(65+i)}. {opt}", callback_data=f"quiz:{index}:{i}")]
        for i, opt in enumerate(q["options"])
    ]
    return InlineKeyboardMarkup(buttons)

# ── Handlers ──────────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name)
    await update.message.reply_text(
        f"👋 Welcome, {user.first_name}! I'm SmartTechBot — your AI tech tutor! 🚀\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "👨‍💼 A message from our Founder & CEO:\n\n"
        "Hi! I'm Yeron Dereje, Founder & CEO of Smart Technologies. "
        "This bot was built to help students like you explore the exciting world of future technology — "
        "from AI and robotics to space exploration and beyond. "
        "I hope this becomes your go-to learning companion! 🌍✨\n\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"You have {FREE_DAILY_LIMIT} free questions per day.\n\n"
        "Here's what SmartTechBot can do:\n\n"
        "🔹 /learn — Browse technology topics\n"
        "🔹 /quiz — Test your tech knowledge\n"
        "🔹 /ask — Ask me anything about tech\n"
        "🔹 /fact — Get a random tech fact\n"
        "🔹 /status — Check your daily usage\n"
        "🔹 /help — Show all commands\n\n"
        "Or just type any question and I'll answer it! 💬"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 SmartBot Commands\n\n"
        "📚 /learn — Pick a tech topic\n"
        "🧠 /quiz — Take a quiz\n"
        "❓ /ask [question] — Ask anything\n"
        "⚡ /fact — Random tech fact\n"
        "📊 /status — Check daily usage\n"
        "🏠 /start — Welcome screen\n\n"
        "Powered by Gemini AI • Smart Technologies"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name)
    can_ask, remaining = can_ask_question(user.id)
    await update.message.reply_text(
        f"📊 Your Daily Status\n\n"
        f"Questions remaining today: {remaining}/{FREE_DAILY_LIMIT}\n"
        f"Resets: Tomorrow at midnight\n\n"
        f"{'✅ You can still ask questions!' if can_ask else '⛔ Limit reached! Come back tomorrow.'}"
    )

async def learn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 Choose a topic to explore:",
        reply_markup=build_topic_keyboard(),
    )

async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    index = random.randint(0, len(QUIZ_QUESTIONS) - 1)
    q = QUIZ_QUESTIONS[index]
    await update.message.reply_text(
        f"🧠 Tech Quiz!\n\nQ: {q['q']}\n\nChoose the correct answer:",
        reply_markup=build_quiz_keyboard(index),
    )

async def ask(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name)
    can_ask, remaining = can_ask_question(user.id)

    if not can_ask:
        await update.message.reply_text(limit_reached_message(user.id))
        return

    question = " ".join(context.args)
    if not question:
        await update.message.reply_text("❓ Example: /ask How does machine learning work?")
        return

    await update.message.reply_text(f"🔍 Thinking... ({remaining - 1} questions left today)")
    increment_question_count(user.id)
    await update.message.reply_text(ask_gemini(question))

async def fact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name)
    can_ask, remaining = can_ask_question(user.id)

    if not can_ask:
        await update.message.reply_text(limit_reached_message(user.id))
        return

    await update.message.reply_text("⚡ Loading a mind-blowing fact...")
    increment_question_count(user.id)
    result = ask_gemini("Give me one surprising tech fact. Start with an emoji. Keep it 3-5 sentences. No markdown symbols.")
    await update.message.reply_text(result)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name)
    can_ask, remaining = can_ask_question(user.id)

    if not can_ask:
        await update.message.reply_text(limit_reached_message(user.id))
        return

    await update.message.reply_text(f"💭 Thinking... ({remaining - 1} questions left today)")
    increment_question_count(user.id)
    await update.message.reply_text(ask_gemini(update.message.text))

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user = update.effective_user
    register_user(user.id, user.username or "", user.first_name)

    if data.startswith("topic:"):
        can_ask, remaining = can_ask_question(user.id)
        if not can_ask:
            await query.edit_message_text(limit_reached_message(user.id))
            return

        topic_key = data.split(":")[1]
        topic_name = TOPICS.get(topic_key, topic_key)
        await query.edit_message_text(f"📖 Loading {topic_name}...")
        increment_question_count(user.id)
        lesson = ask_gemini(
            f"Teach me about {topic_name} as a future technology. "
            "Include: a one-line definition, 3 key points, a real-world use, and what the future holds. "
            "Do not use markdown symbols like ** or ##."
        )
        back_btn = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Topics", callback_data="back:topics")]])
        await query.edit_message_text(f"📚 {topic_name}\n\n{lesson}", reply_markup=back_btn)

    elif data.startswith("quiz:") and data.count(":") == 2:
        _, q_index, chosen = data.split(":")
        q_index, chosen = int(q_index), int(chosen)
        q = QUIZ_QUESTIONS[q_index]
        correct = chosen == q["answer"]
        result = (
            f"✅ Correct!\n\n{q['q']}\n\nAnswer: {q['options'][q['answer']]}\n\n📖 {q['explanation']}"
            if correct else
            f"❌ Not quite!\n\n{q['q']}\n\nYours: {q['options'][chosen]}\n✅ Correct: {q['options'][q['answer']]}\n\n📖 {q['explanation']}"
        )
        next_btn = InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Next Question", callback_data="quiz:next")]])
        await query.edit_message_text(result, reply_markup=next_btn)

    elif data == "quiz:next":
        index = random.randint(0, len(QUIZ_QUESTIONS) - 1)
        q = QUIZ_QUESTIONS[index]
        await query.edit_message_text(
            f"🧠 Tech Quiz!\n\nQ: {q['q']}\n\nChoose the correct answer:",
            reply_markup=build_quiz_keyboard(index),
        )

    elif data == "back:topics":
        await query.edit_message_text(
            "📚 Choose a topic to explore:",
            reply_markup=build_topic_keyboard(),
        )

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error("Error:", exc_info=context.error)
    if update and update.message:
        await update.message.reply_text("⚠️ Something went wrong. Please try again!")

async def main():
    init_db()
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("learn", learn))
    app.add_handler(CommandHandler("quiz", quiz))
    app.add_handler(CommandHandler("ask", ask))
    app.add_handler(CommandHandler("fact", fact))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)
    logger.info("🚀 SmartBot is running...")
    async with app:
        await app.start()
        await app.updater.start_polling()
        await asyncio.Event().wait()
        await app.updater.stop()
        await app.stop()

if __name__ == "__main__":
    asyncio.run(main())