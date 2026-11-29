import os
import random
import time

import requests

TOKEN = os.environ.get("BOT_TOKEN", "BU_YERGA_TOKEN_YOZING")
API = f"https://api.telegram.org/bot{TOKEN}"

# Bir postga nechta reaksiya (min, max)
MIN_R, MAX_R = 1, 3

# Qoida: (kalit so'zlar, mos reaksiyalar). Birinchi mos kelgani ishlaydi.
KEYWORD_RULES = [
    (["omad", "baxt", "muvaffaqiyat"], ["🔥", "🙏", "🏆", "❤", "💯"]),
    (["quiz", "test", "savol", "imtihon", "milliy", "dtm", "sertifikat"], ["🏆", "🔥", "💯", "⚡", "👍"]),
    (["natija", "yutuq", "g'olib", "tabrik", "bayram"], ["🎉", "🏆", "🔥", "❤", "👏"]),
    (["rahmat", "minnatdor"], ["❤", "🙏", "🥰", "🔥"]),
    (["dars", "mavzu", "video", "konspekt", "qo'llanma"], ["🔥", "👍", "💯", "⚡", "✍"]),
]

# Post turi bo'yicha
TYPE_RULES = {
    "poll": ["🏆", "🔥", "💯", "⚡", "🤯"],
    "photo": ["❤", "🥰", "🔥", "😍", "👌", "🤩"],
    "video": ["🔥", "👏", "🤩", "⚡", "💯"],
    "document": ["👍", "🔥", "🙏", "💯", "✍"],
    "text": ["👍", "🔥", "❤", "💯", "⚡"],
}

# Hech narsa mos kelmasa — faqat ijobiy reaksiyalar
SAFE_POOL = ["👍", "🔥", "❤", "💯", "🎉", "🏆", "⚡", "😄", "🥰", "👏", "🤩", "👌", "🙏"]


def norm(e: str) -> str:
    return e.replace("\ufe0f", "")


_cache = {}  # chat_id -> (vaqt, {norm_emoji: asl_emoji} yoki None)


def allowed_reactions(chat_id):
    """Kanalda yoqilgan reaksiyalar. None = hammasi ruxsat."""
    now = time.time()
    if chat_id in _cache and now - _cache[chat_id][0] < 600:
        return _cache[chat_id][1]
    result = None
    try:
        r = requests.get(f"{API}/getChat", params={"chat_id": chat_id}, timeout=20).json()
        ar = r.get("result", {}).get("available_reactions")
        if ar is not None:
            result = {
                norm(x["emoji"]): x["emoji"]
                for x in ar
                if x.get("type") == "emoji"
            }
    except Exception as e:
        print("getChat xato:", e)
    _cache[chat_id] = (now, result)
    return result


def post_text(msg):
    return (msg.get("text") or msg.get("caption") or "").lower()


def candidates(msg):
    text = post_text(msg)
    if "poll" in msg:
        return TYPE_RULES["poll"]
    for words, emojis in KEYWORD_RULES:
        if any(w in text for w in words):
            return emojis
    if "photo" in msg:
        return TYPE_RULES["photo"]
    if "video" in msg or "animation" in msg:
        return TYPE_RULES["video"]
    if "document" in msg:
        return TYPE_RULES["document"]
    return TYPE_RULES["text"]


def choose(msg, allowed):
    count = random.randint(MIN_R, MAX_R)
    picked = []

    def add_from(pool):
        pool = [norm(e) for e in pool]
        random.shuffle(pool)
        for e in pool:
            if len(picked) >= count:
                return
            if e in picked:
                continue
            if allowed is None or e in allowed:
                picked.append(e)

    add_from(candidates(msg))          # 1) postga mosi
    add_from(SAFE_POOL)                # 2) yetmasa — umumiy ijobiy
    if allowed is None:
        return picked
    return [allowed[e] for e in picked]  # kanalning o'z yozuvi bilan


def react(chat_id, message_id, emojis):
    body = {
        "chat_id": chat_id,
        "message_id": message_id,
        "reaction": [{"type": "emoji", "emoji": e} for e in emojis],
    }
    r = requests.post(f"{API}/setMessageReaction", json=body, timeout=20).json()
    if not r.get("ok") and len(emojis) > 1:
        # bittasi rad etilsa, birinchisini yolg'iz sinab ko'ramiz
        body["reaction"] = [{"type": "emoji", "emoji": emojis[0]}]
        r = requests.post(f"{API}/setMessageReaction", json=body, timeout=20).json()
    if not r.get("ok"):
        print("Reaksiya xato:", r)
    return r


def main():
    """GitHub Actions uchun: bir marta ishlaydi, kutilayotgan postlarga reaksiya bosadi va tugaydi."""
    data = requests.get(
        f"{API}/getUpdates",
        params={"timeout": 0, "allowed_updates": '["channel_post"]'},
        timeout=30,
    ).json()
    if not data.get("ok"):
        print("getUpdates xato:", data)
        return
    updates = data.get("result", [])
    print(f"{len(updates)} ta yangi update")
    last = None
    for upd in updates:
        last = upd["update_id"]
        msg = upd.get("channel_post")
        if not msg:
            continue
        chat_id = msg["chat"]["id"]
        emojis = choose(msg, allowed_reactions(chat_id))
        if emojis:
            time.sleep(random.uniform(1, 3))
            react(chat_id, msg["message_id"], emojis)
            print(chat_id, msg["message_id"], emojis)
    if last is not None:
        # updatelarni "o'qilgan" deb belgilash
        requests.get(f"{API}/getUpdates", params={"offset": last + 1, "timeout": 0}, timeout=30)


if __name__ == "__main__":
    main()
