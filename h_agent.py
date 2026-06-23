"""
Sanash jarayoni (agent va menejer uchun), klent qidirish, ro'yxatlar.
Agent faqat O'ZIGA biriktirilgan klentlarni ko'radi.
"""
import datetime as dt

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

import database as db
import keyboards as kb
from states import Counting, SearchClient

router = Router()


async def _agent_scope(uid):
    """Foydalanuvchi roli bo'yicha agent filtri: agent -> o'z ismi, aks holda None."""
    user = await db.get_user(uid)
    if not user:
        return None, None
    scope = user["full_name"] if user["role"] == "agent" else None
    return user, scope


# ============ SANASH ============
@router.message(F.text == kb.BTN_COUNT)
async def count_start(message: Message, state: FSMContext):
    user, scope = await _agent_scope(message.from_user.id)
    if not user or user["role"] not in ("agent", "manager"):
        return
    regions = await db.get_regions(agent_name=scope)
    if not regions:
        await message.answer("Sizga biriktirilgan klent topilmadi.")
        return
    await state.set_state(Counting.choosing_region)
    await state.update_data(regions=[r["region"] for r in regions], scope=scope)
    await message.answer("📋 <b>Sanash</b>\nTumanni tanlang:",
                         reply_markup=kb.regions_kb(regions, "cnt"))


@router.callback_query(Counting.choosing_region, F.data == "cnt:srch")
async def count_search_mode(call: CallbackQuery, state: FSMContext):
    await state.set_state(Counting.searching)
    await call.message.edit_text("🔍 Klent ismini yozing:")
    await call.answer()


@router.message(Counting.searching, F.text)
async def count_search_input(message: Message, state: FSMContext):
    d = await state.get_data()
    clients = await db.search_clients(message.text.strip(), agent_name=d.get("scope"))
    if not clients:
        await message.answer("Topilmadi. Boshqa ism bilan urinib ko'ring:")
        return
    await state.update_data(src=("search", message.text.strip()))
    await state.set_state(Counting.choosing_client)
    await message.answer(f"{len(clients)} ta topildi. Klentni tanlang:",
                         reply_markup=kb.clients_kb(clients, "cnt", 0))


@router.callback_query(Counting.choosing_region, F.data.startswith("cnt:rg:"))
async def count_region(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    region = d["regions"][int(call.data.split(":")[2])]
    clients = await db.get_clients_by_region(region, agent_name=d.get("scope"))
    await state.update_data(src=("region", region))
    await state.set_state(Counting.choosing_client)
    await call.message.edit_text(f"📍 {region}\nKlentni tanlang:",
                                 reply_markup=kb.clients_kb(clients, "cnt", 0, back="cnt:backrg"))
    await call.answer()


async def _clients_for_src(src, scope):
    if src and src[0] == "region":
        return await db.get_clients_by_region(src[1], agent_name=scope)
    if src and src[0] == "search":
        return await db.search_clients(src[1], agent_name=scope)
    return []


@router.callback_query(Counting.choosing_client, F.data.startswith("cnt:pg:"))
async def count_client_page(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    page = int(call.data.split(":")[2])
    clients = await _clients_for_src(d.get("src"), d.get("scope"))
    back = "cnt:backrg" if d.get("src", [None])[0] == "region" else None
    await call.message.edit_reply_markup(reply_markup=kb.clients_kb(clients, "cnt", page, back=back))
    await call.answer()


@router.callback_query(Counting.choosing_client, F.data == "cnt:backrg")
async def count_back_region(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    regions = await db.get_regions(agent_name=d.get("scope"))
    await state.set_state(Counting.choosing_region)
    await call.message.edit_text("Tumanni tanlang:", reply_markup=kb.regions_kb(regions, "cnt"))
    await call.answer()


@router.callback_query(Counting.choosing_client, F.data.startswith("cnt:cl:"))
async def count_pick_client(call: CallbackQuery, state: FSMContext):
    client_id = int(call.data.split(":")[2])
    client = await db.get_client(client_id)
    products = await db.get_products()
    prev = await db.get_last_session_for_client(client_id)
    prev_items = {str(k): v for k, v in (prev["items"].items() if prev else {}.items())}
    await state.update_data(client_id=client_id, client_name=client["name"],
                            products=[dict(p) for p in products],
                            counted={}, prev_items=prev_items)
    await state.set_state(Counting.choosing_product)
    await call.message.edit_text(
        f"🏬 <b>{client['name']}</b>\nTovarni tanlang → sonini kiriting. Tugagach «💾 Saqlash»:",
        reply_markup=kb.count_loop_kb(products, {}))
    await call.answer()


@router.callback_query(F.data == "cnt:cancel")
async def count_cancel(call: CallbackQuery, state: FSMContext):
    user = await db.get_user(call.from_user.id)
    await state.clear()
    await call.message.edit_text("🚫 Bekor qilindi.")
    if user:
        await call.message.answer("Asosiy menyu", reply_markup=kb.main_menu(user["role"]))
    await call.answer()


@router.callback_query(Counting.choosing_product, F.data.startswith("cnt:pr:"))
async def count_pick_product(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    pid = int(call.data.split(":")[2])
    p = next((x for x in d["products"] if x["id"] == pid), None)
    if not p:
        await call.answer(); return
    await state.update_data(cur_pid=pid)
    await state.set_state(Counting.entering_qty)
    prev = d.get("prev_items", {}).get(str(pid))
    hint = f"\n<i>oldingi sanash: {prev:g}</i>" if prev is not None else ""
    cur = d.get("counted", {}).get(str(pid))
    curtxt = f"\n<i>hozir kiritilgan: {cur:g} (qayta yozsangiz yangilanadi)</i>" if cur is not None else ""
    await call.message.answer(
        f"<b>{p['name']}</b>\nNarx: {p['price']:,.0f} so'm\nQoldiq nechta?{hint}{curtxt}")
    await call.answer()


@router.message(Counting.entering_qty, F.text)
async def count_qty_input(message: Message, state: FSMContext):
    txt = message.text.strip().replace(",", ".").replace(" ", "")
    try:
        qty = float(txt)
        if qty < 0:
            raise ValueError
    except ValueError:
        await message.answer("Faqat son kiriting (masalan 12 yoki 12.5).")
        return
    d = await state.get_data()
    pid = d["cur_pid"]
    counted = d.get("counted", {})
    counted[str(pid)] = qty
    await state.update_data(counted=counted)
    await state.set_state(Counting.choosing_product)
    p = next((x for x in d["products"] if x["id"] == pid), None)
    await message.answer(
        f"✅ {p['name']}: <b>{qty:g}</b>\n\nYana tovar tanlang yoki «💾 Saqlash»:",
        reply_markup=kb.count_loop_kb(d["products"], counted))


@router.callback_query(Counting.choosing_product, F.data == "cnt:save")
async def count_save(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    counted = d.get("counted", {})
    if not counted:
        await call.answer("Avval hech bo'lmasa 1 ta tovar sanang", show_alert=True)
        return
    client_id = d["client_id"]
    today = dt.date.today().strftime("%Y-%m-%d")
    prev_items = d.get("prev_items", {})
    user = await db.get_user(call.from_user.id)

    count_id = await db.create_count(client_id, call.from_user.id, today)
    for pid_str, qty in counted.items():
        await db.add_count_item(count_id, int(pid_str), qty)

    lines = [f"✅ <b>{d['client_name']}</b> sanaldi ({today})\n"]
    jami = 0.0
    for p in d["products"]:
        pid_str = str(p["id"])
        if pid_str not in counted:
            continue
        new = counted[pid_str]
        jami += new * p["price"]
        old = prev_items.get(pid_str)
        if old is None:
            holat = "⚪️ birinchi"
        elif new < old:
            holat = f"🟢 sotildi {old-new:g}"
        elif new > old:
            holat = f"🔵 yangi yuk +{new-old:g}"
        else:
            holat = "🔴 o'zgarmadi"
        lines.append(f"• {p['name']}: {new:g} {p['unit']}  {holat}")
    lines.append(f"\n💰 Qoldiq qiymati: <b>{jami:,.0f} so'm</b>")

    await state.clear()
    await call.message.edit_text("\n".join(lines))
    await call.message.answer("Asosiy menyu", reply_markup=kb.main_menu(user["role"]))
    await call.answer()


# ============ KLENT QIDIRISH ============
@router.message(F.text == kb.BTN_SEARCH)
async def search_start(message: Message, state: FSMContext):
    user, scope = await _agent_scope(message.from_user.id)
    if not user:
        return
    await state.set_state(SearchClient.waiting)
    await state.update_data(scope=scope)
    await message.answer("🔍 Klent ismini yozing:", reply_markup=kb.cancel_menu())


@router.message(SearchClient.waiting, F.text)
async def search_input(message: Message, state: FSMContext):
    if message.text == kb.BTN_CANCEL:
        return
    d = await state.get_data()
    clients = await db.search_clients(message.text.strip(), agent_name=d.get("scope"))
    user = await db.get_user(message.from_user.id)
    if not clients:
        await message.answer("Topilmadi.", reply_markup=kb.main_menu(user["role"]))
        await state.clear()
        return
    await state.clear()
    await message.answer(f"{len(clients)} ta topildi:",
                         reply_markup=kb.clients_kb(clients, "info", 0))
    await message.answer("Tafsilot uchun klentni tanlang.", reply_markup=kb.main_menu(user["role"]))


@router.callback_query(F.data.startswith("info:cl:"))
async def search_card(call: CallbackQuery):
    client_id = int(call.data.split(":")[2])
    client = await db.get_client(client_id)
    sessions = await db.get_client_recent_counts(client_id, limit=1)
    txt = [f"🏬 <b>{client['name']}</b>",
           f"📍 Tuman: {client.get('region') or '—'}",
           f"👤 Agent: {client.get('agent_name') or '—'}"]
    if sessions:
        s = sessions[0]
        txt.append(f"\n🗓 Oxirgi sanash: {s['count_date']} ({s['agent_name']})")
        total = 0.0
        for it in s["items"]:
            total += it["quantity"] * it["price"]
            txt.append(f"• {it['product_name']}: {it['quantity']:g} {it['unit']}")
        txt.append(f"💰 Qiymat: <b>{total:,.0f} so'm</b>")
    else:
        txt.append("\nHali sanalmagan.")
    await call.message.answer("\n".join(txt))
    await call.answer()


@router.callback_query(F.data.startswith("info:pg:"))
async def search_card_page(call: CallbackQuery):
    await call.answer()


# ============ RO'YXATLAR ============
@router.message(F.text == kb.BTN_CLIENTS)
async def list_clients(message: Message):
    user, scope = await _agent_scope(message.from_user.id)
    if not user:
        return
    regions = await db.get_regions(agent_name=scope)
    total = sum(r["cnt"] for r in regions)
    lines = [f"👥 <b>Klentlar: {total} ta</b>\n"]
    for r in regions:
        lines.append(f"• {r['region']}: {r['cnt']}")
    await message.answer("\n".join(lines))


@router.message(F.text == kb.BTN_PRODUCTS)
async def list_products(message: Message):
    user = await db.get_user(message.from_user.id)
    if not user:
        return
    products = await db.get_products()
    lines = [f"📦 <b>Tovarlar: {len(products)} ta</b>\n"]
    for p in products:
        lines.append(f"• {p['name']} — {p['price']:,.0f} so'm")
    await message.answer("\n".join(lines))
