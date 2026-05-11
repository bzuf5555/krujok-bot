# CLAUDE.md — Loyiha qoidalari (circle_bot)

## Vazifa kuzatuvi
- Bajarilishi kerak bo'lgan vazifalar: `tasks.md`
- Bajarilgan vazifalar: `done.md`
- Vazifa bajarilgandan so'ng DARHOL `tasks.md` dan `done.md` ga ko'chiriladi

## Xavfsizlik qoidalari
- Bot tokeni HECH QACHON kodda yoki commitda bo'lmaydi
- Token faqat `.env` fayldan `token_manager.py` orqali o'qiladi
- `.env` fayli `.gitignore` da bo'lishi shart
- Token hech qachon `logging` yoki `print` ga yozilmaydi

## Kod qoidalari
- Python 3.10+ async/await ishlatiladi
- Barcha temp fayllar `finally` blokida o'chiriladi
- Xato xabarlari foydalanuvchiga o'zbek tilida ko'rsatiladi
- `subprocess` da `capture_output=True` va `timeout` har doim beriladi

## Video qayta ishlash qoidalari
- FFmpeg subprocess orqali chaqiriladi (to'g'ridan-to'g'ri emas)
- Maqsad o'lcham: 512×512 piksel, kvadrat (1:1 crop markazdan)
- Maksimal davomiylik: 60 soniya (uzunroq bo'lsa birinchi 60 s olinadi)
- Maksimal fayl hajmi: 50 MB (tekshiruv bot tomonidan amalga oshiriladi)

## Fayl tuzilmasi
```
bzuf-hub/
├── CLAUDE.md          ← bu fayl (qoidalar)
├── tasks.md           ← bajarilishi kerak bo'lgan vazifalar
├── done.md            ← bajarilgan vazifalar
├── bot.py             ← asosiy bot (handler'lar)
├── video_processor.py ← FFmpeg orqali video qayta ishlash
├── token_manager.py   ← token saqlash agenti
├── requirements.txt   ← Python kutubxonalari
├── .env               ← maxfiy sozlamalar (git ga QOSHILMAYDI)
└── .env.example       ← .env namunasi (git ga qo'shiladi)
```

## Ishga tushirish tartibi
1. `pip install -r requirements.txt`
2. FFmpeg o'rnating: https://ffmpeg.org/download.html
3. `.env.example` dan `.env` nusxa oling
4. Token saqlash: `python token_manager.py YOUR_TOKEN`
5. Botni ishga tushirish: `python bot.py`
