# Xabarim · Django 5.2 · WSGI

Python 3.12 yoki 3.13. Mustaqil Django loyihasi. Avvalgi ~/mysite/manage.py, mysite/settings.py va xabarim/server.py o‘zgartirilmaydi. Yangi ish papkasi /home/xabarim/mysite/XabarimDjango bo‘ladi.

## PythonAnywhere uchun o‘rnatish

1. Web sahifasida eski Virtualenv, Source code, Working directory va WSGI fayli tarkibini qaytarish uchun saqlang. Files orqali XabarimDjango.zip ni /home/xabarim/mysite ichiga yuklang. Diskda baza nusxalari uchun yetarli joy borligini tekshiring.
2. Bash konsolida quyidagilarni bajaring. Eski aloqa muhiti o‘z joyida qoladi. PythonAnywhere Web dagi Python versiyasi virtual muhit bilan bir xil bo‘lsin.

```bash
cd /home/xabarim/mysite
unzip -n XabarimDjango.zip
mkvirtualenv xabarim_dj --python=python3.13
cd /home/xabarim/mysite/XabarimDjango
bash setup.sh
```

Keyingi safar konsol ochilganda workon xabarim_dj va cd ~/mysite/XabarimDjango kifoya. setup.sh kutubxonalar, migratsiyalar, statik fayllar va testlarni bajaradi. Xato chiqsa, saytni o‘zgartirishdan oldin uni tuzating. Test bazasi alohida bo‘lib, vaqtinchalik ikki hisob haqidagi satr sinov importiga tegishli.

3. Eski ma’lumotlar kerak bo‘lsa, avval eski dasturga yozishni to‘xtating. Eski bazaning zaxirasini SQLite yordamida oling. WAL va SHM fayllarini qo‘lda o‘chirmang. Quyidagini yangi administrator yaratishdan OLDIN faqat bir marta bajaring.

```bash
cd ~/mysite/XabarimDjango
umask 077
SNAPSHOT="$HOME/aloqa-$(date +%Y%m%d-%H%M%S).db"
python - "$SNAPSHOT" <<'PY'
import sqlite3,sys
src=sqlite3.connect('file:/home/xabarim/mysite/xabarim/aloqa.db?mode=ro',uri=True)
dst=sqlite3.connect(sys.argv[1])
src.backup(dst)
dst.close()
src.close()
PY
python manage.py import_aloqa "$SNAPSHOT"
```

Import hisoblar, eski parol xeshlari, profil, guruhlar, a’zolar, yozishmalar, fayllar, bloklash va shikoyatlarni ko‘chiradi. Eski admin maqomi, audit va sessiyalar ko‘chmaydi. Import faqat bo‘sh bazaga bajariladi. Oldingi Django loyihasi bazasi alohida bo‘lib qoladi. Import uzilsa, tranzaksiya bekor qilinadi.

4. Yangi, avval ishlatilmagan administrator loginini tanlang. Login uchun 3–30 ta kichik lotin harfi, raqam va pastki chiziq ishlating. Parol kiritilganda terminalda belgilar ko‘rinmaydi.

```bash
python manage.py createsuperuser
cat pythonanywhere_wsgi.py
```

5. PythonAnywhere → Web → xabarim.pythonanywhere.com bo‘limida quyidagilarni sozlang.

| Maydon | Qiymat |
|---|---|
| Python | 3.13 |
| Source code | /home/xabarim/mysite/XabarimDjango |
| Working directory | /home/xabarim/mysite/XabarimDjango |
| Virtualenv | /home/xabarim/.virtualenvs/xabarim_dj |

Web → WSGI configuration file ichidagi matnni pythonanywhere_wsgi.py tarkibi bilan almashtiring. Save, so‘ng Reload ni bosing. Eski mysite/wsgi.py fayliga tegmang. HTTPS yoqilgan bo‘lishi kerak. WhiteNoise /xabarim-static/ orqali admin dizaynini beradi. Web → Static files da /media/ yoki / kabi yangi yo‘llarni to‘suvchi eski xaritalash bo‘lsa, uni avval qayd etib, o‘chirib qo‘ying. /media/ so‘rovlari Django orqali a’zolikni tekshiradi. Baza, arxiv va .secret faylini ommaviy katalogga qo‘ymang.

6. https://xabarim.pythonanywhere.com/health, /admin/ va bosh sahifani tekshiring. Ikki alohida brauzer profilida kirib sinang. Xatolik bo‘lsa Web → Error log ning oxirgi satrlarini tekshiring. Qaytish uchun eski WSGI tarkibi, virtual muhit va Web yo‘llarini tiklab Reload ni bosing. Bu paytda yangi yozishmalar eski bazaga avtomatik o‘tmaydi.

## Windows va VS Code

ZIP ni to‘liq oching. Python 3.12 yoki 3.13 bilan START.bat ni ishga tushiring. Birinchi o‘rnatishda internet kerak. http://127.0.0.1:8000/ ni oching. ADMIN.bat mahalliy administrator yaratadi. Import kerak bo‘lsa, ro‘yxatdan o‘tishdan va admin yaratishdan avval .venv ichidagi Python bilan import_aloqa buyrug‘ini bajaring.

## Ishlatish

Kontaktlar barcha faol chat hisoblarini ko‘rsatadi. Profil orqali rasm, ism, tavsif va parolni almashtirish, bildirishnomalar va tungi rejimni boshqarish mumkin. Admin panelida shikoyatni ko‘rish va hisobning Active belgisini olib tashlab kirishni cheklash mumkin. Chatda ishlatilgan loginlarni o‘zgartirmang. Hisobni o‘chirish o‘rniga faolsizlantiring.

Guruh yaratishda bitta a’zo tanlang, boshqalarini sarlavha menyusidan qo‘shing. Yangi a’zo avvalgi tarixni ko‘radi. Guruh egasi rol berishi va egalikni topshirishi mumkin. Bloklash shaxsiy aloqaga taalluqli. Bir belgi saqlanganini, ikki belgi barcha joriy suhbatdoshlar chatni ochganini anglatadi. Qidiruv oxirgi 5000 xabar ichida ishlaydi. Ovoz yozilgach to‘xtatish va yuborish tugmalarini bosing.

## Texnik chegaralar

WSGI uchun HTTP so‘rovlari har 3 soniyada, qo‘ng‘iroqda taxminan 1,2 soniyada takrorlanadi. Sahifa yopilganda push ishlamaydi. Onlayn holat 35 soniyagacha kechikishi mumkin. Signal birinchi faol oynaga boradi. WebRTC uchun HTTPS yoki localhost, brauzer ruxsatlari va mos tarmoq kerak. ICE muhiti JSON ro‘yxatidir. Standart qiymat []. Turli tarmoqlar uchun STUN/TURN talab qilinishi mumkin. ICE brauzerga beriladi, unga doimiy maxfiy kalit qo‘ymang. Audio/video media uzatish to‘liq tekshirilmagan.

Baza xabarlarni va 15 MiB gacha fayllarni saqlaydi. Fayl turi va boshlang‘ich tarkibi tekshiriladi, antivirus yo‘q. E2EE, telefon/email tasdiqlash va elektron pochta orqali parolni tiklash yo‘q. SMS yoki email xizmatlari ulanmagan. Administrator zaruratda python manage.py changepassword LOGIN orqali yangi parol belgilashi mumkin. Keng ommaga ochishdan avval qo‘shimcha himoya, yuklama sinovi, kvota va zaxiralash rejasini belgilang. Loyiha kichik guruh sinoviga mo‘ljallangan. SQLite va lokal so‘rov limiti ko‘p server uchun mo‘ljallanmagan.

## Texnik xizmat

- python manage.py test chat — avtomatik sinovlar.
- python manage.py backup_chat — yangi bazaning vaqt belgili zaxirasi. Uni himoyalangan alohida joyga nusxalang. Tiklashdan oldin saytga yozishni to‘xtating, amaldagi bazani saqlang va nusxani xabarim.sqlite3 nomi bilan joylang. .secret faylini saqlang.
- python manage.py clearsessions — muddati o‘tgan sessiyalarni tozalash.
- python manage.py check — Django konfiguratsiyasi tekshiruvi.
- XABARIM_HTTPS=1 python manage.py check --deploy — HTTPS tekshiruvi. Umumiy hostingda HSTS subdomenlar va preload uchun yoqilmagan. Ushbu ikki ogohlantirish kutiladi.
