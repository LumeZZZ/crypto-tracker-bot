import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
import requests
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime

from config import BOT_TOKEN, DEFAULT_PAIRS, DEFAULT_INTERVAL, DEFAULT_CHANGE_PERCENT, MIN_INTERVAL, MAX_INTERVAL
from database import Database

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

db = Database()
scheduler = AsyncIOScheduler()

def get_coin_id(pair: str):
    """Конвертирует пару в ID монеты для CoinGecko"""
    mapping = {
        'BTC': 'bitcoin',
        'ETH': 'ethereum',
        'SOL': 'solana',
        'JLP': 'jlp',  # Уточните ID на CoinGecko
        'XAUT': 'tether-gold',
        'TWT': 'trust-wallet-token',
        'USDT': 'tether'
    }
    base = pair.split('/')[0]
    return mapping.get(base, base.lower())

async def get_price(pair: str):
    """Получает цену с CoinGecko"""
    try:
        coin_id = get_coin_id(pair)
        vs_currency = 'usd'
        if 'BTC' in pair and 'ETH' in pair:
            # Для ETH/BTC
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={coin_id}&vs_currencies=btc"
        else:
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={coin_id}&vs_currencies={vs_currency}"
        
        response = requests.get(url)
        data = response.json()
        
        if vs_currency == 'btc' or ('BTC' in pair and 'ETH' in pair):
            return data[coin_id]['btc']
        return data[coin_id]['usd']
    except Exception as e:
        logger.error(f"Ошибка получения цены для {pair}: {e}")
        return None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user_id = str(update.effective_user.id)
    
    # Добавляем начальные пары
    for pair in DEFAULT_PAIRS:
        db.add_pair(user_id, pair)
    
    await update.message.reply_text(
        "🤖 *Бот отслеживания криптовалют запущен!*\n\n"
        "Добавлены стандартные пары:\n"
        + "\n".join(DEFAULT_PAIRS) +
        "\n\nДоступные команды:\n"
        "/menu - Главное меню\n"
        "/pairs - Управление парами\n"
        "/settings - Настройки\n"
        "/status - Статус мониторинга",
        parse_mode='Markdown'
    )

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Главное меню"""
    keyboard = [
        [InlineKeyboardButton("📊 Управление парами", callback_data='pairs')],
        [InlineKeyboardButton("⚙️ Настройки", callback_data='settings')],
        [InlineKeyboardButton("📈 Статус", callback_data='status')],
        [InlineKeyboardButton("➕ Добавить пару", callback_data='add_pair_menu')],
        [InlineKeyboardButton("❌ Удалить пару", callback_data='remove_pair_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "🏠 *Главное меню*",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик кнопок"""
    query = update.callback_query
    await query.answer()
    
    user_id = str(update.effective_user.id)
    user_data = db.get_user(user_id)
    
    if query.data == 'pairs':
        await show_pairs(query, user_id)
    elif query.data == 'settings':
        await show_settings(query, user_id)
    elif query.data == 'status':
        await show_status(query, user_id)
    elif query.data == 'add_pair_menu':
        await query.edit_message_text(
            "Введите название пары в формате *BTC/USDT*:",
            parse_mode='Markdown'
        )
        context.user_data['waiting_for_pair'] = 'add'
    elif query.data == 'remove_pair_menu':
        await show_remove_pairs(query, user_id)
    elif query.data.startswith('toggle_'):
        pair = query.data.replace('toggle_', '')
        db.toggle_pair(user_id, pair)
        await show_pairs(query, user_id)
    elif query.data.startswith('remove_'):
        pair = query.data.replace('remove_', '')
        db.remove_pair(user_id, pair)
        await show_pairs(query, user_id)
    elif query.data == 'back_to_menu':
        await back_to_menu(query)

async def show_pairs(query, user_id):
    """Показывает список пар"""
    user_data = db.get_user(user_id)
    active_pairs = user_data['active_pairs']
    all_pairs = user_data['all_pairs']
    
    text = "📊 *Управление парами*\n\n"
    keyboard = []
    
    for pair in all_pairs:
        status = "✅" if pair in active_pairs else "❌"
        text += f"{status} {pair}\n"
        keyboard.append([
            InlineKeyboardButton(
                f"{'🔴 Выключить' if pair in active_pairs else '🟢 Включить'} {pair}",
                callback_data=f'toggle_{pair}'
            ),
            InlineKeyboardButton(
                f"❌ Удалить",
                callback_data=f'remove_{pair}'
            )
        ])
    
    keyboard.append([InlineKeyboardButton("➕ Добавить пару", callback_data='add_pair_menu')])
    keyboard.append([InlineKeyboardButton("🏠 Главное меню", callback_data='back_to_menu')])
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def show_remove_pairs(query, user_id):
    """Показывает пары для удаления"""
    user_data = db.get_user(user_id)
    all_pairs = user_data['all_pairs']
    
    keyboard = []
    for pair in all_pairs:
        keyboard.append([
            InlineKeyboardButton(f"❌ {pair}", callback_data=f'remove_{pair}')
        ])
    
    keyboard.append([InlineKeyboardButton("🏠 Главное меню", callback_data='back_to_menu')])
    
    await query.edit_message_text(
        "Выберите пару для удаления:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def show_settings(query, user_id):
    """Показывает настройки"""
    user_data = db.get_user(user_id)
    interval = user_data['interval']
    change_percent = user_data['change_percent']
    
    text = f"⚙️ *Настройки*\n\n"
    text += f"🕐 Интервал опроса: *{interval}с*\n"
    text += f"📊 Процент изменения: *{change_percent}%*\n\n"
    text += f"Доступные команды:\n"
    text += f"/interval [10-3600] - Установить интервал\n"
    text += f"/percent [0.1-50] - Установить процент изменения"
    
    keyboard = [
        [InlineKeyboardButton("🏠 Главное меню", callback_data='back_to_menu')]
    ]
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def show_status(query, user_id):
    """Показывает статус мониторинга"""
    user_data = db.get_user(user_id)
    active_pairs = user_data['active_pairs']
    
    text = f"📈 *Статус мониторинга*\n\n"
    text += f"Активные пары: *{len(active_pairs)}*\n"
    text += f"Интервал: *{user_data['interval']}с*\n"
    text += f"Порог изменения: *{user_data['change_percent']}%*\n\n"
    
    if active_pairs:
        text += "Текущие курсы:\n"
        for pair in active_pairs:
            price = db.get_price(pair)
            if price:
                text += f"• {pair}: *${price:.2f}*\n"
            else:
                text += f"• {pair}: *Загрузка...*\n"
    
    keyboard = [
        [InlineKeyboardButton("🔄 Обновить", callback_data='status')],
        [InlineKeyboardButton("🏠 Главное меню", callback_data='back_to_menu')]
    ]
    
    await query.edit_message_text(
        text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def back_to_menu(query):
    """Возврат в главное меню"""
    keyboard = [
        [InlineKeyboardButton("📊 Управление парами", callback_data='pairs')],
        [InlineKeyboardButton("⚙️ Настройки", callback_data='settings')],
        [InlineKeyboardButton("📈 Статус", callback_data='status')],
        [InlineKeyboardButton("➕ Добавить пару", callback_data='add_pair_menu')],
        [InlineKeyboardButton("❌ Удалить пару", callback_data='remove_pair_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "🏠 *Главное меню*",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    if 'waiting_for_pair' in context.user_data:
        user_id = str(update.effective_user.id)
        pair = update.message.text.upper().strip()
        
        if '/' in pair and len(pair.split('/')) == 2:
            db.add_pair(user_id, pair)
            await update.message.reply_text(f"✅ Пара {pair} успешно добавлена!")
        else:
            await update.message.reply_text(
                "❌ Неверный формат. Используйте формат BTC/USDT"
            )
        
        del context.user_data['waiting_for_pair']
        await menu(update, context)

async def set_interval(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Установка интервала опроса"""
    user_id = str(update.effective_user.id)
    
    try:
        interval = int(context.args[0])
        if MIN_INTERVAL <= interval <= MAX_INTERVAL:
            db.set_interval(user_id, interval)
            await update.message.reply_text(f"✅ Интервал опроса установлен: {interval}с")
        else:
            await update.message.reply_text(f"❌ Интервал должен быть от {MIN_INTERVAL} до {MAX_INTERVAL}с")
    except (IndexError, ValueError):
        await update.message.reply_text(f"Использование: /interval [10-3600]")

async def set_percent(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Установка процента изменения"""
    user_id = str(update.effective_user.id)
    
    try:
        percent = float(context.args[0])
        if 0.1 <= percent <= 50:
            db.set_change_percent(user_id, percent)
            await update.message.reply_text(f"✅ Процент изменения установлен: {percent}%")
        else:
            await update.message.reply_text("❌ Процент должен быть от 0.1 до 50")
    except (IndexError, ValueError):
        await update.message.reply_text("Использование: /percent [0.1-50]")

async def check_prices():
    """Проверка цен и отправка уведомлений"""
    users = db.data['users']
    
    for user_id, user_data in users.items():
        active_pairs = user_data['active_pairs']
        change_percent = user_data['change_percent']
        
        for pair in active_pairs:
            current_price = await get_price(pair)
            if current_price:
                db.update_price(pair, current_price)
                
                last_price = db.get_user_last_price(user_id, pair)
                
                if last_price:
                    change = abs((current_price - last_price) / last_price * 100)
                    if change >= change_percent:
                        # Отправляем уведомление
                        await send_alert(user_id, pair, last_price, current_price, change)
                
                db.update_user_last_price(user_id, pair, current_price)

async def send_alert(user_id, pair, old_price, new_price, change):
    """Отправка уведомления об изменении цены"""
    try:
        app = Application.builder().token(BOT_TOKEN).build()
        direction = "📈" if new_price > old_price else "📉"
        
        message = (
            f"{direction} *{pair}*\n"
            f"Изменился на *{change:.1f}%*\n"
            f"Старая цена: *${old_price:.2f}*\n"
            f"Новая цена: *${new_price:.2f}*"
        )
        
        await app.bot.send_message(
            chat_id=int(user_id),
            text=message,
            parse_mode='Markdown'
        )
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления: {e}")

def main():
    """Запуск бота"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Регистрируем обработчики команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("menu", menu))
    application.add_handler(CommandHandler("pairs", lambda u,c: show_pairs(None, str(u.effective_user.id))))
    application.add_handler(CommandHandler("settings", lambda u,c: show_settings(None, str(u.effective_user.id))))
    application.add_handler(CommandHandler("status", lambda u,c: show_status(None, str(u.effective_user.id))))
    application.add_handler(CommandHandler("interval", set_interval))
    application.add_handler(CommandHandler("percent", set_percent))
    
    # Обработчики кнопок и сообщений
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Запускаем планировщик
    scheduler.add_job(check_prices, 'interval', seconds=30)
    scheduler.start()
    
    # Запускаем бота
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()