# Jarvis module for the existing Telethon multi-user userbot.
# Import via register_jarvis(client, account_id, db, save_callback).
import os, re, json, io, asyncio, logging, tempfile
from pathlib import Path
import aiohttp
from telethon import events, Button

log = logging.getLogger('JARVIS')
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '').strip()
GROQ_MODEL = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
GROQ_STT_MODEL = os.getenv('GROQ_STT_MODEL', 'whisper-large-v3-turbo')
# Safe default for Render. Raise only after confirming disk/RAM and Telegram file support.
MAX_PDF_MB = int(os.getenv('JARVIS_MAX_FILE_MB', '50'))
OWNER_ID = int(os.getenv('OWNER_ID', '0') or 0)

SYSTEM_PROMPT = (
    'You are Jarvis, a careful, helpful multilingual assistant. Reply in the language used by the user. '
    'Be concise but useful. Do not claim to have performed actions you cannot perform. '
    'For Quran and Hadith questions, distinguish verified quotation from explanation; never invent a verse, '
    'Hadith wording, narrator, collection, grade, or reference. If uncertain, say so and ask for a source. '
    'For medical, legal, financial, and religious rulings, provide educational context and recommend a qualified expert.'
)


def register_jarvis(client, account_id, db, save_callback):
    """Register Jarvis handlers on one already-connected Telethon user client."""
    jar = db.setdefault('jarvis', {})
    jar.setdefault('active', True)
    jar.setdefault('grants', {})       # user_id -> set/list of capabilities
    jar.setdefault('quiz_sessions', {})
    async def persist():
        try:
            await save_callback()
        except Exception as exc:
            log.warning('Jarvis state save failed: %s', exc)

    def is_owner(uid):
        return int(uid or 0) == OWNER_ID and OWNER_ID > 0

    def caps(uid):
        if is_owner(uid):
            return {'full'}
        return set(jar.get('grants', {}).get(str(uid), []))

    def allowed(uid, capability='basic'):
        c = caps(uid)
        return 'full' in c or capability in c or (capability == 'basic' and 'basic' in c)

    async def ask_ai(prompt, system=SYSTEM_PROMPT):
        if not GROQ_API_KEY:
            return 'AI abhi configured nahi hai. Render Environment mein GROQ_API_KEY add karo.'
        url = 'https://api.groq.com/openai/v1/chat/completions'
        payload = {'model': GROQ_MODEL, 'messages': [{'role':'system','content':system},
                   {'role':'user','content':prompt}], 'temperature':0.4, 'max_tokens':1800}
        timeout = aiohttp.ClientTimeout(total=50)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, json=payload, headers={'Authorization':f'Bearer {GROQ_API_KEY}'}) as resp:
                data = await resp.json(content_type=None)
                if resp.status != 200:
                    raise RuntimeError(str(data)[:500])
                return data['choices'][0]['message']['content'].strip()

    async def safe_reply(event, text):
        # Telegram messages have a 4096 character limit.
        for i in range(0, len(text), 3900):
            await event.reply(text[i:i+3900], link_preview=False)

    PANEL_TEXT = {
        'ai': "🤖 **AI & CHAT**\n\n• `Jarvis <message>` — AI se baat\n• `.jarvis on` / `.jarvis off` — AI ON/OFF\n• `.jchat status` — chat settings\n• `.jchat pause` / `.jchat resume` — pause/resume\n• `.jchat all-dm on/off` — sabhi DMs\n• `.jchat all-groups on/off` — sabhi groups\n• `.jchat this on/off` — current chat override",
        'islam': "🕌 **ISLAMIC LIBRARY**\n\n• `.quran 2:255` — Quran ayah lookup\n• `.jislam <sawal>` — Islamic Q&A\n• `.jread` — reply ki hui PDF padhna\n\nNote: Hadith/Ala Hazrat references ko source se verify karna zaroori hai; unverified quote ko verified nahi bataya jayega.",
        'study': "📚 **STUDY & DOCUMENTS**\n\n• `.jquiz Biology: Cell 5` — 5 MCQs\n• PDF/document par reply karke `.jread` — summary\n• `.jtranscribe` — voice par reply karke transcription\n• `.jspeak <text>` — text ko voice mein\n• `.jsummary` — kisi message par reply karke summary",
        'media': "🎬 **MEDIA & NOTES**\n\n• `.jsearch <keywords>` — YouTube/Instagram/Telegram public search links\n• `.jnote <text>` — note save\n• `.jnotes` — saved notes\n• `.jsummary` — replied message ka summary\n\nProtected media ki restrictions bypass karke download nahi hota.",
        'settings': "⚙️ **SETTINGS & OWNER**\n\n• `/Shahnawaz` — ye panel dobara kholo\n• `.jpanel` — panel ka alternate command\n• `.jperms` — granted permissions (owner)\n• `.jgrant <user_id> <basic|quiz|pdf|voice|full>` — permission do\n• `.jrevoke <user_id> [capability]` — permission hatao\n• `.jmonitor status` — giveaway/abuse alerts status\n• `.jmonitor giveaway on/off` — giveaway alerts\n• `.jmonitor abuse on/off` — abuse alerts\n• `.jmonitor group-only on/off` — group filter",
    }

    def panel_buttons():
        return [
            [Button.inline('🤖 AI & Chat', b'j:ai')],
            [Button.inline('🕌 Islamic Library', b'j:islam')],
            [Button.inline('📚 Study & PDF', b'j:study')],
            [Button.inline('🎬 Media & Notes', b'j:media')],
            [Button.inline('⚙️ Settings & Owner', b'j:settings')],
        ]

    @client.on(events.NewMessage(pattern=r'^(?:/Shahnawaz|\.jpanel)$'))
    async def jpanel(event):
        uid = event.sender_id
        if not allowed(uid, 'basic'):
            return
        await event.reply('⚡ **SHAHNAWAZ JARVIS PANEL**\nApna section choose karo:', buttons=panel_buttons(), parse_mode='markdown')

    @client.on(events.CallbackQuery(pattern=rb'^j:'))
    async def jpanel_callback(event):
        uid = event.sender_id
        if not allowed(uid, 'basic'):
            await event.answer('Access denied', alert=True); return
        key = event.data.decode().split(':',1)[1]
        if key == 'back':
            await event.answer()
            await event.edit('⚡ **SHAHNAWAZ JARVIS PANEL**\nApna section choose karo:', buttons=panel_buttons(), parse_mode='markdown')
            return
        if key not in PANEL_TEXT:
            await event.answer('Unknown section', alert=True); return
        await event.answer()
        await event.edit(PANEL_TEXT[key], buttons=[[Button.inline('⬅️ Back to Panel', b'j:back')]], parse_mode='markdown')

    @client.on(events.NewMessage(pattern=r'^\.jarvis\s+(on|off)$'))
    async def jarvis_toggle(event):
        if not is_owner(event.sender_id):
            await event.reply('❌ Sirf main owner Jarvis ko globally toggle kar sakta hai.'); return
        jar['active'] = event.pattern_match.group(1) == 'on'
        await persist()
        await event.reply('🟢 Jarvis ON. Ab sirf authorized users ke `Jarvis ...` messages par respond karega.' if jar['active'] else '🔴 Jarvis OFF.')

    @client.on(events.NewMessage(pattern=r'^\.jgrant\s+(\d+)\s+(basic|quiz|pdf|voice|full)$'))
    async def jgrant(event):
        if not is_owner(event.sender_id):
            await event.reply('❌ Owner only.'); return
        target, capability = event.pattern_match.group(1), event.pattern_match.group(2)
        if capability == 'full':
            jar['grants'][target] = ['full']
        else:
            old = set(jar['grants'].get(target, [])); old.discard('full'); old.add(capability)
            jar['grants'][target] = sorted(old)
        await persist(); await event.reply(f'✅ `{target}` ko `{capability}` permission de di.', parse_mode='markdown')

    @client.on(events.NewMessage(pattern=r'^\.jrevoke\s+(\d+)(?:\s+(basic|quiz|pdf|voice|full))?$'))
    async def jrevoke(event):
        if not is_owner(event.sender_id):
            await event.reply('❌ Owner only.'); return
        target, capability = event.pattern_match.group(1), event.pattern_match.group(2)
        if not capability or capability == 'full':
            jar['grants'].pop(target, None)
        else:
            values = set(jar['grants'].get(target, [])); values.discard(capability)
            if values: jar['grants'][target] = sorted(values)
            else: jar['grants'].pop(target, None)
        await persist(); await event.reply(f'✅ `{target}` ki permission update ho gayi.', parse_mode='markdown')

    @client.on(events.NewMessage(pattern=r'^\.jperms$'))
    async def jperms(event):
        if not is_owner(event.sender_id): return
        grants = jar.get('grants', {})
        out = '\n'.join(f'• `{k}`: {", ".join(v)}' for k,v in grants.items()) or 'Koi delegated permission nahi.'
        await event.reply('👑 **Jarvis permissions**\n'+out, parse_mode='markdown')

    @client.on(events.NewMessage(pattern=r'^\.jquiz(?:\s+(.+))?$'))
    async def jquiz(event):
        if not allowed(event.sender_id, 'quiz'):
            return
        raw = (event.pattern_match.group(1) or '').strip()
        if not raw:
            await event.reply('Usage: `.jquiz Biology: Cell 5`'); return
        m = re.match(r'^(.*?)(?:\s+(\d{1,2}))?$', raw)
        topic = (m.group(1) or raw).strip(); count = min(10, max(1, int(m.group(2) or 5)))
        status = await event.reply('🧠 Quiz bana raha hoon...')
        prompt = (f'Create exactly {count} multiple-choice questions about: {topic}. '
                  'Return ONLY valid JSON array. Each item: {"q":"question","options":["A...","B...","C...","D..."],"answer":0,"explanation":"brief explanation"}. '
                  'answer is zero-based. Ensure factual accuracy; for Quran/Hadith do not fabricate references and mention source in explanation where known.')
        try:
            raw_json = await ask_ai(prompt, 'You are a careful educational quiz author. Return valid JSON only.')
            raw_json = re.sub(r'^```(?:json)?|```$', '', raw_json.strip(), flags=re.M).strip()
            questions = json.loads(raw_json)
            if not isinstance(questions, list) or not questions: raise ValueError('AI returned no questions')
            token = str(event.id)
            jar['quiz_sessions'][token] = {'questions':questions[:count], 'index':0, 'score':0, 'user':event.sender_id}
            await persist()
            await status.delete()
            await send_question(event.chat_id, token)
        except Exception as exc:
            await status.edit(f'❌ Quiz error: {str(exc)[:250]}')

    async def send_question(chat_id, token):
        session = jar['quiz_sessions'].get(token)
        if not session: return
        idx = session['index']; qs = session['questions']
        if idx >= len(qs):
            await client.send_message(chat_id, f"🏁 **Quiz complete!**\nScore: {session['score']}/{len(qs)}")
            jar['quiz_sessions'].pop(token, None); await persist(); return
        q = qs[idx]
        rows = [[Button.inline(f'{chr(65+i)}. {str(opt)[:45]}', f'jq:{token}:{idx}:{i}'.encode())] for i,opt in enumerate(q['options'][:4])]
        await client.send_message(chat_id, f"📝 **Question {idx+1}/{len(qs)}**\n{q['q']}", buttons=rows, parse_mode='markdown')

    @client.on(events.CallbackQuery(pattern=rb'^jq:'))
    async def quiz_answer(event):
        try:
            _, token, idx, choice = event.data.decode().split(':')
            session = jar['quiz_sessions'].get(token)
            if not session or int(session['user']) != event.sender_id:
                await event.answer('Ye quiz kisi aur ka hai.', alert=True); return
            if int(idx) != session['index']:
                await event.answer('Ye question purana ho chuka hai.', alert=True); return
            q = session['questions'][session['index']]
            correct = int(q.get('answer', -1)) == int(choice)
            if correct: session['score'] += 1
            session['index'] += 1
            await event.answer('✅ Correct!' if correct else '❌ Incorrect', alert=True)
            explanation = str(q.get('explanation',''))[:700]
            await event.respond(('✅ Correct. ' if correct else '❌ Incorrect. ') + explanation)
            await send_question(event.chat_id, token)
            await persist()
        except Exception as exc:
            log.warning('Quiz callback failed: %s', exc)
            await event.answer('Quiz error. Please start again.', alert=True)

    @client.on(events.NewMessage(pattern=r'^\.quran\s+(\d{1,3}:\d{1,3})$'))
    async def quran(event):
        if not allowed(event.sender_id, 'basic'): return
        ref = event.pattern_match.group(1)
        try:
            url = f'https://api.alquran.cloud/v1/ayah/{ref}/editions/quran-uthmani,en.asad'
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as s:
                async with s.get(url) as r:
                    data = await r.json(content_type=None)
                    if r.status != 200 or data.get('code') != 200: raise ValueError('Ayah reference not found')
            items = data['data']
            arabic = next((x['text'] for x in items if x.get('edition',{}).get('identifier') == 'quran-uthmani'), '')
            trans = next((x['text'] for x in items if x.get('edition',{}).get('identifier') == 'en.asad'), '')
            await safe_reply(event, f'🕌 **Quran {ref}**\n\n{arabic}\n\n**English translation (Muhammad Asad):**\n{trans}\n\n_Translation is an interpretation; consult a trusted Quran edition for study._')
        except Exception as exc:
            await event.reply(f'❌ Quran lookup failed: {str(exc)[:180]}')

    @client.on(events.NewMessage(pattern=r'^\.jread$'))
    async def jread(event):
        if not allowed(event.sender_id, 'pdf'): return
        if not event.is_reply:
            await event.reply('PDF/document par reply karke `.jread` bhejo.'); return
        reply = await event.get_reply_message()
        if not reply or not reply.media:
            await event.reply('Reply mein document attach hona chahiye.'); return
        size = getattr(getattr(reply, 'file', None), 'size', 0) or 0
        if size > MAX_PDF_MB * 1024 * 1024:
            await event.reply(f'❌ File {MAX_PDF_MB} MB limit se badi hai.'); return
        status = await event.reply('📚 Document download/read ho raha hai...')
        path = None
        try:
            with tempfile.NamedTemporaryFile(prefix='jarvis_', suffix='.pdf', delete=False) as f: path=f.name
            await client.download_media(reply, file=path)
            if Path(path).stat().st_size > MAX_PDF_MB * 1024 * 1024:
                raise ValueError('Downloaded file exceeds configured limit')
            from pypdf import PdfReader
            reader = PdfReader(path)
            pages = []
            for page in reader.pages[:120]:
                pages.append(page.extract_text() or '')
            content = '\n'.join(pages).strip()
            if not content: raise ValueError('PDF has no extractable text (it may be scanned/image-only).')
            # Bound prompt size to avoid exhausting memory/context.
            content = content[:45000]
            summary = await ask_ai('Summarize this document in Hinglish/English as appropriate. Give key points and possible study questions.\n\n'+content)
            await status.delete(); await safe_reply(event, summary)
        except Exception as exc:
            await status.edit(f'❌ Read error: {str(exc)[:250]}')
        finally:
            if path:
                try: os.unlink(path)
                except OSError: pass

    @client.on(events.NewMessage(pattern=r'^\.jtranscribe$'))
    async def jtranscribe(event):
        if not allowed(event.sender_id, 'voice'): return
        if not event.is_reply:
            await event.reply('Voice/audio par reply karke `.jtranscribe` bhejo.'); return
        reply = await event.get_reply_message()
        status = await event.reply('🎙 Voice transcribe ho rahi hai...')
        path = None
        try:
            with tempfile.NamedTemporaryFile(prefix='jarvis_audio_', suffix='.ogg', delete=False) as f: path=f.name
            await client.download_media(reply, file=path)
            if Path(path).stat().st_size > 24*1024*1024: raise ValueError('Audio 24 MB se badi hai.')
            if not GROQ_API_KEY: raise ValueError('GROQ_API_KEY missing')
            form = aiohttp.FormData(); form.add_field('model', GROQ_STT_MODEL)
            form.add_field('file', open(path,'rb'), filename='voice.ogg', content_type='audio/ogg')
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as s:
                async with s.post('https://api.groq.com/openai/v1/audio/transcriptions', data=form,
                                  headers={'Authorization':f'Bearer {GROQ_API_KEY}'}) as r:
                    data=await r.json(content_type=None)
                    if r.status != 200: raise RuntimeError(str(data)[:300])
            await status.edit('📝 **Transcription:**\n'+str(data.get('text',''))[:3500])
        except Exception as exc: await status.edit(f'❌ Transcription failed: {str(exc)[:200]}')
        finally:
            if path:
                try: os.unlink(path)
                except OSError: pass

    @client.on(events.NewMessage(pattern=r'^\.jspeak(?:\s+(.+))?$'))
    async def jspeak(event):
        if not allowed(event.sender_id, 'voice'): return
        path = None
        text = (event.pattern_match.group(1) or '').strip()
        if not text and event.is_reply:
            rep=await event.get_reply_message(); text=rep.raw_text or ''
        if not text:
            await event.reply('Usage: `.jspeak <text>` ya text message par reply karo.'); return
        try:
            from gtts import gTTS
            lang = 'hi' if re.search(r'[\u0900-\u097F]', text) else 'en'
            with tempfile.NamedTemporaryFile(prefix='jarvis_tts_', suffix='.mp3', delete=False) as f: path=f.name
            gTTS(text=text[:3500], lang=lang).save(path)
            await client.send_file(event.chat_id, path, voice_note=True, reply_to=event.id)
        except Exception as exc: await event.reply(f'❌ TTS failed: {str(exc)[:180]}')
        finally:
            try: os.unlink(path)
            except Exception: pass

    # Strict wake phrase: Jarvis only responds when message begins with "Jarvis".
    @client.on(events.NewMessage(func=lambda e: bool(e.raw_text and re.match(r'^jarvis(?:\s+|$)', e.raw_text.strip(), re.I))))
    async def wake_phrase(event):
        uid = event.sender_id
        if not jar.get('active', True) or not allowed(uid, 'basic'):
            return
        prompt = re.sub(r'^jarvis\s*', '', event.raw_text.strip(), flags=re.I).strip()
        if not prompt:
            await event.reply('Haan, main yahan hoon. Kya kaam hai?'); return
        status = await event.reply('⚡ Jarvis processing...')
        try:
            answer = await ask_ai(prompt)
            await status.edit(answer[:3900], link_preview=False)
        except Exception as exc:
            await status.edit(f'❌ Jarvis error: {str(exc)[:250]}')


    # Optional feature modules. Each module registers on this same connected client.
    try:
        from bot3 import register_chat_control
        register_chat_control(client, account_id, db, save_callback, ask_ai)
    except Exception as exc:
        log.exception('Chat control module registration failed: %s', exc)
    try:
        from bot4 import register_islamic
        register_islamic(client, account_id, db, save_callback, ask_ai)
    except Exception as exc:
        log.exception('Islamic module registration failed: %s', exc)
    try:
        from bot5 import register_media_search
        register_media_search(client, account_id, db, save_callback)
    except Exception as exc:
        log.exception('Media search module registration failed: %s', exc)
    try:
        from bot6 import register_personal_tools
        register_personal_tools(client, account_id, db, save_callback, ask_ai)
    except Exception as exc:
        log.exception('Personal tools module registration failed: %s', exc)

    try:
        from bot7 import register_monitor
        register_monitor(client, account_id, db, save_callback)
    except Exception as exc:
        log.exception('Monitor module registration failed: %s', exc)

    log.info('Jarvis handlers registered for account %s', account_id)
