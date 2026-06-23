# Kraska Sanoq Bot 🤖

Bot: **@Kraska_sanoqbot**

CP Sklad Bot'ning aynan o'zi — faqat **Kraska (BERK)** tovarlari va klentlari uchun
moslangan. Agent klentdagi tovar qoldig'ini sanaydi, bot oldingi sanash bilan
solishtirib tahlil qiladi, admin/menejer **rangli Excel hisobot** oladi.

## Asosiy farq: har agent — o'z klentlari
- Klentlarga **agent biriktirilgan** (Sardorbek / Baxtiyorjon / Islomjon).
- Agent `📋 Sanash` bossa — **faqat o'ziga tegishli** klentlar va tumanlar chiqadi.
- **Agentsiz klentlar umuman yo'q** (import paytida 111 tasi tashlab ketilgan).
- Admin/menejer hammasini ko'radi.

## Bazada (tayyor — `sklad.db`)
**12 tovar** (BERK) · **180 klent** (agentli) · **3 agent** · **28 tuman**.

## Rollar
- **Admin** (siz, 7242956193) — hammasi: hisobotlar, klent/tovar qo'shish-o'chirish,
  agent/menejer qo'shish, sanashni tuzatish.
- **Menejer** — sanash + hisobotlar + klent/tovar boshqaruvi.
- **Agent** — faqat o'z klentlarini sanaydi va qidiradi.

## Hisobotlar (siz xohlagan format)
- **📊 Kunlik** (`kunlik_sana.xlsx`) — Bugun / Kecha / istalgan sana (2026-06-15) yozib olinadi.
  : Agent · Klent · Tovar · Birlik · Qoldiq · Narx ·
  Summa · Vaqt + JAMI. Kam qolgan (≤30) qizil.
- **📈 Oylik** (`oylik_yil_oy.xlsx`) — 3 varaq: **Klent qoldiqlari** · **Tovar bo'yicha** ·
  **Batafsil sanashlar**.
- **📉 Tezkor tahlil** — 🟢 tez · 🟠 sekin · 🔴 qotgan · 🔵 yangi.

---

## Ishga tushirish

### Token
Token **`config.py` ichida bor** — sozlamasiz ishlaydi.

### Lokalda test
```bash
pip install -r requirements.txt
python bot.py
```

### Railway'ga chiqarish
1. Bu papkani GitHub'ga yuklang.
2. Railway → **New Project → Deploy from GitHub** → repo'ni tanlang.
3. (Ixtiyoriy) Variables → `ADMIN_IDS` = `7242956193`.
4. `Procfile` orqali bot o'zi ishga tushadi.

> ⚠️ `runtime.txt` **qo'ymang** — u Railway'da build'ni buzadi. Yo'qligi to'g'ri.

### ❗ Sanashlar saqlanib qolishi uchun (Railway Volume)
Railway diski har deploy'da tozalanadi — sanashlar yo'qolmasligi uchun:
1. Railway → **Settings → Volumes → New Volume**, mount path: `/data`.
2. Variables → `DB_PATH` = `/data/sklad.db`.

Bot birinchi ishga tushganda bo'sh bazani `data/` Excel'dan **avtomatik to'ldiradi**
(12 tovar + 180 klent), shuning uchun volume bo'lsa ham hammasi joyida bo'ladi.

---

## Agentlarni qo'shish
1. Agent botga **/start** bossin → adminga (sizga) so'rov keladi.
2. Siz **«Agent qil»** ni bosasiz → **qaysi agent** (Sardorbek/Baxtiyorjon/Islomjon)
   ekanini tanlaysiz.
3. Tamom — endi o'sha agent faqat o'z klentlarini ko'radi.

> Yoki «➕ Agent qo'shish» → ID → **ism yozasiz** (yangi yoki mavjud agent). Yangi agentga keyin «Klent qo'shish»da klent biriktiriladi.

## Tovar / klent o'zgartirish
- Bot ichidan: «➕ Tovar qo'shish», «➕ Klent qo'shish» (klentga agent tanlanadi), o'chirish.
- Yoki ommaviy: `data/tovarlar.xlsx` / `data/klentlar.xlsx` ni yangilab,
  `python import_data.py` ishlatasiz (mavjudlari takrorlanmaydi).

## Buyruqlar
- `/start` — menyu · `/id` — o'z ID'ingiz · «❌ Bekor qilish» — jarayonni to'xtatish

## Fayllar (hammasi bitta papkada — ichki papka YO'Q)
```
bot.py            — asosiy
config.py         — token, adminlar, sozlamalar
database.py       — SQLite (clients'ga agent_name qo'shilgan)
analytics.py      — sotuv/qotgan tahlili
excel_report.py   — kunlik + oylik (3 varaq) Excel
import_data.py    — Kraska Excel'dan baza
keyboards.py      — menyular
states.py         — FSM bosqichlari
h_common.py       — start, rol, so'rov-tasdiq
h_agent.py        — sanash, qidirish
h_reports.py      — kunlik/oylik/tahlil
h_admin.py        — klent/tovar/xodim boshqaruvi
tovarlar.xlsx     — tovar bazasi
klentlar.xlsx     — klent bazasi
sklad.db          — tayyor baza
```

> ⚠️ Endi hech qanday ichki papka yo'q — GitHub'ga **hamma faylni bittada** yuklang, papka yo'qolib qolmaydi.
