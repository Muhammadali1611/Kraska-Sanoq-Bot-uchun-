"""
Umumiy handlerlar: /start, rol menyusi, yangi foydalanuvchi so'rovi, /id, bekor qilish.
"""
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import database as db
import keyboards as kb

router = Router()

# Ro'yxatdan o'tmagan foydalanuvchi so'rovlari: {telegram_id: ism}
PENDING = {}

ROLE_LABEL = {"admin": "Admin", "manager": "Menejer", "agent": "Agent"}


async def show_main_menu(message: Message, user: dict):
    label = ROLE_LABEL.get(user["role"], user["role"])
    extra = ""
    if user["role"] == "agent":
        n = len(await db.get_clients(agent_name=user["full_name"]))
        extra = f"\nSizning klentlaringiz: {n} ta"
    await message.answer(
        f"Asosiy menyu — <b>{user['full_name']}</b> ({label}){extra}",
        reply_markup=kb.main_menu(user["role"]))


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    user = await db.get_user(uid)
    if user:
        await message.answer(f"Salom, <b>{user['full_name']}</b>! 👋")
        await show_main_menu(message, user)
        return

    # Ro'yxatdan o'tmagan — adminga so'rov yuboramiz
    name = message.from_user.full_name or "Noma'lum"
    PENDING[uid] = name
    admins = await db.get_all_admins()
    sent = False
    for a in admins:
        try:
            await message.bot.send_message(
                a["id"],
                f"🆕 <b>Yangi so'rov</b>\nIsm: {name}\nID: <code>{uid}</code>\n\nKim sifatida qo'shamiz?",
                reply_markup=kb.approve_kb(uid))
            sent = True
        except Exception:
            pass
    if sent:
        await message.answer(
            "So'rovingiz adminga yuborildi. Tasdiqlangach sizga xabar keladi.\n"
            f"Sizning ID: <code>{uid}</code>")
    else:
        await message.answer(
            "Hozircha admin yo'q. Adminga shu ID ni yuboring:\n"
            f"<code>{uid}</code>")


@router.message(Command("id"))
async def cmd_id(message: Message):
    await message.answer(f"Sizning ID: <code>{message.from_user.id}</code>")


@router.message(F.text == kb.BTN_CANCEL)
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    user = await db.get_user(message.from_user.id)
    if user:
        await message.answer("❌ Bekor qilindi.", reply_markup=kb.main_menu(user["role"]))
    else:
        await message.answer("❌ Bekor qilindi.")
