import re

import six


_CHALLENGE_MARKERS = (
    '__cf_chl_f_tk',
    '__cf_chl_jschl_tk__=',
    'cf_chl_opt',
    'cf-browser-verification',
)
_CHALLENGE_TITLE = re.compile(
    r'<title\b[^>]*>\s*(?:just a moment|attention required)\b',
    re.IGNORECASE,
)


def is_challenge_page(html):
    if not html:
        return False
    try:
        low = html[:20000].lower()
    except Exception:
        try:
            low = six.ensure_text(html, errors='ignore')[:20000].lower()
        except Exception:
            return False
    if any(marker in low for marker in _CHALLENGE_MARKERS):
        return True
    return bool(
        _CHALLENGE_TITLE.search(low)
        and (
            'cloudflare' in low
            or '/cdn-cgi/challenge-platform/' in low
        )
    )


def is_challenge_response(status, headers, body):
    if status not in (403, 429, 503):
        return False
    try:
        mitigated = headers.get('cf-mitigated')
        if mitigated is None:
            for name in headers:
                if str(name).lower() == 'cf-mitigated':
                    mitigated = headers.get(name)
                    break
    except (AttributeError, TypeError):
        mitigated = None
    if (mitigated or '').strip().lower() == 'challenge':
        return True
    return is_challenge_page(body)
