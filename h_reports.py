"""
Hisobotlar: Kunlik Excel, Oylik Excel (3 varaq), Tezkor tahlil.
Sana/oy ni tugmadan tanlash YOKI qo'lda yozish mumkin (masalan 2026-06-15).
"""
import calendar
import datetime as dt

import aiosqlite
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import (Message, CallbackQuery, BufferedInputFile,
                           InlineKeyboardMarkup, InlineKeyboardButton)

import database as db
import keyboards as kb
import analytics
import excel_report as xls
from states import ReportDate

router = Router()

OY_NOM = {1: "Yanvar", 2: "Fevral", 3: "Mart", 4: "Aprel", 5: "May", 6: "Iyun",
          7: "Iyul", 8: "Avgust", 9: "Sentabr", 10: "Oktabr", 11: "Noyabr", 12: "Dekabr"}


async def _is_staff(uid):
    u = await db.get_user(uid)
    return u and u["role"] in ("admin", "manager")


async def _dates_with_counts(limit=8):
    async with aiosqlite.connect(db.DB_PATH) as con:
        con.row_factory = aiosqlite.Row
        cur = await con.execute(
            "SELECT DISTINCT count_date FROM counts ORDER BY count_date DESC LIMIT ?", (limit,))
        return [r["count_date"] for r in await cur.fetchall()]


async def _months_with_counts(limit=8):
    async with aiosqlite.connect(db.DB_PATH) as con:
        con.row_factory = aiosqlite.Row
        cur = await con.execute(
            "SELECT DISTINCT substr(count_date,1,7) m FROM counts ORDER BY m DESC LIMIT ?", (limit,))
        return [r["m"] for r in await cur.fetchall()]


# ==================== KUNLIK ====================
async def _send_daily(target, date_str):
    rows = await db.get_counts_by_date(date_str)
    if not rows:
        await target.answer(f"📅 {date_str}: bu kunda sanash yo'q.")
        return
    data = xls.build_daily_report(date_str, rows)
    await target.answer_document(
        BufferedInputFile(data, filename=f"kunlik_{date_str}.xlsx"),
        caption=f"📊 Kunlik sanash — {date_str}")


@router.message(F.text == kb.BTN_DAILY)
async def daily_menu(message: Message):
    if not await _is_staff(message.from_user.id):
        return
    today = dt.date.today()
    yest = today - dt.timedelta(days=1)
    ts, ys = today.strftime("%Y-%m-%d"), yest.strftime("%Y-%m-%d")
    rows = [[InlineKeyboardButton(text="📅 Bugun", callback_data=f"rep:day:{ts}"),
             InlineKeyboardButton(text="📅 Kecha", callback_data=f"rep:day:{ys}")]]
    for d in await _dates_with_counts():
        if d in (ts, ys):
            continue
        rows.append([InlineKeyboardButton(text=d, callback_data=f"rep:day:{d}")])
    rows.append([InlineKeyboardButton(text="✏️ Boshqa sana yozish", callback_data="rep:dayinput")])
    await message.answer("📊 Kunlik hisobot — qaysi kun?",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.startswith("rep:day:"))
async def daily_send(call: CallbackQuery):
    if not await _is_staff(call.from_user.id):
        await call.answer(); return
    date_str = call.data.split(":", 2)[2]
    await call.answer("Tayyorlanmoqda...")
    await _send_daily(call.message, date_str)


@router.callback_query(F.data == "rep:dayinput")
async def daily_input_ask(call: CallbackQuery, state: FSMContext):
    if not await _is_staff(call.from_user.id):
        await call.answer(); return
    await state.set_state(ReportDate.waiting_daily)
    await call.message.answer("Sanani yozing (masalan 2026-06-15):", reply_markup=kb.cancel_menu())
    await call.answer()


@router.message(ReportDate.waiting_daily, F.text)
async def daily_input_get(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    s = message.text.strip()
    try:
        dt.datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        await message.answer("Format noto'g'ri. YYYY-MM-DD ko'rinishida yozing (masalan 2026-06-15):")
        return
    await state.clear()
    user = await db.get_user(message.from_user.id)
    await _send_daily(message, s)
    await message.answer("Asosiy menyu", reply_markup=kb.main_menu(user["role"]))


# ==================== OYLIK ====================
async def _send_monthly(target, year, month):
    start = f"{year:04d}-{month:02d}-01"
    end = f"{year:04d}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"
    rows = await db.get_counts_in_period(start, end)
    if not rows:
        await target.answer(f"📆 {OY_NOM[month]} {year}: bu oyda sanash yo'q.")
        return
    title = f"{OY_NOM[month]} {year}"
    data = xls.build_monthly_report(title, rows)
    await target.answer_document(
        BufferedInputFile(data, filename=f"oylik_{year}_{month:02d}.xlsx"),
        caption=f"📈 Oylik hisobot — {title}")


@router.message(F.text == kb.BTN_MONTHLY)
async def monthly_menu(message: Message):
    if not await _is_staff(message.from_user.id):
        return
    today = dt.date.today()
    shu = today.strftime("%Y-%m")
    prev_m = (today.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    rows = [[InlineKeyboardButton(text="📆 Shu oy", callback_data=f"rep:mon:{shu}"),
             InlineKeyboardButton(text="📆 O'tgan oy", callback_data=f"rep:mon:{prev_m}")]]
    for m in await _months_with_counts():
        if m in (shu, prev_m):
            continue
        y, mm = m.split("-")
        rows.append([InlineKeyboardButton(text=f"{OY_NOM[int(mm)]} {y}", callback_data=f"rep:mon:{m}")])
    rows.append([InlineKeyboardButton(text="✏️ Boshqa oy yozish", callback_data="rep:moninput")])
    await message.answer("📈 Oylik hisobot — qaysi oy?",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.startswith("rep:mon:"))
async def monthly_send(call: CallbackQuery):
    if not await _is_staff(call.from_user.id):
        await call.answer(); return
    m = call.data.split(":", 2)[2]  # YYYY-MM
    await call.answer("Tayyorlanmoqda...")
    await _send_monthly(call.message, int(m[:4]), int(m[5:7]))


@router.callback_query(F.data == "rep:moninput")
async def monthly_input_ask(call: CallbackQuery, state: FSMContext):
    if not await _is_staff(call.from_user.id):
        await call.answer(); return
    await state.set_state(ReportDate.waiting_monthly)
    await call.message.answer("Oyni yozing (masalan 2026-06):", reply_markup=kb.cancel_menu())
    await call.answer()


@router.message(ReportDate.waiting_monthly, F.text)
async def monthly_input_get(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    s = message.text.strip()
    try:
        d = dt.datetime.strptime(s, "%Y-%m")
    except ValueError:
        await message.answer("Format noto'g'ri. YYYY-MM ko'rinishida yozing (masalan 2026-06):")
        return
    await state.clear()
    user = await db.get_user(message.from_user.id)
    await _send_monthly(message, d.year, d.month)
    await message.answer("Asosiy menyu", reply_markup=kb.main_menu(user["role"]))


# ==================== TEZKOR TAHLIL ====================
@router.message(F.text == kb.BTN_ANALYZE)
async def quick_analysis(message: Message):
    if not await _is_staff(message.from_user.id):
        return
    end = dt.date.today()
    start = end - dt.timedelta(days=45)
    rows = await db.get_counts_in_period(start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"))
    if not rows:
        await message.answer("So'nggi 45 kunda sanash yo'q.")
        return
    res = analytics.analyze_period(rows)
    buckets = {"tez": [], "sekin": [], "qotgan": [], "yangi_klent": [], "normal": []}
    for cid, a in res.items():
        buckets.get(a["status"], buckets["normal"]).append(a)

    lines = ["📉 <b>Tezkor tahlil</b> (45 kun)\n"]
    def blok(code, sarlavha):
        items = buckets.get(code, [])
        if not items:
            return
        lines.append(f"\n<b>{sarlavha}</b> ({len(items)}):")
        for a in sorted(items, key=lambda x: -x["sold_value"])[:10]:
            extra = ""
            if a["sold_units"]:
                extra = f" — sotildi {a['sold_units']:g}"
            if a["cover_days"]:
                extra += f", qoplama ~{a['cover_days']:.0f} kun"
            lines.append(f"• {a['client_name']}{extra}")
    blok("tez", "🟢 Tez sotyapti")
    blok("sekin", "🟠 Sekin sotyapti")
    blok("qotgan", "🔴 Qotib qolgan")
    blok("yangi_klent", "🔵 Yangi (1 marta)")

    await message.answer("\n".join(lines)[:4000])
