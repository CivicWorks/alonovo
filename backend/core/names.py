"""Company names compared across sources (PETA, World Benchmarking Alliance, ...): one rule for every importer."""
import html
import re
import unicodedata

SUFFIXES = re.compile(r'\b(the|and|co|company|companies|inc|incorporated|corp|corporation|llc|ltd|limited|plc|group|'
                      r'holdings|sa|ag|nv|se|asa)\b')


def name_key(name):
    """Name for matching: no parenthetical owner, no '&'/'and', no company suffixes, letters and digits only.
    "Procter & Gamble Co." and "procter-gamble" both give "proctergamble"."""
    name = unicodedata.normalize('NFKD', html.unescape(name)).encode('ascii', 'ignore').decode().lower().replace('&', ' ')
    name = re.sub(r'\(.*?\)', ' ', name).replace('-', ' ')
    return re.sub(r'[^a-z0-9]', '', SUFFIXES.sub(' ', name))


def match_companies(names, companies):
    """Their names -> our company, only when exactly one of theirs and one of ours share a name_key. Names that only
    start with ours ("Samsung Electronics" for Samsung, but also "Target Hospitality" for Target) are never matched:
    they are returned as (our name, their name) pairs to check by hand. Returns (matches, to_check)."""
    theirs, ours = {}, {}
    for n in names:
        theirs.setdefault(name_key(n), []).append(n)
    for c in companies:
        ours.setdefault(name_key(c.name), []).append(c)
    matches, to_check = {}, []
    for k, cs in ours.items():
        if len(k) < 3:
            continue
        if len(cs) == 1 and len(theirs.get(k, [])) == 1:
            matches[theirs[k][0]] = cs[0]
        elif k not in theirs:
            to_check += [(c.name, n) for key, ns in theirs.items() if key.startswith(k) for n in ns for c in cs]
    return matches, to_check
