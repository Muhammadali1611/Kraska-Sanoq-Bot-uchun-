"""
Kraska Sanoq Bot — asosiy fayl.
Ishga tushirish:  python bot.py
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage

import config
import database as db
import import_data
import h_common, h_admin, h_agent, h_reports

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")


async def main():
    if not config.BOT_TOKEN or ":" not in config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN topilmadi! config.py yoki .env ni tekshiring.")

    await db.init_db()
    # Baza bo'sh bo'lsa (yangi server) — data/ dagi Excel'dan avtomatik to'ldiramiz
    await import_data.ensure_base_data()

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher(storage=MemoryStorage())

    # Router tartibi: bekor/start birinchi, keyin maxsus
    dp.include_router(h_common.router)
    dp.include_router(h_agent.router)
    dp.include_router(h_reports.router)
    dp.include_router(h_admin.router)

    me = await bot.get_me()
    logging.info("Bot ishga tushdi: @%s", me.username)
    logging.info("Klent: %s | Tovar: %s | Agentlar: %s",
                 await db.count_clients(), await db.count_products(),
                 ", ".join(await db.get_agent_names()))
    if config.ADMIN_IDS:
        logging.info("Adminlar: %s", config.ADMIN_IDS)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit) as e:
        logging.info("To'xtatildi: %s", e)
