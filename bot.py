import os
import json
import random
import asyncio
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from dotenv import load_dotenv

# ---------------------- Переменные окружения ----------------------
load_dotenv()
TOKEN = os.environ.get("BOT_TOKEN")
OWNER_ID = int(os.environ.get("OWNER_ID"))
DAILY_BONUS = int(os.environ.get("DAILY_BONUS", 10000))

# ---------------------- JSON-хранилище ----------------------
DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"users_data": {}, "chat_access": {}}
    return data

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

data = load_data()
users_data = data["users_data"]
chat_access = data["chat_access"]

# ---------------------- Слоты ----------------------
SLOTS = [
    {"combo": "💧💧💧", "multiplier": 1, "chance": 0.2},
    {"combo": "⚡⚡⚡", "multiplier": 2, "chance": 0.18},
    {"combo": "🔮🔮🔮", "multiplier": 3, "chance": 0.15},
    {"combo": "🎰🎰🎰", "multiplier": 5, "chance": 0.07},
    {"combo": "💎💎💎", "multiplier": 10, "chance": 0.03},
]

def ensure_user(user_id, username):
    uid = str(user_id)
    if uid not in users_data:
        users_data[uid] = {"balance": 1000, "last_bonus": str(datetime.min), "username": username}
    return users_data[uid]

def random_slot():
    total = sum(s["chance"] for s in SLOTS)
    r = random.random() * (total + 0.4)
    ssum = 0
    for s in SLOTS:
        ssum += s["chance"]
        if r <= ssum:
            return s
    return {"combo": "❌❌❌", "multiplier": 0}

async def require_access(update: Update):
    chat_id = str(update.message.chat_id)
    if not chat_access.get(chat_id) and not update.message.text.startswith("/access"):
        await update.message.reply_text("❌ Сначала введите код доступа /access <код>")
        return False
    return True

# ---------------------- Команды ----------------------

# /access <код>
async def access(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.message.chat_id)
    args = context.args
    if not args:
        await update.message.reply_text("Использование: /access <код>")
        return
    if args[0] == "m5m8m1":
        chat_access[chat_id] = True
        save_data({"users_data": users_data, "chat_access": chat_access})
        await update.message.reply_text("✅ Доступ к боту получен для этого чата!")
    else:
        await update.message.reply_text("❌ Неверный код.")

# /balance
async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_access(update): return
    user = update.message.from_user
    udata = ensure_user(user.id, user.username)
    await update.message.reply_text(f"Баланс @{udata['username']}: {udata['balance']} Арктиков")
    save_data({"users_data": users_data, "chat_access": chat_access})

# /daily
async def daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_access(update): return
    user = update.message.from_user
    udata = ensure_user(user.id, user.username)
    now = datetime.now()
    last_bonus = datetime.fromisoformat(udata["last_bonus"])
    if now - last_bonus >= timedelta(days=1):
        udata["balance"] += DAILY_BONUS
        udata["last_bonus"] = now.isoformat()
        save_data({"users_data": users_data, "chat_access": chat_access})
        await update.message.reply_text(f"🎁 Бонус: +{DAILY_BONUS} Арктиков!")
    else:
        remain = timedelta(days=1) - (now - last_bonus)
        h, m, s = remain.seconds//3600, (remain.seconds%3600)//60, remain.seconds%60
        await update.message.reply_text(f"⏳ Следующий бонус через {h}ч {m}м {s}с")

# /bet <сумма> с анимацией
async def bet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_access(update): return
    user = update.message.from_user
    udata = ensure_user(user.id, user.username)

    if len(context.args) != 1:
        await update.message.reply_text("Использование: /bet <сумма>")
        return
    try:
        bet_amount = int(context.args[0])
    except:
        await update.message.reply_text("Ставка должна быть числом.")
        return
    if bet_amount <= 0 or bet_amount > udata["balance"]:
        await update.message.reply_text("Недостаточно Арктиков или неверная ставка.")
        return

    udata["balance"] -= bet_amount
    save_data({"users_data": users_data, "chat_access": chat_access})

    # Анимация слотов
    spinning = ["💧⚡🔮", "⚡🔮🎰", "🔮🎰💎", "🎰💎💧"]
    msg = await update.message.reply_text(f"🎰 Прокрутка...\n{spinning[0]}")
    for s in spinning[1:]:
        await asyncio.sleep(0.4)
        await msg.edit_text(f"🎰 Прокрутка...\n{s}")

    # Финальный результат
    slot = random_slot()
    if slot["multiplier"] > 0:
        win_amount = bet_amount * slot["multiplier"]
        udata["balance"] += win_amount
        text = f"🎰 {slot['combo']}\n🎉 Победа!\nВыигрыш: {win_amount}\nБаланс: {udata['balance']}"
    else:
        text = f"🎰 {slot['combo']}\n❌ Проигрыш\nБаланс: {udata['balance']}"

    save_data({"users_data": users_data, "chat_access": chat_access})
    await msg.edit_text(text)

# /top
async def top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_access(update): return
    top_users = sorted(users_data.values(), key=lambda x: x["balance"], reverse=True)[:5]
    msg = "🏆 Топ 5 игроков 🏆\n"
    for i, u in enumerate(top_users, 1):
        msg += f"{i}. @{u['username']} — {u['balance']}\n"
    await update.message.reply_text(msg)

# /give <@username> <сумма> OWNER_ID only
async def give(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != OWNER_ID:
        await update.message.reply_text("❌ Команда доступна только владельцу")
        return
    if len(context.args) != 2:
        await update.message.reply_text("Использование: /give @username <сумма>")
        return
    username = context.args[0].replace("@","")
    try:
        amount = int(context.args[1])
    except:
        await update.message.reply_text("Сумма должна быть числом")
        return
    target = next((v for v in users_data.values() if v["username"]==username), None)
    if not target:
        await update.message.reply_text("Пользователь не найден")
        return
    target["balance"] += amount
    save_data({"users_data": users_data, "chat_access": chat_access})
    await update.message.reply_text(f"✅ Выдано {amount} Арктиков @{username}")

# /reset OWNER_ID only
async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != OWNER_ID:
        await update.message.reply_text("❌ Команда доступна только владельцу")
        return
    for u in users_data.values():
        u["balance"] = 1000
        u["last_bonus"] = str(datetime.min)
    save_data({"users_data": users_data, "chat_access": chat_access})
    await update.message.reply_text("♻ Все балансы сброшены до 1000 Арктиков")

# /pay <@username> <сумма>
async def pay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_access(update): return
    if len(context.args)!=2:
        await update.message.reply_text("Использование: /pay @username <сумма>")
        return
    from_user = ensure_user(update.message.from_user.id, update.message.from_user.username)
    username = context.args[0].replace("@","")
    try:
        amount = int(context.args[1])
    except:
        await update.message.reply_text("Сумма должна быть числом")
        return
    if from_user["balance"] < amount:
        await update.message.reply_text("Недостаточно средств")
        return
    target = next((v for v in users_data.values() if v["username"]==username), None)
    if not target:
        await update.message.reply_text("Пользователь не найден")
        return
    from_user["balance"] -= amount
    target["balance"] += amount
    save_data({"users_data": users_data, "chat_access": chat_access})
    await update.message.reply_text(f"✅ Передано {amount} Арктиков @{username}")

# ---------------------- Запуск бота ----------------------
app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("access", access))
app.add_handler(CommandHandler("balance", balance))
app.add_handler(CommandHandler("daily", daily))
app.add_handler(CommandHandler("bet", bet))
app.add_handler(CommandHandler("top", top))
app.add_handler(CommandHandler("give", give))
app.add_handler(CommandHandler("reset", reset))
app.add_handler(CommandHandler("pay", pay))

print("Bot started...")
app.run_polling()