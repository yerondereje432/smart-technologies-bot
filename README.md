# Sedecia Technologies SmartBot

An advanced Telegram learning assistant powered by Gemini. It combines conversational AI tutoring, structured technology lessons, quizzes, multilingual responses, learner profiles, premium access, and operational admin tools.

## Highlights

- Context-aware AI conversation with per-user memory
- English, Amharic, and Afaan Oromoo response preferences
- 10 technology learning paths and interactive mini-lessons
- Quiz scoring, accuracy, and daily learning streaks
- Atomic daily limits (safe even when messages arrive together)
- Premium plans with automatic expiration
- Trusted free-learning resources and user feedback
- Group-chat support that responds only to mentions/replies
- Admin analytics, account upgrades, user list, and broadcast
- SQLite migrations from the original bot database
- AI request retries, timeouts, safety settings, and usage refunds on failure
- Telegram command menu and inline dashboard

## Setup

1. Use Python 3.10 or newer.
2. Create a bot with [@BotFather](https://t.me/BotFather) and obtain a token.
3. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/app/apikey).
4. Install and configure:

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with real values
python bot.py
```

The bot uses Telegram long polling, so no public web server is required.

## User commands

| Command | Purpose |
|---|---|
| `/menu` | Interactive dashboard |
| `/ask <question>` | Ask the contextual AI tutor |
| `/learn` | Browse guided technology topics |
| `/quiz` | Answer a random practice question |
| `/profile` | View plan, allowance, quiz score, and streak |
| `/language` | Select English, Amharic, or Afaan Oromoo |
| `/resources` | Open trusted free courses |
| `/fact` | Generate a technology fact |
| `/clear` | Clear conversation memory |
| `/feedback [message]` | Rate the bot or leave feedback |
| `/premium` | Show payment and activation instructions |

In a private chat, normal text is treated as a question. In a group, the bot responds only when mentioned or when a user replies to one of its messages.

## Admin commands

Admin IDs are configured in `ADMIN_IDS` as comma-separated numeric Telegram IDs.

- `/stats` — user, premium, daily active, and usage totals
- `/users` — recent user list
- `/upgrade USER_ID [DAYS]` — enable Premium (default: 30 days)
- `/downgrade USER_ID` — disable Premium
- `/broadcast MESSAGE` — send an announcement to all users

Telegram broadcasts are intentionally throttled. For a very large audience, use a durable job queue rather than polling.

## Data and privacy

The SQLite database stores Telegram IDs/profile labels, usage, language, quiz results, feedback, and up to 20 recent conversation turns. Only the most recent 8 turns are sent to Gemini for free users (14 for Premium). `/clear` deletes a user's saved conversation context.

Do not commit `.env` or production databases. Both are ignored by Git. Back up `users.db` before major deployments.

## Deployment

Run under a process manager so the bot restarts after failures. Example systemd command:

```ini
ExecStart=/path/to/venv/bin/python /path/to/repo/bot.py
Restart=always
RestartSec=5
```

Only one polling instance should use a Telegram token at a time. For container deployments, mount the directory containing `users.db` as persistent storage.

## Validation

```bash
python -m unittest discover -s tests -v
python -m py_compile bot.py
```
