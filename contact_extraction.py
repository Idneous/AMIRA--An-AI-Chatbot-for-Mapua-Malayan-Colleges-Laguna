"""Conservative contact suggestions from explicit user declarations.

No model, inferred consent, inferred geography, or assistant text. Suggestions
are unconfirmed editor drafts; the contact form is the only save path.
"""
import re

MAX_MESSAGES = 40
FIELDS = ('full_name', 'email', 'phone_number', 'program_of_interest', 'city', 'province')
LIMITS = dict(full_name=150, email=254, phone_number=30, program_of_interest=200, city=100, province=100)
# Ambiguous/negative/example messages invalidate previous unreviewed suggestions.
# Deliberately conservative: false negatives are preferable to attributing a
# relative's/example contact details to the current user.
UNSAFE = re.compile(
    r"\b(?:example|sample|suppose|imagine|hypothetical|friend|mother|father|mom|dad|"
    r"sister|brother|parent|daughter|son|classmate|teacher|counselor|"
    r"not\s+my|isn['’]t\s+my|don['’]t|do\s+not|remove|delete|forget|huwag|hindi)\b", re.I
)
# Stop before the next field, a new sentence, comma, newline or semicolon.
END = r"(?=\s+(?:and\s+)?(?:my\s+|ang\s+)?(?:name|email|phone|mobile|number|city|province|program|pangalan)\s*(?:is|ay|:)|[,;\n!?]|\.(?:\s|$)|$)"
PREFIXES = {
    'full_name': r"(?:\bmy\s+name\s+is\s+|\bako\s+si\s+|\b(?:ang\s+)?pangalan\s+ko\s+(?:ay|si)\s+|(?:^|[;\n])\s*(?:full\s+name|name|pangalan)\s*:\s*)",
    'email': r"(?:\bmy\s+email(?:\s+address)?\s*(?:is|:)\s*|(?:^|[;\n])\s*(?:email|email\s+address)\s*:\s*)",
    'phone_number': r"(?:\bmy\s+(?:phone|mobile|contact)(?:\s+number)?\s*(?:is|:)\s*|(?:^|[;\n])\s*(?:phone|mobile|contact)(?:\s+number)?\s*:\s*)",
    'program_of_interest': r"(?:\bmy\s+program(?:\s+of\s+interest)?\s*(?:is|:)\s*|\bi\s*(?:am|['’]m)\s+interested\s+in\s+|(?:^|[;\n])\s*(?:program|program\s+of\s+interest)\s*:\s*)",
    'city': r"(?:\bmy\s+city\s*(?:is|:)\s*|(?:^|[;\n])\s*(?:city|municipality)\s*:\s*)",
    'province': r"(?:\bmy\s+province\s*(?:is|:)\s*|(?:^|[;\n])\s*province\s*:\s*)",
}
PATTERNS = {field: re.compile(prefix + r'(?P<value>.+?)' + END, re.I | re.M) for field, prefix in PREFIXES.items()}
RESIDENCE = re.compile(r"\bi\s+live\s+in\s+(?P<city>[^,;\n.!?]+),\s*(?P<province>[^,;\n.!?]+)(?=[.;\n!?]|$)", re.I)


def valid(field, raw):
    value = raw.strip().rstrip('.')
    if not value or len(value) > LIMITS[field] or any(ord(c) < 32 for c in value):
        return None
    if field == 'email':
        return value if re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value) else None
    if field == 'phone_number':
        if not re.fullmatch(r'\+?[0-9 ()-]+', value):
            return None
        value = re.sub(r'[ ()-]', '', value)
        return value if 7 <= len(value.lstrip('+')) <= 15 else None
    if field == 'full_name':
        if len(value) < 2 or not all(c.isalpha() or c in " .'-’" for c in value):
            return None
        if value.casefold() in ('a student', 'an applicant', 'student', 'applicant'):
            return None
    if field in ('city', 'province', 'program_of_interest'):
        if any(c in value for c in ('@', '<', '>', '{', '}')):
            return None
    if value.casefold() in ('none', 'unknown', 'n/a', 'null', 'not sure'):
        return None
    return value


def extract_contact_suggestions(messages):
    """Return fields with exact source quotes and IDs; never include consent."""
    fields = {}
    warnings = []
    users = [m for m in messages if m.get('role', '').lower() == 'user'][-MAX_MESSAGES:]
    for message in users:
        text = message.get('content', '')
        if not isinstance(text, str):
            continue
        context = re.sub(r'[^\s@]+@[^\s@]+\.[^\s@]+', '', text)
        if '?' in text:
            continue
        if UNSAFE.search(context):
            if re.search(r"\b(?:not\s+my|isn['’]t\s+my|don['’]t|do\s+not|remove|delete|forget|huwag|hindi)\b", context, re.I):
                mentioned = [field for field, label in {'full_name':r'name|pangalan', 'email':r'email', 'phone_number':r'phone|mobile|number', 'city':r'city|municipality', 'province':r'province', 'program_of_interest':r'program'}.items() if re.search(r'\b(?:' + label + r')\b', context, re.I)]
                for field in mentioned or list(fields):
                    fields.pop(field, None)
            warnings.append('An example, negative statement, or third-party reference was skipped. Enter or correct details manually if needed.')
            continue
        found = {field: [] for field in FIELDS}
        for field, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                value = valid(field, match['value'])
                # Explicit invalid declarations discard an older suggestion.
                fields.pop(field, None)
                if value is not None:
                    found[field].append((value, match.group(0).strip()))
        for match in RESIDENCE.finditer(text):
            for field in ('city', 'province'):
                fields.pop(field, None)
                value = valid(field, match[field])
                if value:
                    found[field].append((value, match.group(0).strip()))
        for field, candidates in found.items():
            unique = {value for value, _ in candidates}
            if len(unique) > 1:
                warnings.append(f'Multiple values for {field} were found in one message. Review this field manually.')
                fields.pop(field, None)
            elif candidates:
                value, quote = candidates[-1]
                fields[field] = {'value': value, 'quote': quote, 'message_id': message['id']}
    return {
        'fields': fields,
        'review_required': True,
        'consent_inferred': False,
        'method': 'explicit_user_contact_patterns_v1',
        'warnings': list(dict.fromkeys(warnings)),
    }
