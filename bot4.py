"""Quran lookup and searchable user-supplied Islamic source library.
No source is labelled verified merely because it was uploaded. The owner must attest to it.
"""
import re, time, aiohttp
from telethon import events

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
                    from pypdf import PdfReader
                    reader=PdfReader(path)
                    text='\n'.join((p.extract_text() or '') for p in reader.pages)
                else:
                    with open(path,'r',encoding='utf-8',errors='ignore') as f: text=f.read()
            finally:
                import os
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
