import sys,json,time
from pathlib import Path
import httpx
PROJECT=Path(r'C:\Users\jagap\OneDrive\Desktop\DOTT_WORKSHOP\WEDDING AGENT')
sys.path.insert(0,str(PROJECT/'scripts'))
from env_support import settings
e=settings();report={'date':'2026-12-03','groq':{},'deepgram':{}}
client=httpx.Client(timeout=90)
schema={'type':'object','properties':{'city':{'type':'string'},'guests':{'type':'integer'},'budget_inr':{'type':'integer'},'date':{'type':'string'}},'required':['city','guests','budget_inr','date'],'additionalProperties':False}
expected={'city':'Rajahmundry','guests':500,'budget_inr':500000,'date':'2027-01-15'}
headers={'Authorization':'Bearer '+e['GROQ_API_KEY']}
fixture='రాజమండ్రిలో జనవరి 15, 2027న పెళ్లి ఉంది. 500 మంది అతిథులు వస్తారు. బడ్జెట్ 5 లక్షల రూపాయలు.'
for key in ['GROQ_PRIMARY_MODEL','GROQ_REASONING_MODEL','GROQ_LIGHT_MODEL']:
 model=e[key];entry={}
 body={'model':model,'messages':[{'role':'system','content':'Extract event details exactly. Normalize city to Rajahmundry in English and date to YYYY-MM-DD. Return required JSON only.'},{'role':'user','content':fixture}], 'max_completion_tokens':2048,'response_format':{'type':'json_schema','json_schema':{'name':'event_details','strict':True,'schema':schema}}}
 if model.startswith('openai/'):body['reasoning_effort']='low'
 try:
  r=client.post('https://api.groq.com/openai/v1/chat/completions',headers=headers,json=body)
  entry['structured_http_status']=r.status_code
  if r.is_success:
   result=json.loads(r.json()['choices'][0]['message']['content']);entry['telugu_fixture_passed']=result==expected;entry['structured_result']=result
  else:entry['structured_error_code']=r.json().get('error',{}).get('code')
 except Exception as ex:entry['structured_error_type']=type(ex).__name__
 tool={'type':'function','function':{'name':'find_venues','description':'Find candidate venues without reserving or changing anything.','parameters':schema}}
 body.pop('response_format');body['tools']=[tool];body['tool_choice']={'type':'function','function':{'name':'find_venues'}}
 body['messages'][0]['content']='Extract event details and call find_venues. Normalize city to Rajahmundry and date to YYYY-MM-DD. Do not book anything.'
 try:
  r=client.post('https://api.groq.com/openai/v1/chat/completions',headers=headers,json=body);entry['tool_http_status']=r.status_code
  if r.is_success:
   calls=r.json()['choices'][0]['message'].get('tool_calls',[])
   entry['tool_call_passed']=len(calls)==1 and calls[0]['function']['name']=='find_venues' and json.loads(calls[0]['function']['arguments'])==expected
   entry['tools_executed']=False
  else:entry['tool_error_code']=r.json().get('error',{}).get('code')
 except Exception as ex:entry['tool_error_type']=type(ex).__name__
 report['groq'][model]=entry
 print(json.dumps({'model':model,**entry},ensure_ascii=True),flush=True)
auth={'Authorization':'Token '+e['DEEPGRAM_API_KEY']}
r=client.get('https://api.deepgram.com/v1/models',headers=auth)
report['deepgram']['models_http_status']=r.status_code
if r.is_success:
 data=r.json();models=data.get('tts',[])
 report['deepgram']['telugu_tts_listed']=[x.get('canonical_name',x.get('name')) for x in models if 'te' in x.get('languages',[]) or 'sravani' in json.dumps(x).lower()]
for name,text in [('flux-sravani-te','నమస్కారం. రాజమండ్రిలో పెళ్లికి ఐదు వందల మంది అతిథులు వస్తారు.'),('aura-2-thalia-en','Hello. The wedding in Rajahmundry has five hundred guests.')]:
 try:
  r=client.post('https://api.deepgram.com/'+('v2' if name.startswith('flux-') else 'v1')+'/speak',params={'model':name,'encoding':'linear16','container':'wav'},headers=auth,json={'text':text})
  entry={'http_status':r.status_code,'audio_bytes':len(r.content) if r.is_success else 0}
  if r.is_success:
   folder=PROJECT/'work'/'setup-checks';folder.mkdir(parents=True,exist_ok=True)
   audio=folder/(name+'.wav');audio.write_bytes(r.content)
   language='te' if name.endswith('-te') else 'en'
   stt=client.post('https://api.deepgram.com/v1/listen',params={'model':e['DEEPGRAM_STT_MODEL'],'language':language,'smart_format':'true'},headers={**auth,'Content-Type':'audio/wav'},content=r.content)
   entry['stt_http_status']=stt.status_code
   if stt.is_success:entry['transcript']=stt.json()['results']['channels'][0]['alternatives'][0]['transcript']
  else:
   try:entry['error_code']=r.json().get('err_code')
   except Exception:pass
  report['deepgram'][name]=entry
 except Exception as ex:report['deepgram'][name]={'error_type':type(ex).__name__}
 print(json.dumps({'voice_model':name,**report['deepgram'][name]},ensure_ascii=True),flush=True)
folder=PROJECT/'work'/'setup-checks';folder.mkdir(parents=True,exist_ok=True)
(folder/'service-smoke-results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
