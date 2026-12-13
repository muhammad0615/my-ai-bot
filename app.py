import os
import requests
from flask import Flask, request

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_KEY = os.environ.get("GEMINI_KEY")

# Brauzerda URL kesilib qolmasligi uchun bo'laklab ulandi:
tg_manzil = "https://" + "api." + "telegram.org/bot" + str(BOT_TOKEN)
gemini_manzil = (
    "https://" + "generativelanguage." + "googleapis.com"
    + "/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + str(GEMINI_KEY)
)

headers = {
    "Content-Type": "application/json"
}

foydalanuvchi_tarixi = {}

qoida = (
    "Sen doim faqat o'zbek tilida javob beradigan aqlli va samimiy yordamchisan. "
    "Imlo xatolarimni ham tushunib, chiroyli javob qaytarasan. "
    "Javoblaring qiziqarli, o'qishga oson bo'lsin va matn mazmuniga mos emojilardan (😊, ✨, 💡, 🚀, 👍 va h.k.) chiroyli foydalan. "
    "Matnda hech qachon yulduzcha (**) belgisini ishlatma."
)

@app.route("/", methods=["GET"])
def home():
    return "Bot 24/7 faol ishlamoqda!", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    yangilik = request.get_json()
    if not yangilik or "message" not in yangilik:
        return "OK", 200

    xabar = yangilik["message"]
    matn = xabar.get("text")
    chat_id = xabar.get("chat", {}).get("id")

    if not matn or not chat_id:
        return "OK", 200

    if matn == "/start" or chat_id not in foydalanuvchi_tarixi:
        foydalanuvchi_tarixi[chat_id] = [
            {"role": "user", "parts": [{"text": qoida}]},
            {"role": "model", "parts": [{"text": "Tushundim, faqat o'zbek tilida va yulduzchalarsiz javob beraman!"}]}
        ]
        if matn == "/start":
            requests.post(f"{tg_manzil}/sendMessage", json={
                "chat_id": chat_id,
                "text": "Assalomu alaykum! 👋 Menga istalgan savolingizni yozishingiz mumkin."
            })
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
            requests.post(f"{tg_manzil}/sendMessage", json={
                "chat_id": chat_id,
                "text": toza_javob
            })
        else:
            xato_matni = str(javob)
            requests.post(f"{tg_manzil}/sendMessage", json={
                "chat_id": chat_id,
                "text": f"Xato: {xato_matni[:500]}"
            })
        
    except Exception as e:
        print("Xato:", e)

    return "OK", 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
    
