from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌲 Поход в Лес (Бои)", callback_data="forest")],
        [InlineKeyboardButton(text="🏢 Мой Бизнес", callback_data="business_menu")],
        [InlineKeyboardButton(text="💊 Лечиться (200 💰)", callback_data="heal")]
    ])