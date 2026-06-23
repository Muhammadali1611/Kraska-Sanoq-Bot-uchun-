"""
Admin handlerlari: yangi xodim tasdiqlash (agent ismini biriktirish bilan),
klent/tovar qo'shish-o'chirish, xodimlar, sanashni tuzatish/o'chirish.
"""
import datetime as dt

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

import database as db
import keyboards as kb
from states import AddUser, AddClient, AddProduct, DelClient, EditCount
from h_common import PENDING, show_main_menu

router = Router()


async def _is_admin(uid):
    u = await db.get_user(uid)
    return u and u["role"] == "admin"


# ===================== TASDIQLASH (so'rov) =====================
@router.callback_query(F.data.startswith("appr:agent:"))
async def approve_agent(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    uid = int(call.data.split(":")[2])
    agents = await db.get_agent_names()
    if not agents:
        await call.answer("Avval agentli klent yuklanishi kerak", show_alert=True)
        return
    await call.message.edit_text(
        f"{call.message.text}\n\n👤 Qaysi agent? (ID {uid})",
        reply_markup=kb.agent_names_kb(agents, f"setag:{uid}"))
    await call.answer()


@router.callback_query(F.data.startswith("setag:"))
async def set_agent_name(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    _, uid_s, idx_s = call.data.split(":")
    uid = int(uid_s)
    agents = await db.get_agent_names()
    agent_name = agents[int(idx_s)]
    await db.add_user(uid, agent_name, "agent", added_by=call.from_user.id)
    PENDING.pop(uid, None)
    await call.message.edit_text(f"✅ {agent_name} (agent) qo'shildi.")
    try:
        await call.bot.send_message(uid, f"✅ Tasdiqlandingiz! Siz — agent <b>{agent_name}</b>.\n/start bosing.")
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("appr:manager:"))
async def approve_manager(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    uid = int(call.data.split(":")[2])
    name = PENDING.get(uid, "Menejer")
    await db.add_user(uid, name, "manager", added_by=call.from_user.id)
    PENDING.pop(uid, None)
    await call.message.edit_text(f"✅ {name} (menejer) qo'shildi.")
    try:
        await call.bot.send_message(uid, "✅ Tasdiqlandingiz! Siz — menejer.\n/start bosing.")
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("appr:no:"))
async def approve_no(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    uid = int(call.data.split(":")[2])
    PENDING.pop(uid, None)
    await call.message.edit_text("❌ Rad etildi.")
    await call.answer()


# ===================== QO'LDA AGENT/MENEJER QO'SHISH =====================
@router.message(F.text == kb.BTN_ADD_AGENT)
async def add_agent_start(message: Message, state: FSMContext):
    if not await _is_admin(message.from_user.id):
        return
    await state.set_state(AddUser.waiting_id)
    await state.update_data(new_role="agent")
    await message.answer("Agentning Telegram ID sini yuboring:", reply_markup=kb.cancel_menu())


@router.message(F.text == kb.BTN_ADD_MANAGER)
async def add_manager_start(message: Message, state: FSMContext):
    if not await _is_admin(message.from_user.id):
        return
    await state.set_state(AddUser.waiting_id)
    await state.update_data(new_role="manager")
    await message.answer("Menejerning Telegram ID sini yuboring:", reply_markup=kb.cancel_menu())


@router.message(AddUser.waiting_id, F.text)
async def add_user_id(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    txt = message.text.strip()
    if not txt.isdigit():
        await message.answer("ID faqat raqamlardan iborat. Qayta yuboring:")
        return
    uid = int(txt)
    d = await state.get_data()
    await state.set_state(AddUser.waiting_name)
    await state.update_data(new_id=uid)
    rol = "Agent" if d["new_role"] == "agent" else "Menejer"
    await message.answer(f"{rol} ismini yozing (yangi yoki mavjud agent ismi):")


@router.callback_query(F.data.startswith("auag:"))
async def add_user_agent_name(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    if not d.get("new_id"):
        await call.answer(); return
    agents = await db.get_agent_names()
    agent_name = agents[int(call.data.split(":")[1])]
    await db.add_user(d["new_id"], agent_name, "agent", added_by=call.from_user.id)
    await state.clear()
    await call.message.edit_text(f"✅ {agent_name} (agent) qo'shildi.")
    try:
        await call.bot.send_message(d["new_id"], f"✅ Siz agent <b>{agent_name}</b> sifatida qo'shildingiz. /start")
    except Exception:
        pass
    await call.answer()


@router.message(AddUser.waiting_name, F.text)
async def add_user_name(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    d = await state.get_data()
    role = d.get("new_role", "manager")
    name = message.text.strip()
    await db.add_user(d["new_id"], name, role, added_by=message.from_user.id)
    await state.clear()
    user = await db.get_user(message.from_user.id)
    rl = "agent" if role == "agent" else "menejer"
    await message.answer(f"✅ {name} ({rl}) qo'shildi.", reply_markup=kb.main_menu(user["role"]))
    try:
        await message.bot.send_message(d["new_id"], f"✅ Siz {rl} sifatida qo'shildingiz. /start bosing.")
    except Exception:
        pass


# ===================== XODIMLAR =====================
@router.message(F.text == kb.BTN_STAFF)
async def staff_list(message: Message):
    if not await _is_admin(message.from_user.id):
        return
    users = await db.get_all_users()
    non_admin = [u for u in users if u["role"] != "admin"]
    if not non_admin:
        await message.answer("Hozircha agent/menejer yo'q. «➕ Agent qo'shish» orqali qo'shing.")
        return
    lines = ["🧑‍💼 <b>Xodimlar:</b>"]
    for u in users:
        lines.append(f"• {u['full_name']} — {u['role']} (ID {u['id']})")
    await message.answer("\n".join(lines), reply_markup=kb.staff_kb(non_admin))


@router.callback_query(F.data.startswith("staff:del:"))
async def staff_delete(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    uid = int(call.data.split(":")[2])
    await db.delete_user(uid)
    await call.message.edit_text("🗑 O'chirildi.")
    await call.answer()


# ===================== KLENT QO'SHISH =====================
@router.message(F.text == kb.BTN_ADD_CLIENT)
async def add_client_start(message: Message, state: FSMContext):
    if not await _is_admin(message.from_user.id):
        return
    await state.set_state(AddClient.waiting_name)
    await message.answer("Yangi klent nomi:", reply_markup=kb.cancel_menu())


@router.message(AddClient.waiting_name, F.text)
async def add_client_name(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    await state.update_data(name=message.text.strip())
    await state.set_state(AddClient.waiting_region)
    await message.answer("Tuman (region):")


@router.message(AddClient.waiting_region, F.text)
async def add_client_region(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    await state.update_data(region=message.text.strip())
    agents = await db.get_agent_names()
    await state.set_state(AddClient.waiting_agent)
    await message.answer("Qaysi agentga biriktiramiz?", reply_markup=kb.agent_names_kb(agents, "acag"))


@router.callback_query(AddClient.waiting_agent, F.data.startswith("acag:"))
async def add_client_agent(call: CallbackQuery, state: FSMContext):
    agents = await db.get_agent_names()
    agent_name = agents[int(call.data.split(":")[1])]
    d = await state.get_data()
    await db.add_client(d["name"], region=d["region"], agent_name=agent_name)
    await state.clear()
    user = await db.get_user(call.from_user.id)
    await call.message.edit_text(
        f"✅ Klent qo'shildi:\n{d['name']} — {d['region']} — agent: {agent_name}")
    await call.message.answer("Asosiy menyu", reply_markup=kb.main_menu(user["role"]))
    await call.answer()


# ===================== KLENT O'CHIRISH =====================
@router.message(F.text == kb.BTN_DEL_CLIENT)
async def del_client_start(message: Message, state: FSMContext):
    if not await _is_admin(message.from_user.id):
        return
    await state.set_state(DelClient.waiting)
    await message.answer("O'chiriladigan klent ismini yozing:", reply_markup=kb.cancel_menu())


@router.message(DelClient.waiting, F.text)
async def del_client_search(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    clients = await db.search_clients(message.text.strip())
    if not clients:
        await message.answer("Topilmadi. Qayta yozing:")
        return
    await state.clear()
    await message.answer("O'chirish uchun tanlang:", reply_markup=kb.clients_kb(clients, "delc", 0))


@router.callback_query(F.data.startswith("delc:cl:"))
async def del_client_confirm(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    cid = int(call.data.split(":")[2])
    client = await db.get_client(cid)
    await call.message.edit_text(
        f"O'chirilsinmi?\n🏬 {client['name']}",
        reply_markup=kb.confirm_kb("delcc", cid))
    await call.answer()


@router.callback_query(F.data.startswith("delcc:yes:"))
async def del_client_yes(call: CallbackQuery):
    cid = int(call.data.split(":")[2])
    await db.delete_client(cid)
    await call.message.edit_text("🗑 Klent o'chirildi (tarix saqlanadi).")
    await call.answer()


@router.callback_query(F.data.startswith("delcc:no:"))
async def del_client_no(call: CallbackQuery):
    await call.message.edit_text("Bekor qilindi.")
    await call.answer()


# ===================== TOVAR QO'SHISH / O'CHIRISH =====================
@router.message(F.text == kb.BTN_ADD_PRODUCT)
async def add_product_start(message: Message, state: FSMContext):
    if not await _is_admin(message.from_user.id):
        return
    await state.set_state(AddProduct.waiting_name)
    await message.answer("Yangi tovar nomi:", reply_markup=kb.cancel_menu())


@router.message(AddProduct.waiting_name, F.text)
async def add_product_name(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    await state.update_data(name=message.text.strip())
    await state.set_state(AddProduct.waiting_price)
    await message.answer("Narxi (so'm, faqat son):")


@router.message(AddProduct.waiting_price, F.text)
async def add_product_price(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    txt = message.text.strip().replace(" ", "").replace(",", "")
    if not txt.isdigit():
        await message.answer("Narx faqat son. Qayta yozing:")
        return
    d = await state.get_data()
    await db.add_product(d["name"], "dona", float(txt))
    await state.clear()
    user = await db.get_user(message.from_user.id)
    await message.answer(f"✅ Tovar qo'shildi: {d['name']} — {int(txt):,} so'm",
                         reply_markup=kb.main_menu(user["role"]))


@router.message(F.text == kb.BTN_DEL_PRODUCT)
async def del_product_start(message: Message):
    if not await _is_admin(message.from_user.id):
        return
    products = await db.get_products()
    await message.answer("O'chiriladigan tovarni tanlang:", reply_markup=kb.products_del_kb(products))


@router.callback_query(F.data.startswith("delp:pr:"))
async def del_product_confirm(call: CallbackQuery):
    if not await _is_admin(call.from_user.id):
        await call.answer(); return
    pid = int(call.data.split(":")[2])
    p = await db.get_product(pid)
    await call.message.edit_text(f"O'chirilsinmi?\n📦 {p['name']}",
                                 reply_markup=kb.confirm_kb("delpc", pid))
    await call.answer()


@router.callback_query(F.data.startswith("delpc:yes:"))
async def del_product_yes(call: CallbackQuery):
    pid = int(call.data.split(":")[2])
    await db.delete_product(pid)
    await call.message.edit_text("🗑 Tovar o'chirildi.")
    await call.answer()


@router.callback_query(F.data.startswith("delpc:no:"))
async def del_product_no(call: CallbackQuery):
    await call.message.edit_text("Bekor qilindi.")
    await call.answer()


# ===================== SANASHNI TUZATISH =====================
@router.message(F.text == kb.BTN_EDIT_COUNT)
async def edit_start(message: Message, state: FSMContext):
    user = await db.get_user(message.from_user.id)
    if not user:
        return
    scope = user["full_name"] if user["role"] == "agent" else None
    await state.set_state(EditCount.searching)
    await state.update_data(edit_scope=scope)
    await message.answer("Tuzatiladigan klent ismini yozing:", reply_markup=kb.cancel_menu())


async def _is_staff_uid(uid):
    u = await db.get_user(uid)
    return u and u["role"] in ("admin", "manager")


@router.message(EditCount.searching, F.text)
async def edit_search(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    d = await state.get_data()
    clients = await db.search_clients(message.text.strip(), agent_name=d.get("edit_scope"))
    if not clients:
        await message.answer("Topilmadi. Qayta yozing:")
        return
    await state.set_state(EditCount.choosing_session)
    await message.answer("Klentni tanlang:", reply_markup=kb.clients_kb(clients, "edcl", 0))


@router.callback_query(EditCount.choosing_session, F.data.startswith("edcl:cl:"))
async def edit_pick_client(call: CallbackQuery, state: FSMContext):
    cid = int(call.data.split(":")[2])
    sessions = await db.get_client_recent_counts(cid, limit=6)
    if not sessions:
        await call.message.edit_text("Bu klentda sanash yo'q.")
        await call.answer(); return
    await call.message.edit_text("Qaysi sanashni tuzatamiz?", reply_markup=kb.sessions_kb(sessions))
    await call.answer()


@router.callback_query(EditCount.choosing_session, F.data.startswith("edcl:pg:"))
async def edit_client_page(call: CallbackQuery):
    await call.answer()


@router.callback_query(F.data.startswith("edit:cs:"))
async def edit_session(call: CallbackQuery, state: FSMContext):
    count_id = int(call.data.split(":")[2])
    c = await db.get_count_by_id(count_id)
    await call.message.edit_text(
        f"🗓 {c['count_date']} — {c['client_name']}\nNima qilamiz?",
        reply_markup=kb.edit_actions_kb(count_id))
    await call.answer()


@router.callback_query(F.data.startswith("edit:del:"))
async def edit_delete(call: CallbackQuery, state: FSMContext):
    count_id = int(call.data.split(":")[2])
    await db.delete_count(count_id)
    await state.clear()
    await call.message.edit_text("🗑 Sanash o'chirildi.")
    await call.answer()


@router.callback_query(F.data.startswith("edit:fix:"))
async def edit_fix(call: CallbackQuery, state: FSMContext):
    count_id = int(call.data.split(":")[2])
    c = await db.get_count_by_id(count_id)
    recent = await db.get_client_recent_counts(c["client_id"], limit=20)
    items = next((s["items"] for s in recent if s["id"] == count_id), [])
    if not items:
        await call.answer("Tovar yo'q", show_alert=True); return
    await call.message.edit_text("Qaysi tovarni tuzatamiz?",
                                 reply_markup=kb.count_items_edit_kb(items, count_id))
    await call.answer()


@router.callback_query(F.data.startswith("edit:it:"))
async def edit_item(call: CallbackQuery, state: FSMContext):
    _, _, count_id, product_id = call.data.split(":")
    await state.set_state(EditCount.entering_qty)
    await state.update_data(count_id=int(count_id), product_id=int(product_id))
    p = await db.get_product(int(product_id))
    await call.message.answer(f"<b>{p['name']}</b> — yangi qoldiq sonini yozing:",
                              reply_markup=kb.cancel_menu())
    await call.answer()


@router.message(EditCount.entering_qty, F.text)
async def edit_item_qty(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    txt = message.text.strip().replace(",", ".").replace(" ", "")
    try:
        qty = float(txt)
    except ValueError:
        await message.answer("Faqat son kiriting:")
        return
    d = await state.get_data()
    await db.update_count_item(d["count_id"], d["product_id"], qty)
    await state.clear()
    user = await db.get_user(message.from_user.id)
    await message.answer(f"✅ Tuzatildi: {qty:g}", reply_markup=kb.main_menu(user["role"]))
