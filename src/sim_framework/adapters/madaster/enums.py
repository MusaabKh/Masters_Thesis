import os
import re
import json
import datetime as dt
from ...paths import DATA_DIR

CACHE = os.path.join(DATA_DIR, 'madaster', 'platform_enums.json')

# one member of each enum we need
# (that's how we recognise the right object in the minified js of the web app)
SIGNATURES = dict(unit_type='OtherUnitQuantity',
                  connection_type='DryConnection',
                  connection_detail='BoltAndNut',
                  accessibility='PartialWithRepairableDamage',
                  product_edge='Overlapping')
# not in the js, just scores
SCORE_ONLY = dict(intersection=dict(Unknown=0, Score10=10, Score40=40, Score100=100))

FIELD_OF = dict(connection_type='detachabilityConnectionType',
                connection_detail='detachabilityConnectionTypeDetail')
for _k in ('accessibility', 'intersection'):
    FIELD_OF[_k] = 'detachability' + _k.capitalize()
FIELD_OF['product_edge'] = 'detachabilityProductEdge'
del _k
_OBJ = re.compile(r'\{[A-Za-z]+:\d+(?:e\d+)?(?:,[A-Za-z]+:\d+(?:e\d+)?)+\}')


def _parse(obj):
    result = {}
    for pair in obj.strip('{}').split(','):
        key, val = pair.split(':')
        # the minifier writes some numbers as 1e3 instead of 1000
        result[key] = int(float(val))
    return result


def fetch_enums(client):
    """Dig the enums out of the js files loaded by the web app"""
    js = "() => performance.getEntriesByType('resource').map(r => r.name).filter(n => n.endsWith('.js'))"
    found = {}
    for url in client.tab.evaluate(js):
        code = client.tab.evaluate("async u => (await fetch(u)).text()", url)
        for m in _OBJ.finditer(code):
            text = m.group(0)
            for key, example in SIGNATURES.items():
                if key in found:
                    continue
                if re.search(r"[{,]" + example + r":", text):
                    found[key] = _parse(text)
    missing = sorted(k for k in SIGNATURES if k not in found)
    if missing:
        raise RuntimeError("Enums not found in the web app bundles: %s" % missing)
    found.update(SCORE_ONLY)
    return {"read": dt.datetime.now().isoformat(timespec="seconds"), "enums": found, "fields": FIELD_OF}


def load():
    with open(CACHE, encoding="utf-8") as fp:
        return json.load(fp)


if __name__ == '__main__':
    import sys
    sys.dont_write_bytecode = True
    from .platform import MadasterClient
    from .buildings import default_baseline
    b = default_baseline()
    with MadasterClient(b['sandbox'], browser='own', login_timeout_s=900) as c:
        enums = fetch_enums(c)
    json.dump(enums, open(CACHE, 'w', encoding='utf-8'), indent=1)
    print('saved', CACHE, {k: len(v) for k, v in enums['enums'].items()})
