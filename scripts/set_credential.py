"""Prompt locally for one configuration value; never echo a key or token."""
import argparse
import getpass
import json
import re
if __package__:
    from .env_support import PRIVATE, TEMPLATE, parse
else:
    from env_support import PRIVATE, TEMPLATE, parse

def save_value(name, value, path=PRIVATE):
    if '\n' in value or '\r' in value or '\x00' in value:
        raise ValueError('Use a single-line value; store OAuth JSON as a file.')
    if name == 'RAZORPAY_KEY_ID' and not value.startswith('rzp_test_'):
        raise ValueError('Only a Razorpay Test Mode key is accepted.')
    lines = path.read_text(encoding='utf-8-sig').splitlines() if path.exists() else TEMPLATE.read_text(encoding='utf-8-sig').splitlines()
    line = name + '=' + json.dumps(value, ensure_ascii=False)
    matches = [i for i, text in enumerate(lines) if text.startswith(name + '=')]
    if len(matches) > 1:
        raise ValueError('Duplicate configuration entries; fix the local file first.')
    if matches:
        lines[matches[0]] = line
    else:
        lines.append(line)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    temporary.replace(path)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', choices=sorted(parse(TEMPLATE)))
    name = parser.parse_args().name
    value = getpass.getpass('Enter ' + name + ' (hidden): ')
    if not value:
        raise SystemExit('No value entered; nothing changed.')
    try:
        save_value(name, value)
    except ValueError as error:
        raise SystemExit(str(error))
    print(name + ' saved locally. Value not displayed.')

if __name__ == '__main__':
    main()
