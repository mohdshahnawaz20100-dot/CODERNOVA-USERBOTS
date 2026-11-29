JARVIS MODULE - INSTALLATION

FILES
- bot.py: existing main userbot with Jarvis registration added.
- bot2.py: Jarvis extension module.
- requirements.txt: dependencies.

GITHUB
Upload/replace these three files in the SAME repository root. Do not rename bot2.py.

RENDER
Build Command: pip install -r requirements.txt
Start Command: python bot.py
Keep existing API_ID, API_HASH, BOT_TOKEN, OWNER_ID, SESSION-related settings and SQLite settings.
Add:
GROQ_API_KEY = your Groq API key
GROQ_MODEL = llama-3.3-70b-versatile (optional)
GROQ_STT_MODEL = whisper-large-v3-turbo (optional)
JARVIS_MAX_FILE_MB = 50 (optional; safe default)

COMMANDS
.jpanel                       Open button panel
Jarvis <question>             AI responds only when message starts with Jarvis and sender has permission
.jarvis on / .jarvis off      Main owner toggles wake-phrase responder
.jgrant <telegram_id> basic   Grant basic AI/panel access
.jgrant <telegram_id> quiz    Grant quiz access
.jgrant <telegram_id> pdf     Grant PDF access
.jgrant <telegram_id> voice   Grant voice access
.jgrant <telegram_id> full    Grant all current Jarvis capabilities
.jrevoke <telegram_id>        Revoke all delegated permissions
.jrevoke <telegram_id> quiz   Revoke one capability
.jperms                       Owner lists delegated permissions
.jquiz <topic> [count]        Interactive MCQ quiz (max 10 per run)
.quran 2:255                 Quran Arabic + English translation lookup
.jread                        Reply to a PDF/document to extract and summarize text
.jtranscribe                  Reply to a voice note/audio to transcribe it
.jspeak <text>                Convert text to a voice note (Hindi/English basic detection)

IMPORTANT LIMITATIONS
- This is a first working Jarvis module, not a literal Iron Man AI and not an unrestricted agent.
- It does not automatically cast giveaway votes, manipulate polls, or enter contests. That could violate group rules; use manual participation only.
- It does not continuously listen to a phone microphone. Telegram voice notes can be transcribed; text wake phrase starts with "Jarvis".
- Quran lookup is through AlQuran Cloud and currently returns Arabic plus Muhammad Asad English translation. Hadith lookup/audio recitation and verified Urdu tafsir are not yet included; do not treat AI-generated religious answers as authoritative fatwa.
- PDF extraction reads up to 120 text pages and sends a bounded text excerpt to AI. Scanned PDFs need OCR, which is not included.
- Default document cap is 50 MB to protect Render memory/disk. A 700 MB file is not a safe promise on Render Free; increasing the cap alone does not add disk/RAM or Telegram API capacity.
- TTS supports Hindi/English detection only in this starter; Groq transcription requires GROQ_API_KEY.
- Quiz answers are AI-generated and should be checked, especially for Islamic/Quran/Hadith topics.
- Existing bot's SQLite persistence stores delegated permissions. Render Free ephemeral storage may lose DB state on redeploy/restart unless persistent storage is available.

SECURITY
Never put API keys or Telegram session strings in source code/GitHub. Keep them in Render Environment Variables. Do not share OTPs, 2FA passwords, or session strings.
