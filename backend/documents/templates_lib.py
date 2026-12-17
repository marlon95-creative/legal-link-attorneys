"""Document templates for the generator.

Each template lists the fields a staff member fills in and returns the document as simple blocks:
  ('title', text) ('h', text) ('p', text) ('li', text) ('kv', (label, value)) ('sig', None)
Information already known to the system (client, matter, the person chosen under a corporate client, the author, the date)
is merged automatically. Anything left empty prints as "[to be completed]" so it is obvious what still needs doing.
Every generated document is a DRAFT for an advocate to check and sign; none of it is legal advice by itself.
"""
BLANK = '[to be completed]'


def F(name, label, type='text', required=False, hint='', default=''):
    return {'name': name, 'label': label, 'type': type, 'required': required, 'hint': hint, 'default': default}


def v(ctx, key):
    return (ctx.get(key) or '').strip() or BLANK


def lines(text):
    return [x.strip() for x in (text or '').splitlines() if x.strip()]


def _salutation(ctx):
    who = ctx.get('person_name') or ctx.get('addressee') or ctx.get('client_name')
    return f'Dear {who},' if who else 'Dear Sir/Madam,'


def _letter_head(ctx, subject):
    out = [('p', ctx['date']), ('p', f'Our ref: {ctx.get("matter_ref") or BLANK}')]
    out.append(('p', '\n'.join(x for x in [ctx.get('person_name'), ctx.get('person_role'), ctx.get('client_name'), ctx.get('client_address')] if x) or BLANK))
    out += [('p', _salutation(ctx)), ('h', subject.upper())]
    return out


def _sign(ctx):
    return [('p', 'Yours faithfully,'), ('sig', None)]


def engagement(ctx):
    return _letter_head(ctx, f'Engagement letter: {ctx.get("matter_title") or "legal services"}') + [
        ('p', f'Thank you for choosing {ctx["firm_name"]} to act for {ctx.get("client_name") or BLANK}. This letter confirms the terms on which we will act.'),
        ('h', 'Scope of work'), ('p', v(ctx, 'scope')),
        ('h', 'Fees and billing'), ('p', v(ctx, 'fees')),
        ('h', 'Your instructions and documents'),
        ('p', 'Please give us complete and accurate information and the documents we ask for in good time. We will keep you informed of progress and will treat everything you tell us as confidential.'),
        ('h', 'Conflict of interest'),
        ('p', 'We have checked our records and are not aware of a conflict of interest. We will tell you at once if one arises.'),
        ('p', 'Please sign and return a copy of this letter to confirm that you accept these terms.')] + _sign(ctx) + [
        ('p', 'I accept the terms of this letter.\n\nName: ______________________   Signature: ______________________   Date: ______________')]


def general(ctx):
    return _letter_head(ctx, v(ctx, 'subject')) + [('p', v(ctx, 'body'))] + _sign(ctx)


def demand(ctx):
    days = (ctx.get('days') or '14').strip() or '14'
    out = [('p', ctx['date']), ('p', f'Our ref: {ctx.get("matter_ref") or BLANK}'), ('p', 'To: ' + v(ctx, 'debtor')), ('p', 'Dear Sir/Madam,'),
           ('h', 'DEMAND FOR PAYMENT'),
           ('p', f'We act for {ctx.get("client_name") or BLANK}. We write on its instructions.'),
           ('h', 'Basis of the claim'), ('p', v(ctx, 'basis')),
           ('h', 'Amount due'), ('p', f'The amount due and unpaid is {v(ctx, "amount")}.'),
           ('p', f'Please pay that amount within {days} days of the date of this letter. {ctx.get("payment_details") or ""}'.strip()),
           ('p', 'If we do not receive payment within that time, we are instructed to take the steps open to our client to recover the amount, including legal proceedings, without further notice to you. Our client will then also seek its costs.'),
           ('p', 'Nothing in this letter waives any right or remedy of our client.')]
    return out + _sign(ctx)


def opinion(ctx):
    return [('title', 'LEGAL OPINION'), ('p', f'{ctx["date"]}\nClient: {ctx.get("client_name") or BLANK}\nOur ref: {ctx.get("matter_ref") or BLANK}'),
            ('h', '1. Question on which our opinion is asked'), ('p', v(ctx, 'question')),
            ('h', '2. Facts and documents relied on'), ('p', v(ctx, 'facts')),
            ('h', '3. Assumptions'), ('p', ctx.get('assumptions') or 'We have assumed that the documents and information given to us are complete, accurate and genuine.'),
            ('h', '4. Analysis'), ('p', v(ctx, 'analysis')),
            ('h', '5. Opinion'), ('p', v(ctx, 'opinion')),
            ('p', 'This opinion is given for the client named above and for the purpose stated. It is based on the law of Tanzania in force on its date, and may not be relied on by anyone else without our written consent.')] + _sign(ctx)


def _directors(ctx):
    given = lines(ctx.get('directors'))
    return given or ctx.get('known_directors') or []


def resolution(ctx):
    out = [('title', 'RESOLUTION OF THE BOARD OF DIRECTORS'), ('p', f'{ctx.get("client_name") or BLANK}\nCompany registration no.: {ctx.get("reg_no") or BLANK}'),
           ('p', f'Passed at / by written resolution dated {v(ctx, "meeting_date")}.'), ('h', 'Present / signing directors')]
    out += [('li', d) for d in _directors(ctx)] or [('p', BLANK)]
    out += [('h', f'Matter: {v(ctx, "subject")}')]
    out += [('li', f'RESOLVED: {r}') for r in lines(ctx.get('resolutions'))] or [('p', BLANK)]
    out += [('p', 'There being no further business, the meeting was closed.'), ('h', 'Signed by the directors'),
            ('p', '\n\n'.join(f'{d}\nSignature: ____________________   Date: ____________' for d in (_directors(ctx) or [BLANK]))), ('sig', None)]
    return out


def authority(ctx):
    who = ctx.get('authorised_person') or ctx.get('person_name') or BLANK
    out = [('title', 'LETTER OF AUTHORITY'), ('p', ctx['date']), ('p', 'To whom it may concern,'),
           ('p', f'{ctx.get("client_name") or BLANK} (registration no. {ctx.get("reg_no") or BLANK}) authorises {who}, {ctx.get("position") or ctx.get("person_role") or BLANK}, to act on its behalf for the following purpose:'),
           ('p', v(ctx, 'purpose')),
           ('p', f'This authority is valid until {ctx.get("valid_until") or "it is withdrawn in writing"}. A specimen signature of the authorised person is below.'),
           ('p', f'Specimen signature of {who}: ____________________'), ('p', 'For and on behalf of the company:'), ('sig', None)]
    return out


def minutes(ctx):
    out = [('title', 'MINUTES OF MEETING'), ('p', f'{ctx.get("client_name") or BLANK}\nDate: {v(ctx, "meeting_date")}\nVenue: {v(ctx, "venue")}'), ('h', 'Present')]
    out += [('li', a) for a in (lines(ctx.get('attendees')) or ctx.get('known_directors') or [BLANK])]
    out += [('h', 'Agenda')] + [('li', a) for a in (lines(ctx.get('agenda')) or [BLANK])]
    out += [('h', 'Proceedings and decisions'), ('p', v(ctx, 'minutes')), ('p', 'Signed as a correct record:'), ('p', 'Chairperson: ____________________   Date: ____________'),
            ('p', 'Company secretary: ____________________   Date: ____________')]
    return out


TEMPLATES = {
    'engagement_letter': {'title': 'Engagement letter', 'folder': 'Letters', 'corporate': False, 'build': engagement,
                          'desc': 'Confirms what the firm will do for the client, the fees and the terms of engagement.',
                          'fields': [F('scope', 'Scope of work', 'textarea', True, 'What the firm has been engaged to do.'), F('fees', 'Fees and billing basis', 'textarea', True, 'For example hourly rates, a fixed fee, deposits.')]},
    'general_letter': {'title': 'Letter', 'folder': 'Letters', 'corporate': False, 'build': general,
                       'desc': 'A general letter on firm letterhead to the client or to a third party.',
                       'fields': [F('addressee', 'Addressed to (if not the client or chosen person)'), F('subject', 'Subject', 'text', True), F('body', 'Body of the letter', 'textarea', True)]},
    'demand_letter': {'title': 'Demand letter', 'folder': 'Letters', 'corporate': False, 'build': demand,
                      'desc': 'Demands payment of an amount owed to the client within a set number of days.',
                      'fields': [F('debtor', 'Name and address of the person or company owing', 'textarea', True), F('amount', 'Amount owed (with currency)', 'text', True), F('basis', 'Basis of the claim', 'textarea', True),
                                 F('days', 'Days allowed to pay', 'number', False, '', '14'), F('payment_details', 'Payment details (optional)', 'textarea')]},
    'legal_opinion': {'title': 'Legal opinion', 'folder': 'Opinions', 'corporate': False, 'build': opinion,
                      'desc': 'A structured written opinion: question, facts, analysis and conclusion.',
                      'fields': [F('question', 'Question asked', 'textarea', True), F('facts', 'Facts and documents relied on', 'textarea'), F('assumptions', 'Assumptions (optional)', 'textarea'),
                                 F('analysis', 'Analysis', 'textarea'), F('opinion', 'Opinion / conclusion', 'textarea', True)]},
    'board_resolution': {'title': 'Board resolution', 'folder': 'Corporate', 'corporate': True, 'build': resolution,
                         'desc': 'A resolution of the directors of a corporate client, with signature blocks.',
                         'fields': [F('meeting_date', 'Date of meeting or resolution', 'date', True), F('subject', 'Subject of the resolution', 'text', True),
                                    F('resolutions', 'Resolutions (one per line)', 'textarea', True), F('directors', 'Directors (one per line; leave empty to use the directors recorded for this client)', 'textarea')]},
    'authority_letter': {'title': 'Letter of authority', 'folder': 'Corporate', 'corporate': True, 'build': authority,
                         'desc': 'Authorises a named person (for example a director or signatory) to act for a corporate client.',
                         'fields': [F('authorised_person', 'Authorised person (leave empty to use the person chosen above)'), F('position', 'Position held'), F('purpose', 'What the person may do', 'textarea', True),
                                    F('valid_until', 'Valid until (date, optional)', 'date')]},
    'meeting_minutes': {'title': 'Minutes of meeting', 'folder': 'Corporate', 'corporate': True, 'build': minutes,
                        'desc': 'Minutes of a meeting of a corporate client (company secretarial record).',
                        'fields': [F('meeting_date', 'Date of meeting', 'date', True), F('venue', 'Venue', 'text', True), F('attendees', 'Attendees (one per line; empty uses the recorded directors)', 'textarea'),
                                   F('agenda', 'Agenda (one item per line)', 'textarea', True), F('minutes', 'Proceedings and decisions', 'textarea', True)]},
}


def catalogue():
    return [{'key': k, 'title': t['title'], 'desc': t['desc'], 'folder': t['folder'], 'corporateOnly': t['corporate'], 'fields': t['fields']} for k, t in TEMPLATES.items()]
