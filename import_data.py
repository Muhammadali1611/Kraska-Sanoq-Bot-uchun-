"""
Kraska klent va tovar bazasini Excel fayllardan yuklaydi.

Fayllar:
    data/tovarlar.xlsx   — A: tovar nomi, B: narx
    data/klentlar.xlsx   — A: tuman, B: klent nomi, C: agent

Qoidalar:
    • Agentsiz klentlar KIRITILMAYDI.
    • "KRASKA" sarlavha qatori o'tkazib yuboriladi.

Ishlatish:  python import_data.py   (yoki bot ishga tushganda avtomatik)
"""
import asyncio
import re

from openpyxl import load_workbook

import database as db
from config import DATA_DIR

PRODUCT_UNIT = "dona"

# Agent ismlarini bир xil ko'rinishga keltirish
_AGENT_NORM = {"sardorbek": "Sardorbek", "islomjon": "Islomjon", "baxtiyorjon": "Baxtiyorjon"}


def _norm_agent(a: str) -> str:
    a = (a or "").strip()
    return _AGENT_NORM.get(a.lower(), a)


def parse_products(path):
    wb = load_workbook(path, data_only=True)
    ws = wb.worksheets[0]
    out = []
    for r in range(1, ws.max_row + 1):
        name = ws.cell(r, 1).value
        price = ws.cell(r, 2).value
        if not name or str(name).strip() == "":
            continue
        num = int(re.sub(r"[^\d]", "", str(price or "0")) or 0)
        out.append((str(name).strip(), float(num)))
    return out


def parse_clients(path):
    """A: tuman, B: nom, C: agent. Agentsizlar tashlanadi."""
    wb = load_workbook(path, data_only=True)
    ws = wb.worksheets[0]
    out = []
    for r in range(1, ws.max_row + 1):
        tuman = ws.cell(r, 1).value
        name = ws.cell(r, 2).value
        agent = ws.cell(r, 3).value
        if not name or str(name).strip() == "":
            continue
        nm = str(name).strip()
        if nm.upper().replace(" ", "") == "KRASKA":   # sarlavha
            continue
        ag = _norm_agent(str(agent) if agent else "")
        if not ag:                                     # agentsiz -> tashlab ketamiz
            continue
        out.append((nm, (str(tuman).strip() if tuman else "Boshqa"), ag))
    return out


async def run_import(verbose=True):
    await db.init_db()
    products = parse_products(DATA_DIR / "tovarlar.xlsx")
    clients = parse_clients(DATA_DIR / "klentlar.xlsx")

    existing_clients = {c["name"] for c in await db.get_clients()}
    existing_products = {p["name"] for p in await db.get_products()}

    added_p = 0
    for name, price in products:
        if name not in existing_products:
            await db.add_product(name, PRODUCT_UNIT, price)
            added_p += 1

    added_c = 0
    for name, region, agent in clients:
        if name not in existing_clients:
            await db.add_client(name, region=region, agent_name=agent)
            added_c += 1

    if verbose:
        regions = await db.get_regions()
        agents = await db.get_agent_names()
        print(f"✅ Tovarlar: {added_p} ta qo'shildi (jami {await db.count_products()})")
        print(f"✅ Klentlar: {added_c} ta qo'shildi (jami {await db.count_clients()})")
        print(f"✅ Agentlar: {', '.join(agents)}")
        print(f"✅ Tumanlar: {len(regions)} ta")
    return added_p, added_c


async def ensure_base_data():
    """Baza bo'sh bo'lsa (yangi Railway volume) — avtomatik to'ldiradi."""
    await db.init_db()
    if await db.count_products() == 0 or await db.count_clients() == 0:
        try:
            await run_import(verbose=False)
        except Exception as e:
            print("Auto-import o'tmadi:", e)


if __name__ == "__main__":
    asyncio.run(run_import())
