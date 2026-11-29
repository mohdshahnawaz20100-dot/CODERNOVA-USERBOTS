JARVIS ULTIMATE - DEPLOYMENT NOTES

Files:
- bot.py: existing main userbot project (preserved)
- bot2.py: existing Jarvis core + imports optional modules
- bot3.py: per-chat and global conversation controls
- bot4.py: Quran lookup and source-conscious Islamic Q&A
- bot5.py: platform search links (not a downloader)
- bot6.py: notes and message summary
- requirements.txt

Render:
Build: pip install -r requirements.txt
Start: python bot.py

Keep existing environment variables required by your existing bot.py:
API_ID, API_HASH, BOT_TOKEN, OWNER_ID, SESSION_STRING (if your current code uses it),
GROQ_API_KEY, and any other existing keys. Do not delete old environment variables.
The existing main file was preserved and still imports bot2.py. bot2.py imports bot3..bot6.

Commands:
.jpanel
.jarvis on | .jarvis off
.jgrant <telegram_id> <basic|quiz|pdf|voice|full>
.jrevoke <telegram_id> [basic|quiz|pdf|voice|full]
.jperms
.jquiz <topic> [count]
.quran 2:255
.jread (reply to PDF)
.jtranscribe (reply to voice)
.jspeak <text>
.jchat status|pause|resume|global on/off|all-dm on/off|all-groups on/off|this on/off
.jislam <question>
.jsearch <keywords>
.jnote <text>
.jnotes
.jsummary (reply to a text message)

Notes and limitations:
- Run one deployment/session only for the same Telegram account to avoid duplicate handlers.
- Group auto-replies only trigger on mention/reply/Jarvis prefix.
- DM/group auto-reply scopes are opt-in; all-DM mode responds to incoming messages in accessible chats and should be used carefully.
- Quran lookup uses AlQuran Cloud API; translation is not the Arabic original.
- Hadith and Ala Hazrat source lookup is AI-assisted, not a complete verified searchable corpus. Verify citations with trusted editions/scholars.
- .jsearch produces official platform search pages, not guaranteed direct media previews/downloads. No bypass of platform restrictions or creator download controls.
- Render Free storage is ephemeral; notes/settings persist only as long as your existing database persistence allows. Configure a persistent disk or external DB if durable storage is required.
- Syntax checked only. No live Telegram/API/Render test has been performed.


ADDED FEATURES (same userbot account/client)
- `.jmonitor status` : giveaway and abuse-alert settings
- `.jmonitor giveaway on/off`
- `.jmonitor abuse on/off`
- `.jmonitor group-only on/off`
- Alerts are sent privately to OWNER_ID. Detection is keyword-based and can have false positives/false negatives.
- `.jislam_import hadith Book/volume/page` : reply to a searchable PDF/TXT to add it to the local source library
- `.jislam_sources` : list imported source entries
- `.jislam <question>` : search imported excerpts and ask for a source-conscious explanation
- `.jislam_attest <ID> exact book/edition/volume/page` : records the owner's source attestation; this is NOT independent scholarly verification.
- `.jforward` : reply to media already present in Telegram to send/share it in the current chat.
- `.jsearch <keywords>` : public platform search links. Protected platform videos are not downloaded or playback restrictions bypassed.

IMPORTANT
The Islamic source library starts empty. Import legitimate searchable source PDFs/TXT that you have permission to use. Scanned PDFs need OCR and are not indexed by this importer. Hadith grading and Ala Hazrat quotations must be checked against reliable editions by a qualified scholar; software cannot certify a complete verified corpus.
The monitor uses a small keyword list and is not perfect moderation. Review alerts before taking action.
\n\nPANEL COMMAND\nSend /Shahnawaz from the connected user account (Saved Messages is fine). It opens five category buttons: AI & Chat, Islamic Library, Study & PDF, Media & Notes, Settings & Owner. The old .jpanel command remains available.\n