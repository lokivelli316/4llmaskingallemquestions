import json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'termux'))
from history_core import HistoryDB, text_of

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=HistoryDB(Path(self.temp.name)/'archive.sqlite')
    def tearDown(self): self.db.db.close();self.temp.cleanup()
    def test_chatgpt_graph_full_alternates_and_rerun(self):
        export=[{'id':'chat_0001','title':'Two answers','current_node':'a2',
          'create_time':1760000000,'mapping':{
           'root':{'parent':None,'message':None},
           'u1':{'parent':'root','message':{'author':{'role':'user'},'content':{'parts':['keep entire chat']},'create_time':1760000001}},
           'a1':{'parent':'u1','message':{'author':{'role':'assistant'},'content':{'parts':['first answer']},'create_time':1760000002}},
           'a2':{'parent':'u1','message':{'author':{'role':'assistant'},'content':{'parts':['revised answer']},'create_time':1760000003}}
          }}]
        raw=json.dumps(export).encode()
        self.assertEqual(self.db.import_bytes(raw,'conversations.json'),(1,3))
        self.assertEqual(self.db.stats()['messages'],3)
        self.assertEqual(len(self.db.search('revised')),1)
        self.assertEqual(len(self.db.search('first')),1)
        branches={x['body']:x['branch'] for x in self.db.conversation(1)['messages']}
        self.assertEqual(branches['first answer'],'alternate')
        self.assertEqual(branches['revised answer'],'current')
        self.assertEqual(self.db.import_bytes(raw,'conversations.json'),(0,0))
        self.assertEqual(self.db.stats()['messages'],3)
    def test_claude_and_csv(self):
        claude=[{'uuid':'c-1','name':'Recover repo','chat_messages':[{'uuid':'m1','sender':'human','text':'find me the lost code'},{'uuid':'m2','sender':'assistant','text':'found file name'}]}]
        self.db.import_bytes(json.dumps(claude).encode(),'claude.json')
        self.assertEqual(self.db.search('lost')[0]['provider'],'claude')
        self.db.import_bytes(b'prompt,response\nquestion,solution\n','rows.csv')
        self.assertEqual(self.db.stats()['messages'],4)
    def test_zip_safety_and_document(self):
        p=Path(self.temp.name)/'bundle.zip'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('x/notes.md','# LOST NOTES\nLots of text')
            z.writestr('../../ignored.exe','not parsed')
            z.writestr('x/meta.json','{"messages":[{"role":"user","content":"full archive"}]}')
        r=self.db.import_path(p)
        self.assertEqual(r['files'],2)
        self.assertEqual(len(self.db.search('LOST')),1)
        self.assertEqual(len(self.db.search('archive')),1)
    def test_capture_incremental(self):
        one={'provider':'grok','url':'https://grok.com/c/1','title':'Test','messages':[{'id':'a','role':'user','content':'beginning'}]}
        self.db.capture(one)
        self.assertEqual(self.db.stats()['messages'],1)
        one['messages'].append({'id':'b','role':'assistant','content':'middle complete'})
        self.db.capture(one)
        self.assertEqual(self.db.stats()['messages'],2)
    def test_literal_quote(self):
        self.db.import_bytes(b'hello context 2 words','example.txt')
        self.assertEqual(len(self.db.search('hello context')),1)
        self.assertEqual(len(self.db.search('"unexpected syntax')),0)
    def test_html(self):
        self.db.import_bytes(b'<h1>Hello</h1><script>password hidden</script><p>searchable line</p>','chat.html')
        self.assertEqual(len(self.db.search('searchable')),1)
        self.assertEqual(len(self.db.search('password')),0)

if __name__=='__main__':unittest.main(verbosity=2)
