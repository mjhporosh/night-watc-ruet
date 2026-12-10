"""Night Watch reference service. Python 3.11+, standard library only."""
from __future__ import annotations
import json, re, threading, time, unicodedata, sqlite3, os
from datetime import datetime, date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

INCOMING={'SALARY_CREDIT','REMITTANCE_IN'}
OUT={'TRANSFER','MFS_CASHOUT','CARD_TXN','BILL_PAY'}
MONEY=INCOMING|OUT
TYPES={'ANALYST_VERDICT','BENEFICIARY_ADD','BILL_PAY','CARD_TXN','DEVICE_CHANGE','LOGIN','MFS_CASHOUT','PASSWORD_RESET','REMITTANCE_IN','RULES_UPDATE','SALARY_CREDIT','SESSION_END','SESSION_START','SIM_SWAP','TRANSFER'}
REASONS={'account takeover':'ACCOUNT_TAKEOVER','mule activity':'MULE_ACTIVITY','social engineering scam':'SOCIAL_ENGINEERING_SCAM','card testing':'CARD_TESTING','dormant reactivation':'DORMANT_REACTIVATION','no fraud reason':'NONE'}
FEATURES={
 'f.agents_90m':('agents',90,True),'f.bills_20m':('bills',20,False),'f.card_30m':('card_count',30,False),'f.card_cnt_5m':('card_count',5,False),'f.card_count_10m':('card_count',10,False),'f.card_max_120m':('card_max',120,True),'f.card_max_30m':('card_max',30,False),'f.card_txn_15m':('card_count',15,False),'f.cash_count_60m':('cash_customer',60,False),'f.cash_max_45m':('cash_max',45,False),'f.cashouts_10m':('cash_count',10,False),'f.cp_senders_30m':('cp_senders',30,True),'f.cust_amt_60m':('cust_amt',60,False),'f.dev_big_60m':('dev_big',60,False),'f.dev_fail_30m':('dev_fail',30,False),'f.dev_people_60m':('dev_people',60,False),'f.devices_60m':('devices',60,False),'f.failed_25m':('failed',25,False),'f.failed_logins_20m':('failed',20,False),'f.failed_logins_30m':('failed',30,False),'f.failed_logins_45m':('failed',45,False),'f.failed_logins_60m':('failed',60,False),'f.last_memo':('last_memo',0,False),'f.last_out_memo':('last_out_memo',0,False),'f.last_reset_method':('last_reset',0,False),'f.mins_since_device_change':('since_device',0,False),'f.mins_since_fail':('since_fail',0,False),'f.mins_since_login':('since_login',0,False),'f.mins_since_out':('since_out',0,False),'f.mins_since_reset':('since_reset',0,False),'f.mins_since_sim_swap':('since_sim',0,False),'f.new_device':('new_device',0,False),'f.out_cnt_60m':('out_count',60,False),'f.out_count_10m':('out_count',10,False),'f.out_count_15m':('out_count',15,False),'f.out_count_20m':('out_count',20,False),'f.out_count_25m':('out_count',25,False),'f.out_count_30m':('out_count',30,False),'f.out_new_sum_90m':('new_sum',90,False),'f.out_sum_15m':('out_sum',15,False),'f.out_sum_30m':('out_sum',30,False),'f.out_sum_60m':('out_sum',60,False),'f.out_sum_90m':('out_sum',90,False),'f.out_sum_30m_inc':('out_sum',30,True),'f.payers_60m':('payers',60,False),'f.senders_15m':('senders',15,True),'f.senders_to_cp_60m':('senders',60,True),'f.small_card_10m':('small_card',10,False),'f.tr_max_60m':('tr_max',60,False)}
# Semantic phrase inventory follows the published keyword table; longer patterns win.
ALIASES={
'event.amount':['amount'],'event.account_id':['account','account_id'],'event.customer.id':['customer','customer id'],'event.customer.segment':['segment'],'event.customer.age_band':['age band','aged 60 or more','aged 18-25','aged 26-35','aged 36-45','aged 46-59'],'event.customer.account_age_days':['account age'],'event.customer.last_active_days':['last active','inactive for'],'event.customer.avg_monthly_out':['average monthly outgoing'],'event.customer.home_geo':['usual city','home location'],'event.geo':['event location','where this event was made'],'event.device_id':['device used','same device','device'],'event.rail':['rail'],'event.memo':['memo'],'event.counterparty.account_id':['payee account'],'event.counterparty.bank':['payee bank'],'event.counterparty.name':['payee name'],'event.counterparty.first_seen':['first seen'],'event.agent_id':['agent'],'event.card_id':['card'],'event.merchant.id':['merchant'],'event.merchant.category':['merchant category'],'event.merchant.country':['merchant country'],'event.entry_mode':['entry mode'],'event.biller_category':['biller category'],'event.source_country':['remittance came from'],'event.success':['login worked','login was successful'],'event.old_device_id':['old device'],'event.new_device_id':['new device'],'event.method':['reset method'],'event.beneficiary.account_id':['beneficiary account'],'event.ref_seq':['referenced event'],'event.verdict':['verdict'],
'account.balance':['available balance','could still spend','balance'],'txn.hour':['hour'],'txn.geo_is_home':['geo is exactly','location is home','at home'],'txn.amount_pct_of_monthly_avg':['percentage of average monthly outgoing','amount as a percentage'],'counterparty.is_new':['payee they have never paid','never paid this payee','payee is new','payee this customer has never paid before'],'counterparty.first_seen_days':['days ago they first paid','days since first paid'],'counterparty.confirmed_fraud':['confirmed as a fraudster','confirmed fraudster'],'counterparty.mins_since_beneficiary_add':['minutes since adding this payee','minutes since this payee was added'],
'f.agents_90m':['different agents','number of agents'],'f.bills_20m':['bill payments in the 20 minutes'],'f.card_30m':['card payments in the 30 minutes'],'f.card_cnt_5m':['card payments in the 5 minutes'],'f.card_count_10m':['card payments in the 10 minutes'],'f.card_max_120m':['largest card payment in the 120 minutes'],'f.card_max_30m':['largest card payment in the 30 minutes'],'f.card_txn_15m':['card payments in the 15 minutes'],'f.cash_count_60m':['cash-outs by this customer in the 60 minutes'],'f.cash_max_45m':['largest cash-out in the 45 minutes'],'f.cashouts_10m':['cash-outs in the 10 minutes'],'f.cp_senders_30m':['different senders to this payee in the 30 minutes'],'f.cust_amt_60m':['total amount sent or logged in by this customer in the 60 minutes'],'f.dev_big_60m':['large payments on this device in the 60 minutes'],'f.dev_fail_30m':['failed logins on this device in the 30 minutes'],'f.dev_people_60m':['different customers on this device in the 60 minutes'],'f.devices_60m':['different devices used by this customer in the 60 minutes'],'f.failed_25m':['failed logins in the 25 minutes'],'f.failed_logins_45m':['failed to log in','failed logins in the 45 minutes'],'f.last_memo':['latest earlier transfer memo'],'f.last_out_memo':['latest earlier outgoing memo'],'f.last_reset_method':['latest password reset method'],'f.mins_since_device_change':['minutes since the last device change'],'f.mins_since_fail':['minutes since the last failed login'],'f.mins_since_login':['minutes since the last successful login'],'f.mins_since_out':['minutes since the last outgoing payment'],'f.mins_since_reset':['minutes since the last password reset'],'f.mins_since_sim_swap':['minutes since the last SIM swap','sim was swapped','sim swap was',"customer's sim was swapped","customer's latest SIM swap was","the customer's latest SIM swap was"],'f.new_device':['latest new device'],'f.out_cnt_60m':['outgoing payments in the 60 minutes'],'f.out_new_sum_90m':['total sent to new payees in the 90 minutes'],'f.out_sum_30m_inc':['total outgoing amount in the 30 minutes including this one'],'f.payers_60m':['different senders to this payee in the 60 minutes'],'f.senders_15m':['different senders in the 15 minutes'],'f.senders_to_cp_60m':['different senders to this payee in the 60 minutes'],'f.small_card_10m':['small card payments in the 10 minutes'],'f.tr_max_60m':['largest transfer in the 60 minutes']}
EXTRA_ALIASES={
 'event.type':['event type','this event is a','the event is a','this is a transfer','this is a cash-out'],
 'event.source':['salary source','who paid the salary'],
 'event.beneficiary.bank':['beneficiary bank'],
 'event.beneficiary.name':['beneficiary name','saved payee name'],
 'event.amount':['transaction amount','payment amount','amount of this transfer','amount in taka'],
 'event.account_id':['source account','customer account','account this payment is from'],
 'event.customer.id':['customer identifier','same customer'],
 'event.customer.segment':['customer segment','elderly customer','student customer','salaried customer','business customer','expat family'],
 'event.customer.age_band':['customer age band','aged 60 or more'],
 'event.customer.account_age_days':['days since the account was opened','account has been open for'],
 'event.customer.last_active_days':['days since last activity','inactive for'],
 'event.customer.avg_monthly_out':['average monthly outgoing amount'],
 'event.customer.home_geo':['customer home city','usual location'],
 'event.geo':['transaction location','location of the transaction'],
 'event.device_id':['device identifier','device used for this event'],
 'event.rail':['transfer rail','payment rail','sent by NPSB','sent by BEFTN','sent by RTGS','sent by INTERNAL'],
 'event.memo':['transfer memo','cash-out memo','memo text'],
 'event.counterparty.account_id':['payee account','recipient account','beneficiary account'],
 'event.counterparty.bank':['payee bank','recipient bank'],
 'event.counterparty.name':['payee name','recipient name'],
 'event.counterparty.first_seen':['date first paid this payee','date this payee was first paid'],
 'event.agent_id':['MFS agent','mobile money agent'],
 'event.card_id':['payment card','same card'],
 'event.merchant.category':['merchant category','merchant sells'],
 'event.merchant.country':['merchant country'],
 'event.entry_mode':['card entry mode','used online or at POS'],
 'event.biller_category':['bill category'],
 'event.source_country':['country remittance came from'],
 'event.success':['login succeeded','login failed','whether the login succeeded'],
 'event.old_device_id':['previous device'],
 'event.new_device_id':['replacement device','newly used device'],
 'event.method':['password reset method','reset was performed by'],
 'event.beneficiary.account_id':['newly saved beneficiary','saved payee account'],
 'event.ref_seq':['sequence number of the earlier event'],
 'event.verdict':['analyst verdict','verdict is FRAUD','verdict is LEGIT'],
 'account.balance':['available funds','money available to spend','remaining account balance'],
 'txn.hour':['hour of the day','hour in Dhaka'],
 'txn.geo_is_home':['transaction was made at home','event location matches the customer home','location matches their usual city'],
 'txn.amount_pct_of_monthly_avg':['amount divided by average monthly outgoing','amount is what percentage of average monthly spending'],
 'counterparty.is_new':['payee has never received a transfer','first time paying this payee','payee has never been paid before'],
 'counterparty.first_seen_days':['how many days ago this payee was first paid','days since first paying the payee'],
 'counterparty.confirmed_fraud':['payee has been confirmed fraudulent','analysts confirmed this payee as fraud'],
 'counterparty.mins_since_beneficiary_add':['minutes since this payee was saved as a beneficiary','minutes since adding the beneficiary'],
 'f.agents_90m':['different MFS agents in the last 90 minutes','number of distinct agents used'],
 'f.bills_20m':['bill payments in the last 20 minutes'],
 'f.card_30m':['card transactions in the last 30 minutes'],
 'f.card_cnt_5m':['card transactions in the last 5 minutes'],
 'f.card_count_10m':['card transactions in the last 10 minutes'],
 'f.card_max_120m':['maximum card transaction in the last 120 minutes'],
 'f.card_max_30m':['maximum card transaction in the last 30 minutes'],
 'f.card_txn_15m':['card transactions in the last 15 minutes'],
 'f.cash_count_60m':['cash-outs by the customer in the last 60 minutes'],
 'f.cash_max_45m':['maximum cash-out in the last 45 minutes'],
 'f.cashouts_10m':['cash-outs from this account in the last 10 minutes'],
 'f.cp_senders_30m':['distinct accounts that paid this payee in the last 30 minutes'],
 'f.cust_amt_60m':['customer transfer and login amount in the last 60 minutes'],
 'f.dev_big_60m':['large transfers or cash-outs from this device in the last 60 minutes'],
 'f.dev_fail_30m':['failed logins from this device in the last 30 minutes'],
 'f.dev_people_60m':['distinct customers using this device in the last 60 minutes'],
 'f.devices_60m':['distinct login devices for this customer in the last 60 minutes'],
 'f.failed_25m':['failed logins in the last 25 minutes'],
 'f.failed_logins_20m':['failed logins in the last 20 minutes'],
 'f.failed_logins_30m':['failed logins in the last 30 minutes'],
 'f.failed_logins_45m':['failed logins in the last 45 minutes'],
 'f.failed_logins_60m':['failed logins in the last 60 minutes'],
 'f.last_memo':['memo on the most recent earlier transfer'],
 'f.last_out_memo':['memo on the most recent earlier transfer or cash-out'],
 'f.last_reset_method':['method of the most recent password reset'],
 'f.mins_since_device_change':['minutes since the customer changed devices'],
 'f.mins_since_fail':['minutes since the customer last failed to log in'],
 'f.mins_since_login':['minutes since the customer last logged in successfully'],
 'f.mins_since_out':['minutes since the most recent outgoing payment'],
 'f.mins_since_reset':['minutes since the last password reset'],
 'f.mins_since_sim_swap':['minutes since the customer last changed their SIM','minutes since the SIM swap','the customer SIM was swapped'],
 'f.new_device':['device most recently added by device change'],
 'f.out_cnt_60m':['outgoing payments in the last 60 minutes'],
 'f.out_count_10m':['outgoing payments in the last 10 minutes'],
 'f.out_count_15m':['outgoing payments in the last 15 minutes'],
 'f.out_count_20m':['outgoing payments in the last 20 minutes'],
 'f.out_count_25m':['outgoing payments in the last 25 minutes'],
 'f.out_count_30m':['outgoing payments in the last 30 minutes'],
 'f.out_new_sum_90m':['sum sent to new payees in the last 90 minutes'],
 'f.out_sum_15m':['sum of outgoing payments in the last 15 minutes'],
 'f.out_sum_30m':['sum of outgoing payments in the last 30 minutes'],
 'f.out_sum_60m':['sum of outgoing payments in the last 60 minutes'],
 'f.out_sum_90m':['sum of outgoing payments in the last 90 minutes'],
 'f.out_sum_30m_inc':['sum of outgoing payments including this one in the last 30 minutes'],
 'f.payers_60m':['distinct senders to this payee in the last 60 minutes'],
 'f.senders_15m':['distinct senders in the last 15 minutes'],
 'f.senders_to_cp_60m':['distinct senders to this payee in the last 60 minutes including this one'],
 'f.small_card_10m':['small card transactions in the last 10 minutes'],
 'f.tr_max_60m':['maximum transfer in the last 60 minutes']
}
for _key,_values in EXTRA_ALIASES.items(): ALIASES.setdefault(_key,[]).extend(_values)

def dt(s): return datetime.fromisoformat(s)
def path(obj,p):
 for x in p.split('.'): 
  if not isinstance(obj,dict) or x not in obj:return None
  obj=obj[x]
 return obj

def factnames(text):
 low=re.sub(r'"(?:[^"\\]|\\.)*"',lambda m:' '*len(m.group(0)),text).lower(); found=set()
 for k,phrases in ALIASES.items():
  if any(p.lower() in low for p in phrases): found.add(k)
 return found

def _spoken_value(rest, fact):
 rest=rest.strip()
 if fact=='event.customer.age_band':
  m=re.match(r'(60\+|60 or more|18-25|26-35|36-45|46-59)',rest,re.I)
  if m:return ('60+' if m.group(1).lower()=='60 or more' else m.group(1)),m.end()
 rest=re.sub(r'^(?:the number\s+|number\s+|the string\s+|string\s+)', '', rest, flags=re.I)
 m=re.match(r'(true|false|null|-?\d+|"(?:[^"\\]|\\.)*")',rest,re.I)
 if m:
  t=m.group(1); v={'true':True,'false':False,'null':None}.get(t.lower(),None)
  if t.lower() not in ('true','false','null'):v=int(t) if re.fullmatch(r'-?\d+',t) else json.loads(t)
  return v,m.end()
 if fact=='event.type':
  vals=sorted(TYPES,key=len,reverse=True)
  m=re.match(r'(?:a\s+)?('+'|'.join(vals)+r')\b',rest,re.I)
  if m:return m.group(1).upper(),m.end()
 if fact=='event.verdict':
  m=re.match(r'(FRAUD|LEGIT)',rest,re.I)
  if m:return m.group(1).upper(),m.end()
 if fact=='event.rail':
  m=re.match(r'(?:sent by\s+)?(NPSB|BEFTN|RTGS|INTERNAL)',rest,re.I)
  if m:return m.group(1).upper(),m.end()
 if fact=='event.customer.segment':
  for phrase,value in [('student','STUDENT'),('salaried','SALARIED'),('business','BUSINESS'),('elderly','ELDERLY'),('expat family','EXPAT_FAMILY'),('general','GENERAL')]:
   if rest.lower().startswith(phrase):return value,len(phrase)
 if fact=='event.customer.age_band':
  m=re.match(r'(60\+|60 or more|18-25|26-35|36-45|46-59)',rest,re.I)
  if m:return ('60+' if m.group(1).lower()=='60 or more' else m.group(1)),m.end()
 if fact=='event.type':
  vals=sorted(TYPES,key=len,reverse=True)
  m=re.match(r'(?:a\s+)?('+'|'.join(vals)+r')\b',rest,re.I)
  if m:return m.group(1).upper(),m.end()
 if fact=='event.verdict':
  m=re.match(r'(FRAUD|LEGIT)',rest,re.I)
  if m:return m.group(1).upper(),m.end()
 if fact=='event.rail':
  m=re.match(r'(NPSB|BEFTN|RTGS|INTERNAL)',rest,re.I)
  if m:return m.group(1).upper(),m.end()
 if fact=='event.entry_mode':
  m=re.match(r'(ONLINE|POS|point of sale)',rest,re.I)
  if m:return ('POS' if m.group(1).lower()=='point of sale' else m.group(1).upper()),m.end()
 return None,0

def _spoken_list(text,fact):
 text=text.strip()
 if 'empty list' in text.lower():return [],min((m.start() for m in re.finditer(r'\bwhich is\b',text,re.I)),default=len(text))
 values=[];pos=0
 first=re.match(r'\s*(?:values?\s+)?("(?:[^"\\]|\\.)*")',text)
 if first:
  pos=first.start()
  while True:
   m=re.match(r'\s*("(?:[^"\\]|\\.)*")',text[pos:])
   if not m:break
   try:values.append(json.loads(m.group(1)))
   except Exception:break
   pos+=m.end()
   sep=re.match(r'\s*(?:,\s*(?:and\s+|or\s+)?|\b(?:and|or)\s+)',text[pos:],re.I)
   if not sep:break
   nextpos=pos+sep.end()
   if not re.match(r'"',text[nextpos:]):break
   pos=nextpos
  return values,pos
 while pos<len(text):
  sep=re.match(r'\s*(?::\s*)?',text[pos:])
  if sep:pos+=sep.end()
  value,n=_spoken_value(text[pos:],fact)
  if not n:break
  values.append(value);pos+=n
  sep=re.match(r'\s*(?:,\s*(?:and\s+|or\s+)?|\b(?:and|or)\s+)',text[pos:],re.I)
  if not sep:break
  nextpos=pos+sep.end()
  value2,n2=_spoken_value(text[nextpos:],fact)
  if not n2:break
  pos=nextpos
 return values,pos

def compile_rule(rule):
 s=rule['text']; surface=re.sub(r'"(?:[^"\\]|\\.)*"',lambda m:' '*len(m.group(0)),s); low=surface.lower(); found=factnames(s); pieces=[]
 for fact in sorted(found,key=lambda x:max((len(p) for p in ALIASES.get(x,[x])),default=0),reverse=True):
  for alias in sorted(ALIASES.get(fact,[fact]),key=len,reverse=True):
   for match in re.finditer(re.escape(alias.lower()),low):
    at=match.start()
    if at<0:continue
    tail=s[at+len(alias):]
    # Published enum descriptions may themselves name the value without an explicit comparator.
    inferred=None
    if fact=='event.customer.segment':
     inferred=next((v for phrase,v in [('student','STUDENT'),('salaried','SALARIED'),('business','BUSINESS'),('elderly','ELDERLY'),('expat family','EXPAT_FAMILY'),('general','GENERAL')] if phrase in alias.lower()),None)
    if fact=='event.customer.age_band':
     m_age=re.search(r'(60\+|60 or more|18-25|26-35|36-45|46-59)',alias,re.I)
     if m_age:inferred='60+' if m_age.group(1).lower()=='60 or more' else m_age.group(1)
    if inferred is not None:
     pieces.append({'fact':fact,'op':'eq','value':inferred,'_pos':at,'_end':at+len(alias)});continue
    if fact=='event.success' and alias.lower() in ('login failed','failed login','login succeeded','successful login'):
     pieces.append({'fact':fact,'op':'eq','value':alias.lower() in ('login succeeded','successful login'),'_pos':at,'_end':at+len(alias)});continue
    # The affirmative description itself is the boolean test for these facts.
    if fact=='counterparty.is_new' and 'never paid' in alias.lower():
     pieces.append({'fact':fact,'op':'eq','value':True,'_pos':at,'_end':at+len(alias)});continue
    if fact=='counterparty.confirmed_fraud' and ('confirmed as a fraudster' in alias.lower() or 'confirmed fraudster' in alias.lower()):
     pieces.append({'fact':fact,'op':'eq','value':True,'_pos':at,'_end':at+len(alias)});continue
    if fact=='f.mins_since_sim_swap':
     m=re.match(r'\s*(\d+)\s+minutes? ago or less',tail,re.I)
     if m:
      pieces.append({'fact':fact,'op':'lte','value':int(m.group(1)),'_pos':at,'_end':at+len(alias)+m.end()});continue
    if fact.startswith('f.failed_logins_'):
     m=re.match(r'\s*(\d+) or more times',tail,re.I)
     if m:
      pieces.append({'fact':fact,'op':'gte','value':int(m.group(1)),'_pos':at,'_end':at+len(alias)+m.end()});continue
    # A value-first boundary is spoken as “X or more/less”.
    m=re.match(r'\s*(?:is\s+)?(-?\d+)\s*(?:Taka|minutes?|times|days)?\s+(or more|or less)',tail,re.I)
    if m:
     pieces.append({'fact':fact,'op':'gte' if m.group(2).lower()=='or more' else 'lte','value':int(m.group(1)),'_pos':at,'_end':at+len(alias)+m.end()});continue
    # Missing tests and list operators.
    m=re.match(r'\s*(?:is\s+)?(is missing or null|missing or null|is missing|null)',tail,re.I)
    if m:
     pieces.append({'fact':fact,'op':'is_missing','value':None,'_pos':at,'_end':at+len(alias)+m.end()});continue
    m=re.match(r'\s*(?:is\s+)?(is one of|one of these|is none of|none of these|contains any of these, ignoring case)',tail,re.I)
    if m:
     opword=m.group(1).lower(); rest=tail[m.end():]
     vals,used=_spoken_list(rest,fact)
     if opword.startswith('contains'):op='contains_any';val=vals
     else:op='in' if 'one of' in opword and not opword.startswith('is none') and not opword.startswith('none') else 'not_in';val=vals
     pieces.append({'fact':fact,'op':op,'value':val,'_pos':at,'_end':at+len(alias)+m.end()+used});continue
    m=re.match(r'\s*(?:is\s+)?(at least|no more than|more than|less than|is not equal to|is something other than|is equal to|equals?|is|contains any of these, ignoring case)\s+(.*)',tail,re.I)
    if not m:continue
    opword=m.group(1).lower(); rest=m.group(2)
    op={'at least':'gte','no more than':'lte','more than':'gt','less than':'lt','is not equal to':'neq','is something other than':'neq','is equal to':'eq','equals':'eq','equal':'eq','is':'eq','contains any of these, ignoring case':'contains_any'}.get(opword)
    if op=='contains_any':
     val,used=_spoken_list(rest,fact); endpos=m.start(2)+used
    else:
     val,n=_spoken_value(rest,fact)
     if n==0:continue
     endpos=m.start(2)+n
    if op is None:continue
    pieces.append({'fact':fact,'op':op,'value':val,'_pos':at,'_end':at+len(alias)+endpos});continue
 # Undefined keywords intentionally evaluate as missing, per the published rule language.
 unknown_missing=re.compile(r'\b(?:if|when|and|or|either|both|that|where)\s+(?:the\s+)?(?P<name>[a-z][a-z \'-]{1,70}?)\s+is missing or null\b',re.I)
 for m in unknown_missing.finditer(surface):
  if any(not (m.end()<=p['_pos'] or m.start()>=p['_end']) for p in pieces):continue
  name=m.group('name').strip().lower()
  if any(alias.lower() in name for aliases in ALIASES.values() for alias in aliases):continue
  pieces.append({'fact':'__unknown__','op':'is_missing','value':None,'_pos':m.start('name'),'_end':m.end()})
 unknown_boundary=re.compile(r'\b(?:if|when|and|or|either|both|that|where)\s+(?:the\s+)?(?P<name>[a-z][a-z \'-]{1,70}?)\s+(?:is\s+)?(?P<number>-?\d+)\s*(?:Taka|minutes?|times|days)?\s+(?P<bound>or more|or less)',re.I)
 for m in unknown_boundary.finditer(surface):
  if any(not (m.end()<=p['_pos'] or m.start()>=p['_end']) for p in pieces):continue
  name=m.group('name').strip().lower()
  if any(alias.lower() in name for aliases in ALIASES.values() for alias in aliases):continue
  pieces.append({'fact':'__unknown__','op':'gte' if m.group('bound').lower()=='or more' else 'lte','value':int(m.group('number')),'_pos':m.start('name'),'_end':m.end()})
 unknown_pattern=re.compile(r'\b(?:if|when|and|or|either|both|that|where)\s+(?:the\s+)?(?P<name>[a-z][a-z \'-]{1,70}?)\s+(?P<op>is not equal to|is something other than|is at least|at least|no more than|more than|less than|is one of|is none of|is|equals?)\s+(?P<value>[^,.;:]+)',re.I)
 for m in unknown_pattern.finditer(surface):
  if any(not (m.end()<=p['_pos'] or m.start()>=p['_end']) for p in pieces):continue
  name=m.group('name').strip().lower()
  if any(alias.lower() in name for aliases in ALIASES.values() for alias in aliases):continue
  opword=m.group('op').lower(); rest=m.group('value').strip()
  op={'is not equal to':'neq','is something other than':'neq','is at least':'gte','at least':'gte','no more than':'lte','more than':'gt','less than':'lt','is one of':'in','is none of':'not_in','is':'eq','equals':'eq','equal':'eq'}.get(opword)
  if op in ('in','not_in'):
   value,_=_spoken_list(rest,'__unknown__')
  elif op=='is_missing':value=None
  else:value,n=_spoken_value(rest,'__unknown__')
  pieces.append({'fact':'__unknown__','op':op,'value':value,'_pos':m.start('name'),'_end':m.end()})
 # The outgoing-payment count has a standard description whose number and window follow the count phrase.
 for m in re.finditer(r'(?:(?:at least)\s+(\d+)|(\d+)\s+or more)\s+outgoing payment.{0,180}?in the (10|15|20|25|30|60) minutes before',surface,re.I):
  key='f.out_cnt_60m' if m.group(3)=='60' else 'f.out_count_'+m.group(3)+'m'
  if not any(p['fact']==key for p in pieces):pieces.append({'fact':key,'op':'gte','value':int(m.group(1) or m.group(2)),'_pos':m.start(),'_end':m.end()})
 # Repeated aliases can find the same atom through more than one wording; keep one exact copy.
 unique=[]
 for piece in sorted(pieces,key=lambda x:(x['_pos'],-(x['_end']-x['_pos']))):
  same_value=json.dumps(piece.get('value'),sort_keys=True,ensure_ascii=False)
  duplicate=any(old['fact']==piece['fact'] and old['op']==piece['op'] and json.dumps(old.get('value'),sort_keys=True,ensure_ascii=False)==same_value and not (piece['_end']<=old['_pos'] or piece['_pos']>=old['_end']) for old in unique)
  if not duplicate:unique.append(piece)
 pieces=unique
 # Build each explicit either/any-one group only through its own OR-linked items.
 pieces.sort(key=lambda x:x['_pos'])
 outcomes=[p for p in (low.find('approve it'),low.find('hold it'),low.find('decline it')) if p>=0]
 outcome=min(outcomes,default=len(low))
 condition_intro=re.search(r'\b(?:if|when)\b',low)
 cond_start=condition_intro.start() if condition_intro else 0
 cond_end=outcome if outcome>cond_start else len(low)
 for marker in ("once that matches","and don't check any further rules","and do not check any further rules","and keep checking the rest"):
  pos=low.find(marker,cond_start)
  if pos>=0:cond_end=min(cond_end,pos)
 groups=[]
 marker_re=re.compile(r'\b(?:either|any one of these|any one of the following)\b',re.I)
 for marker in marker_re.finditer(low,cond_start,cond_end):
  first=next((i for i,p in enumerate(pieces) if marker.end()<=p['_pos']<cond_end),None)
  if first is None:continue
  indexes=[first];j=first
  while j+1<len(pieces) and pieces[j+1]['_pos']<cond_end:
   gap=low[pieces[j]['_end']:pieces[j+1]['_pos']]
   has_or=bool(re.search(r'\bor\b',gap,re.I))
   has_and=bool(re.search(r'\band\b',gap,re.I))
   if has_or and not has_and:indexes.append(j+1);j+=1
   else:break
  if len(indexes)>1:groups.append(indexes)
 group_by_start={g[0]:g for g in groups};used=set();nodes=[];i=0
 while i<len(pieces):
  if i in used:i+=1;continue
  group=group_by_start.get(i)
  if group:
   children=[{k:v for k,v in pieces[j].items() if not k.startswith('_')} for j in group]
   nodes.append({'any':children});used.update(group);i+=1
  else:
   nodes.append({k:v for k,v in pieces[i].items() if not k.startswith('_')});i+=1
 cond={'all':nodes}
 if pieces and re.search(r'\bit is not the case that\b',low[:pieces[0]['_pos']]):cond={'not':cond}
 if not pieces:
  if 'empty list of conditions' in low and 'always true' in low:cond={'all':[]}
  elif 'empty list of conditions' in low and 'never true' in low:cond={'any':[]}
  else:raise ValueError('Rule condition could not be compiled')
 decision=next((v for phrase,v in [('approve it','APPROVE'),('hold it','HOLD'),('decline it','DECLINE')] if phrase in low),None)
 reason=next((v for p,v in REASONS.items() if p in low),None)
 stop=True if any(x in low for x in ("don't check any further rules","do not check any further rules")) else False if 'keep checking the rest' in low else None
 if decision is None or reason is None or stop is None:raise ValueError('Rule outcome or stop instruction could not be compiled')
 return {'id':rule['id'],'priority':rule['priority'],'enabled':rule['enabled'],'when':cond,'then':{'decision':decision,'reason':reason,'freeze':'freeze the account' in low},'stop':stop}

def eqtyped(a,b): return type(a) is type(b) and a==b
def test_leaf(f,op,v):
 if op=='is_missing':return f is None
 if f is None:return False
 if op in ('eq','neq'):
  if type(f) is not type(v):return False
  return f==v if op=='eq' else f!=v
 if op in ('gt','gte','lt','lte'):
  if type(f) is not int or type(v) is not int:return False
  return {'gt':f>v,'gte':f>=v,'lt':f<v,'lte':f<=v}[op]
 if op in ('in','not_in'):
  if not isinstance(v,list):return False
  hit=any(eqtyped(f,x) for x in v);return hit if op=='in' else not hit
 if op=='contains_any':
  if not isinstance(f,str) or not isinstance(v,list) or any(not isinstance(x,str) for x in v):return False
  a=unicodedata.normalize('NFC',f).lower();return any(unicodedata.normalize('NFC',x).lower() in a for x in v)
 return False
def eval_cond(c, facts):
 if 'all' in c:return all(eval_cond(x,facts) for x in c['all'])
 if 'any' in c:return any(eval_cond(x,facts) for x in c['any'])
 if 'not' in c:return not eval_cond(c['not'],facts)
 return test_leaf(facts.get(c['fact']),c['op'],c.get('value'))

def utcmin(ts): return int(dt(ts).timestamp()//60)
def ts_seconds(ts): return dt(ts).timestamp()
def calc_feature(key,e,hist):
 kind,w,inc=FEATURES[key]; now=utcmin(e['ts']); now_s=ts_seconds(e['ts']); typ=e['type']; acct=e.get('account_id'); cust=path(e,'customer.id'); dev=e.get('device_id'); card=e.get('card_id'); cp=path(e,'counterparty.account_id')
 if kind.startswith('since_') or kind in ('last_memo','last_out_memo','last_reset','new_device'):
  opts=[]
  for h in hist:
   x=h['event']; xt=x['type']; same=path(x,'customer.id')==cust
   pred={'since_device':xt=='DEVICE_CHANGE' and same,'since_fail':xt=='LOGIN' and same and x.get('success') is False,'since_login':xt=='LOGIN' and same and x.get('success') is True,'since_out':xt in OUT and x.get('account_id')==acct,'since_reset':xt=='PASSWORD_RESET' and same,'since_sim':xt=='SIM_SWAP' and same,'last_memo':xt=='TRANSFER' and x.get('account_id')==acct,'last_out_memo':xt in ('TRANSFER','MFS_CASHOUT') and x.get('account_id')==acct,'last_reset':xt=='PASSWORD_RESET' and same,'new_device':xt=='DEVICE_CHANGE' and same}[kind]
   if pred: opts.append(x)
  if not opts:return None
  x=opts[-1]
  if kind=='last_memo':return x.get('memo')
  if kind=='last_out_memo':return x.get('memo')
  if kind=='last_reset':return x.get('method')
  if kind=='new_device':return x.get('new_device_id')
  return int((ts_seconds(e['ts'])-ts_seconds(x['ts']))//60)
 if kind in ('failed','devices','cash_customer','cust_amt') : keyval=cust
 elif kind in ('card_count','card_max','small_card'): keyval=card
 elif kind in ('agents','bills','cash_max','cash_count','out_count','out_sum','new_sum','tr_max'): keyval=acct
 elif kind in ('cp_senders','senders','payers'): keyval=cp
 elif kind in ('dev_big','dev_fail','dev_people'): keyval=dev
 else:keyval=card
 if keyval is None:return None
 selected=[]
 for h in hist + ([{'event':e}] if inc else []):
  x=h['event']; xt=x['type']; delta=now-utcmin(x['ts']); delta_s=now_s-ts_seconds(x['ts'])
  if delta_s<0 or (w and delta_s>w*60):continue
  ok=False
  if kind in ('card_count','card_max','small_card'):ok=x.get('card_id')==card
  elif kind in ('agents','bills','cash_max','cash_count','out_count','out_sum','new_sum','tr_max'): ok=x.get('account_id')==acct
  elif kind in ('failed','devices','cash_customer','cust_amt'):ok=path(x,'customer.id')==cust
  elif kind in ('cp_senders','senders','payers'):ok=path(x,'counterparty.account_id')==cp
  elif kind in ('dev_big','dev_fail','dev_people'):ok=x.get('device_id')==dev
  else:ok=x.get('card_id')==card
  if not ok:continue
  if kind=='agents' and xt=='MFS_CASHOUT':selected.append(x)
  elif kind=='bills' and xt=='BILL_PAY':selected.append(x)
  elif kind in ('card_count','card_max','small_card') and xt=='CARD_TXN' and (kind!='small_card' or x.get('amount',0)<=100):selected.append(x)
  elif kind in ('cash_max','cash_count') and xt=='MFS_CASHOUT':selected.append(x)
  elif kind=='cp_senders' and xt=='TRANSFER':selected.append(x)
  elif kind=='cash_customer' and xt=='MFS_CASHOUT':selected.append(x)
  elif kind=='cust_amt' and xt in ('TRANSFER','LOGIN'):selected.append(x)
  elif kind=='dev_big' and xt in ('TRANSFER','MFS_CASHOUT') and x.get('amount',0)>=10000:selected.append(x)
  elif kind=='dev_fail' and xt=='LOGIN' and x.get('success') is False:selected.append(x)
  elif kind=='dev_people' and xt in ('LOGIN','TRANSFER'):selected.append(x)
  elif kind=='devices' and xt=='LOGIN':selected.append(x)
  elif kind=='failed' and xt=='LOGIN' and x.get('success') is False:selected.append(x)
  elif kind in ('out_count','out_sum','new_sum') and xt in OUT and (kind!='new_sum' or xt=='TRANSFER' and path(x,'counterparty.first_seen') is None):selected.append(x)
  elif kind=='tr_max' and xt=='TRANSFER':selected.append(x)
  elif kind=='senders' and xt=='TRANSFER':selected.append(x)
 if kind=='agents':return len({x.get('agent_id') for x in selected})
 if kind in ('bills','card_count','cash_count','out_count','failed','devices','dev_fail','small_card'):return len(selected) if kind!='devices' else len({x.get('device_id') for x in selected})
 if kind in ('cp_senders','senders','payers'):return len({x.get('account_id') for x in selected})
 if kind in ('card_max','cash_max','tr_max'):return max((x['amount'] for x in selected if 'amount'in x),default=None)
 if kind in ('out_sum','new_sum','cust_amt'):return sum(x.get('amount',0) for x in selected)
 if kind=='dev_big':return len(selected)
 if kind=='dev_people':return len({path(x,'customer.id') for x in selected})
 if kind=='cash_customer':return len(selected)
 return None

def allfacts(rules,e,state,bal):
 keys=set()
 def walk(c):
  if 'fact'in c:keys.add(c['fact'])
  for k in ('all','any'):
   for z in c.get(k,[]):walk(z)
  if 'not'in c:walk(c['not'])
 for r in rules:
  if r.get('enabled'):walk(r['when'])
 out={}
 for k in keys:
  if k.startswith('event.'):
   out[k]=path(e,k[6:])
  elif k in FEATURES:out[k]=calc_feature(k,e,state.history)
  elif k=='account.balance':out[k]=bal if e['type'] in OUT else None
  elif k=='txn.hour':out[k]=dt(e['ts']).hour if e['type'] in OUT else None
  elif k=='txn.geo_is_home':out[k]=e.get('geo')==path(e,'customer.home_geo') if e['type'] in ('TRANSFER','MFS_CASHOUT') else None
  elif k=='txn.amount_pct_of_monthly_avg':out[k]=e['amount']*100//max(1,path(e,'customer.avg_monthly_out') or 0) if e['type'] in OUT else None
  elif k=='counterparty.is_new':out[k]=path(e,'counterparty.first_seen') is None if e['type']=='TRANSFER' else None
  elif k=='counterparty.first_seen_days':
   v=path(e,'counterparty.first_seen');out[k]=(dt(e['ts']).date()-date.fromisoformat(v)).days if e['type']=='TRANSFER' and v else None
  elif k=='counterparty.confirmed_fraud':out[k]=path(e,'counterparty.account_id') in state.fraud_cp if e['type']=='TRANSFER' else None
  elif k=='counterparty.mins_since_beneficiary_add':
   cp=path(e,'counterparty.account_id'); t=state.benef.get((path(e,'customer.id'),cp));out[k]=int((ts_seconds(e['ts'])-ts_seconds(t))//60) if e['type']=='TRANSFER' and t else None
  else:out[k]=None
 return out

class Night:
 def __init__(self,e):
  c=e['config']; self.lock=threading.Condition(); self.expected=1; self.pending={}; self.responses={}; self.payloads={}; self.timeout=c.get('gap_timeout_ms',1500)/1000
  self.accounts={a['account_id']:a['balance'] for a in c['accounts']}; self.customer_accounts={a['customer_id']:a['account_id'] for a in c['accounts']}
  self.frozen=set();self.holds={};self.capacity={};self.rules=[];self.default={'decision':'APPROVE','reason':'NONE'};self.history=[];self.events_by_seq={};self.fraud_cp=set();self.benef={}; self.ended=False
  self.hold_capacity=c.get('hold_capacity_per_hour',0)
  try:
   self.start_rules(c.get('rules'));self.initial_compile_failed=False
  except (ValueError,KeyError,TypeError):
   self.rules=[];self.default=c.get('rules',{}).get('default',{'decision':'APPROVE','reason':'NONE'});self.initial_compile_failed=True
 def start_rules(self,r):
  # Build first, then swap, so a failed update leaves both old rules and old default intact.
  compiled=[compile_rule(x) for x in r.get('rules',[]) if x.get('enabled',True)]
  default=r['default']
  self.default=default;self.rules=compiled
 def ack(self):return {'decision':'ACK','reason_codes':['NONE'],'matched_rules':[],'actions':[]}
 def turn(self,e):
  typ=e['type']; seq=e['seq']
  if seq in self.responses:return 200,self.responses[seq]
  if typ=='SESSION_START':return (422,{'error':'COMPILATION_FAILED'}) if self.initial_compile_failed else (200,self.ack())
  if typ=='RULES_UPDATE':
   try:self.start_rules(e['rules'])
   except (ValueError,KeyError,TypeError):return 422,{'error':'COMPILATION_FAILED'}
   return 200,self.ack()
  if typ=='ANALYST_VERDICT':
   h=self.holds.get(e['ref_seq'])
   if h and h['open']:
    h['open']=False
    if e['verdict']=='FRAUD':self.accounts[h['account']]+=h['amount']
    elif h['event'].get('rail')=='INTERNAL':self.accounts[path(h['event'],'counterparty.account_id')]+=h['amount']
   # A FRAUD verdict confirms a transfer payee even when that transfer was not held.
   target=self.events_by_seq.get(e['ref_seq'])
   if e['verdict']=='FRAUD' and target and target['type']=='TRANSFER':self.fraud_cp.add(path(target,'counterparty.account_id'))
   return 200,self.ack()
  if typ=='BENEFICIARY_ADD':
   # beneficiary history indexed by exact customer and payee; current event time
   self.benef[(path(e,'customer.id'),path(e,'beneficiary.account_id'))]=e['ts'];return 200,self.ack()
  if typ not in MONEY:return 200,self.ack()
  acct=e['account_id']; amount=e['amount']; bal=self.accounts[acct]; actions=[]
  if typ in INCOMING:
   self.accounts[acct]+=amount; resp={'decision':'APPROVE','reason_codes':['NONE'],'matched_rules':[],'actions':[],'balance_after':self.accounts[acct],'explanation':'Approved: incoming funds credited.'}
   return 200,resp
  if acct in self.frozen:decision='DECLINE'; reasons=['ACCOUNT_FROZEN'];matched=[];facts={}
  elif bal<amount:decision='DECLINE';reasons=['INSUFFICIENT_FUNDS'];matched=[];facts={}
  else:
   engine_facts=allfacts(self.rules,e,self,bal);facts={k:v for k,v in engine_facts.items() if not k.startswith('event.')}
   matched_rules=[];freeze=False
   for r in sorted((x for x in self.rules if x['enabled']),key=lambda x:(x['priority'],x['id'])):
    if eval_cond(r['when'],engine_facts):
     matched_rules.append(r)
     if r['stop']:break
   if matched_rules:
    rank={'APPROVE':0,'HOLD':1,'DECLINE':2}
    winning_rank=max(rank[r['then']['decision']] for r in matched_rules)
    decision=next(r['then']['decision'] for r in matched_rules if rank[r['then']['decision']]==winning_rank)
    winning_rules=[r for r in matched_rules if rank[r['then']['decision']]==winning_rank]
    reasons=list(dict.fromkeys(r['then']['reason'] for r in winning_rules))
    if len(reasons)>1:reasons=[reason for reason in reasons if reason!='NONE']
    matched=[r['id'] for r in matched_rules]
    freeze=decision=='DECLINE' and any(r['then']['freeze'] for r in winning_rules)
   else:
    decision=self.default['decision'];reasons=[self.default['reason']];matched=[]
  if decision=='HOLD':
   hour=dt(e['ts']).strftime('%Y-%m-%dT%H'); used=self.capacity.get(hour,0)
   if used>=self.hold_capacity:decision='APPROVE';reasons=['HOLD_CAPACITY_EXCEEDED']
   else:self.capacity[hour]=used+1
  if decision=='DECLINE' and 'freeze' in locals() and freeze:
   actions=[{'type':'FREEZE','account_id':acct}];self.frozen.add(acct)
  if decision in ('APPROVE','HOLD'):
   self.accounts[acct]-=amount
   if typ=='TRANSFER' and e.get('rail')=='INTERNAL' and decision=='APPROVE':self.accounts[path(e,'counterparty.account_id')]+=amount
   if decision=='HOLD':self.holds[seq]={'open':True,'account':acct,'amount':amount,'event':e}
  resp={'decision':decision,'reason_codes':reasons,'matched_rules':matched,'actions':actions,'balance_after':self.accounts[acct],'facts':facts,'explanation':f'{decision} by {", ".join(matched) if matched else "default/system checks"}; reasons: {", ".join(reasons)}.'}
  return 200,resp
 def export_state(self):
  return {'expected':self.expected,'timeout':self.timeout,'accounts':self.accounts,'customer_accounts':self.customer_accounts,'frozen':sorted(self.frozen),'holds':self.holds,'capacity':self.capacity,'rules':self.rules,'default':self.default,'history':self.history,'events_by_seq':self.events_by_seq,'fraud_cp':sorted(self.fraud_cp),'benef':[[list(k),v] for k,v in self.benef.items()],'ended':self.ended,'hold_capacity':self.hold_capacity,'initial_compile_failed':self.initial_compile_failed,'responses':{str(k):list(v) for k,v in self.responses.items()},'payloads':{str(k):v for k,v in self.payloads.items()}}
 @classmethod
 def restore_state(cls,d):
  self=cls.__new__(cls);self.lock=threading.Condition();self.pending={}
  self.expected=d['expected'];self.timeout=d['timeout'];self.accounts=d['accounts'];self.customer_accounts=d['customer_accounts'];self.frozen=set(d['frozen']);self.holds={int(k):v for k,v in d['holds'].items()};self.capacity=d['capacity'];self.rules=d['rules'];self.default=d['default'];self.history=d['history'];self.events_by_seq={int(k):v for k,v in d['events_by_seq'].items()};self.fraud_cp=set(d['fraud_cp']);self.benef={tuple(k):v for k,v in d['benef']};self.ended=d['ended'];self.hold_capacity=d['hold_capacity'];self.initial_compile_failed=d['initial_compile_failed'];self.responses={int(k):tuple(v) for k,v in d['responses'].items()};self.payloads={int(k):v for k,v in d['payloads'].items()}
  return self
 def accept(self,e):
  seq=e['seq']; identity={k:v for k,v in e.items() if k!='received_at'}
  raw=json.dumps(identity,sort_keys=True,separators=(',',':'))
  with self.lock:
   if seq in self.payloads and self.payloads[seq]!=raw:return 409,{'error':'PAYLOAD_MISMATCH'}
   if seq in self.responses:return self.responses[seq]
   if seq<self.expected:return 409,{'error':'STALE_SEQ'}
   if seq not in self.payloads:
    self.payloads[seq]=raw
    self.pending[seq]=e
   deadline=time.monotonic()+self.timeout
   while seq not in self.responses:
    while self.expected in self.pending:
     cur=self.pending.pop(self.expected); status,body=self.turn(cur)
     self.responses[self.expected]=(status,body)
     self.history.append({'event':cur})
     self.events_by_seq[self.expected]=cur
     self.expected+=1
     if state_store is not None:state_store.save(cur['session_id'],self.export_state())
     self.lock.notify_all()
    if seq in self.responses:break
    remaining=deadline-time.monotonic()
    if remaining<=0:
     # Gap is declared lost. Future arrival at this seq is stale.
     if self.expected<seq:self.expected=seq
     self.lock.notify_all();continue
    self.lock.wait(remaining)
   return self.responses[seq]

class SQLiteStateStore:
 def __init__(self,path):
  self.path=path;self.lock=threading.Lock()
  with sqlite3.connect(self.path) as db:db.execute('CREATE TABLE IF NOT EXISTS nights (session_id TEXT PRIMARY KEY, state_json TEXT NOT NULL)')
 def save(self,sid,state):
  with self.lock,sqlite3.connect(self.path,timeout=10) as db:
   db.execute('INSERT INTO nights(session_id,state_json) VALUES(?,?) ON CONFLICT(session_id) DO UPDATE SET state_json=excluded.state_json',(sid,json.dumps(state,separators=(',',':'))))
 def load_all(self):
  with sqlite3.connect(self.path,timeout=10) as db: rows=db.execute('SELECT session_id,state_json FROM nights').fetchall()
  return [(sid,json.loads(data)) for sid,data in rows]
state_path=os.environ.get('STATE_DB')
state_store=SQLiteStateStore(state_path) if state_path else None
sessions={}; sessions_lock=threading.Lock()
if state_store is not None:
 for _sid,_state in state_store.load_all():sessions[_sid]=Night.restore_state(_state)
def validate(e):
 def has(obj, keys): return isinstance(obj,dict) and all(k in obj and obj[k] is not None for k in keys)
 def strings(obj, keys): return isinstance(obj,dict) and all(isinstance(obj.get(k),str) for k in keys)
 def integer(v): return type(v) is int
 def customer_error(c):
  keys=('id','segment','age_band','account_age_days','last_active_days','avg_monthly_out','home_geo')
  if not isinstance(c,dict):return 'INVALID_FIELD'
  if any(k not in c or c[k] is None for k in keys):return 'MISSING_FIELD'
  if not strings(c,('id','segment','age_band','home_geo')):return 'INVALID_FIELD'
  if not all(integer(c[k]) and c[k]>=0 for k in ('account_age_days','last_active_days','avg_monthly_out')):return 'INVALID_FIELD'
  if c['segment'] not in ('STUDENT','SALARIED','BUSINESS','ELDERLY','EXPAT_FAMILY','GENERAL') or c['age_band'] not in ('18-25','26-35','36-45','46-59','60+'):return 'INVALID_FIELD'
  return None
 if not isinstance(e,dict):return 'MALFORMED_JSON'
 if 'type' not in e or e['type'] is None:return 'MISSING_FIELD'
 if not isinstance(e['type'],str):return 'INVALID_FIELD'
 if e['type'] not in TYPES:return 'UNKNOWN_TYPE'
 if not has(e,('session_id','seq','ts','received_at')):return 'MISSING_FIELD'
 if not isinstance(e['session_id'],str) or not integer(e['seq']) or e['seq']<1:return 'INVALID_FIELD'
 stamp=r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+06:00'
 try:
  if any(not isinstance(e[k],str) or not re.fullmatch(stamp,e[k]) for k in ('ts','received_at')):return 'INVALID_FIELD'
  dt(e['ts']);dt(e['received_at'])
  if dt(e['received_at'])<dt(e['ts']):return 'INVALID_FIELD'
 except:return 'INVALID_FIELD'
 typ=e['type']
 if typ=='SESSION_START':
  if 'config' not in e or e['config'] is None:return 'MISSING_FIELD'
  c=e['config']
  if not isinstance(c,dict):return 'INVALID_FIELD'
  if not has(c,('night_start','night_end','hold_capacity_per_hour','gap_timeout_ms','accounts','rules')):return 'MISSING_FIELD'
  if not isinstance(c['accounts'],list) or not integer(c['hold_capacity_per_hour']) or c['hold_capacity_per_hour']<0 or not integer(c['gap_timeout_ms']) or c['gap_timeout_ms']<0:return 'INVALID_FIELD'
  try:
   if any(not re.fullmatch(stamp,c[k]) for k in ('night_start','night_end')):return 'INVALID_FIELD'
   dt(c['night_start']);dt(c['night_end'])
  except:return 'INVALID_FIELD'
  for ac in c['accounts']:
   if not has(ac,('account_id','customer_id','balance')):return 'MISSING_FIELD'
   if not strings(ac,('account_id','customer_id')) or not integer(ac['balance']) or ac['balance']<0:return 'INVALID_FIELD'
  return None
 if typ=='RULES_UPDATE':
  if 'rules' not in e or e['rules'] is None:return 'MISSING_FIELD'
  return None if isinstance(e['rules'],dict) else 'INVALID_FIELD'
 if typ=='ANALYST_VERDICT':
  if not has(e,('ref_seq','verdict')):return 'MISSING_FIELD'
  return None if integer(e['ref_seq']) and 0<e['ref_seq']<e['seq'] and e['verdict'] in ('FRAUD','LEGIT') else 'INVALID_FIELD'
 if typ=='SESSION_END':return None
 if typ=='SIM_SWAP':return 'MISSING_FIELD' if 'customer' not in e or e['customer'] is None else customer_error(e['customer'])
 if typ=='BENEFICIARY_ADD':
  if not has(e,('customer','beneficiary')):return 'MISSING_FIELD'
  b=e['beneficiary']
  ce=customer_error(e['customer'])
  if ce:return ce
  if not isinstance(b,dict):return 'INVALID_FIELD'
  if any(k not in b or b[k] is None for k in ('account_id','bank','name')):return 'MISSING_FIELD'
  return None if strings(b,('account_id','bank','name')) else 'INVALID_FIELD'
 if typ in ('LOGIN','DEVICE_CHANGE','PASSWORD_RESET'):
  req={'LOGIN':('customer','device_id','geo','success'),'DEVICE_CHANGE':('customer','old_device_id','new_device_id'),'PASSWORD_RESET':('customer','device_id','method')}[typ]
  if not has(e,req):return 'MISSING_FIELD'
  ce=customer_error(e['customer'])
  if ce:return ce
  scalar=tuple(k for k in req if k!='customer' and k!='success')
  if not strings(e,scalar) or ('success' in req and type(e['success']) is not bool):return 'INVALID_FIELD'
  return None
 if typ in MONEY:
  req={'customer','account_id','amount'}
  extras={'TRANSFER':('rail','device_id','geo','counterparty'),'MFS_CASHOUT':('agent_id','geo'),'CARD_TXN':('card_id','merchant','entry_mode'),'BILL_PAY':('biller_category',),'SALARY_CREDIT':('source',),'REMITTANCE_IN':('source_country',)}[typ]
  req.update(extras)
  if not all(k in e and e[k] is not None for k in req):return 'MISSING_FIELD'
  ce=customer_error(e['customer'])
  if ce:return ce
  if not strings(e,('account_id',)) or not integer(e['amount']) or e['amount']<=0:return 'INVALID_FIELD'
  if 'memo' in e and e['memo'] is not None and not isinstance(e['memo'],str):return 'INVALID_FIELD'
  if typ=='TRANSFER':
   cp=e['counterparty']
   if not isinstance(cp,dict):return 'INVALID_FIELD'
   if any(k not in cp for k in ('account_id','bank','name','first_seen')):return 'MISSING_FIELD'
   if cp['account_id'] is None or cp['bank'] is None or cp['name'] is None:return 'MISSING_FIELD'
   if not strings(e,('device_id','geo')) or e['rail'] not in ('NPSB','BEFTN','RTGS','INTERNAL') or not strings(cp,('account_id','bank','name')):return 'INVALID_FIELD'
   if cp['first_seen'] is not None:
    try:
     if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',cp['first_seen']):return 'INVALID_FIELD'
     date.fromisoformat(cp['first_seen'])
    except:return 'INVALID_FIELD'
  if typ=='MFS_CASHOUT' and not strings(e,('agent_id','geo')):return 'INVALID_FIELD'
  if typ=='CARD_TXN':
   m=e['merchant']
   if not isinstance(m,dict):return 'INVALID_FIELD'
   if any(k not in m or m[k] is None for k in ('id','category','country')):return 'MISSING_FIELD'
   if e['entry_mode'] not in ('ONLINE','POS') or not strings(e,('card_id',)) or not strings(m,('id','category','country')):return 'INVALID_FIELD'
  if typ=='BILL_PAY' and not isinstance(e['biller_category'],str):return 'INVALID_FIELD'
  if typ=='SALARY_CREDIT' and not isinstance(e['source'],str):return 'INVALID_FIELD'
  if typ=='REMITTANCE_IN' and not isinstance(e['source_country'],str):return 'INVALID_FIELD'
  return None
 return None

class Handler(BaseHTTPRequestHandler):
 def send(self,status,obj):
  data=json.dumps(obj,separators=(',',':'),ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if urlparse(self.path).path=='/health':self.send(200,{'status':'ok'})
  else:self.send(404,{'error':'NOT_FOUND'})
 def do_POST(self):
  if urlparse(self.path).path!='/decide':return self.send(404,{'error':'NOT_FOUND'})
  try:e=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
  except:return self.send(400,{'error':'MALFORMED_JSON'})
  err=validate(e)
  if err:return self.send(400,{'error':err})
  sid=e['session_id']
  with sessions_lock:
   if e['type']=='SESSION_START':
    if sid not in sessions:sessions[sid]=Night(e)
   elif sid not in sessions:return self.send(400,{'error':'UNKNOWN_SESSION'})
   n=sessions[sid]
  if e['type']!='SESSION_START':
   acct=e.get('account_id')
   if acct is not None and acct not in n.accounts:return self.send(400,{'error':'UNKNOWN_ACCOUNT'})
   if acct is not None and e['type'] in MONEY and n.customer_accounts.get(path(e,'customer.id'))!=acct:
    return self.send(400,{'error':'INVALID_FIELD'})
   if e['type']=='TRANSFER' and e.get('rail')=='INTERNAL' and path(e,'counterparty.account_id') not in n.accounts:return self.send(400,{'error':'UNKNOWN_ACCOUNT'})
  status,body=n.accept(e);self.send(status,body)
 def log_message(self,*args):pass
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(__import__('os').environ.get('PORT','8000'))),Handler).serve_forever()

