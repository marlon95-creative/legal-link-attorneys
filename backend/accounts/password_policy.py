import re

from common.errors import fail


def check_password(password, email='', field='password'):
    p = password or ''
    problems = []
    if len(p) < 12:
        problems.append('at least 12 characters')
    if len(p) > 128:
        problems.append('no more than 128 characters')
    if not re.search(r'[a-z]', p):
        problems.append('a lowercase letter')
    if not re.search(r'[A-Z]', p):
        problems.append('an uppercase letter')
    if not re.search(r'\d', p):
        problems.append('a digit')
    if not re.search(r'[^A-Za-z0-9]', p):
        problems.append('a symbol')
    local = (email or '').split('@')[0].lower()
    if len(local) >= 3 and local in p.lower():
        problems.append('no part of the email address')
    if problems:
        fail({field: 'Password needs ' + ', '.join(problems) + '.'})
