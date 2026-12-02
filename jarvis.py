#!/usr/bin/env python3
"""Jarvis AI, quiz, Islamic lookup, PDF/voice tools and natural-language scheduler."""
import os, re, json, io, asyncio, logging, tempfile, time, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import aiohttp
from telethon import events, Button
from urllib.parse import quote_plus
from modules import register_modules
from pypdf import PdfReader
from gtts import gTTS

log = logging.getLogger('JARVIS')
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '').strip()
GROQ_MODEL = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
GROQ_STT_MODEL = os.getenv('GROQ_STT_MODEL', 'whisper-large-v3-turbo')
MAX_PDF_MB = max(1, min(int(os.getenv('JARVIS_MAX_FILE_MB', '50')), 100))
IST_TZ = ZoneInfo('Asia/Kolkata')
SYSTEM_PROMPT = (
    'You are Jarvis, a careful, helpful multilingual assistant. Reply in the language used by the user. '
    'Be concise but useful. Do not claim to have performed actions you cannot perform. '
    'For Quran and Hadith questions, distinguish verified quotation from explanation; never invent a verse, '
    'Hadith wording, narrator, collection, grade, or reference. If uncertain, say so and ask for a source. '
    'For medical, legal, financial, and religious rulings, provide educational context and recommend a qualified expert.'
)



# Jarvis module for the existing Telethon multi-user userbot.
# Import via register_jarvis(client, account_id, db, save_callback).

def register_jarvis(client, account_id, db, save_callback, schedule_runner=None, schedule_collection=None):
    """Register Jarvis handlers on one already-connected Telethon user client."""
    jar = db.setdefault('jarvis', {})
    jar.setdefault('active', True)
    jar.setdefault('grants', {})       # member user_id -> capabilities
    jar.setdefault('owner_data', {})
    jar.setdefault('member_data', {}) # per-member records, separate from owner data
    jar.setdefault('running_tasks', {})
    jar.setdefault('quiz_sessions', {})
    async def persist():
        try:
            await save_callback()
        except Exception as exc:
            log.warning('Jarvis state save failed: %s', exc)

    def is_owner(uid):
        return int(uid or 0) == int(account_id)

    def caps(uid):
        if is_owner(uid):
            return {'full'}
        return set(jar.get('grants', {}).get(str(uid), []))

    def allowed(uid, capability='basic'):
        c = caps(uid)
        return 'full' in c or capability in c or (capability == 'basic' and 'basic' in c)

    AI_PROVIDER_DEFAULTS = {
        'groq': ('GROQ_API_KEY', 'GROQ_MODEL', 'llama-3.3-70b-versatile', 'https://api.groq.com/openai/v1/chat/completions'),
        'openrouter': ('OPENROUTER_API_KEY', 'OPENROUTER_MODEL', 'openai/gpt-oss-120b:free', 'https://openrouter.ai/api/v1/chat/completions'),
        'openai': ('OPENAI_API_KEY', 'OPENAI_MODEL', 'gpt-4o-mini', 'https://api.openai.com/v1/chat/completions'),
        'together': ('TOGETHER_API_KEY', 'TOGETHER_MODEL', 'meta-llama/Llama-3.3-70B-Instruct-Turbo', 'https://api.together.xyz/v1/chat/completions'),
        'cerebras': ('CEREBRAS_API_KEY', 'CEREBRAS_MODEL', 'llama-3.3-70b', 'https://api.cerebras.ai/v1/chat/completions'),
        'gemini': ('GEMINI_API_KEY', 'GEMINI_MODEL', 'gemini-2.5-flash', None),
        'custom': ('CUSTOM_AI_API_KEY', 'CUSTOM_AI_MODEL', '', None),
    }
    ai_cfg = jar.setdefault('ai_settings', {})
    ai_cfg.setdefault('mode', 'auto')
    ai_cfg.setdefault('primary', 'groq')
    ai_cfg.setdefault('order', ['groq', 'openrouter', 'gemini', 'openai', 'together', 'cerebras', 'custom'])

    def ai_provider_config(name):
        key_env, model_env, default_model, default_url = AI_PROVIDER_DEFAULTS[name]
        key = os.getenv(key_env, '').strip()
        model = os.getenv(model_env, default_model).strip()
        url = os.getenv('CUSTOM_AI_BASE_URL', '').strip() if name == 'custom' else default_url
        return key, model, url

    async def call_ai_provider(name, prompt, system):
        key, model, url = ai_provider_config(name)
        if not key:
            raise RuntimeError('API key missing')
        if not model:
            raise RuntimeError('Model missing')
        timeout = aiohttp.ClientTimeout(total=50)
        headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}
        async with aiohttp.ClientSession(timeout=timeout) as session:
            if name == 'gemini':
                endpoint = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}'
                payload = {
                    'systemInstruction': {'parts': [{'text': system}]},
                    'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
                    'generationConfig': {'temperature': 0.4, 'maxOutputTokens': 1800}
                }
                async with session.post(endpoint, json=payload) as resp:
                    data = await resp.json(content_type=None)
                    if resp.status != 200:
                        raise RuntimeError(f'HTTP {resp.status}: {str(data)[:250]}')
                    return data['candidates'][0]['content']['parts'][0]['text'].strip()
            if not url:
                raise RuntimeError('CUSTOM_AI_BASE_URL missing')
            payload = {
                'model': model,
                'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}],
                'temperature': 0.4, 'max_tokens': 1800
            }
            if name == 'openrouter':
                headers['HTTP-Referer'] = 'https://telegram.org/'
                headers['X-Title'] = 'Jarvis Telegram Assistant'
            async with session.post(url, json=payload, headers=headers) as resp:
                data = await resp.json(content_type=None)
                if resp.status != 200:
                    raise RuntimeError(f'HTTP {resp.status}: {str(data)[:250]}')
                return data['choices'][0]['message']['content'].strip()

    async def ask_ai(prompt, system=SYSTEM_PROMPT):
        order = [p for p in ai_cfg.get('order', []) if p in AI_PROVIDER_DEFAULTS]
        primary = ai_cfg.get('primary', 'groq')
        if primary in AI_PROVIDER_DEFAULTS:
            order = [primary] + [p for p in order if p != primary]
        candidates = order if ai_cfg.get('mode', 'auto') == 'auto' else ([primary] if primary in AI_PROVIDER_DEFAULTS else [])
        failures = []
        for name in candidates:
            key, _, _ = ai_provider_config(name)
            if not key:
                failures.append(f'{name}: key missing')
                continue
            try:
                answer = await call_ai_provider(name, prompt, system)
                ai_cfg['last_provider'] = name
                ai_cfg['last_success'] = time.time()
                ai_cfg.pop('last_error', None)
                await persist()
                return answer
            except Exception as exc:
                failures.append(f'{name}: {str(exc)[:140]}')
                ai_cfg['last_error'] = f'{name}: {str(exc)[:200]}'
                log.warning('Jarvis provider %s failed: %s', name, exc)
                if ai_cfg.get('mode', 'auto') == 'manual':
                    break
        await persist()
        raise RuntimeError('AI providers fail hue: ' + ' | '.join(failures[:7]) +
                           '. `.aiset auto` try karo ya provider key/model check karo.')

    @client.on(events.NewMessage(pattern=r'^\.aiset(?:\s+(.*))?$', outgoing=True))
    async def ai_set_command(event):
        if not is_owner(event.sender_id):
            await event.reply('❌ AI settings sirf owner change kar sakta hai.')
            return
        args = (event.pattern_match.group(1) or '').strip().lower().split()
        names = ', '.join(AI_PROVIDER_DEFAULTS)
        if not args or args[0] == 'status':
            await event.reply(f'Mode: {ai_cfg.get("mode")}\\nPrimary: {ai_cfg.get("primary")}\\nProviders: {names}\\nUse `.aiset auto` or `.aiset manual groq`')
            return
        if args == ['auto']:
            ai_cfg['mode'] = 'auto'
        elif len(args) == 2 and args[0] == 'manual' and args[1] in AI_PROVIDER_DEFAULTS:
            ai_cfg['mode'], ai_cfg['primary'] = 'manual', args[1]
        elif len(args) == 2 and args[0] == 'primary' and args[1] in AI_PROVIDER_DEFAULTS:
            ai_cfg['primary'] = args[1]
        else:
            await event.reply(f'Usage: `.aiset auto` | `.aiset manual PROVIDER` | `.aiset primary PROVIDER`\\nProviders: {names}')
            return
        await persist()
        await event.reply(f'✅ AI settings: mode={ai_cfg["mode"]}, primary={ai_cfg["primary"]}')

    @client.on(events.NewMessage(pattern=r'^\.aistatus$', outgoing=True))
    async def ai_status_command(event):
        if not is_owner(event.sender_id):
            await event.reply('❌ Owner only.')
            return
        lines = [f'Mode: {ai_cfg.get("mode")}', f'Primary: {ai_cfg.get("primary")}',
                 f'Last successful: {ai_cfg.get("last_provider", "Not tested")}']
        for name in AI_PROVIDER_DEFAULTS:
            key, model, _ = ai_provider_config(name)
            lines.append(f'• {name}: {"configured" if key else "not configured"}; model={model or "not set"}')
        await event.reply('🤖 **Jarvis AI Status**\\n' + '\\n'.join(lines) +
                          '\\nKeys are hidden. Use `.aiset auto` / `.aiset manual groq`.')

    async def safe_reply(event, text):
        # Telegram messages have a 4096 character limit.
        for i in range(0, len(text), 3900):
            await event.reply(text[i:i+3900], link_preview=False)

    # Full nine-section command panel is registered in modules.py.

    @client.on(events.NewMessage(pattern=r'^\.jarvis\s+(on|off)$', outgoing=True))
    async def jarvis_toggle(event):
        if not is_owner(event.sender_id):
            await event.reply('❌ Sirf main owner Jarvis ko globally toggle kar sakta hai.'); return
        jar['active'] = event.pattern_match.group(1) == 'on'
        await persist()
        await event.reply('🟢 Jarvis ON. Ab sirf authorized users ke `Jarvis ...` messages par respond karega.' if jar['active'] else '🔴 Jarvis OFF.')

    @client.on(events.NewMessage(pattern=r'^\.jgrant\s+(\d+)\s+(basic|quiz|pdf|voice|full)$', outgoing=True))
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

    @client.on(events.NewMessage(pattern=r'^\.jrevoke\s+(\d+)(?:\s+(basic|quiz|pdf|voice|full))?$', outgoing=True))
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

    @client.on(events.NewMessage(pattern=r'^\.jperms$', outgoing=True))
    async def jperms(event):
        if not is_owner(event.sender_id): return
        grants = jar.get('grants', {})
        out = '\n'.join(f'• `{k}`: {", ".join(v)}' for k,v in grants.items()) or 'Koi delegated permission nahi.'
        await event.reply('👑 **Jarvis permissions**\n'+out, parse_mode='markdown')

    async def create_quiz(event, topic, count):
        if not allowed(event.sender_id, 'quiz'):
            await event.reply('⛔ Quiz permission nahi hai. Owner se `.jgrant YOUR_USER_ID quiz` permission lo.')
            return
        count = min(20, max(1, int(count)))
        status = await event.reply(f'🧠 {count} questions ka quiz ban raha hai...')
        prompt = (f'Create exactly {count} multiple-choice questions about: {topic}. '
                  'Return ONLY valid JSON array. Each item: {"q":"question","options":["A...","B...","C...","D..."],"answer":0,"explanation":"brief explanation"}. '
                  'answer is zero-based. Use clear English questions unless the user requests otherwise. '
                  'Ensure factual accuracy; for Quran/Hadith do not fabricate references and mention source in explanation where known.')
        try:
            raw_json = await ask_ai(prompt, 'You are a careful educational quiz author. Return valid JSON only.')
            raw_json = re.sub(r'^```(?:json)?|```$', '', raw_json.strip(), flags=re.M).strip()
            questions = json.loads(raw_json)
            if not isinstance(questions, list) or not questions:
                raise ValueError('AI returned no questions')
            questions = questions[:count]
            for q in questions:
                if not isinstance(q, dict) or not q.get('q') or not isinstance(q.get('options'), list) or len(q['options']) < 2:
                    raise ValueError('AI returned an invalid question format')
                q['answer'] = int(q.get('answer', -1))
                if not 0 <= q['answer'] < len(q['options']):
                    raise ValueError('AI returned an invalid answer index')
            token = f'{event.sender_id}_{event.id}'
            jar['quiz_sessions'][token] = {'questions':questions, 'index':0, 'score':0, 'user':event.sender_id}
            await persist()
            await status.delete()
            await send_question(event.chat_id, token)
        except Exception as exc:
            await status.edit(f'❌ Quiz error: {str(exc)[:250]}')

    @client.on(events.NewMessage(pattern=r'^\.jquiz(?:\s+(.+))?$', outgoing=True))
    async def jquiz(event):
        raw = (event.pattern_match.group(1) or '').strip()
        if not raw:
            await event.reply('Usage: `.jquiz Biology: Cell 5`'); return
        m = re.match(r'^(.*?)(?:\s+(\d{1,2}))?$', raw)
        topic = (m.group(1) or raw).strip()
        count = int(m.group(2) or 5)
        await create_quiz(event, topic, count)

    @client.on(events.NewMessage(pattern=r'(?i)^/Jarvisquiz\s+(\d{1,2})\s+(.+)$', outgoing=True))
    async def jarvisquiz_slash(event):
        count = int(event.pattern_match.group(1))
        topic = event.pattern_match.group(2).strip()
        await create_quiz(event, topic, count)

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

    @client.on(events.NewMessage(pattern=r'^\.quran\s+(\d{1,3}:\d{1,3})$', outgoing=True))
    async def quran(event):
        if not allowed(event.sender_id, 'basic'):
            await event.reply('⛔ Jarvis access nahi hai. Owner se basic permission lo.')
            return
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

    @client.on(events.NewMessage(pattern=r'^\.jread$', outgoing=True))
    async def jread(event):
        if not allowed(event.sender_id, 'pdf'):
            await event.reply('⛔ PDF permission nahi hai. Owner se `.jgrant YOUR_USER_ID pdf` permission lo.')
            return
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

    @client.on(events.NewMessage(pattern=r'^\.jtranscribe$', outgoing=True))
    async def jtranscribe(event):
        if not allowed(event.sender_id, 'voice'):
            await event.reply('⛔ Voice permission nahi hai. Owner se `.jgrant YOUR_USER_ID voice` permission lo.')
            return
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
            with open(path, 'rb') as audio_file:
                form.add_field('file', audio_file, filename='voice.ogg', content_type='audio/ogg')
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

    @client.on(events.NewMessage(pattern=r'^\.jspeak(?:\s+(.+))?$', outgoing=True))
    async def jspeak(event):
        if not allowed(event.sender_id, 'voice'):
            await event.reply('⛔ Voice permission nahi hai. Owner se `.jgrant YOUR_USER_ID voice` permission lo.')
            return
        path = None
        text = (event.pattern_match.group(1) or '').strip()
        if not text and event.is_reply:
            rep=await event.get_reply_message(); text=rep.raw_text or ''
        if not text:
            await event.reply('Usage: `.jspeak <text>` ya text message par reply karo.'); return
        try:
            lang = 'hi' if re.search(r'[\u0900-\u097F]', text) else 'en'
            with tempfile.NamedTemporaryFile(prefix='jarvis_tts_', suffix='.mp3', delete=False) as f: path=f.name
            gTTS(text=text[:3500], lang=lang).save(path)
            await client.send_file(event.chat_id, path, voice_note=True, reply_to=event.id)
        except Exception as exc: await event.reply(f'❌ TTS failed: {str(exc)[:180]}')
        finally:
            try: os.unlink(path)
            except Exception: pass


    # Slash command alias for direct AI chat.
    @client.on(events.NewMessage(pattern=r'(?i)^/Jarvis(?:\s+(.+))?$', outgoing=True))
    async def jarvis_slash(event):
        if not allowed(event.sender_id, 'basic'):
            await event.reply('⛔ Jarvis access nahi hai. Owner se `.jgrant YOUR_USER_ID basic` permission lo.')
            return
        prompt = (event.pattern_match.group(1) or '').strip()
        if not prompt:
            await event.reply('Usage: `/Jarvis apna sawal likho`')
            return
        status = await event.reply('⚡ Jarvis soch raha hai...')
        key = str(event.chat_id)
        task = asyncio.create_task(ask_ai(prompt))
        jar.setdefault('running_tasks', {})[key] = task
        try:
            answer = await task
            await status.edit(answer[:3900], link_preview=False)
        except asyncio.CancelledError:
            await status.edit('❎ Jarvis task cancel kar diya.')
        except Exception as exc:
            await status.edit(f'❌ Jarvis error: {str(exc)[:250]}')
        finally:
            if jar.get('running_tasks', {}).get(key) is task:
                jar['running_tasks'].pop(key, None)

    MONTHS = {
        'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
        'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
        'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9,
        'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'dec': 12, 'december': 12
    }

    def parse_natural_datetime(prompt):
        """Parse explicit IST times (including seconds), relative delays, or immediate requests."""
        low = prompt.lower()
        now = datetime.now(IST_TZ)

        # Immediate delivery: scheduler starts after confirmation, with a tiny safety buffer.
        if re.search(r'\b(abhi|turant|immediately|right\s+now|now)\b', low):
            return now + timedelta(seconds=3)

        # Relative delays: e.g. "5 min baad", "30 seconds later", "2 ghante baad".
        rel = re.search(
            r'\b(\d{1,4})\s*(seconds?|secs?|sec|minutes?|mins?|min|hours?|hrs?|hr|ghante?|ghanta)\s*(?:baad|later|ke\s+baad)?\b',
            low, re.I
        )
        if rel:
            amount = int(rel.group(1))
            unit = rel.group(2).lower()
            if amount < 1:
                raise ValueError('Duration kam se kam 1 hona chahiye.')
            if unit.startswith(('sec',)):
                delta = timedelta(seconds=amount)
            elif unit.startswith(('min',)):
                delta = timedelta(minutes=amount)
            else:
                delta = timedelta(hours=amount)
            return now + delta

        # 12-hour times: 8 PM, 8:24 PM, 8:24:35 PM, or "raat 8:24:35".
        tm = re.search(
            r'(?P<h>\d{1,2})(?:\s*:\s*(?P<m>\d{1,2})(?:\s*:\s*(?P<s>\d{1,2}))?)?'
            r'(?:\s*(?:baj(?:kar|e)?))?\s*(?P<ap>am|pm)?\b', low, re.I
        )
        if not tm:
            raise ValueError('Time likho, jaise `8:24:00 PM`, `raat 8 baje`, `5 min baad`, ya `abhi`.')
        hour = int(tm.group('h'))
        minute = int(tm.group('m') or 0)
        second = int(tm.group('s') or 0)
        ap = (tm.group('ap') or '').lower()
        if not (1 <= hour <= 12 and 0 <= minute <= 59 and 0 <= second <= 59):
            raise ValueError('Time valid nahi hai. Hour 1-12, minute/second 0-59 rakho.')
        if not ap:
            if re.search(r'\b(raat|shaam|evening|night)\b', low):
                ap = 'pm'
            elif re.search(r'\b(subah|morning)\b', low):
                ap = 'am'
            else:
                raise ValueError('AM/PM clear karo, ya `raat 8 baje` / `subah 8 baje` likho.')
        hour = hour % 12 + (12 if ap == 'pm' else 0)

        date_match = re.search(r'\b(\d{4}-\d{2}-\d{2})\b', low)
        if date_match:
            d = datetime.strptime(date_match.group(1), '%Y-%m-%d').date()
        elif re.search(r'\b(aaj|today)\b', low):
            d = now.date()
        elif re.search(r'\b(kal|tomorrow)\b', low):
            d = (now + timedelta(days=1)).date()
        else:
            dm = re.search(r'\b(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b(?:\s+(\d{4}))?', low)
            if dm:
                day = int(dm.group(1))
                month_key = dm.group(2)
                month = MONTHS.get(month_key, MONTHS.get(month_key[:3]))
                year = int(dm.group(3)) if dm.group(3) else now.year
                d = datetime(year, month, day).date()
                if not dm.group(3) and d < now.date():
                    d = datetime(year + 1, month, day).date()
            else:
                # If only a clock time is given, use today unless that time has passed.
                d = now.date()

        due = datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=IST_TZ)
        if due <= now and not date_match and not re.search(r'\b(aaj|today|kal|tomorrow)\b', low):
            due += timedelta(days=1)
        if due <= now:
            raise ValueError('Ye time guzar chuka hai. Future date/time do.')
        return due

    def natural_schedule_intent(prompt):
        low = prompt.lower()
        has_action = bool(re.search(r'\b(dm|message|msg|bhej|bhejna|reminder|remind|schedule|scheduled|task|comment|post\s+par)\b', low))
        has_time = bool(re.search(r'\b(am|pm|baje|bajkar|abhi|turant|now|immediately|today|aaj|kal|tomorrow|baad|later|seconds?|secs?|sec|minutes?|mins?|min|hours?|hrs?|hr|ghante?)\b|\d{4}-\d{2}-\d{2}', low))
        return has_action and has_time

    @client.on(events.NewMessage(outgoing=True))
    async def jarvis_natural_schedule_request(event):
        raw = (event.raw_text or '').strip()
        if not raw or not re.match(r'^jarvis\b', raw, re.I):
            return
        if not allowed(event.sender_id, 'basic'):
            await event.reply('⛔ Jarvis scheduler access nahi hai. Owner se basic permission lo.')
            return
        collection = schedule_collection() if callable(schedule_collection) else schedule_collection
        low = raw.lower()
        if collection is not None and ('scheduled' in low or 'schedule' in low or 'task' in low):
            if any(word in low for word in ('dikhao', 'show', 'list', 'batao')):
                rows = await collection.find({'owner_id': int(account_id), 'status': 'pending'}).to_list(length=50)
                if not rows:
                    await event.reply('Koi pending scheduled task nahi hai.')
                else:
                    listing = '\n'.join(
                        f"• `{str(x.get('_id',''))[:8]}` — {x.get('scheduled_str','')} — {x.get('task_kind','message')}"
                        for x in rows[:25]
                    )
                    await event.reply('**Tumhare pending scheduled tasks**\n' + listing + '\n\nCancel: `/Jarcancel ID`', parse_mode='markdown')
                event.stop_propagation()
                return
            cancel_match = re.search(r'\b(?:cancel|rद्द|cancle)\b.*?\b([a-f0-9]{4,32})\b', low)
            if cancel_match:
                prefix = cancel_match.group(1)
                rows = await collection.find({'owner_id': int(account_id), 'status': 'pending'}).to_list(length=100)
                match = next((x for x in rows if str(x.get('_id','')).startswith(prefix)), None)
                if match:
                    await collection.update_one({'_id': match['_id']}, {'$set': {'status': 'cancelled', 'cancelled_at': time.time()}})
                    await event.reply(f"❎ Scheduled task `{prefix}` cancel ho gaya.")
                else:
                    await event.reply('Is ID ka pending task nahi mila.')
                event.stop_propagation()
                return
            if 'cancel' in low and ('task' in low or 'schedule' in low):
                rows = await collection.find({'owner_id': int(account_id), 'status': 'pending'}).to_list(length=100)
                if rows:
                    listing = '\\n'.join(f"• `{str(x.get('_id',''))[:8]}` — {x.get('scheduled_str','')}" for x in rows[:20])
                    await event.reply('Cancel karne ke liye task ID bhejo:\\n' + listing + '\\nUse: `/Jarcancel ID`', parse_mode='markdown')
                else:
                    await event.reply('Koi pending scheduled task nahi hai.')
                event.stop_propagation()
                return
        if not natural_schedule_intent(raw):
            return
        try:
            due = parse_natural_datetime(raw)
            post_match = re.search(r'https?://t\.me/(?:c/\d+|[A-Za-z0-9_]+)/\d+', raw)
            uname = re.search(r'@([A-Za-z0-9_]{5,32})', raw)
            comment_to = None
            post_link = None
            if post_match and re.search(r'\b(comment|comment kar|post par|is post)\b', low):
                post_link = post_match.group(0).rstrip('.,)')
                bits = post_link.split('/')
                post_id = int(bits[-1])
                if len(bits) >= 5 and bits[-3] == 'c':
                    internal_channel = int(bits[-2])
                    target_id = int(f'-100{internal_channel}')
                    target_name = f'Private channel post {post_id}'
                else:
                    channel_part = bits[-2]
                    entity = await client.get_entity('@' + channel_part)
                    target_id = int(entity.id)
                    target_name = getattr(entity, 'title', '@' + channel_part)
                # Verify the post is accessible before scheduling a comment.
                post_msg = await client.get_messages(target_id, ids=post_id)
                if not post_msg:
                    raise ValueError('Post nahi mila ya account ko access nahi hai.')
                comment_to = post_id
                task_kind = 'comment'
            elif uname:
                entity = await client.get_entity('@' + uname.group(1))
                if getattr(entity, 'bot', False):
                    raise ValueError('Bot accounts ko scheduled DM nahi bheja jayega.')
                target_id = int(entity.id)
                target_name = '@' + uname.group(1)
                task_kind = 'dm'
            elif getattr(event, 'is_private', False) and int(event.chat_id) != int(account_id):
                entity = await client.get_entity(int(event.chat_id))
                if getattr(entity, 'bot', False):
                    raise ValueError('Bot accounts ko scheduled DM nahi bheja jayega.')
                target_id = int(entity.id)
                target_name = getattr(entity, 'first_name', None) or str(target_id)
                task_kind = 'dm'
            else:
                target_id = int(account_id)
                target_name = 'Tumhara Saved Messages / self reminder'
                task_kind = 'reminder'
            display_time = ('Immediately after confirmation' if re.search(r'\b(abhi|turant|immediately|right\s+now|now)\b', low) else due.strftime('%d %b %Y, %I:%M:%S %p IST'))
            jar.setdefault('nl_schedule_pending', {})[str(event.chat_id)] = {
                'target_id': target_id,
                'target_name': target_name,
                'task_kind': task_kind,
                'comment_to': comment_to,
                'post_link': post_link,
                'scheduled_ts': due.timestamp(),
                'scheduled_str': ('Immediately after confirmation' if re.search(r'\b(abhi|turant|immediately|right\s+now|now)\b', low) else due.strftime('%d %b %Y, %I:%M:%S %p IST')),
                'immediate': bool(re.search(r'\b(abhi|turant|immediately|right\s+now|now)\b', low)),
                'created_at': time.time()
            }
            await persist()
            await event.reply(
                f'📝 **Jarvis schedule setup**\nTarget: {target_name}\n'
                f'Type: {task_kind}\n'
                f'Time: {display_time}\n'
                + (f'Post: {post_link}\n' if post_link else '') + '\n'
                'Ab agle message mein bhejne wala exact text likho. Main preview dikhaunga; '
                'Confirm dabane ke baad hi schedule save hoga. Cancel ke liye `cancel` bhejo.',
                parse_mode='markdown'
            )
        except Exception as exc:
            await event.reply(f'⚠️ Schedule nahi bana: {str(exc)[:220]}')
        event.stop_propagation()

    @client.on(events.NewMessage(outgoing=True))
    async def jarvis_natural_schedule_text(event):
        raw = (event.raw_text or '').strip()
        if not raw:
            return
        key = str(event.chat_id)
        pending = jar.get('nl_schedule_pending', {}).get(key)
        if not pending or re.match(r'^(?:jarvis\b|/|\.)', raw, re.I):
            return
        if raw.lower() in {'cancel', 'cancel karo', 'rehne do'}:
            jar['nl_schedule_pending'].pop(key, None)
            await persist()
            await event.reply('❎ Schedule setup cancel kar diya.')
            event.stop_propagation()
            return
        token = uuid.uuid4().hex[:12]
        jar.setdefault('nl_schedule_confirmations', {})[token] = {
            **pending, 'text': raw[:3500], 'chat_id': int(event.chat_id),
            'created_at': time.time()
        }
        jar['nl_schedule_pending'].pop(key, None)
        await persist()
        await event.reply(
            f'🔎 **Schedule Preview**\nTarget: {pending["target_name"]}\n'
            f'Type: {pending.get("task_kind", "message")}\n'
            f'Time: {pending["scheduled_str"]}\n'
            + (f'Post: {pending.get("post_link")}\n' if pending.get('post_link') else '')
            + f'\nMessage / comment:\n{raw[:2500]}\n\n'
            'Schedule tabhi save hoga jab tum Confirm dabaaoge.',
            buttons=[[Button.inline('✅ Confirm schedule', f'nls:yes:{token}'.encode()),
                      Button.inline('❌ Cancel', f'nls:no:{token}'.encode())]],
            parse_mode='markdown'
        )
        event.stop_propagation()

    @client.on(events.CallbackQuery(pattern=rb'^nls:(yes|no):([0-9a-f]+)$'))
    async def jarvis_natural_schedule_confirm(event):
        if int(event.sender_id or 0) != int(account_id):
            await event.answer('Owner only', alert=True)
            return
        action = event.pattern_match.group(1).decode()
        token = event.pattern_match.group(2).decode()
        item = jar.get('nl_schedule_confirmations', {}).get(token)
        if not item:
            await event.answer('Confirmation expire ho gaya.', alert=True)
            return
        if action == 'no':
            jar['nl_schedule_confirmations'].pop(token, None)
            await persist()
            await event.edit('❎ Scheduled task cancel kar diya.')
            return
        collection = schedule_collection() if callable(schedule_collection) else schedule_collection
        if collection is None or schedule_runner is None:
            await event.answer('Scheduler unavailable hai.', alert=True)
            return
        if item.get('immediate'):
            # Start the immediate task only after the user has reviewed and confirmed it.
            item['scheduled_ts'] = time.time() + 2
            item['scheduled_str'] = datetime.fromtimestamp(item['scheduled_ts'], IST_TZ).strftime('%d %b %Y, %I:%M:%S %p IST')
        elif float(item['scheduled_ts']) <= time.time():
            jar['nl_schedule_confirmations'].pop(token, None)
            await persist()
            await event.edit('⚠️ Time guzar gaya. Naya request bhejo.')
            return
        doc = {
            '_id': uuid.uuid4().hex,
            'owner_id': int(account_id),
            'target_id': int(item['target_id']),
            'text': item['text'],
            'reply_to_msg_id': None,
            'comment_to': item.get('comment_to'),
            'post_link': item.get('post_link'),
            'scheduled_ts': float(item['scheduled_ts']),
            'scheduled_str': item['scheduled_str'],
            'scheduled_short': datetime.fromtimestamp(item['scheduled_ts'], IST_TZ).strftime('%I:%M:%S %p IST'),
            'chat_id': int(item['chat_id']),
            'created_at': time.time(),
            'status': 'pending',
            'created_by': 'jarvis',
            'task_kind': item['task_kind']
        }
        try:
            await collection.insert_one(doc)
            asyncio.create_task(schedule_runner(client, doc))
            jar['nl_schedule_confirmations'].pop(token, None)
            await persist()
            await event.edit(
                f'✅ **Scheduled task saved**\nID: `{doc["_id"][:8]}`\n'
                f'Target: {item["target_name"]}\nWhen: {item["scheduled_str"]}\n'
                f'Cancel: `/Jarcancel {doc["_id"][:8]}`',
                parse_mode='markdown'
            )
            await event.answer('Schedule confirmed.')
        except Exception as exc:
            await event.answer(f'Save failed: {str(exc)[:120]}', alert=True)

    @client.on(events.NewMessage(pattern=r'(?i)^/Jarcancel(?:\s+([a-fA-F0-9]{4,32}))?$', outgoing=True))
    async def jarvis_cancel(event):
        if not allowed(event.sender_id, 'basic'):
            await event.reply('⛔ Jarvis access nahi hai. Owner se basic permission lo.')
            return
        collection = schedule_collection() if callable(schedule_collection) else schedule_collection
        if collection is None:
            await event.reply('Scheduler database available nahi hai.')
            return
        prefix = event.pattern_match.group(1)
        running = jar.get('running_tasks', {}).get(str(event.chat_id))
        running_cancelled = False
        if running and not running.done():
            running.cancel()
            running_cancelled = True
        rows = await collection.find({'owner_id': int(account_id), 'status': 'pending', 'created_by': 'jarvis'}).to_list(length=100)
        if not rows:
            await event.reply('❎ Running Jarvis task cancel ho gaya.' if running_cancelled else 'Koi pending Jarvis task nahi hai.')
            return
        if prefix:
            match = next((x for x in rows if str(x.get('_id', '')).startswith(prefix)), None)
            if not match:
                await event.reply('Is ID ka pending Jarvis task nahi mila.')
                return
            await collection.update_one({'_id': match['_id']}, {'$set': {'status': 'cancelled', 'cancelled_at': time.time()}})
            await event.reply(f'❎ Jarvis task `{str(match["_id"])[:8]}` cancel ho gaya.')
        else:
            listing = '\n'.join(f'• `{str(x.get("_id",""))[:8]}` — {x.get("scheduled_str","")} — {x.get("task_kind","task")}' for x in rows[:20])
            await event.reply('**Pending Jarvis tasks**\n' + listing + '\n\nCancel: `/Jarcancel ID`', parse_mode='markdown')


    # Strict wake phrase: Jarvis only responds when message begins with "Jarvis".
    @client.on(events.NewMessage(func=lambda e: bool(e.raw_text and re.match(r'^jarvis(?:\s+|$)', e.raw_text.strip(), re.I)), incoming=True, outgoing=True))
    async def wake_phrase(event):
        uid = event.sender_id
        raw_low = (event.raw_text or '').lower()
        # These natural-language commands are handled by the scheduler and modules handlers.
        if event.out and (
            ('abuse' in raw_low and ('alert' in raw_low or 'monitor' in raw_low))
            or ('target' in raw_low and 'vote' in raw_low and ('deadline' in raw_low or 'competition' in raw_low or 'contest' in raw_low))
        ):
            return
        if not jar.get('active', True):
            await event.reply('🔴 Jarvis abhi OFF hai. Owner `.jarvis on` se ON kar sakta hai.')
            return
        if not allowed(uid, 'basic'):
            await event.reply('⛔ Jarvis access nahi hai. Owner se basic permission lo.')
            return
        prompt = re.sub(r'^jarvis\s*', '', event.raw_text.strip(), flags=re.I).strip()
        if not prompt:
            await event.reply('Haan, main yahan hoon. Kya kaam hai?'); return
        status = await event.reply('⚡ Jarvis processing...')
        key = str(event.chat_id)
        task = asyncio.create_task(ask_ai(prompt))
        jar.setdefault('running_tasks', {})[key] = task
        try:
            answer = await task
            await status.edit(answer[:3900], link_preview=False)
        except asyncio.CancelledError:
            await status.edit('❎ Jarvis task cancel kar diya.')
        except Exception as exc:
            await status.edit(f'❌ Jarvis error: {str(exc)[:250]}')
        finally:
            if jar.get('running_tasks', {}).get(key) is task:
                jar['running_tasks'].pop(key, None)


    # Optional feature modules. Each module registers on this same connected client.
    try:
        register_chat_control(client, account_id, db, save_callback, ask_ai)
    except Exception as exc:
        log.exception('Chat control module registration failed: %s', exc)
    try:
        register_islamic(client, account_id, db, save_callback, ask_ai)
    except Exception as exc:
        log.exception('Islamic module registration failed: %s', exc)
    try:
        register_media_search(client, account_id, db, save_callback)
    except Exception as exc:
        log.exception('Media search module registration failed: %s', exc)
    try:
        register_personal_tools(client, account_id, db, save_callback, ask_ai)
    except Exception as exc:
        log.exception('Personal tools module registration failed: %s', exc)

    try:
        register_modules(client, account_id, db, save_callback)
    except Exception as exc:
        log.exception('Command panel / giveaway / monitor registration failed: %s', exc)

    log.info('Jarvis handlers registered for account %s', account_id)


"""Jarvis chat-scope controls. Owner commands are sent from the connected account."""
log=logging.getLogger("JARVIS.CHAT")

def register_chat_control(client, account_id, db, save_callback, ask_ai):
    state=db.setdefault("jarvis_chat_control", {})
    state.setdefault("global", True)
    state.setdefault("all_dm", False)
    state.setdefault("all_groups", False)
    state.setdefault("paused", False)
    state.setdefault("chats", {})  # chat_id -> {"enabled": bool, "kind": "dm|group"}
    owner=int(account_id)

    async def save():
        try:
            result=save_callback()
            if hasattr(result,"__await__"): await result
        except Exception: log.exception("Could not persist chat settings")

    def owner_event(e):
        return bool(e.out and (e.sender_id==owner or e.chat_id==owner))

    def active_for(chat_id, is_group):
        jarvis_state = db.get("jarvis", {})
        if not jarvis_state.get("active", True): return False
        if state.get("paused") or not state.get("global", True): return False
        item=state.get("chats",{}).get(str(chat_id))
        if item is not None: return bool(item.get("enabled"))
        return bool(state.get("all_groups" if is_group else "all_dm"))

    @client.on(events.NewMessage(outgoing=True))
    async def natural_controls(event):
        if not owner_event(event): return
        raw=(event.raw_text or "").strip()
        low=raw.lower()
        chat_id=str(event.chat_id)
        if not low.startswith("jarvis"): return
        # Commands operate on current chat, except explicit global/all scopes.
        target=chat_id  # Per-chat overrides must use the same key as incoming chat_id.
        try:
            if re.search(r"\b(sab jagah|everywhere)\b.*\b(chup|band|pause)\b|\b(chup|band)\b.*\b(sab jagah|everywhere)\b",low):
                state["paused"]=True; await save(); await event.reply("🔇 Jarvis sab chats mein pause ho gaya."); return
            if re.search(r"\b(active|resume|wapas chalu)\b",low):
                state["paused"]=False; state["global"]=True; await save(); await event.reply("🟢 Jarvis resume ho gaya."); return
            if "sabke dm" in low or "sabhi dm" in low or "sab dm" in low:
                state["all_dm"]=not any(x in low for x in ("mat ","band","chup","off"))
                await save(); await event.reply("DM auto-reply "+("ON" if state["all_dm"] else "OFF")); return
            if "sab gc" in low or "sabhi gc" in low or "sab groups" in low:
                state["all_groups"]=not any(x in low for x in ("mat ","band","chup","off"))
                await save(); await event.reply("Group auto-reply "+("ON" if state["all_groups"] else "OFF")); return
            if "is gc" in low or "is group" in low or "is chat" in low or "iske dm" in low or "is dm" in low:
                enabled=not any(x in low for x in ("mat ","band","chup","off"))
                state["chats"][target]={"enabled":enabled,"kind":"group" if event.is_group else "dm"}
                await save(); await event.reply(f"Is chat/contact ke liye Jarvis {'ON' if enabled else 'OFF'}."); return
            if "chup" in low or "band" in low:
                state["paused"]=True; await save(); await event.reply("🔇 Jarvis pause hai."); return
        except Exception as exc:
            log.exception("Natural control failed"); await event.reply("Control error: "+str(exc)[:150])

    @client.on(events.NewMessage(incoming=True))
    async def scoped_auto_reply(event):
        if not event.raw_text or event.raw_text.startswith("."): return
        if event.sender_id==owner: return
        if re.match(r"(?i)^jarvis\b", event.raw_text.strip()): return  # handled by the main wake-phrase handler
        if not active_for(event.chat_id, event.is_group): return
        # In groups only answer when explicitly addressed or replied to by the user.
        if event.is_group:
            me=await client.get_me()
            mentioned=bool(me and me.username and ("@"+me.username.lower()) in event.raw_text.lower())
            replied=False
            if event.is_reply:
                try:
                    msg=await event.get_reply_message()
                    replied=bool(msg and msg.out)
                except Exception: pass
            if not (mentioned or replied or re.match(r"(?i)^jarvis\b",event.raw_text.strip())): return
        prompt=event.raw_text.strip()
        if re.match(r"(?i)^jarvis\b",prompt): prompt=re.sub(r"(?i)^jarvis\s*[:,]?\s*","",prompt)
        try:
            answer=await ask_ai(prompt)
            await event.reply(answer[:3900], link_preview=False)
        except Exception as exc: log.warning("Auto reply failed: %s",exc)

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jchat(?:\s+(.*))?$"))
    async def jchat_cmd(event):
        if not owner_event(event): return
        arg=(event.pattern_match.group(1) or "status").strip().lower()
        if arg=="pause": state["paused"]=True
        elif arg=="resume": state["paused"]=False; state["global"]=True
        elif arg=="global on": state["global"]=True
        elif arg=="global off": state["global"]=False
        elif arg in ("all-dm on","all-dm off"): state["all_dm"]=arg.endswith("on")
        elif arg in ("all-groups on","all-groups off"): state["all_groups"]=arg.endswith("on")
        elif arg in ("this on","this off"):
            state["chats"][str(event.chat_id)]={"enabled":arg.endswith("on"),"kind":"group" if event.is_group else "dm"}
        elif arg=="status":
            await event.reply("**Jarvis Chat Status**\n"+f"Global: {state['global']}\nPaused: {state['paused']}\nAll DMs: {state['all_dm']}\nAll groups: {state['all_groups']}\nOverrides: {len(state['chats'])}")
            return
        else:
            await event.reply("Usage: `.jchat status|pause|resume|global on/off|all-dm on/off|all-groups on/off|this on/off`"); return
        await save(); await event.reply("✅ Chat settings updated.")


"""Quran lookup and searchable user-supplied Islamic source library.
No source is labelled verified merely because it was uploaded. The owner must attest to it.
"""

MAX_LIBRARY_CHARS = 120000

def register_islamic(client, account_id, db, save_callback, ask_ai):
    library = db.setdefault('jarvis_islamic_library', [])

    async def save():
        try:
            result = save_callback()
            if hasattr(result, '__await__'): await result
        except Exception: pass

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jislam\s+(.+)$"))
    async def islam_query(event):
        q=event.pattern_match.group(1).strip()
        matches=[]
        terms=set(re.findall(r'\w+', q.lower()))
        for item in library:
            hay=(item.get('title','')+' '+item.get('text','')).lower()
            score=sum(1 for t in terms if len(t)>2 and t in hay)
            if score: matches.append((score,item))
        matches.sort(key=lambda x:x[0], reverse=True)
        excerpts='\n\n'.join(f"[{x.get('kind','Source')}] {x.get('title')} | {x.get('citation','Citation not supplied')} | Owner-attested: {x.get('owner_attested',False)}\n{x.get('text','')[:1800]}" for _,x in matches[:4])
        prompt=("Answer in Hinglish, source-first. Never invent Quran verses, Hadith wording, grades, book/page references, "
                "or quotes attributed to Ala Hazrat. Separate supplied source excerpts from explanation. "
                "If no reliable source excerpt is present, clearly say you cannot verify the exact quotation/reference. "
                "For fatwas, advise consulting a qualified scholar.\nQuestion: "+q+
                ("\nLibrary excerpts (uploaded by user; owner-attestation is not independent verification):\n"+excerpts if excerpts else "\nNo matching uploaded source was found."))
        status=await event.reply('🕌 Source search and explanation...')
        try: await status.edit(await ask_ai(prompt))
        except Exception as e: await status.edit('AI unavailable: '+str(e)[:180])

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jislam_import(?:\s+(quran|hadith|ala-hazrat|other))?(?:\s+(.+))?$"))
    async def import_source(event):
        if int(event.sender_id or 0) != int(account_id): return
        if not event.is_reply:
            await event.reply('PDF/TXT/document par reply karke `.jislam_import hadith Book-Name, volume/page` bhejo.'); return
        msg=await event.get_reply_message()
        kind=event.pattern_match.group(1) or 'other'
        citation=(event.pattern_match.group(2) or '').strip()
        if not msg.document:
            text=msg.raw_text or ''
        else:
            name=(getattr(msg.file,'name','') or '').lower()
            if not (name.endswith('.pdf') or name.endswith('.txt')):
                await event.reply('Abhi sirf searchable PDF/TXT import supported hai.'); return
            path=await client.download_media(msg)
            try:
                if name.endswith('.pdf'):
                    reader=PdfReader(path)
                    text='\n'.join((p.extract_text() or '') for p in reader.pages)
                else:
                    with open(path,'r',encoding='utf-8',errors='ignore') as f: text=f.read()
            finally:
                try: os.unlink(path)
                except Exception: pass
        text=(text or '').strip()
        if not text:
            await event.reply('Readable text nahi mila; scanned PDF ke liye OCR alag se chahiye.'); return
        item={'id':str(int(time.time()*1000)),'kind':kind,'title':getattr(msg.file,'name',None) or (text[:70].replace('\n',' ')),
              'citation':citation or 'Citation not supplied','owner_attested':False,'text':text[:MAX_LIBRARY_CHARS], 'added_at':int(time.time())}
        library.append(item); del library[:-30]
        await save()
        await event.reply(f"✅ Source library mein add hua. ID: `{item['id']}`\nAbhi status: **Not independently verified / not owner-attested**. Search: `.jislam <question>`")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jislam_attest\s+(\d+)\s+(.+)$"))
    async def attest_source(event):
        if int(event.sender_id or 0) != int(account_id): return
        sid=event.pattern_match.group(1); citation=event.pattern_match.group(2).strip()
        item=next((x for x in library if x.get('id')==sid),None)
        if not item: await event.reply('Source ID nahi mila.'); return
        item['citation']=citation; item['owner_attested']=True; await save()
        await event.reply('✅ Aapki source-attestation save hui. Note: ye independent scholarly verification ka proof nahi hai.')

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jislam_sources$"))
    async def list_sources(event):
        lines=[f"{x['id']} | {x.get('kind')} | {x.get('title','')[:60]} | owner-attested={x.get('owner_attested',False)}" for x in library[-20:]]
        await event.reply('📚 **Islamic source library**\n'+('\n'.join(lines) if lines else 'Library empty.')+'\n\nImport: reply `.jislam_import hadith Book/page`')


"""Platform search helper: returns official/public search pages, not unauthorized downloads."""

def register_media_search(client, account_id, db, save_callback):
    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jforward$"))
    async def forward_media(event):
        if not event.is_reply:
            await event.reply('Telegram video/media par reply karke `.jforward` bhejo.')
            return
        msg = await event.get_reply_message()
        if not msg or not msg.media:
            await event.reply('Replied message mein media nahi mila.')
            return
        try:
            await client.send_file(event.chat_id, msg.media, caption='📹 Shared media', reply_to=event.id)
        except Exception as exc:
            await event.reply('Media share nahi ho saka: ' + str(exc)[:160])

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jsearch\s+(.+)$"))
    async def search(event):
        q=event.pattern_match.group(1).strip()
        enc=quote_plus(q)
        text=(f"🔎 **Search results for:** {q}\n\n"
              f"▶️ YouTube: https://www.youtube.com/results?search_query={enc}\n"
              f"📸 Instagram: https://www.instagram.com/explore/search/keyword/?q={enc}\n"
              f"✈️ Telegram public search: https://t.me/s/{enc}\n\n"
              "Platform access and indexing vary. Only public/accessible results appear. Jarvis does not bypass platform restrictions or download protected videos. Reply to an already available Telegram video with `.jforward` to send it onward.")
        await event.reply(text, link_preview=True)


"""Simple persistent notes and AI summaries."""

def register_personal_tools(client, account_id, db, save_callback, ask_ai):
    data=db.setdefault("jarvis_personal",{})
    data.setdefault("notes",[])
    async def save():
        try:
            r=save_callback()
            if hasattr(r,"__await__"): await r
        except Exception: pass

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jnote\s+(.+)$"))
    async def note_add(event):
        text=event.pattern_match.group(1).strip()
        data["notes"].append({"text":text[:1000],"time":int(time.time())})
        data["notes"]=data["notes"][-100:]
        await save(); await event.reply("📝 Note saved.")

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jnotes$"))
    async def notes(event):
        items=data.get("notes",[])
        await event.reply("📝 **Your notes**\n"+("\n".join(f"{i+1}. {x['text']}" for i,x in enumerate(items[-20:])) or "No notes saved."))

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.jsummary$"))
    async def summary(event):
        if not event.is_reply:
            await event.reply("Kisi message par reply karke `.jsummary` bhejo."); return
        msg=await event.get_reply_message()
        text=msg.raw_text or ""
        if not text: await event.reply("Replied message mein readable text nahi."); return
        try: await event.reply(await ask_ai("Summarize this in Hinglish, preserving key facts:\n"+text[:12000]))
        except Exception as e: await event.reply("Summary failed: "+str(e)[:180])
