import os
import base64
import requests
import random
import io
from PIL import Image
import urllib.parse
from flask import Flask, request

app = Flask("telegram_bot")

BOT_TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_KEY = os.environ.get("GEMINI_KEY")
CF_ACCOUNT_ID = os.environ.get("CF_ACCOUNT_ID")
CF_API_TOKEN = os.environ.get("CF_API_TOKEN")
ADMIN_ID = 8744987583

s = chr(47)
p = "https:" + s + s

tg_manzil = p + "api." + "telegram." + "org" + s + "bot" + str(BOT_TOKEN)
tg_file_manzil = p + "api." + "telegram." + "org" + s + "file" + s + "bot" + str(BOT_TOKEN)

gemini_base = p + "generativelanguage." + "googleapis." + "com" + s + "v1beta" + s + "models" + s
cf_base = p + "api." + "cloudflare." + "com" + s + "client" + s + "v4" + s + "accounts" + s + str(CF_ACCOUNT_ID) + s + "ai" + s + "run" + s
gemini_manzil = gemini_base + "gemini-3.5-flash-lite:generateContent?key=" + str(GEMINI_KEY)
headers = {
    "Content-Type": "application/json"
}

foydalanuvchi_tarixi = {}
foydalanuvchilar = set()
admin_holati = {}
oxirgi_rasm = {}
qoida = (
    "Sen doim faqat o'zbek tilida, samimiy va do'stona ohangda javob berasan. "
    "Imlo xatolarimni ham tushunib, chiroyli va tushunarli javob qaytarasan. "
    "Javoblaringda mavzuga mos emoji va stikerlarni (masalan: 😊, 🚀, ✨, 💡, 🔥, 👍) joyida va chiroyli ishlat, matn jonli ko'rinsin. "
    "Matnda hech qachon yulduzcha (**) belgisini ishlatma."
)

YASASH_SOZLARI = (
    "rasm yasa", "rasm chiz", "rasmini yasa", "rasmini chiz",
    "surat yasa", "surat chiz", "chizib ber", "yasab ber", "generatsiya qil"
)

TAHRIRLASH_SOZLARI = (
    "tahrirla", "o'zgartir", "ozgartir", "qil", "qilib ber", "qo'sh", "qosh",
    "olib tashla", "o'chir", "ochir", "fonini", "fon", "rangini", "kiyim",
    "bunday", "shunday", "qo'y", "qoy", "almashtir", "bezat", "chiroyli qil"
)

TAHLIL_SOZLARI = (
    "ko'rib ber", "korib ber", "nima bu", "tushuntir", "tahlil", "o'qi", "oqi",
    "fikr", "qara", "kim bu", "qayer", "tarjima", "yordam", "yechib ber"
)


def xabar_yuborish(chat_id, text, tugmalar=None):
    malumot = {"chat_id": chat_id, "text": text}
    if tugmalar:
        malumot["reply_markup"] = {"keyboard": tugmalar, "resize_keyboard": True}
    requests.post(f"{tg_manzil}/sendMessage", json=malumot)


def rasm_yuborish(chat_id, rasm_bayt, izoh=""):
    files = {"photo": ("rasm.png", rasm_bayt, "image/png")}
    data = {"chat_id": chat_id, "caption": izoh[:1000]}
    requests.post(f"{tg_manzil}/sendPhoto", data=data, files=files)


def tg_rasmni_olish(file_id):
    res = requests.get(f"{tg_manzil}/getFile?file_id={file_id}").json()
    if res.get("ok"):
        file_path = res["result"]["file_path"]
        rasm_url = f"{tg_file_manzil}/{file_path}"
        rasm_res = requests.get(rasm_url)
        return base64.b64encode(rasm_res.content).decode("utf-8"), rasm_url
    return None, None

def inglizchaga_tarjima(matn):
    try:
        payload = {
            "contents": [{"role": "user", "parts": [{
                "text": (
                    "Translate this image instruction into clear English. "
                    "If editing a photo with a person, explicitly add: "
                    "'Keep the person's exact face, facial features, expression, body, and pose completely unchanged and identical to the original image.' "
                    "Return ONLY the English prompt: " + matn
                )
            }]}]
        }
        res = requests.post(gemini_manzil, headers=headers, json=payload, timeout=15).json()
        if "candidates" in res:
            return res["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        pass
    return matn

def ai_rasm_yarat_yoki_tahrirla(chat_id, prompt, rasm_base64=None, rasm_url=None):
    requests.post(f"{tg_manzil}/sendChatAction", json={"chat_id": chat_id, "action": "upload_photo"})
    inglizcha = inglizchaga_tarjima(prompt)
    cf_headers = {"Authorization": f"Bearer {CF_API_TOKEN}"}

    try:
        if rasm_url:
            rasm_bayt = requests.get(rasm_url).content
            img = Image.open(io.BytesIO(rasm_bayt)).convert("RGB")
            w, h = img.size
            scale = 1024 / max(w, h)
            new_w = max(256, (int(w * scale) // 16) * 16)
            new_h = max(256, (int(h * scale) // 16) * 16)
            img = img.resize((new_w, new_h), Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png_bayt = buf.getvalue()

            model_url = cf_base + "@cf/black-forest-labs/flux-2-klein-4b"
            files = {
                "input_image_0": ("rasm.png", png_bayt, "image/png")
            }
            data = {
                "prompt": inglizcha,
                "width": str(new_w),
                "height": str(new_h)
            }
            res = requests.post(model_url, headers=cf_headers, files=files, data=data, timeout=90).json()
            if res.get("success") and "image" in res.get("result", {}):
                tayyor_rasm = base64.b64decode(res["result"]["image"])
                rasm_yuborish(chat_id, tayyor_rasm, "Tayyor!")
                return
        else:
            model_url = cf_base + "@cf/black-forest-labs/flux-1-schnell"
            res = requests.post(model_url, headers=cf_headers, json={"prompt": inglizcha}, timeout=90).json()
            if res.get("success") and "image" in res.get("result", {}):
                tayyor_rasm = base64.b64decode(res["result"]["image"])
                rasm_yuborish(chat_id, tayyor_rasm, "Tayyor!")
                return

        xabar_yuborish(chat_id, "Rasmni tayyorlab bo'lmadi, buyruqni boshqacharoq yozib ko'ring.")
    except Exception as e:
        print("CF xato:", e)
        xabar_yuborish(chat_id, "Rasm tayyorlashda xatolik yuz berdi.")
    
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
    izoh = xabar.get("caption", "")
    rasmlar = xabar.get("photo")
    chat_id = xabar.get("chat", {}).get("id")
    reply_rasm = xabar.get("reply_to_message", {}).get("photo")
    if not rasmlar and matn and reply_rasm:
        rasmlar = reply_rasm
        izoh = matn
        matn = None
    elif not rasmlar and matn and chat_id in oxirgi_rasm:
        matn_kichik = matn.lower().strip()
        if any(s in matn_kichik for s in TAHRIRLASH_SOZLARI) and not any(s in matn_kichik for s in YASASH_SOZLARI):
            rasmlar = [{"file_id": oxirgi_rasm[chat_id]}]
            izoh = matn
            matn = None

    if not chat_id or (not matn and not rasmlar):
        return "OK", 200

    foydalanuvchilar.add(chat_id)

    if matn and chat_id == ADMIN_ID:
        if matn == "/admin":
            admin_holati[chat_id] = None
            tugmalar = [
                [{"text": "📊 Statistika"}],
                [{"text": "🧠 Qoidani o'zgartirish"}],
                [{"text": "📢 Hammaga xabar"}],
                [{"text": "❌ Panelni yopish"}]
            ]
            xabar_yuborish(chat_id, "👑 Admin panelga xush kelibsiz!", tugmalar)
            return "OK", 200

        elif matn == "📊 Statistika":
            xabar_yuborish(chat_id, f"📊 Jami foydalanuvchilar: {len(foydalanuvchilar)} ta")
            return "OK", 200

        elif matn == "📢 Hammaga xabar":
            admin_holati[chat_id] = "reklama"
            xabar_yuborish(chat_id, "📢 Barchaga yuboriladigan xabarni yozing:")
            return "OK", 200

        elif matn == "🧠 Qoidani o'zgartirish":
            admin_holati[chat_id] = "qoida"
            xabar_yuborish(chat_id, f"🧠 Hozirgi qoida:\n{qoida}\n\nYangi qoidani yozing:")
            return "OK", 200

        elif matn == "❌ Panelni yopish":
            admin_holati[chat_id] = None
            requests.post(f"{tg_manzil}/sendMessage", json={
                "chat_id": chat_id,
                "text": "Admin panel yopildi.",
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
            xabar_yuborish(chat_id, "✅ Bot qoidasi yangilandi!")
            return "OK", 200

    if rasmlar:
        file_id = rasmlar[-1]["file_id"]
        oxirgi_rasm[chat_id] = file_id
        rasm_b64, rasm_url = tg_rasmni_olish(file_id)
        if not rasm_b64:
            xabar_yuborish(chat_id, "Rasmni yuklab olishda xatolik bo'ldi.")
            return "OK", 200

        izoh_kichik = izoh.lower().strip()
        tahlil_soralganmi = any(s in izoh_kichik for s in TAHLIL_SOZLARI)
        tahrir_soralganmi = any(s in izoh_kichik for s in TAHRIRLASH_SOZLARI)

        if izoh_kichik and (tahrir_soralganmi or (not tahlil_soralganmi and "?" not in izoh_kichik)):
            ai_rasm_yarat_yoki_tahrirla(chat_id, izoh, rasm_url=rasm_url)
            return "OK", 200

        requests.post(f"{tg_manzil}/sendChatAction", json={
            "chat_id": chat_id,
            "action": "typing"
        })
        sorov_matni = izoh if izoh else "Ushbu rasmga qarab batafsil va tushunarli fikr bildir."
        payload = {
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": f"{qoida}\n\nFoydalanuvchi savoli: {sorov_matni}"},
                    {"inline_data": {"mime_type": "image/jpeg", "data": rasm_b64}}
                ]
            }]
        }
        try:
            javob = requests.post(gemini_manzil, headers=headers, json=payload).json()
            if "candidates" in javob:
                ai_javobi = javob["candidates"][0]["content"]["parts"][0]["text"]
                toza_javob = ai_javobi.replace("**", "")
                xabar_yuborish(chat_id, toza_javob)
            else:
                xabar_yuborish(chat_id, "Kechirasiz, rasmni tahlil qilib bo'lmadi.")
        except Exception as e:
            print("Rasm tahlil xatosi:", e)
            xabar_yuborish(chat_id, "Xatolik yuz berdi.")
        return "OK", 200

    if matn == "/start" or chat_id not in foydalanuvchi_tarixi:
        foydalanuvchi_tarixi[chat_id] = [
            {"role": "user", "parts": [{"text": qoida}]},
            {"role": "model", "parts": [{"text": "Tushunarli, men faqat o'zbek tilida, chiroyli va yulduzchasiz javob beraman."}]}
        ]
    if matn == "/start":
        xabar_yuborish(
            chat_id,
            "Assalomu alaykum! Menga savol yozishingiz, rasm yuborib fikr so'rashingiz "
            "yoki rasm ostiga o'zgartirish buyrug'ini yozib tahrirlatishingiz mumkin!"
        )
        return "OK", 200

    if any(s in matn.lower() for s in YASASH_SOZLARI):
        ai_rasm_yarat_yoki_tahrirla(chat_id, matn)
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
            ai_javobi = javob["candidates"][0]["content"]["parts"][0]["text"]
            toza_javob = ai_javobi.replace("**", "")
            foydalanuvchi_tarixi[chat_id].append({"role": "model", "parts": [{"text": toza_javob}]})
            xabar_yuborish(chat_id, toza_javob)
        else:
            xabar_yuborish(chat_id, "Kechirasiz, javob olishda xatolik yuz berdi.")
    except Exception as e:
        print("Xato:", e)
        xabar_yuborish(chat_id, "Texnik xatolik yuz berdi.")

    return "OK", 200
    
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
    
