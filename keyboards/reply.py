from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def bottom_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="⛏ Фарм")],
            [KeyboardButton(text="🛒 Магазин"), KeyboardButton(text="⚔️ Арена (PvP)")],
            [KeyboardButton(text="🐲 Босс"), KeyboardButton(text="📜 Квесты")],
            [KeyboardButton(text="📱 Главное меню"), KeyboardButton(text="🎲 Таверна")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Выбери действие..."
    )