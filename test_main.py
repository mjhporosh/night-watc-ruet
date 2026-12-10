import copy, json, sys, threading, time, unittest, tempfile, os, io
from email.message import Message
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import main

SAMPLE=Path(__file__).with_name('Night_Watch_Night_0.json')

class NightWatchChecks(unittest.TestCase):
 @classmethod
 def setUpClass(cls): cls.sample=json.loads(SAMPLE.read_text())
 def test_night_zero_out_of_order(self):
  d=self.sample; n=main.Night(d['deliveries'][0]['event']); got={}
  for i in (0,1):
   x=d['deliveries'][i];got[x['event']['seq']]=n.accept(x['event'])
  def send(x):got[x['event']['seq']]=n.accept(x['event'])
  a=threading.Thread(target=send,args=(d['deliveries'][3],));a.start();time.sleep(.02)
  b=threading.Thread(target=send,args=(d['deliveries'][2],));b.start();a.join();b.join()
  for x in d['deliveries'][4:]:got[x['event']['seq']]=n.accept(x['event'])
  for x in d['deliveries']:
   status,body=got[x['event']['seq']]
   self.assertEqual(status,x['status'])
   for k in ('decision','reason_codes','matched_rules','actions','balance_after','facts'):
    self.assertEqual(body.get(k),x['body'].get(k),f"seq={x['event']['seq']} field={k}")
 def test_duplicates_and_payload_mismatch(self):
  e=copy.deepcopy(self.sample['deliveries'][0]['event']);n=main.Night(e)
  first=n.accept(e);self.assertEqual(n.accept(copy.deepcopy(e)),first)
  redelivery=copy.deepcopy(e);redelivery['received_at']='2026-12-10T22:31:00+06:00'
  self.assertEqual(n.accept(redelivery),first)
  changed=copy.deepcopy(e);changed['ts']='2026-12-10T22:30:01+06:00'
  self.assertEqual(n.accept(changed),(409,{'error':'PAYLOAD_MISMATCH'}))
 def test_strictest_matched_decision_and_winning_reasons(self):
  start=copy.deepcopy(self.sample['deliveries'][0]['event']);n=main.Night(start)
  n.accept(start)
  n.rules=[
   {'id':'HOLD-1','priority':1,'enabled':True,'when':{'all':[]},'then':{'decision':'HOLD','reason':'SOCIAL_ENGINEERING_SCAM','freeze':False},'stop':False},
   {'id':'DECLINE-1','priority':2,'enabled':True,'when':{'all':[]},'then':{'decision':'DECLINE','reason':'ACCOUNT_TAKEOVER','freeze':False},'stop':False},
   {'id':'DECLINE-2','priority':3,'enabled':True,'when':{'all':[]},'then':{'decision':'DECLINE','reason':'NONE','freeze':False},'stop':False},
   {'id':'APPROVE-1','priority':4,'enabled':True,'when':{'all':[]},'then':{'decision':'APPROVE','reason':'NONE','freeze':False},'stop':False},
  ]
  event=copy.deepcopy(self.sample['deliveries'][5]['event'])
  event.update(seq=2,session_id=start['session_id'])
  _,resp=n.accept(event)
  self.assertEqual(resp['decision'],'DECLINE')
  self.assertEqual(resp['matched_rules'],['HOLD-1','DECLINE-1','DECLINE-2','APPROVE-1'])
  self.assertEqual(resp['reason_codes'],['ACCOUNT_TAKEOVER'])
 def test_none_is_kept_when_it_is_the_only_winning_reason(self):
  start=copy.deepcopy(self.sample['deliveries'][0]['event']);n=main.Night(start)
  n.accept(start)
  n.rules=[{'id':'NO-REASON','priority':1,'enabled':True,'when':{'all':[]},'then':{'decision':'APPROVE','reason':'NONE','freeze':False},'stop':False}]
  event=copy.deepcopy(self.sample['deliveries'][5]['event']);event.update(seq=2,session_id=start['session_id'])
  _,resp=n.accept(event)
  self.assertEqual(resp['reason_codes'],['NONE'])
 def test_event_fields_are_evaluated_but_not_returned(self):
  rule={'id':'x','priority':1,'enabled':True,'text':'If the amount is 50000 Taka or more, decline it as account takeover, and don\'t check any further rules.'}
  compiled=main.compile_rule(rule)
  facts={'event.amount':50000}
  self.assertTrue(main.eval_cond(compiled['when'],facts))
  self.assertTrue(main.test_leaf(True,'eq',True))
  self.assertFalse(main.test_leaf(True,'eq',1))
 def test_cash_count_feature_groups_by_customer(self):
  current={'type':'MFS_CASHOUT','ts':'2026-12-10T23:00:00+06:00','account_id':'A1','customer':{'id':'C1'}}
  hist=[{'event':{'type':'MFS_CASHOUT','ts':'2026-12-10T22:59:00+06:00','account_id':'A2','customer':{'id':'C1'}}},{'event':{'type':'TRANSFER','ts':'2026-12-10T22:59:30+06:00','account_id':'A1','customer':{'id':'C1'}}}]
  self.assertEqual(main.calc_feature('f.cash_count_60m',current,hist),1)
 def test_card_features_group_by_card_id(self):
  current={'type':'CARD_TXN','seq':4,'ts':'2026-12-10T23:00:00+06:00','account_id':'A1','customer':{'id':'C1'},'card_id':'CARD-A','amount':50}
  hist=[{'event':{'type':'CARD_TXN','seq':1,'ts':'2026-12-10T22:59:00+06:00','account_id':'A1','customer':{'id':'C1'},'card_id':'CARD-B','amount':20}}, {'event':{'type':'CARD_TXN','seq':2,'ts':'2026-12-10T22:59:30+06:00','account_id':'A1','customer':{'id':'C1'},'card_id':'CARD-A','amount':30}}]
  self.assertEqual(main.calc_feature('f.card_count_10m',current,hist),1)
 def test_window_uses_seconds_and_inclusive_boundary(self):
  current={'type':'BILL_PAY','ts':'2026-12-10T23:00:00+06:00','account_id':'A1'}
  hist=[{'event':{'type':'BILL_PAY','ts':'2026-12-10T22:40:00+06:00','account_id':'A1'}}, {'event':{'type':'BILL_PAY','ts':'2026-12-10T22:39:59+06:00','account_id':'A1'}}]
  self.assertEqual(main.calc_feature('f.bills_20m',current,hist),1)
 def test_high_amount_rule_declines_and_freezes(self):
  data=self.sample['deliveries']; start=copy.deepcopy(data[0]['event']); n=main.Night(start)
  for item in data[1:5]: n.accept(copy.deepcopy(item['event']))
  event=copy.deepcopy(data[5]['event']);event['amount']=50000
  _,resp=n.accept(event)
  self.assertEqual(resp['decision'],'DECLINE')
  self.assertEqual(resp['matched_rules'],['R-ATO-02'])
  self.assertEqual(resp['actions'],[{'type':'FREEZE','account_id':'A-113'}])
  self.assertEqual(resp['balance_after'],80000)
 def test_fraud_verdict_confirms_payee_even_without_hold(self):
  n=main.Night(copy.deepcopy(self.sample['deliveries'][0]['event']))
  transfer=copy.deepcopy(self.sample['deliveries'][5]['event']);transfer['seq']=2
  n.expected=2
  self.assertEqual(n.accept(transfer)[0],200)
  verdict={'session_id':'S-014','seq':3,'type':'ANALYST_VERDICT','ts':'2026-12-10T23:21:00+06:00','received_at':'2026-12-10T23:21:00+06:00','ref_seq':2,'verdict':'FRAUD'}
  self.assertEqual(n.accept(verdict)[0],200)
  self.assertIn('X-771',n.fraud_cp)
 def test_simultaneous_withdrawals_do_not_overdraw(self):
  config=copy.deepcopy(self.sample['deliveries'][0]['event']);config['config']['accounts'][0]['balance']=100
  n=main.Night(config); n.expected=2
  def ev(seq):
   x=copy.deepcopy(self.sample['deliveries'][5]['event']);x.update(seq=seq,amount=80,ts=f'2026-12-10T23:2{seq}:00+06:00',received_at=f'2026-12-10T23:2{seq}:00+06:00');x['counterparty']['first_seen']='2026-01-01';return x
  out={}; ts=[threading.Thread(target=lambda e:out.update({e['seq']:n.accept(e)}),args=(ev(i),)) for i in (2,3)]
  for t in ts:t.start()
  for t in ts:t.join()
  decisions=[out[i][1]['decision'] for i in (2,3)]
  self.assertCountEqual(decisions,['APPROVE','DECLINE'])
  self.assertEqual(n.accounts['A-113'],20)
 def test_hold_capacity_and_verdict_resolution_for_internal_transfer(self):
  events=self.sample['deliveries']; start=copy.deepcopy(events[0]['event'])
  start['config']['hold_capacity_per_hour']=1
  start['config']['accounts'].append({'account_id':'A-114','customer_id':'C-114','balance':5000})
  n=main.Night(start)
  for item in events[1:5]:n.accept(copy.deepcopy(item['event']))
  first=copy.deepcopy(events[5]['event']);first['rail']='INTERNAL';first['counterparty'].update(account_id='A-114',first_seen=None)
  _,held=n.accept(first);self.assertEqual(held['decision'],'HOLD');self.assertEqual(n.accounts['A-114'],5000)
  second=copy.deepcopy(first);second.update(seq=7,ts='2026-12-10T23:21:00+06:00',received_at='2026-12-10T23:21:00+06:00',amount=1000)
  second['counterparty']['first_seen']='2026-01-01'
  _,overcap=n.accept(second);self.assertEqual(overcap['decision'],'APPROVE')
  self.assertEqual(overcap['reason_codes'],['HOLD_CAPACITY_EXCEEDED'])
  verdict={'session_id':'S-014','seq':8,'type':'ANALYST_VERDICT','ts':'2026-12-10T23:22:00+06:00','received_at':'2026-12-10T23:22:00+06:00','ref_seq':6,'verdict':'LEGIT'}
  n.accept(verdict);self.assertEqual(n.accounts['A-114'],21000)
 def test_rule_operators_lists_and_unknown_fact_missing(self):
  r={'id':'x','priority':1,'enabled':True,'text':'It is not the case that the customer segment is one of these: STUDENT, BUSINESS. Approve it with no fraud reason and keep checking the rest.'}
  c=main.compile_rule(r)['when']
  self.assertTrue(main.eval_cond(c,{'event.customer.segment':'SALARIED'}))
  self.assertFalse(main.eval_cond(c,{'event.customer.segment':'STUDENT'}))
  r['text']='If the risk score is missing or null, approve it with no fraud reason and keep checking the rest.'
  c=main.compile_rule(r)['when'];self.assertTrue(main.eval_cond(c,{'__unknown__':None}))
 def test_nested_any_group_does_not_absorb_following_and(self):
  rule={'id':'x','priority':1,'enabled':True,'text':'If either the customer segment is STUDENT or the customer age band is 60+, and the amount is 50000 Taka or more, hold it for the analysts as a social engineering scam and keep checking the rest.'}
  cond=main.compile_rule(rule)['when']
  self.assertTrue(main.eval_cond(cond,{'event.customer.segment':'STUDENT','event.customer.age_band':'18-25','event.amount':50000}))
  self.assertTrue(main.eval_cond(cond,{'event.customer.segment':'GENERAL','event.customer.age_band':'60+','event.amount':50000}))
  self.assertFalse(main.eval_cond(cond,{'event.customer.segment':'STUDENT','event.customer.age_band':'18-25','event.amount':49999}))
  self.assertFalse(main.eval_cond(cond,{'event.customer.segment':'GENERAL','event.customer.age_band':'18-25','event.amount':50000}))
 def test_lists_stop_before_the_next_condition(self):
  rule={'id':'x','priority':1,'enabled':True,'text':'If all of these: the amount is 50000 Taka or more, the rail is one of these: NPSB, RTGS, and the memo contains any of these, ignoring case: "Cash", "Gift", then decline it as mule activity and keep checking the rest.'}
  cond=main.compile_rule(rule)['when']
  leaves=cond['all']
  self.assertEqual(leaves[1],{'fact':'event.rail','op':'in','value':['NPSB','RTGS']})
  self.assertEqual(leaves[2],{'fact':'event.memo','op':'contains_any','value':['Cash','Gift']})
 def test_repeated_fact_conditions_are_both_compiled(self):
  rule={'id':'x','priority':1,'enabled':True,'text':'If both the amount is 1000 Taka or more and the amount is less than 5000 Taka, hold it for the analysts as a social engineering scam and keep checking the rest.'}
  cond=main.compile_rule(rule)['when']
  self.assertTrue(main.eval_cond(cond,{'event.amount':1500}))
  self.assertFalse(main.eval_cond(cond,{'event.amount':6000}))
 def test_age_band_60_plus_is_not_number_60(self):
  rule={'id':'x','priority':1,'enabled':True,'text':'If the customer age band is 60+, approve it with no fraud reason and keep checking the rest.'}
  cond=main.compile_rule(rule)['when']
  self.assertTrue(main.eval_cond(cond,{'event.customer.age_band':'60+'}))
  self.assertFalse(main.eval_cond(cond,{'event.customer.age_band':'18-25'}))
 def test_state_survives_store_reload(self):
  start=copy.deepcopy(self.sample['deliveries'][0]['event']);n=main.Night(start)
  response=n.accept(start); snapshot=n.export_state(); restored=main.Night.restore_state(snapshot)
  self.assertEqual(restored.accept(start),response)
  with tempfile.TemporaryDirectory() as folder:
   store=main.SQLiteStateStore(os.path.join(folder,'state.sqlite3'))
   store.save('S-014',snapshot)
   loaded=store.load_all();self.assertEqual(loaded[0][0],'S-014')
   recovered=main.Night.restore_state(loaded[0][1]);self.assertEqual(recovered.accept(start),response)
 def test_http_handlers_health_and_errors(self):
  class Fake:
   def __init__(self,path,body=b''):
    self.path=path;self.rfile=io.BytesIO(body);self.headers=Message();self.headers['Content-Length']=str(len(body));self.sent=None
   def send(self,status,obj):self.sent=(status,obj)
  health=Fake('/health');main.Handler.do_GET(health)
  self.assertEqual(health.sent,(200,{'status':'ok'}))
  bad=Fake('/decide',b'{not json');main.Handler.do_POST(bad)
  self.assertEqual(bad.sent,(400,{'error':'MALFORMED_JSON'}))
  unknown=copy.deepcopy(self.sample['deliveries'][1]['event']);unknown['session_id']='no-such-session'
  h=Fake('/decide',json.dumps(unknown).encode());main.Handler.do_POST(h)
  self.assertEqual(h.sent,(400,{'error':'UNKNOWN_SESSION'}))
 def test_validation_distinguishes_missing_and_invalid_nested_fields(self):
  event=copy.deepcopy(self.sample['deliveries'][5]['event'])
  del event['customer']['home_geo']
  self.assertEqual(main.validate(event),'MISSING_FIELD')
  event=copy.deepcopy(self.sample['deliveries'][5]['event']);event['type']=[]
  self.assertEqual(main.validate(event),'INVALID_FIELD')
  event=copy.deepcopy(self.sample['deliveries'][5]['event']);event['customer']['avg_monthly_out']='5000'
  self.assertEqual(main.validate(event),'INVALID_FIELD')

 def test_validation_sample_events(self):
  for item in self.sample['deliveries']:
   self.assertIsNone(main.validate(item['event']))

if __name__=='__main__':unittest.main(verbosity=2)

