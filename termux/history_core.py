#!/usr/bin/env python3
"""Offline, non-destructive multi-provider LLM history indexing and retrieval."""
import csv, hashlib, html, io, json, re, sqlite3, zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

MAX_ZIP_FILES = 3000
MAX_ZIP_ITEM = 512 * 1024 * 1024
MAX_ZIP_TOTAL = 2 * 1024 * 1024 * 1024
EXTENSIONS = {'.json', '.jsonl', '.md', '.txt', '.csv', '.html', '.htm'}


def tidy_time(v):
    if v is None or v == '': return ''
    if isinstance(v, (int, float)):
        try: return datetime.fromtimestamp(v, timezone.utc).isoformat()
        except (OSError, ValueError, OverflowError): return ''
    return str(v)


def normalized_role(s):
    s = str(s or 'unknown').lower()
    if s in ('human', 'user', 'prompt'): return 'user'
    if s in ('assistant', 'ai', 'model', 'bot', 'gpt', 'claude'): return 'assistant'
    if s in ('system', 'developer'): return s
    if s in ('tool', 'function'): return 'tool'
    return s[:60]


def text_of(value):
    if value is None: return ''
    if isinstance(value, str): return value
    if isinstance(value, (int, float, bool)): return str(value)
    if isinstance(value, list): return '\n'.join(filter(None, (text_of(x) for x in value)))
    if isinstance(value, dict):
        if 'parts' in value: return text_of(value['parts'])
        for k in ('text', 'body', 'value', 'result', 'message', 'content'):
            if k in value and value[k] is not value: return text_of(value[k])
        if value.get('type') in ('image', 'audio', 'video', 'file', 'image_asset_pointer'):
            return '[non-text '+str(value.get('type'))+'; associated asset not text-indexed]'
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def sha(s): return hashlib.sha256(s.encode('utf-8', errors='replace')).hexdigest()


class TextHTML(HTMLParser):
    def __init__(self): super().__init__(); self.blocks=[]; self.blocked=0
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript'): self.blocked+=1
        if not self.blocked and tag in ('p','div','section','br','li','article','h1','h2','h3'): self.blocks.append('\n')
    def handle_endtag(self, tag):
        if tag in ('script','style','noscript') and self.blocked: self.blocked-=1
    def handle_data(self, data):
        if not self.blocked: self.blocks.append(data)


class HistoryDB:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA busy_timeout=10000')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS conversations(
          id INTEGER PRIMARY KEY, provider TEXT NOT NULL, external_id TEXT NOT NULL,
          title TEXT NOT NULL, source_file TEXT NOT NULL DEFAULT '', url TEXT NOT NULL DEFAULT '',
          created TEXT NOT NULL DEFAULT '', updated TEXT NOT NULL DEFAULT '',
          UNIQUE(provider,external_id));
        CREATE TABLE IF NOT EXISTS messages(
          id INTEGER PRIMARY KEY, conversation_id INTEGER NOT NULL REFERENCES conversations(id),
          external_id TEXT NOT NULL, parent_id TEXT NOT NULL DEFAULT '', branch TEXT NOT NULL DEFAULT '',
          role TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL DEFAULT '',
          sequence INTEGER NOT NULL DEFAULT 0,
          UNIQUE(conversation_id,external_id));
        CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id,sequence,id);
        CREATE INDEX IF NOT EXISTS idx_conversations_provider ON conversations(provider);
        CREATE TABLE IF NOT EXISTS import_log(
          id INTEGER PRIMARY KEY, filename TEXT, digest TEXT, status TEXT,
          conversations INTEGER, messages INTEGER, completed TEXT);
        ''')
        self.fts = False
        try:
            self.db.executescript('''
            CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(body,content='messages',content_rowid='id',tokenize='unicode61');
            CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
              INSERT INTO messages_fts(rowid,body) VALUES(new.id,new.body); END;
            CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON messages BEGIN
              INSERT INTO messages_fts(messages_fts,rowid,body) VALUES('delete',old.id,old.body); END;
            CREATE TRIGGER IF NOT EXISTS messages_au AFTER UPDATE ON messages BEGIN
              INSERT INTO messages_fts(messages_fts,rowid,body) VALUES('delete',old.id,old.body);
              INSERT INTO messages_fts(rowid,body) VALUES(new.id,new.body); END;
            ''')
            self.fts = True
        except sqlite3.OperationalError: pass
        self.db.commit()

    def add_conversation(self, p, external_id, title, origin, url='', created='', updated=''):
        self.db.execute('''INSERT INTO conversations(provider,external_id,title,source_file,url,created,updated)
          VALUES(?,?,?,?,?,?,?) ON CONFLICT(provider,external_id) DO UPDATE SET
          title=excluded.title, source_file=excluded.source_file,
          url=CASE WHEN excluded.url!='' THEN excluded.url ELSE conversations.url END,
          updated=CASE WHEN excluded.updated!='' THEN excluded.updated ELSE conversations.updated END''',
          (p, str(external_id), str(title)[:500], origin, str(url or ''),tidy_time(created),tidy_time(updated)))
        return self.db.execute('SELECT id FROM conversations WHERE provider=? AND external_id=?', (p,str(external_id))).fetchone()[0]

    def add_message(self, cid, external_id, role, body, seq, created='', parent='', branch=''):
        self.db.execute('''INSERT INTO messages(conversation_id,external_id,role,body,sequence,created,parent_id,branch)
          VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(conversation_id,external_id) DO UPDATE SET
          role=excluded.role, body=excluded.body, sequence=excluded.sequence, created=excluded.created,
          parent_id=excluded.parent_id, branch=excluded.branch''',
          (cid,str(external_id),normalized_role(role),str(body),int(seq),tidy_time(created),str(parent or ''),str(branch or '')))

    def stats(self):
        return dict(conversations=self.db.execute('SELECT COUNT(*) FROM conversations').fetchone()[0],
                    messages=self.db.execute('SELECT COUNT(*) FROM messages').fetchone()[0],
                    providers=[dict(r) for r in self.db.execute('SELECT provider, COUNT(*) conversations FROM conversations GROUP BY provider ORDER BY conversations DESC')],
                    fts5=self.fts)

    def search(self, q='', provider='', role='', start='', end='', limit=60, offset=0):
        limit=max(1,min(int(limit),200)); offset=max(0,int(offset))
        clauses=[]; params=[]
        if provider: clauses.append('c.provider=?'); params.append(provider)
        if role: clauses.append('m.role=?'); params.append(role)
        if start: clauses.append('m.created>=?'); params.append(start)
        if end: clauses.append('m.created<=?'); params.append(end+'T23:59:59' if len(end)==10 else end)
        base=' FROM messages m JOIN conversations c ON c.id=m.conversation_id '
        where=(' AND '.join(clauses))
        fields='SELECT m.id,m.conversation_id,m.role,m.body,m.created,m.branch,m.sequence,c.title,c.provider,c.url '
        if q.strip() and self.fts:
            for terms in (q.strip(), '"'+q.strip().replace('"','""')+'"'):
                try:
                    cond=(' WHERE '+where+' AND ' if where else ' WHERE ')+'messages_fts MATCH ?'
                    rows=self.db.execute(fields+base+' JOIN messages_fts ON messages_fts.rowid=m.id'+cond+
                       ' ORDER BY bm25(messages_fts),m.id DESC LIMIT ? OFFSET ?',params+[terms,limit,offset]).fetchall()
                    return [dict(r) for r in rows]
                except sqlite3.OperationalError: pass
        if q.strip(): clauses.append('m.body LIKE ? COLLATE NOCASE'); params.append('%'+q.strip()+'%')
        cond=' WHERE '+' AND '.join(clauses) if clauses else ''
        rows=self.db.execute(fields+base+cond+' ORDER BY m.id DESC LIMIT ? OFFSET ?',params+[limit,offset]).fetchall()
        return [dict(r) for r in rows]

    def conversation(self, cid):
        c=self.db.execute('SELECT * FROM conversations WHERE id=?',(cid,)).fetchone()
        if not c: return None
        return {'conversation':dict(c), 'messages':[dict(r) for r in self.db.execute(
            'SELECT * FROM messages WHERE conversation_id=? ORDER BY sequence,id',(cid,))]}

    def recent_imports(self):
        return [dict(r) for r in self.db.execute('SELECT * FROM import_log ORDER BY id DESC LIMIT 25')]

    def import_path(self, path, provider='auto'):
        path=Path(path).expanduser()
        if not path.is_file(): raise FileNotFoundError(str(path))
        outcome={'files':0,'conversations':0,'messages':0,'skipped':0,'errors':[]}
        if path.suffix.lower()=='.zip':
            with zipfile.ZipFile(path) as z:
                infos=[i for i in z.infolist() if not i.is_dir() and Path(i.filename).suffix.lower() in EXTENSIONS]
                if len(infos)>MAX_ZIP_FILES: raise ValueError('Archive contains too many documents')
                if sum(i.file_size for i in infos)>MAX_ZIP_TOTAL: raise ValueError('Archive uncompressed size exceeds 2GB limit')
                # Official ChatGPT export: prefer conversations.json, skip chat.html duplicate.
                has_export=any(re.fullmatch(r'conversations(?:_\d+)?\.json',Path(i.filename).name,re.I) for i in infos)
                for info in infos:
                    if info.file_size>MAX_ZIP_ITEM:
                        outcome['skipped']+=1; continue
                    if has_export and (Path(info.filename).name.lower()=='chat.html' or
                        (Path(info.filename).suffix=='.json' and not re.fullmatch(r'conversations(?:_\d+)?\.json',Path(info.filename).name,re.I))):
                        outcome['skipped']+=1; continue
                    # zip names are labels only; never extract onto disk
                    try:
                        raw=z.read(info)
                        got=self.import_bytes(raw,info.filename,provider)
                        outcome['files']+=1; outcome['conversations']+=got[0]; outcome['messages']+=got[1]
                    except (ValueError,UnicodeError,KeyError,json.JSONDecodeError) as ex:
                        outcome['errors'].append({'file':info.filename,'error':str(ex)[:250]})
        else:
            with path.open('rb') as f: raw=f.read()
            got=self.import_bytes(raw,str(path),provider)
            outcome['files']=1;outcome['conversations']=got[0];outcome['messages']=got[1]
        return outcome

    def import_bytes(self, raw, filename, provider='auto'):
        suffix=Path(filename).suffix.lower()
        if suffix not in EXTENSIONS: raise ValueError('Unsupported extension: '+suffix)
        if len(raw)>MAX_ZIP_ITEM: raise ValueError('File exceeds 512MB')
        digest=hashlib.sha256(raw).hexdigest()
        # Skip unchanged file without making duplicate audit rows
        old=self.db.execute('SELECT conversations,messages FROM import_log WHERE filename=? AND digest=? AND status="ok" ORDER BY id DESC LIMIT 1',
                            (filename,digest)).fetchone()
        if old: return (0,0)
        content=raw.decode('utf-8-sig',errors='replace')
        p=provider if provider!='auto' else ('chatgpt' if re.search(r'conversations(?:_\d+)?\.json$',filename,re.I) else 'document')
        before=self.db.total_changes
        if suffix in ('.json','.jsonl'):
            if suffix=='.jsonl':
                data=[json.loads(line) for line in content.splitlines() if line.strip()]
            else: data=json.loads(content)
            counts=self.import_json(data,filename,p,digest)
        elif suffix=='.csv': counts=self.import_csv(content,filename,p,digest)
        else:
            if suffix in ('.html','.htm'):
                parser=TextHTML(); parser.feed(content); content=html.unescape(''.join(parser.blocks))
            counts=self.import_text(content,filename,p,digest)
        self.db.execute('INSERT INTO import_log(filename,digest,status,conversations,messages,completed) VALUES(?,?,?,?,?,?)',
                        (filename,digest,'ok',counts[0],counts[1],datetime.now(timezone.utc).isoformat()))
        self.db.commit()
        return counts

    def import_json(self,data,filename,provider,digest):
        if isinstance(data,dict) and 'conversations' in data and isinstance(data['conversations'],list):
            data=data['conversations']
        elif isinstance(data,dict) and 'chats' in data and isinstance(data['chats'],list): data=data['chats']
        elif isinstance(data,dict) and 'history' in data and isinstance(data['history'],list): data=data['history']
        elif not isinstance(data,list): data=[data]
        if not data: return (0,0)
        total_c=total_m=0
        # Flat list of messages becomes one conversation, not dozens.
        if all(isinstance(x,dict) and ('role' in x or 'sender' in x) and
               ('content' in x or 'text' in x or 'body' in x) and not ('chat_messages' in x) for x in data):
            data=[{'title':Path(filename).stem,'messages':data}]
        for index,obj in enumerate(data):
            if not isinstance(obj,dict):
                obj={'title':Path(filename).stem,'messages':[{'role':'unknown','content':text_of(obj)}]}
            is_chatgpt='mapping' in obj and isinstance(obj.get('mapping'),dict)
            if is_chatgpt: provider_of='chatgpt'
            elif 'chat_messages' in obj and provider=='document': provider_of='claude'
            elif provider=='document' and 'turns' in obj: provider_of='gemini'
            else: provider_of=provider
            extid=obj.get('id') or obj.get('uuid') or obj.get('conversation_id') or obj.get('chat_id') or (digest+':'+str(index))
            title=obj.get('title') or obj.get('name') or obj.get('conversation_title') or Path(filename).stem
            if not is_chatgpt and not any(k in obj for k in ('messages','chat_messages','turns','items','content')):
                raise ValueError('Unrecognized chat JSON schema. Nothing indexed from '+filename)
            cid=self.add_conversation(provider_of,extid,title,filename,obj.get('url',''),
                                      obj.get('create_time') or obj.get('created_at') or obj.get('created'),
                                      obj.get('update_time') or obj.get('updated_at') or obj.get('updated'))
            if is_chatgpt:
                mapping=obj['mapping']; current=obj.get('current_node'); branch_ids=set(); seen=set()
                while current and current not in seen and current in mapping:
                    branch_ids.add(current); seen.add(current); current=mapping[current].get('parent')
                messages=[]
                for node_id,node in mapping.items():
                    msg=node.get('message') if isinstance(node,dict) else None
                    if not isinstance(msg,dict): continue
                    author=msg.get('author') or {}; role=author.get('role') if isinstance(author,dict) else author
                    body=text_of(msg.get('content'))
                    if not body and (msg.get('metadata') or {}).get('attachments'):
                        body='[non-text attachments; metadata preserved in original export]'
                    if not body: continue
                    messages.append((node_id,role,body,msg.get('create_time') or node.get('create_time'),node.get('parent'),
                                     'current' if node_id in branch_ids else 'alternate'))
                messages.sort(key=lambda t:(tidy_time(t[3]) or '',str(t[0])))
                for seq,(mid,role,body,ts,parent,branch) in enumerate(messages):
                    self.add_message(cid,mid,role,body,seq,ts,parent,branch)
                total_m+=len(messages)
            else:
                messages=obj.get('chat_messages') or obj.get('messages') or obj.get('turns') or obj.get('items') or []
                if not messages and 'content' in obj: messages=[obj]
                if not isinstance(messages,list): messages=[messages]
                for seq,msg in enumerate(messages):
                    if not isinstance(msg,dict): msg={'role':'unknown','content':msg}
                    role=msg.get('role') or msg.get('sender') or msg.get('author') or 'unknown'
                    if isinstance(role,dict): role=role.get('role') or role.get('name')
                    body=text_of(msg.get('text') if 'text' in msg else msg.get('content',msg.get('body',msg.get('message',''))))
                    if not body: continue
                    mid=msg.get('uuid') or msg.get('id') or msg.get('message_id') or sha(str(seq)+body)
                    self.add_message(cid,mid,role,body,seq,msg.get('created_at') or msg.get('created') or msg.get('timestamp'),
                                     msg.get('parent') or '',msg.get('branch') or '')
                    total_m+=1
            total_c+=1
        return total_c,total_m

    def import_csv(self,txt,filename,provider,digest):
        rd=csv.DictReader(io.StringIO(txt)); headers=set((x or '').lower() for x in (rd.fieldnames or []))
        cid=self.add_conversation(provider,digest,Path(filename).stem,filename)
        count=0
        for seq,row in enumerate(rd):
            row={str(k).lower():v for k,v in row.items() if k}
            if 'prompt' in headers and ('completion' in headers or 'response' in headers):
                for label,key in (('user','prompt'),('assistant','completion' if 'completion' in headers else 'response')):
                    if row.get(key): self.add_message(cid,str(seq)+':'+key,label,row[key],seq*2+(label=='assistant')); count+=1
            else:
                body=row.get('content') or row.get('text') or row.get('body') or row.get('prompt') or json.dumps(row,ensure_ascii=False)
                self.add_message(cid,str(seq),row.get('role','unknown'),body,seq,row.get('timestamp') or row.get('date',''))
                count+=1
        return (1,count)

    def import_text(self,txt,filename,provider,digest):
        cid=self.add_conversation(provider,digest,Path(filename).stem,filename)
        # Preserve original byte-order text and headings, rather than guessing chat roles.
        self.add_message(cid,'document','document',txt,0)
        return (1,1)

    def capture(self,obj):
        if not isinstance(obj,dict): raise ValueError('Capture must be a JSON object')
        source=str(obj.get('provider') or 'browser')[:50]
        if source not in ('chatgpt','claude','gemini','grok','deepseek','perplexity','copilot','mistral','poe','other','browser'):
            source='browser'
        url=str(obj.get('url') or '')[:2000]
        # Browser captures only user-selected conversations; never system-wide scanning.
        eid=str(obj.get('id') or url or sha(str(obj.get('title'))+str(obj.get('messages'))))[:1000]
        cid=self.add_conversation(source,eid,str(obj.get('title') or 'Captured conversation'), 'browser capture',url)
        messages=obj.get('messages',[])
        if not isinstance(messages,list) or len(messages)>20000: raise ValueError('Expected list of up to 20,000 messages')
        for i,m in enumerate(messages):
            if not isinstance(m,dict): continue
            body=str(m.get('content') or m.get('text') or '')
            if not body: continue
            mid=m.get('id') or sha(str(i)+':'+body)
            self.add_message(cid,mid,m.get('role','unknown'),body,i,m.get('created'))
        self.db.commit()
        return {'conversation_id':cid,'messages_seen':len(messages),'provider':source}
