import asyncio
import aiosqlite
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode

# === НАСТРОЙКИ ===
# Токен будет браться из переменной окружения (на Railway)
import os
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("❌ Переменная окружения BOT_TOKEN не задана!")

DB_PATH = "invites.db"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Инициализация базы
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS invites (
                inviter_id INTEGER,
                inviter_username TEXT,
                invited_id INTEGER UNIQUE,
                joined_at TEXT
            )
        """)
        await db.commit()

# Обработка новых участников
@dp.message()
async def handle_new_members(message: types.Message):
    if message.chat.type not in ["group", "supergroup"]:
        return

    if not message.new_chat_members:
        return

    for new_user in message.new_chat_members:
        # Игнорируем ботов и самого бота
        if new_user.is_bot or new_user.id == bot.id:
            continue

        # Кто добавил — это отправитель сообщения "добавил в группу"
        inviter = message.from_user
        inviter_id = inviter.id
        invited_id = new_user.id
        username = inviter.username or f"user{inviter_id}"

        # Сохраняем в БД (игнорируем дубли по invited_id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO invites (inviter_id, inviter_username, invited_id, joined_at) VALUES (?, ?, ?, ?)",
                (inviter_id, username, invited_id, datetime.utcnow().isoformat())
            )
            await db.commit()

        # Отправляем приветствие в ЛС
        try:
            await bot.send_message(
                chat_id=invited_id,
                text=(
                    "👋 Привет! Добро пожаловать в нашу группу!\n\n"
                    "Рады видеть тебя с нами!\n\n"
                    "Хочешь узнать, сколько друзей *ты* пригласил? Напиши в группу:\n"
                    "`/myinvites`"
                ),
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            print(f"Не отправлено ЛС {invited_id}: {e}")

# Команда: сколько я пригласил?
@dp.message(lambda msg: msg.text and msg.text.lower() == "/myinvites")
async def my_invites(message: types.Message):
    user_id = message.from_user.id
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM invites WHERE inviter_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            count = row[0] if row else 0
    await message.reply(f"👥 Вы пригласили: *{count}* человек", parse_mode=ParseMode.MARKDOWN)

# Команда: топ приглашателей
@dp.message(lambda msg: msg.text and msg.text.lower() == "/top")
async def top_invites(message: types.Message):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT inviter_username, COUNT(*) as cnt
            FROM invites
            GROUP BY inviter_id
            ORDER BY cnt DESC
            LIMIT 10
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await message.reply("📊 Пока никто никого не пригласил.")
        return

    text = "🏆 *Топ приглашателей:*\n\n"
    medals = ["🥇", "🥈", "🥉"] + [""] * 7
    for i, (username, count) in enumerate(rows):
        medal = medals[i] if i < 3 else ""
        text += f"{medal} @{username} — *{count}*\n"

    await message.reply(text, parse_mode=ParseMode.MARKDOWN)

# Запуск
async def main():
    await init_db()
    print("✅ Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())