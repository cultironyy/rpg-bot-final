import asyncio
from aiogram import Bot, Dispatcher
from database.requests import async_main
from handlers.user_commands import router 

TOKEN = "8912807965:AAHEEQIgTrq2_xuy8aQ6h5XmvMzAorZmQlI"

async def main():
    await async_main()
    bot = Bot(token=TOKEN)
    dp = Dispatcher()
    
    dp.include_router(router) 
    
    print("Бот запущен и база данных готова!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())