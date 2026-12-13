import os
import requests
from flask import Flask, request

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_KEY = os.environ.get("GEMINI_KEY")
ADMIN_ID = 8744987583  # <-- SHU YERGA O'Z TELEGRAM ID RAQAMINGIZNI YOZING

tg_manzil = "https://" + "api." + "telegram.org/bot" + str(BOT_TOKEN)
gemini_manzil = (
    "https://" + "generativelanguage." + "googleapis.com"
    + "/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + str(GEMINI_KEY)
)

headers = {
    "Content-Type": "application/json"
}

foydalanuvchi_tarixi = {}
foydalanuvchilar = set()
admin_holati = {}

qoida = (
    "Sen doim faqat o'zbek tilida javob beradigan aqlli va samimiy yordamchisan. "
    "Imlo xatolarimni ham tushunib, chiroyli javob qaytarasan. "
    "Javoblaring qiziqarli, o'qishga oson bo'lsin va matn mazmuniga mos emojilardan (😊, ✨, 💡, 🚀, 👍 va h.k.) chiroyli foydalan. "
    "Matnda hech qachon yulduzcha (**) belgisini ishlatma."
)

def xabar_yuborish(chat_id, text, tugmalar=None):
    malumot = {"chat_id": chat_id, "text": text}
    if tugmalar:
        malumot["reply_markup"] = {"keyboard": tugmalar, "resize_keyboard": True}
    requests.post(f"{tg_manzil}/sendMessage", json=malumot)

@app.route("/", methods=["GET"])
def home():
    return "Bot 24/7 faol ishlamoqda!", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    global qoida
    yangilik = request.get_json()
    if not yangilik or "message" not in yangilik:
        return "OK", 200

    xabar = yangilik["message"]
    matn = xabar.get("text")
    chat_id = xabar.get("chat", {}).get("id")

    if not matn or not chat_id:
        return "OK", 200

    foydalanuvchilar.add(chat_id)

    # ADMIN PANEL BUYRUQLARI
    if chat_id == ADMIN_ID:
        if matn == "/admin":
            admin_holati[chat_id] = None
            tugmalar = [
                [{"text": "📊 Statistika"}, {"text": "📢 Hammaga xabar"}],
                [{"text": "🧠 Qoidani o'zgartirish"}, {"text": "❌ Panelni yopish"}]
            ]
            xabar_yuborish(chat_id, "👑 Admin panelga xush kelibsiz!", tugmalar)
            return "OK", 200

        elif matn == "📊 Statistika":
            xabar_yuborish(chat_id, f"📊 Jami faol foydalanuvchilar: {len(foydalanuvchilar)} ta\n💬 Suhbatdagi xotiralar: {len(foydalanuvchi_tarixi)} ta")
            return "OK", 200

        elif matn == "📢 Hammaga xabar":
            admin_holati[chat_id] = "reklama"
            xabar_yuborish(chat_id, "📢 Barcha foydalanuvchilarga yuboriladigan xabar matnini yozing:")
            return "OK", 200

        elif matn == "🧠 Qoidani o'zgartirish":
            admin_holati[chat_id] = "qoida"
            xabar_yuborish(chat_id, f"🧠 Hozirgi qoida:\n{qoida}\n\nYangi qoidani yozib yuboring:")
            return "OK", 200

        elif matn == "❌ Panelni yopish":
            admin_holati[chat_id] = None
            requests.post(f"{tg_manzil}/sendMessage", json={
                "chat_id": chat_id,
                "text": "Admin panel yopildi ✅",
                "reply_markup": {"remove_keyboard": True}
            })
            return "OK", 200

        elif admin_holati.get(chat_id) == "reklama":
            admin_holati[chat_id] = None
            yuborildi = 0
            for user_id in list(foydalanuvchilar):
                try:
                    xabar_yuborish(user_id, matn)
                    yuborildi += 1
                except Exception:
                    pass
            xabar_yuborish(chat_id, f"✅ Xabar {yuborildi} ta foydalanuvchiga yuborildi!")
            return "OK", 200

        elif admin_holati.get(chat_id) == "qoida":
            admin_holati[chat_id] = None
            qoida = matn
            foydalanuvchi_tarixi.clear()
            xabar_yuborish(chat_id, "✅ Botning qoidasi yangilandi va barcha xotiralar tozalandi!")
            return "OK", 200

    # ODDIY FOYDALANUVCHILAR UCHUN
    if matn == "/start" or chat_id not in foydalanuvchi_tarixi:
        foydalanuvchi_tarixi[chat_id] = [
            {"role": "user", "parts": [{"text": qoida}]},
            {"role": "model", "parts": [{"text": "Tushundim, faqat o'zbek tilida, emojilar bilan va yulduzchalarsiz javob beraman! 😊"}]}
        ]
        if matn == "/start":
            xabar_yuborish(chat_id, "Assalomu alaykum! 👋 Menga istalgan savolingizni yozishingiz mumkin.")
            return "OK", 200

    requests.post(f"{tg_manzil}/sendChatAction", json={
        "chat_id": chat_id,
        "action": "typing"
    })
    foydalanuvchi_tarixi[chat_id].append({"role": "user", "parts": [{"text": matn}]})

    try:
        javob = requests.post(
            gemini_manzil,
            headers=headers,
            json={"contents": foydalanuvchi_tarixi[chat_id]}
        ).json()

        if "candidates" in javob:
            ai_javobi = javob['candidates'][0]['content']['parts'][0]['text']
            toza_javob = ai_javobi.replace("**", "")
            foydalanuvchi_tarixi[chat_id].append({"role": "model", "parts": [{"text": toza_javob}]})
            xabar_yuborish(chat_id, toza_javob)
        else:
            xabar_yuborish(chat_id, "Kechirasiz, hozir javob bera olmayman. Birozdan so'ng urinib ko'ring.")
    except Exception as e:
        print("Xato:", e)

    return "OK", 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
    
