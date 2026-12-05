"""Check presence by default; --network runs bounded read-only API checks."""
import argparse
import base64
import json
import urllib.request
import urllib.error
from env_support import ROOT, settings

IMPORTANT = [
    'DATABASE_URL', 'SUPABASE_PUBLISHABLE_KEY', 'GROQ_API_KEY',
    'DEEPGRAM_API_KEY', 'TELEGRAM_CUSTOMER_BOT_TOKEN',
    'TELEGRAM_OWNER_BOT_TOKEN', 'TELEGRAM_OWNER_USER_ID',
    'GOOGLE_CALENDAR_ID', 'WAHA_API_KEY', 'WAHA_WEBHOOK_HMAC_SECRET',
    'RAZORPAY_KEY_ID', 'RAZORPAY_KEY_SECRET', 'RAZORPAY_WEBHOOK_SECRET',
]

def read_json(url, headers):
    request = urllib.request.Request(url, headers={'User-Agent': 'DealPilot/1.0', 'Accept': 'application/json', **headers})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read())

def run_read(label, operation, report):
    try:
        report[label] = operation()
    except urllib.error.HTTPError as error:
        report[label] = {'ok': False, 'http_status': error.code,
                         'note': 'Check key, endpoint and required read scope.'}
    except Exception as error:
        # Never emit URLs, headers, response bodies or exception messages:
        # Telegram credentials are part of its request URL.
        report[label] = {'ok': False, 'error_type': type(error).__name__}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--network', action='store_true')
    args = parser.parse_args()
    env = settings()
    report = {'local_presence': {k: bool(env.get(k)) for k in IMPORTANT},
              'google_oauth_client_file_present':
                  (ROOT / env.get('GOOGLE_OAUTH_CLIENT_FILE', '')).is_file(),
              'network_checks_requested': args.network}
    if env.get('RAZORPAY_MODE') != 'test':
        raise SystemExit('This kit permits Razorpay Test Mode only.')
    if args.network:
        if env.get('GROQ_API_KEY'):
            def groq():
                result = read_json('https://api.groq.com/openai/v1/models',
                                  {'Authorization': 'Bearer ' + env['GROQ_API_KEY']})
                ids = {m['id'] for m in result['data']}
                candidates = [env[k] for k in ['GROQ_PRIMARY_MODEL',
                              'GROQ_REASONING_MODEL', 'GROQ_LIGHT_MODEL']]
                return {'ok': all(m in ids for m in candidates),
                        'configured_models_available': {m: m in ids for m in candidates}}
            run_read('groq_model_listing', groq, report)
        if env.get('SUPABASE_PUBLISHABLE_KEY'):
            def supabase():
                url = env['SUPABASE_URL']
                if url != 'https://udanwqgoodxwwrzhpfzg.supabase.co':
                    raise ValueError('Unexpected project URL')
                read_json(url + '/auth/v1/settings',
                          {'apikey': env['SUPABASE_PUBLISHABLE_KEY']})
                return {'ok': True, 'note': 'Auth endpoint reachable; not an RLS/SQL test.'}
            run_read('supabase_public_auth_endpoint', supabase, report)
        for name in ['TELEGRAM_CUSTOMER_BOT_TOKEN', 'TELEGRAM_OWNER_BOT_TOKEN']:
            if env.get(name):
                def telegram(key=name):
                    result = read_json('https://api.telegram.org/bot' + env[key] + '/getMe', {})
                    return {'ok': bool(result.get('ok'))}
                run_read(name.lower() + '_identity', telegram, report)
        if env.get('DEEPGRAM_API_KEY'):
            def deepgram():
                read_json('https://api.deepgram.com/v1/projects',
                          {'Authorization': 'Token ' + env['DEEPGRAM_API_KEY']})
                return {'ok': True, 'note': 'Project-read access only; not an STT/TTS test.'}
            run_read('deepgram_project_read', deepgram, report)
        key = env.get('RAZORPAY_KEY_ID', '')
        if key and env.get('RAZORPAY_KEY_SECRET'):
            if not key.startswith('rzp_test_'):
                raise SystemExit('Refusing a non-test Razorpay key.')
            def razorpay():
                pair = (key + ':' + env['RAZORPAY_KEY_SECRET']).encode()
                auth = base64.b64encode(pair).decode()
                read_json('https://api.razorpay.com/v1/payments?count=1',
                          {'Authorization': 'Basic ' + auth})
                return {'ok': True, 'note': 'Test-only payment read; no changes made.'}
            run_read('razorpay_test_read', razorpay, report)
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
