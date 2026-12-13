"""Магазины услуг: Telegram Stars, NFT и подарки, другое.
Один код, четыре отдельных бота (по токену на каждый). Витрина наполняется админом кнопками.
Бот принимает заказы и ведёт их в Orders. Он НЕ покупает и НЕ переводит ничего сам: выдачу делает человек после подтверждённой оплаты."""
import os
from aiogram import Router, F
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
import re
import db
from common import kb, esc, show, notify_admins, ADMIN_IDS
from config import MEDIA_DIR
from i18n import t, LANGS, get_lang, set_lang

CATS = {
    "stars": ("⭐ Telegram Stars", "⭐ Telegram Stars"),
    "nft": ("🎁 NFT и подарки", "🎁 NFT & gifts"),
    "other": ("🧩 Другое", "🧩 Other"),
}


class Buy(StatesGroup):
    qty = State()
    dest = State()


class Custom(StatesGroup):
    text = State()
    dest = State()


class AddOffer(StatesGroup):
    title_ru = State()
    title_en = State()
    desc_ru = State()
    desc_en = State()
    price = State()


class Photo(StatesGroup):
    wait = State()


class Reply(StatesGroup):
    wait = State()


def build(cat):
    r = Router()
    bot_key = {"stars": "stars", "nft": "nft", "other": "shop"}[cat]

    def lang_kb():
        return kb([[(n, f"lg:{k}") for k, n in LANGS.items()]], home=False)

    async def menu(bot, uid, lang):
        li = 0 if lang == "ru" else 1
        rows = [[(t(lang, "btn_catalog"), "sh:cat"), (t(lang, "btn_custom"), "sh:custom")],
                [(t(lang, "btn_support"), "sh:sup"), (t(lang, "btn_lang"), "sh:lang")]]
        if uid in ADMIN_IDS:
            rows.append([("⚙️ Витрина (админ)", "ad:menu")])
        await show(bot, uid, "shop_menu", f"<b>{CATS[cat][li]}</b>\n" + t(lang, "shop_menu"), kb(rows, home=False))

    async def entry(bot, uid):
        lang = await get_lang(uid)
        if not lang:
            return await show(bot, uid, "shop_welcome", "🌐 " + t("ru", "choose_lang") + " / " + t("en", "choose_lang"), lang_kb())
        c = await db.one("SELECT consent FROM clients WHERE id=?", (uid,))
        if not (c and c["consent"]):
            return await show(bot, uid, "shop_welcome", t(lang, "consent"), kb([[(t(lang, "agree"), "sh:ok")]], home=False))
        await menu(bot, uid, lang)

    @r.message(CommandStart())
    async def start(m: Message, command: CommandObject, state: FSMContext):
        await state.clear()
        ref = command.args
        if ref and re.fullmatch(r"[tv]\d{1,12}", ref):
            await db.run("INSERT INTO clients(id,name,username,ref) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET ref=excluded.ref",
                         (m.from_user.id, m.from_user.full_name, m.from_user.username, ref))
        await entry(m.bot, m.from_user.id)

    @r.callback_query(F.data.startswith("lg:"))
    async def lang(cb: CallbackQuery):
        await cb.answer()
        await set_lang(cb.from_user.id, cb.from_user.full_name, cb.from_user.username, cb.data[3:])
        await entry(cb.bot, cb.from_user.id)

    @r.callback_query(F.data == "sh:lang")
    async def chg(cb: CallbackQuery):
        await cb.answer()
        await cb.message.answer("🌐", reply_markup=lang_kb())

    @r.callback_query(F.data == "sh:ok")
    async def ok(cb: CallbackQuery):
        await cb.answer()
        await db.run("UPDATE clients SET consent=1 WHERE id=?", (cb.from_user.id,))
        await menu(cb.bot, cb.from_user.id, await get_lang(cb.from_user.id) or "ru")

    @r.callback_query(F.data == "home")
    async def home(cb: CallbackQuery, state: FSMContext):
        await state.clear()
        await cb.answer()
        await menu(cb.bot, cb.from_user.id, await get_lang(cb.from_user.id) or "ru")

    # ---------- каталог ----------
    @r.callback_query(F.data == "sh:cat")
    async def catalog(cb: CallbackQuery):
        await cb.answer()
        lang = await get_lang(cb.from_user.id) or "ru"
        rows = await db.q("SELECT * FROM offers WHERE category=? AND active=1 ORDER BY id DESC LIMIT 30", (cat,))
        if not rows:
            return await cb.message.answer(t(lang, "no_offers"), reply_markup=kb([[(t(lang, "btn_custom"), "sh:custom")]]))
        await cb.message.answer(t(lang, "btn_catalog"), reply_markup=kb(
            [[(f"{o['title_' + lang] or o['title_ru']} · {o['price']}", f"of:{o['id']}")] for o in rows]))

    @r.callback_query(F.data.startswith("of:"))
    async def offer(cb: CallbackQuery):
        await cb.answer()
        lang = await get_lang(cb.from_user.id) or "ru"
        o = await db.one("SELECT * FROM offers WHERE id=?", (int(cb.data[3:]),))
        if not o:
            return
        text = f"<b>{esc(o['title_' + lang] or o['title_ru'])}</b>\n{esc(o['desc_' + lang] or o['desc_ru'] or '')}\n\n{t(lang, 'price')}: <b>{esc(o['price'])}</b>"
        await show(cb.bot, cb.from_user.id, f"offer_{o['id']}", text, kb([[(t(lang, "btn_buy"), f"by:{o['id']}")]]))

    @r.callback_query(F.data.startswith("by:"))
    async def buy(cb: CallbackQuery, state: FSMContext):
        await cb.answer()
        lang = await get_lang(cb.from_user.id) or "ru"
        await state.set_state(Buy.qty)
        await state.update_data(oid=int(cb.data[3:]))
        await cb.message.answer(t(lang, "ask_qty"))

    @r.message(Buy.qty, F.text)
    async def qty(m: Message, state: FSMContext):
        lang = await get_lang(m.from_user.id) or "ru"
        await state.update_data(qty=m.text[:200])
        await state.set_state(Buy.dest)
        await m.answer(t(lang, "ask_dest"))

    async def make_order(m, title, detail, dest):
        uid = m.from_user.id
        lang = await get_lang(uid) or "ru"
        c = await db.one("SELECT ref FROM clients WHERE id=?", (uid,))
        ref = (c or {}).get("ref")
        oid = await db.run("INSERT INTO orders(client,service,descr,status,client_chat,lang,ref) VALUES(?,?,?,'new',?,?,?)",
                           (f"{m.from_user.full_name} (@{m.from_user.username or '-'})", "S-OTH",
                            f"[{cat}] {title}\n{detail}\nДоставка: {dest}\nЯзык клиента: {lang}", uid, lang, ref))
        await m.answer(t(lang, "shop_thanks", id=oid), reply_markup=kb([[(t(lang, "back"), "home")]], home=False))
        await notify_admins(f"🛒 Заказ #{oid} ({CATS[cat][0]})\n{esc(title)}\n{esc(detail)}\nДоставка: {esc(dest)}\nЯзык: {lang}, источник: {ref or 'прямой'}\n\n"
                            "Ведите его в Orders. Выдача только после подтверждённой оплаты.", kb([[("💬 Написать клиенту", f"rp:{uid}")]], home=False), bot_key=bot_key)

    @r.message(Buy.dest, F.text)
    async def dest(m: Message, state: FSMContext):
        d = await state.get_data()
        await state.clear()
        o = await db.one("SELECT * FROM offers WHERE id=?", (d["oid"],))
        await make_order(m, o["title_ru"] if o else "?", f"Количество/детали: {d['qty']}\nЦена по витрине: {o['price'] if o else '?'}", m.text[:200])

    @r.callback_query(F.data == "sh:custom")
    async def custom(cb: CallbackQuery, state: FSMContext):
        await cb.answer()
        lang = await get_lang(cb.from_user.id) or "ru"
        await state.set_state(Custom.text)
        await cb.message.answer(t(lang, "custom_ask"))

    @r.message(Custom.text, F.text)
    async def custom_text(m: Message, state: FSMContext):
        lang = await get_lang(m.from_user.id) or "ru"
        d0 = await state.get_data()
        if d0.get("support"):
            await state.clear()
            tid = await db.run("INSERT INTO tickets(client_id,text) VALUES(?,?)", (m.from_user.id, m.text[:1000]))
            await m.answer(t(lang, "support_ok", id=tid), reply_markup=kb([[(t(lang, "back"), "home")]], home=False))
            return await notify_admins(f"🆘 Обращение #{tid} ({CATS[cat][0]}, язык {lang})\n{esc(m.text[:800])}",
                                       kb([[("💬 Ответить клиенту", f"rp:{m.from_user.id}")]], home=False), bot_key=bot_key)
        await state.update_data(text=m.text[:500])
        await state.set_state(Custom.dest)
        await m.answer(t(lang, "ask_dest"))

    @r.message(Custom.dest, F.text)
    async def custom_dest(m: Message, state: FSMContext):
        d = await state.get_data()
        await state.clear()
        await make_order(m, "Свой запрос", d["text"], m.text[:200])

    @r.callback_query(F.data == "sh:sup")
    async def sup(cb: CallbackQuery, state: FSMContext):
        await cb.answer()
        lang = await get_lang(cb.from_user.id) or "ru"
        await state.set_state(Custom.text)
        await state.update_data(support=True)
        await cb.message.answer(t(lang, "support_ask"))

    # ---------- админ: связь с клиентом ----------
    @r.callback_query(F.data.startswith("rp:"))
    async def reply_start(cb: CallbackQuery, state: FSMContext):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await cb.answer()
        await state.set_state(Reply.wait)
        await state.update_data(to=int(cb.data[3:]))
        await cb.message.answer("Напишите сообщение клиенту:")

    @r.message(Reply.wait, F.text, ~F.text.startswith("/"))
    async def reply_send(m: Message, state: FSMContext):
        if m.from_user.id not in ADMIN_IDS:
            return
        to = (await state.get_data())["to"]
        await state.clear()
        try:
            await m.bot.send_message(to, esc(m.text))
            await m.answer("✅ Отправлено.")
        except Exception:
            await m.answer("⚠️ Не удалось отправить (клиент мог заблокировать бота).")

    # ---------- админ: витрина ----------
    @r.callback_query(F.data == "ad:menu")
    async def admin(cb: CallbackQuery, state: FSMContext):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await state.clear()
        await cb.answer()
        rows = await db.q("SELECT * FROM offers WHERE category=? ORDER BY id DESC LIMIT 30", (cat,))
        btns = [[("➕ Добавить оффер", "ad:add")]] + [[(f"{'✅' if o['active'] else '⏸'} #{o['id']} {o['title_ru'][:30]} · {o['price']}", f"ao:{o['id']}")] for o in rows]
        await show(cb.bot, cb.from_user.id, "shop_admin", f"⚙️ <b>Витрина: {CATS[cat][0]}</b>\nПишите только реальные цены и условия.", kb(btns))

    @r.callback_query(F.data == "ad:add")
    async def add(cb: CallbackQuery, state: FSMContext):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await cb.answer()
        await state.set_state(AddOffer.title_ru)
        await cb.message.answer("Название оффера по-русски:")

    @r.message(AddOffer.title_ru, F.text)
    async def a1(m: Message, state: FSMContext):
        await state.update_data(title_ru=m.text[:80]); await state.set_state(AddOffer.title_en); await m.answer("Название по-английски:")

    @r.message(AddOffer.title_en, F.text)
    async def a2(m: Message, state: FSMContext):
        await state.update_data(title_en=m.text[:80]); await state.set_state(AddOffer.desc_ru); await m.answer("Описание по-русски (условия, сроки выдачи):")

    @r.message(AddOffer.desc_ru, F.text)
    async def a3(m: Message, state: FSMContext):
        await state.update_data(desc_ru=m.text[:600]); await state.set_state(AddOffer.desc_en); await m.answer("Описание по-английски:")

    @r.message(AddOffer.desc_en, F.text)
    async def a4(m: Message, state: FSMContext):
        await state.update_data(desc_en=m.text[:600]); await state.set_state(AddOffer.price); await m.answer("Цена текстом (например: 25 USDT или «от 1.2 USDT за 100 Stars»):")

    @r.message(AddOffer.price, F.text)
    async def a5(m: Message, state: FSMContext):
        d = await state.get_data()
        await state.clear()
        oid = await db.run("INSERT INTO offers(category,title_ru,title_en,desc_ru,desc_en,price) VALUES(?,?,?,?,?,?)",
                           (cat, d["title_ru"], d["title_en"], d["desc_ru"], d["desc_en"], m.text[:80]))
        await db.audit(m.from_user.id, f"offer {oid} added ({cat})")
        await m.answer(f"✅ Оффер #{oid} добавлен.", reply_markup=kb([[("⚙️ К витрине", "ad:menu")]]))

    @r.callback_query(F.data.startswith("ao:"))
    async def offer_admin(cb: CallbackQuery):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await cb.answer()
        oid = int(cb.data[3:])
        o = await db.one("SELECT * FROM offers WHERE id=?", (oid,))
        await show(cb.bot, cb.from_user.id, f"offer_{oid}", f"<b>#{oid} {esc(o['title_ru'])}</b>\n{esc(o['desc_ru'] or '')}\nЦена: {esc(o['price'])}\nВитрина: {'показывается' if o['active'] else 'скрыт'}",
                   kb([[("🙈 Скрыть / показать", f"at:{oid}"), ("🗑 Удалить", f"ax:{oid}")], [("📷 Фото оффера", f"ap:{oid}")]]))

    @r.callback_query(F.data.startswith("at:"))
    async def toggle(cb: CallbackQuery):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await db.run("UPDATE offers SET active=1-active WHERE id=?", (int(cb.data[3:]),))
        await cb.answer("Готово", show_alert=True)

    @r.callback_query(F.data.startswith("ax:"))
    async def delete(cb: CallbackQuery):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await db.run("DELETE FROM offers WHERE id=?", (int(cb.data[3:]),))
        await db.run("DELETE FROM media WHERE key=?", (f"offer_{cb.data[3:]}",))
        await cb.answer("Удалено", show_alert=True)

    @r.callback_query(F.data.startswith("ap:"))
    async def photo_ask(cb: CallbackQuery, state: FSMContext):
        if cb.from_user.id not in ADMIN_IDS:
            return await cb.answer("Только админ", show_alert=True)
        await cb.answer()
        await state.set_state(Photo.wait)
        await state.update_data(oid=int(cb.data[3:]))
        await cb.message.answer("Пришлите фото оффера или ссылку https://…")

    @r.message(Photo.wait, F.photo)
    async def photo_save(m: Message, state: FSMContext):
        oid = (await state.get_data())["oid"]
        path = os.path.join(MEDIA_DIR, f"offer_{oid}.jpg")
        await m.bot.download(m.photo[-1], destination=path)
        await db.run("INSERT INTO media(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (f"offer_{oid}", path))
        await state.clear()
        await m.answer("✅ Фото сохранено.", reply_markup=kb([[("⚙️ К витрине", "ad:menu")]]))

    @r.message(Photo.wait, F.text, ~F.text.startswith("/"))
    async def photo_url(m: Message, state: FSMContext):
        if not m.text.startswith("http"):
            return await m.answer("Нужна ссылка https://… или фото.")
        oid = (await state.get_data())["oid"]
        await db.run("INSERT INTO media(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (f"offer_{oid}", m.text.strip()))
        await state.clear()
        await m.answer("✅ Ссылка сохранена.", reply_markup=kb([[("⚙️ К витрине", "ad:menu")]]))

    return [r]
