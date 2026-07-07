import asyncio
import json
import os
import sys
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiohttp import web

# Токен, полученный от @BotFather
API_TOKEN = '8850808787:AAE9xBMZwtdSjBjLMgBXRqQ-3ZHruzTlj4Q'

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# В облаке сохраняем локально в файл
DB_FILE = 'reminders_db.json'
REQUIRED_CLICKS = 3

def load_clicks():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_clicks(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f)

clicks_data = load_clicks()

def get_close_keyboard(current_clicks: int):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(
        text=f"❌ Закрити ({current_clicks}/{REQUIRED_CLICKS})",
        callback_data="count_click"
    ))
    return builder.as_markup()

@dp.message(Command("remind"))
async def create_reminder(message: types.Message):
    args = message.text.split(maxsplit=2)
    
    if len(args) < 3:
        await message.answer(
            "❌ **Невірний формат!**\n\n"
            "⏳ **Варіант 1 (Таймер у хвилинах):**\n"
            "`/remind 15 Випити ліки`\n\n"
            "⏰ **Варіант 2 (Будильник на точний час):**\n"
            "`/remind 14:30 Позвонити мамі`", 
            parse_mode="Markdown"
        )
        return

    time_input = args[1]
    reminder_text = args[2]
    delay_seconds = 0

    if ":" in time_input:
        try:
            target_time = datetime.strptime(time_input, "%H:%M").time()
            now = datetime.now()
            target_datetime = datetime.combine(now.date(), target_time)
            
            if target_datetime < now:
                target_datetime += timedelta(days=1)
                
            delay_seconds = (target_datetime - now).total_seconds()
            await message.answer(f"⏰ Будильник встановлено на **{time_input}** (через {int(delay_seconds // 60)} хв).", parse_mode="Markdown")
        except ValueError:
            await message.answer("❌ Невірний формат часу! Використовуйте ГГ:ХХ (наприклад, 17:45).")
            return
    else:
        try:
            minutes = int(time_input)
            delay_seconds = minutes * 60
            await message.answer(f"⏳ Таймер запущено! Нагадування прийде через **{minutes} хв**.", parse_mode="Markdown")
        except ValueError:
            await message.answer("❌ Час має бути або числом (минуты), либо у форматі ГГ:ХХ.")
            return

    await asyncio.sleep(delay_seconds)
    chat_id = message.chat.id
    msg_key = None

    while True:
        sent_message = await bot.send_message(
            chat_id=chat_id,
            text=f"🚨 🚨 🚨\n**НАГАДУВАННЯ!**\n\n{reminder_text}\n\n🚨 🚨 🚨",
            reply_markup=get_close_keyboard(0),
            parse_mode="Markdown",
            disable_notification=False
        )
        
        msg_key = str(sent_message.message_id)
        
        try:
            await bot.pin_chat_message(chat_id=chat_id, message_id=sent_message.message_id, disable_notification=False)
        except Exception:
            pass

        clicks_data[msg_key] = 0
        save_clicks(clicks_data)

        await asyncio.sleep(60)
        
        current_data = load_clicks()
        if msg_key not in current_data or current_data[msg_key] > 0:
            break
        else:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=sent_message.message_id)
            except Exception:
                pass

@dp.callback_query(lambda c: c.data == "count_click")
async def process_callback_click(callback_query: types.CallbackQuery):
    msg_id = str(callback_query.message.message_id)
    chat_id = callback_query.message.chat.id
    
    global clicks_data
    clicks_data = load_clicks()
    current_clicks = clicks_data.get(msg_id, 0) + 1
    
    if current_clicks >= REQUIRED_CLICKS:
        try:
            await bot.unpin_chat_message(chat_id=chat_id, message_id=int(msg_id))
        except Exception:
            pass
        try:
            await bot.delete_message(chat_id=chat_id, message_id=int(msg_id))
        except Exception:
            pass
        
        if msg_id in clicks_data:
            clicks_data.pop(msg_id)
        save_clicks(clicks_data)
        await callback_query.answer("Виконано і повністю закрито!")
    else:
        clicks_data[msg_id] = current_clicks
        save_clicks(clicks_data)
        
        await bot.edit_message_reply_markup(
            chat_id=chat_id,
            message_id=int(msg_id),
            reply_markup=get_close_keyboard(current_clicks)
        )
        await callback_query.answer(f"Натиснуто {current_clicks}/{REQUIRED_CLICKS}")

# Хелсчек сервер для Render
async def handle(request):
    return web.Response(text="Bot is alive")

async def main():
    # Запуск веб-сервера на порту, который требует Render
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    asyncio.create_task(site.start())
    
    # Запуск самого бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
