import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import sync

A='https://a.github.io/repo.json'
B='https://b.github.io/repo.json'
P={'id':'org.test.clock','name':'Clock','version':'1.1','file':'clock.json','only':'bar','app':'org.test.app'}
D={P['id']:'Zeigt die Uhr an.'}
EN={P['id']:['Clock','Status Bar']}
BODY=json.dumps(dict(P,script='throw Error("never execute")')).encode()

class Tests(unittest.TestCase):
    def test_external_targets(self):
        for v in ('http://a.github.io/foo','https://127.0.0.1/x','file:///etc/hosts','https://evilgithub.io/foo',
                  'https://a.github.io@evil.com/foo','https://a.github.io/%2e%2e/foo','https://[::1]/a','https://a.github.io/foo?a=1',
                  'https://raw.githubusercontent.com/mattisklein/jinsb-atlas/main/repo.json'):
            self.assertFalse(sync.address(v))
        self.assertEqual(sync.resolve(A,'packages/a.json'),'https://a.github.io/packages/a.json')
        self.assertEqual(sync.resolve(A,'//evil.com/1'),'')
    def test_verified_entry(self):
        with patch.object(sync,'download',return_value=BODY):
            result=sync.entry(A,P,None)
            self.assertEqual(result['app'],P['app'])
            self.assertEqual(result['only'],'bar')
            self.assertEqual(result['sha256'],hashlib.sha256(BODY).hexdigest())
            self.assertNotIn('script',result)
            self.assertFalse(sync.entry(A,dict(P,id='other'),None))
            self.assertFalse(sync.entry(A,dict(P,version='1.2'),None))
            self.assertFalse(sync.entry(A,dict(P,sha256='b'*64),None))
            self.assertFalse(sync.entry(A,dict(P,app='changed'),None))
            self.assertFalse(sync.entry(A,dict(P,id='io.github.mattisklein.dawn'),None))
    def test_update_failure_and_pin(self):
        with patch.object(sync,'download',return_value=BODY):
            row=sync.entry(A,P,None)
            prior=dict(row,version='1.0')
            self.assertFalse(sync.entry(B,P,prior))
            self.assertEqual(sync.entry(A,P,prior),row)
            self.assertEqual(sync.entry(A,dict(P,version='0.8'),prior),prior)
            with patch.object(sync,'manifest',side_effect=lambda u:[dict(P,version='99')] if u==B else None):
                kept,_,_=sync.build([B,A],D,[row],True,EN)
                self.assertEqual(kept[0]['origin'],A)
                self.assertEqual(kept[0]['version'],'1.1')
    def test_pending_translation(self):
        with patch.object(sync,'manifest',return_value=[P]),patch.object(sync,'download',return_value=BODY):
            rows,q,_=sync.build([A],{},[],True,EN)
            self.assertEqual(rows,[])
            self.assertIn(P['id'],q)
            rows,q,_=sync.build([A],D,[],True,EN)
            self.assertEqual(rows[0]['description'],D[P['id']])
            self.assertFalse(q)
    def test_history(self):
        x=dict(P,origin=A)
        log=sync.additions(None,[x],'init')
        sync.additions(log,[dict(x,version='3')],'update')
        self.assertFalse(log['events'])
        sync.additions(log,[x,dict(x,id='second',origin=B)],'new')
        self.assertEqual(log['events'],[{'at':'new','packages':{'second':'Clock'},'sources':[B]}])
    def test_public_index(self):
        data=sync.load('repo.json',{})
        ids=set()
        for p in data['packages']:
            self.assertTrue(sync.ID.fullmatch(p['id']))
            self.assertNotIn(p['id'],ids)
            ids.add(p['id'])
            self.assertTrue(sync.address(p['origin']) and sync.address(p['file']))
            self.assertTrue(sync.HEX.fullmatch(p['sha256']))
            self.assertNotIn('script',p)
            self.assertTrue(p['description'] and p['description']!='SKIP')
            if not sync.address(p['icon']):
                self.assertTrue(p['icon'].startswith('icons/') and sync.image(Path(p['icon']).read_bytes()))
        self.assertTrue(sync.image(Path(data['icon']).read_bytes()))
        self.assertTrue(all(i.endswith(('seconds.bar','orbitdock')) for i in ids if i.startswith('io.github.mattisklein.')))
    def test_duplicates(self):
        rows=[dict(P,name='AppData',id='org.'+a+'.appdata',author=a) for a in ('John','Jane','Alex')]
        sync.describe(rows,{r['id']:'Zeigt App-Details.' for r in rows})
        self.assertIn('2 ähnliche Varianten',rows[0]['description'])
        self.assertIn('Jane',rows[0]['description'])
        self.assertGreater(sync.ver('1.10'),sync.ver('1.9'))
    def test_removed_id_cannot_be_taken_over_by_a_mirror(self):
        with patch.object(sync,'download',return_value=BODY),patch.object(sync,'manifest',return_value=[P]):
            first=sync.entry(A,P,None)
            rows,_,_=sync.build([B],D,[],True,EN,{first['id']:first})
            self.assertFalse(rows)
            rows,_,_=sync.build([A],D,[],True,EN,{first['id']:first})
            self.assertEqual(len(rows),1)
    def test_misleading_name(self):
        rows=[dict(P,id=i,name='Drift') for i in ['com.houdini27.drift','io.github.justaiden9.drift']]
        sync.describe(rows,{rows[0]['id']:'Bewegt das Dock.',rows[1]['id']:'Animiert das Hintergrundbild.'})
        self.assertNotIn('ähnliche',rows[0]['description'])
        self.assertNotIn('ähnliche',rows[1]['description'])
    def test_exclusions_for_maintainers(self):
        manifest=sync.load('de.json',{})
        self.assertEqual(sync.load('excluded.json',[]),sorted(k for k,v in manifest.items() if v=='SKIP'))

    def test_all_published_names_and_categories(self):
        labels=sync.english_labels(sync.load('intake.json',{}))
        categories=set(sync.load('sections.json',[]))
        index=sync.load('repo.json',{})
        for p in index['packages']:
            self.assertIn(p['section'],categories)
            self.assertTrue(sync.valid_label([p['name'],p['section']],categories),p['id'])
            self.assertIn(p['id'],labels)
        self.assertEqual(labels['com.bs.atajosensilencio'][0],'Silent Shortcuts')
        self.assertEqual(labels['com.ajie.cask3.wechat'],['Cask 3 (WeChat)','List Animations'])
        self.assertEqual(labels['io.github.mattisklein.seconds.bar'],['Seconds','Status Bar'])

    def test_language_gate(self):
        sections={'Status Bar'}
        for name in ['时钟','Atajos en silencio','Cerrar todo','Heure et Date','Clock · Tiếng Việt','Clock\n','',None,[]]:
            self.assertFalse(sync.valid_label([name,'Status Bar'],sections))
        for value in [['Clock','状态栏'],['Clock','AccueIl'],['Clock'],None,'Clock',{},['Clock',[]]]:
            self.assertFalse(sync.valid_label(value,sections))
        self.assertTrue(sync.valid_label(['2nd Plus','Status Bar'],sections))
        with patch.object(sync,'manifest',return_value=[P]),patch.object(sync,'download') as get:
            rows,waiting,_=sync.build([A],D,[],True,{})
            self.assertEqual(rows,[])
            self.assertIn(P['id'],waiting)
            get.assert_not_called()

    def test_names_survive_cached_and_updated_packages_and_outages(self):
        upstream=dict(P,name='Horloge',section='状态栏')
        with patch.object(sync,'download',return_value=BODY):
            cached=sync.entry(A,upstream,None)
            for manifest,prior in (([upstream],dict(cached,version='1.0')),([upstream],cached),(None,cached)):
                with patch.object(sync,'manifest',return_value=manifest):
                    rows,_,_=sync.build([A],D,[dict(prior)],True,EN)
                    self.assertEqual(len(rows),1)
                    self.assertEqual((rows[0]['name'],rows[0]['section']),tuple(EN[P['id']]))
                    self.assertEqual(rows[0]['sha256'],cached['sha256'])
                    self.assertEqual(rows[0]['description'],D[P['id']])

    def test_related_and_history_use_english_names(self):
        rows=[dict(P,id='org.'+n+'.appdata',name='应用数据',author=n,origin=A) for n in ('one','two')]
        labels={p['id']:['AppData','Home Screen'] for p in rows}
        log=sync.additions(None,rows[:1],'first')
        sync.additions(log,rows,'second')
        sync.present(rows,{i:'Zeigt Daten an.' for i in labels},labels)
        self.assertIn('AppData',rows[0]['description'])
        self.assertNotIn('应用数据',rows[0]['description'])
        events=sync.additions(log,rows,'third')['events']
        self.assertEqual(events,[dict(at='second',packages={'org.two.appdata':'AppData'},sources=[])])

    def test_unreviewed_intake_cannot_replace_known_labels(self):
        labels=sync.english_labels({'english':{
            'com.bs.atajosensilencio':['Wrong Name','Apps'],
            'test.pending':['Cerrar todo','App Switcher'],
            'test.ready':['Close All','App Switcher']
        }})
        self.assertEqual(labels['com.bs.atajosensilencio'][0],'Silent Shortcuts')
        self.assertNotIn('test.pending',labels)
        self.assertEqual(labels['test.ready'],['Close All','App Switcher'])
