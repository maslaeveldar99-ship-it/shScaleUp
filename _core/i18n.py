"""Тексты клиентских ботов. Чтобы добавить язык (например es, de, uk), добавьте его в LANGS и в каждую запись T."""
import db

LANGS = {"ru": "🇷🇺 Русский", "en": "🇬🇧 English"}

T = {
    "choose_lang": {"ru": "Выберите язык:", "en": "Choose your language:"},
    "consent": {
        "ru": "👋 Добро пожаловать в SCALEUP.\n\nЧтобы принять заявку, нам нужно обработать ваши контактные данные только для связи по вашему вопросу. Нажимая «Согласен», вы подтверждаете согласие на это.",
        "en": "👋 Welcome to SCALEUP.\n\nTo process your request we need to use your contact details only to get back to you about it. By tapping “I agree” you confirm your consent."},
    "agree": {"ru": "✅ Согласен", "en": "✅ I agree"},
    "menu": {"ru": "👋 <b>SCALEUP</b>\nПомогаем бизнесу привлекать клиентов, автоматизировать процессы и делать контент. Чем помочь?",
             "en": "👋 <b>SCALEUP</b>\nWe help businesses get customers, automate processes and create content. How can we help?"},
    "btn_order": {"ru": "📝 Заказать услугу", "en": "📝 Order a service"},
    "btn_support": {"ru": "🆘 Поддержка", "en": "🆘 Support"},
    "btn_lang": {"ru": "🌐 Язык", "en": "🌐 Language"},
    "choose_service": {"ru": "Какая услуга интересует?", "en": "Which service are you interested in?"},
    "describe": {"ru": "Коротко опишите задачу и цель:", "en": "Briefly describe your task and goal:"},
    "contact": {"ru": "Как с вами связаться? (имя, компания, удобный контакт)", "en": "How can we reach you? (name, company, preferred contact)"},
    "thanks_order": {
        "ru": "✅ Заявка принята. Менеджер свяжется с вами. Цену и сроки подтверждает менеджер в предложении. Оплата принимается в криптовалюте, реквизиты менеджер даст после согласования.",
        "en": "✅ Request received. A manager will contact you. Price and timing are confirmed by the manager in the proposal. Payment is accepted in cryptocurrency; the manager will provide details after agreement."},
    "support_ask": {"ru": "Опишите вопрос или проблему:", "en": "Describe your question or issue:"},
    "support_ok": {"ru": "✅ Обращение #{id} принято. Мы ответим здесь.", "en": "✅ Ticket #{id} received. We will reply here."},
    "reply": {"ru": "💬 Ответ по обращению #{id}:\n\n{text}", "en": "💬 Reply to ticket #{id}:\n\n{text}"},
    # магазины
    "shop_menu": {"ru": "🛍 <b>Каталог</b>\nВыберите раздел или оставьте свой запрос.", "en": "🛍 <b>Catalog</b>\nPick an offer or send a custom request."},
    "btn_catalog": {"ru": "🛍 Каталог", "en": "🛍 Catalog"},
    "btn_custom": {"ru": "✍️ Свой запрос", "en": "✍️ Custom request"},
    "no_offers": {"ru": "Пока нет доступных предложений. Оставьте свой запрос, и менеджер ответит.", "en": "No offers yet. Send a custom request and a manager will reply."},
    "btn_buy": {"ru": "🛒 Заказать", "en": "🛒 Order"},
    "price": {"ru": "Цена", "en": "Price"},
    "ask_qty": {"ru": "Укажите, сколько нужно (количество или детали заказа):", "en": "Tell us how much you need (quantity or order details):"},
    "ask_dest": {"ru": "Куда доставить: ваш @username в Telegram или адрес кошелька.\n⚠️ Никогда не присылайте seed-фразы, пароли и коды входа: они нам не нужны.",
                 "en": "Where should we deliver: your Telegram @username or wallet address.\n⚠️ Never send seed phrases, passwords or login codes: we never need them."},
    "shop_thanks": {
        "ru": "✅ Заказ #{id} принят. Менеджер напишет вам с реквизитами для оплаты в криптовалюте. Выдача производится только после подтверждённой оплаты.",
        "en": "✅ Order #{id} received. A manager will message you with crypto payment details. Delivery is made only after payment is confirmed."},
    "custom_ask": {"ru": "Опишите, что вам нужно (что, сколько, сроки):", "en": "Describe what you need (what, how much, timing):"},
    "back": {"ru": "⬅️ Меню", "en": "⬅️ Menu"},
}


def t(lang, key, **kw):
    d = T[key]
    s = d.get(lang) or d["ru"]
    return s.format(**kw) if kw else s


async def get_lang(uid):
    r = await db.one("SELECT lang FROM clients WHERE id=?", (uid,))
    return (r or {}).get("lang") or None


async def set_lang(uid, name, username, lang):
    await db.run("INSERT INTO clients(id,name,username,lang) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET lang=excluded.lang",
                 (uid, name, username, lang))
