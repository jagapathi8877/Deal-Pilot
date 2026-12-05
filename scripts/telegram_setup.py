"""Verify the customer Telegram bot without logging tokens or private messages."""
import argparse,asyncio,json
from pathlib import Path
from telegram import Bot
from env_support import ROOT,settings
from set_credential import save_value

async def run(action):
    token=settings().get('TELEGRAM_CUSTOMER_BOT_TOKEN')
    if not token:raise ValueError('Customer bot token missing')
    async with Bot(token) as bot:
        me=await bot.get_me()
        webhook=await bot.get_webhook_info()
        result={'ok':True,'name':me.first_name,'username':me.username,
                'is_bot':me.is_bot,'webhook_configured':bool(webhook.url)}
        if action=='check':return result
        if webhook.url:
            return {**result,'incoming_test_passed':False,'reason':'Existing webhook must be reviewed; it was not changed.'}
        path=ROOT/'.secrets/telegram-setup-challenge.json'
        challenge=json.loads(path.read_text(encoding='utf-8'))
        updates=await bot.get_updates(timeout=0,limit=100)
        found=next((u.message for u in updates if u.message
                    and u.message.chat.type=='private'
                    and u.message.from_user and not u.message.from_user.is_bot
                    and u.message.text=='/start '+challenge['challenge']),None)
        if not found:return {**result,'incoming_test_passed':False,'reason':'Awaiting the private setup phrase.'}
        save_value('TELEGRAM_CUSTOMER_TEST_CHAT_ID',str(found.chat.id))
        result.update(incoming_test_passed=True,owner_role_assigned=False)
        if action=='send-test':
            if challenge.get('confirmation_message_id'):
                result.update(outgoing_test_passed=True,already_sent=True)
            else:
                # Run only after the user explicitly asks for this one reply.
                message=await bot.send_message(chat_id=found.chat.id,text=
                    'DealPilot Telegram connection verified. Your setup test succeeded. '
                    'Automated booking replies will be connected when the backend is built.')
                challenge['confirmation_message_id']=message.message_id
                path.write_text(json.dumps(challenge)+'\n',encoding='utf-8')
                result.update(outgoing_test_passed=True)
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['check','receive-test','send-test'])
    action=p.parse_args().action
    try:
        result=asyncio.run(run(action))
        status=ROOT/'SETUP/connection-status.json'
        data=json.loads(status.read_text(encoding='utf-8-sig'))
        entry=data.get('telegram_runtime',{})
        if entry.get('status')=='deferred_by_user':entry={}
        entry.update(status='customer_bot_identity_verified',verified_date='2026-12-04',
                     customer_bot_username=result.get('username'),
                     customer_token_saved_privately=True,
                     polling_library='python-telegram-bot',
                     business_handlers_implemented=False,persistent_poller_started=False)
        if result.get('incoming_test_passed'):entry['incoming_test_passed']=True
        if result.get('outgoing_test_passed'):entry['outgoing_test_passed']=True
        if entry.get('incoming_test_passed'):entry['status']='customer_bot_connection_tested'
        if entry.get('owner_incoming_test_passed') and entry.get('owner_outgoing_test_passed'):
            entry['status']='customer_and_owner_bot_connections_tested'
        data['telegram_runtime']=entry
        status.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps(result))
    except Exception as e:
        print(json.dumps({'ok':False,'error_type':type(e).__name__}));raise SystemExit(1)

if __name__=='__main__':main()
