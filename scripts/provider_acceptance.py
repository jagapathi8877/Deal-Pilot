"""Bounded read/voice probes, using synthetic audio. No messaging, payments or Calendar calls."""
import json,sys
from env_support import ROOT,settings
sys.path.insert(0,str(ROOT/'backend'))
import httpx
from app.integrations.live_checks import routes
from app.integrations.voice import synthesize
def run():
    s=settings()
    result={'groq_routes':routes()}
    for role in ('CUSTOMER','OWNER'):
        r=httpx.get('https://api.telegram.org/bot'+s['TELEGRAM_'+role+'_BOT_TOKEN']+'/getMe',timeout=10)
        result['telegram_'+role.lower()]=r.json()['result']['username']
    for lang,text in [('te','మోరంపూడిలో ఐదు వందల మందికి పెళ్లి హాలు కావాలి.'),('en','We need a wedding hall for five hundred guests.')]:
        audio=synthesize(text,lang)
        response=httpx.post('https://api.deepgram.com/v1/listen',params={'model':'nova-3','language':'te' if lang=='te' else 'en-IN','smart_format':'true'},headers={'Authorization':'Token '+s['DEEPGRAM_API_KEY'],'Content-Type':'audio/wav'},content=audio,timeout=30)
        response.raise_for_status()
        detected=response.json()['results']['channels'][0]['alternatives'][0]['transcript']
        assert detected and len(audio)>100
        result[lang]={'bytes':len(audio),'transcript':detected,'input':text,'guest_count_recognized':any(w in detected.lower() for w in ('500','five hundred','ఐదు వందల'))}
    (ROOT/'evals/provider-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('Configured model IDs, both Telegram getMe calls and two Deepgram synthetic round trips passed.')
if __name__=='__main__':run()
