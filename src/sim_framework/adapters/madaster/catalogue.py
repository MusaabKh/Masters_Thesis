import re
import functools


def _name(n):
    # names come as {"en": ..., "de": ...}, sometimes as a plain string
    if not isinstance(n, dict):
        return n or ""
    label = n.get('en') or n.get('de')
    if label:
        return label
    for v in n.values():
        return v
    return ""


def product_facts(client, pid):
    """The few details of a product we care about"""
    product = _product(id(client), client, pid)
    core = product.get('core') or {}
    lifespan = (product.get('technical') or {}).get('functionalLifespan')
    a2 = False
    for compliance in _compliances(product.get('environmental')):
        if 'A2' in compliance:
            a2 = True
            break
    return {"id": pid, "name": _name(core.get('name')), "unit_type": core.get('type'), "lifespan": lifespan,
            "inactive": bool(core.get('inactive')), "a2": a2, "database": core.get('databaseId')}


def search_terms(name, max_terms=2):
    start = re.split(r"\s[-–(,]\s?|\(", name)[0]
    word_re = r"[A-Za-zÄÖÜäöüß]+"
    words = [w for w in re.findall(word_re, name.lower()) if w not in _STOP and len(w) > 2]
    start_words = [w for w in re.findall(word_re, start.lower()) if w not in _STOP and len(w) > 2]
    res = []
    if words:
        res.append(" ".join(words[:3]))
    first_two = " ".join(start_words[:2])
    if start_words and first_two not in res:
        res.append(first_two)
    return res[:max_terms]


def _compliances(obj):
    res = set()

    def recurse(d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k.lower() in ('compliance', 'compliances'):
                    if isinstance(v, str):
                        res.add(v)
                    elif isinstance(v, list):
                        for x in v:
                            res.add(str(x))
                recurse(v)
        elif isinstance(d, list):
            for x in d:
                recurse(x)

    recurse(obj)
    return res


def family_of(name, families):
    lname = name.lower()
    for family, values in (families or {}).items():
        if family.lower() in lname:
            return values
    return None


def alternatives(client, building_id, file_id, base_pid, *, families=None, exclude_words=None,
                 page_size=15, max_results=8, prefer_databases=None):
    orig = product_facts(client, base_pid)
    fam = family_of(orig['name'], families) or {}
    search_words = list(fam['search']) if fam else search_terms(orig['name'])
    include_words = [w.lower() for w in fam.get('must', [])]
    excluded = [w.lower() for w in exclude_words or []]
    excluded += [w.lower() for w in fam.get('must_not', [])]
    tried = {base_pid}
    results = []
    payload = {"buildingId": building_id, "itemID": file_id, "query": "", "filter": {},
               "pages": {"pageSize": page_size, "skip": 0}, "language": "en", "isoCode": "de",
               "mode": "mapping", "allDatabases": True, "orderBy": []}
    for word in search_words:
        payload['query'] = word
        for result in client.post('commoditysearch/search', payload).get('results', []):
            pid = result.get('id')
            if not pid or pid in tried:
                continue
            tried.add(pid)
            try:
                prod = product_facts(client, pid)
            except Exception:
                continue
            # want active products, assessed to A2, using the same units
            if prod['inactive'] or not prod['a2'] or prod['unit_type'] != orig['unit_type']:
                continue
            lname = prod['name'].lower()
            ok = not include_words or any(w in lname for w in include_words)
            for w in excluded:
                if w in lname:
                    ok = False
            if ok:
                results.append({**prod, "query": word, "term_rank": search_words.index(word)})

    # rank by which search word matched, then by preferred database
    db_order = {db: n for n, db in enumerate(prefer_databases or [])}
    results.sort(key=lambda prod: (prod['term_rank'], db_order.get(prod['database'], len(db_order))))
    # best hit for each search word first, then top up with other names
    selected, names, used_words = [], set(), set()
    for prod in results:
        lname = prod['name'].lower()
        if lname in names or prod['query'] in used_words:
            continue
        selected.append(prod)
        names.add(lname)
        used_words.add(prod['query'])
    for prod in results:
        if len(selected) >= max_results:
            break
        if prod['name'].lower() not in names:
            selected.append(prod)
            names.add(prod['name'].lower())
    return selected[:max_results]


_STOP = {'and', 'with', 'for', 'the', 'of', 'in', 'on', 'generic', 'average', 'mix', 'type', 'kg', 'mm', 'm',
         'triple', 'double', 'glaced', 'glazed', 'glazing', 'bonded', 'low', 'high', 'medium', 'density',
         'reinforcement', 'reinforced', 'phenolic', 'resin', 'extruded', 'expanded'}


@functools.lru_cache(maxsize=4096)
def _product(client_id, client, pid):
    return client.get("commodity/product/%s" % (pid,))
