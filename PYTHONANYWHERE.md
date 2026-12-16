# PythonAnywhere • FastAPI ASGI

Bu fayl yangi, bo‘sh hosting uchun. Oddiy WSGI konfiguratsiyasi mos kelmaydi. ASGI beta. Mavjud saytni o‘chirmang. Hisobda yangi sayt uchun joy borligini tekshiring.

1. Account → API Token orqali token yarating. Tokenni hech kimga jo‘natmang. Files bo‘limidan AloqaFastAPI.zip ni uy papkangizga yuklang.
2. Yangi Bash konsolida quyidagilarni bajaring.

    cd ~
    unzip -n AloqaFastAPI.zip
    python3 -m pip install --user --upgrade pythonanywhere
    export PATH="$HOME/.local/bin:$PATH"
    pa website get
    python3.12 -m venv ~/.venvs/aloqa
    ~/.venvs/aloqa/bin/python -m pip install -r ~/AloqaFastAPI/requirements.txt

Python 3.12 mavjud bo‘lmasa python3.11 dan foydalaning. Kutubxonalarni o‘rnatishda xato chiqsa, sayt yaratishdan avval xatoni tuzating.

3. Quyidagi buyruq odatiy pythonanywhere.com domeni uchun. Yevropa serverida domen qo‘shimchasini eu.pythonanywhere.com ga almashtiring. DOMAIN_SOCKET o‘z holida qolsin.

    DOMAIN="$USER.pythonanywhere.com"
    pa website create --domain "$DOMAIN" --command "$HOME/.venvs/aloqa/bin/uvicorn --app-dir $HOME/AloqaFastAPI --uds \${DOMAIN_SOCKET} server:app --workers 1"
    pa website get --domain "$DOMAIN"
    echo "https://$DOMAIN/health"

4. /health manzilida {"status":"ok"} chiqsa asosiy manzilga kiring. Hisob yaratib, ikkita brauzerda suhbatni sinang. Admin uchun LOGIN o‘rniga o‘z hisobingiz loginini yozing.

    ~/.venvs/aloqa/bin/python ~/AloqaFastAPI/server.py admin LOGIN
    pa website reload --domain "$DOMAIN"

5. Xatolar /var/log/ ichidagi domeningizga tegishli error.log faylida ko‘rinadi. Baza va kod papkasini Static files sifatida ochmang. Ommaviy foydalanish uchun README.md dagi cheklovlarni ko‘ring. Katta media fayllari hosting joyini tez to‘ldiradi.

Rasmiy qo‘llanma https://help.pythonanywhere.com/pages/ASGICommandLine/
