import json
import os
import time

from playwright.sync_api import sync_playwright

from . import session
from ...paths import PROJECT_ROOT

BASE = "https://platform.madaster.com"
API = BASE + "/api/"
FETCH = """async ([u, a, m, b]) => { const r = await fetch(u, {method: m,
    headers: {authorization: a, 'Content-Type': 'application/json'}, body: b === null ? undefined : b});
    return [r.status, await r.text()]; }"""
FETCH_MANY = """async ([urls, a]) => Promise.all(urls.map(async u => { try {
    const r = await fetch(u, {headers: {authorization: a}}); return [r.status, await r.text()]; }
    catch (e) { return [0, String(e)]; } }))"""

# fields the mapping/update call wants, all of them every time (even the ones we don't touch)
EDIT_FIELDS = ["detachabilityAccessibility", "detachabilityConnectionType", "detachabilityIntersection",
               "detachabilityProductEdge", "detachabilityConnectionTypeDetail", "dgnbDetachability",
               "dgnbMaterialSeparability", "inputPercentageReuse", "outputPercentageReuse", "classificationRefId",
               "phase", "scaledValues", "wasteCodes", "assumedConstructionWaste", "overOrdering", "lifeSpan",
               "serialNumber", "installationDate", "technicalCondition", "aestheticCondition", "comment",
               "quantityPropertyName", "quantityUnit"]
# 0-1 on the API, shown as % in the web UI
PERCENT_FIELDS = ("inputPercentageReuse", "outputPercentageReuse", "assumedConstructionWaste", "overOrdering")
BATCH = 100


def _batches(items):
    i = 0
    while i < len(items):
        yield items[i:i + BATCH]
        i += BATCH


PROFILE_DIR = os.path.join(PROJECT_ROOT, ".ui_browser_profile")
# bits of a url that mean we landed on one of the login screens
LOGIN_HOSTS = ("linkedin.com", "b2clogin", "login.microsoftonline", "/login", "/signin")


class LoginExpired(RuntimeError):
    pass


class ApiError(RuntimeError):
    pass


class MadasterClient:
    def __init__(self, home_building, browser="cdp", login_timeout_s=0.0,
                 profile_dir=None, channel="chrome", log=print):
        if browser not in ("own", "cdp"):
            raise ValueError("browser=%r? it's 'own' or 'cdp'" % (browser,))
        self.home_building = home_building
        self.browser = browser
        self.login_timeout_s = login_timeout_s
        self.profile_dir = profile_dir or PROFILE_DIR
        self.channel = channel
        self.log = log
        self._pw = self._ctx = self._tab = None
        self._token = None

    def open(self):
        self._pw = sync_playwright().start()
        try:
            if self.browser == "own":
                self.log("starting %s (profile %s)" % (self.channel or 'chromium', os.path.basename(self.profile_dir)))
                try:
                    self._ctx = self._pw.chromium.launch_persistent_context(
                        self.profile_dir, headless=False, channel=self.channel, no_viewport=True,
                        args=["--start-maximized"])
                except Exception as e:
                    if os.path.exists(os.path.join(self.profile_dir, "lockfile")) or "exitCode=0" in str(e):
                        raise RuntimeError("The browser profile %s is in use by another browser (is the "
                                           "what-if UI running? Press Stop there first)." % self.profile_dir) from e
                    raise
                self._tab = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
            else:  # attach to the browser that's already running
                _, ctx, _ = session.connect(self._pw)
                self._tab = ctx.new_page()
            self._tab.on("request", self._grab_token)
            self.refresh_token()
        except BaseException:
            # an attached browser keeps new tabs paused, so don't leave one behind
            self.close()
            raise
        return self

    def close(self):
        if self._ctx is not None:
            try:
                self._ctx.close()
            except Exception:
                pass
        elif self._tab is not None:
            try:
                self._tab.close()
            except Exception:
                pass
        if self._pw is not None:
            self._pw.stop()
        self._tab = self._pw = self._ctx = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *exc):
        self.close()

    def _grab_token(self, request):
        auth = request.headers.get("authorization")
        if auth and "/api/" in request.url:
            self._token = auth

    def refresh_token(self, timeout_s=30):
        # load the building page and wait for the web app to make an API call we can
        # take the token from, or for the user to log in
        self._token = None
        home = "%s/building/%s/" % (BASE, self.home_building)
        self._tab.goto(home, wait_until="domcontentloaded")
        started = time.time()
        login_since = None
        while True:
            if self._token:
                if login_since is not None:
                    self.log("logged in; continuing")
                    if "/building/" not in self._tab.url:
                        self._tab.goto(home, wait_until="domcontentloaded")
                return
            need_login = any(host in self._tab.url for host in LOGIN_HOSTS)
            timed_out = self.login_timeout_s > 0 and time.time() - started > timeout_s
            if (need_login or timed_out) and login_since is None:
                if self.login_timeout_s <= 0:
                    raise LoginExpired("Login page instead of Madaster (%s). Log in again." % self._tab.url[:60])
                login_since = time.time()
                self.log("LOGIN NEEDED: log in to Madaster in the browser window that opened "
                         "(waiting up to %.0f min)" % (self.login_timeout_s / 60))
                try:  # can fail when attached to a remote browser
                    self._tab.bring_to_front()
                except Exception:
                    pass
            if login_since is not None:
                if time.time() - login_since > self.login_timeout_s:
                    raise LoginExpired("waited, nobody logged in")
            elif time.time() - started > timeout_s:
                raise LoginExpired("No API token from the Madaster web app; is the session logged in?")
            self._tab.wait_for_timeout(500)

    @property
    def tab(self):
        return self._tab

    def request(self, method, path, body=None, retry=True):
        payload = None if body is None else json.dumps(body)
        code, text = self._tab.evaluate(FETCH, [API + path, self._token, method, payload])
        if code == 401 and retry:  # token probably went stale
            self.refresh_token()
            return self.request(method, path, body, retry=False)
        data = None
        if text:
            try:
                data = json.loads(text)
            except ValueError:
                data = text  # not json, keep the raw text
        if not 200 <= code < 300:
            raise ApiError("%s %s: HTTP %s %s" % (method, path, code, str(text)[:200]))
        return code, data

    def get(self, path):
        return self.request("GET", path)[1]

    def post(self, path, body):
        return self.request("POST", path, body)[1]

    def get_many(self, paths):
        found = []
        for i in range(0, len(paths), 40):
            window = paths[i:i + 40]
            answers = self._tab.evaluate(FETCH_MANY, [[API + p for p in window], self._token])
            for p, (rc, raw) in zip(window, answers):
                if rc == 401:
                    # stale token half way through, get a new one and start over
                    self.refresh_token()
                    return self.get_many(paths)
                if rc != 200:
                    raise ApiError("GET %s: HTTP %s" % (p, rc))
                found.append(json.loads(raw) if raw else None)
        return found

    def building(self, bid):
        return self.get("building/%s" % bid)

    def source_files(self, bid):
        files = [f for f in self.get("buildingfile/%s/list" % bid) if f.get("fileType") == 0]
        files.sort(key=lambda f: f.get("createDate") or "")  # so the numbering comes out the same every time
        out = {}
        for f in files:
            tag = "IFC" if f["name"].lower().endswith((".ifc", ".ifczip", ".ifcxml")) else "TGA"
            name, n = tag, 1
            while name in out:
                n += 1
                name = "%s_%d" % (tag, n)
            out[name] = f
        return out

    def element_ids(self, bid, fid):
        collected = []
        while True:
            page = self.post("mapping/search", {"buildingId": bid, "fileId": fid, "query": None,
                                                "skip": len(collected), "filter": {}, "pageSize": 500, "orderBy": []})
            items = page["results"]
            collected += [(e["id"], bool(e.get("hasChildren"))) for e in items]
            if not items or len(collected) >= page["count"]:
                return collected

    def element_records(self, bid, fid, ids):
        ids = list(ids)
        rows = self.get_many(["mapping/building/%s/file/%s/element/%s" % (bid, fid, i) for i in ids])
        return dict(zip(ids, rows))

    def layers_of(self, fid, parent_ids):
        parent_ids = list(parent_ids)
        found = self.get_many(["mapping/buildingfile/%s/element/%s/children" % (fid, pid) for pid in parent_ids])
        layers = {}
        for pid, recs in zip(parent_ids, found):
            for rec in recs or []:
                layers[rec["id"]] = {**rec, "_parent": pid}
        return layers

    def read_state(self, bid):
        out = {"building": self.building(bid), "files": {}}
        for name, info in self.source_files(bid).items():
            ids = self.element_ids(bid, info["fileId"])
            recs = self.element_records(bid, info["fileId"], [eid for eid, _ in ids])
            # only elements with children can have layers
            layers = self.layers_of(info["fileId"], [eid for eid, has_children in ids if has_children])
            out["files"][name] = {"file": info, "elements": recs, "layers": layers}
        return out

    @staticmethod
    def _ids(items):
        return [{"buildingFileElementId": eid, "topElementId": top} for eid, top in items]

    def relink(self, bid, fid, items, commodity_id):
        for chunk in _batches(items):
            rules = [{"elementId": eid, "hasMaterialName": False, "hasType": False, "hasIfcType": False}
                     for eid, _ in chunk]
            self.post("mapping/map", {"buildingId": bid, "buildingFileId": fid,
                                      "fileElementIds": self._ids(chunk), "matchingRules": rules,
                                      "commodityId": commodity_id, "mappingType": 0, "remapAll": False})

    def unlink(self, bid, fid, items):
        for chunk in _batches(items):
            self.post("mapping/unmap", {"buildingId": bid, "buildingFileId": fid,
                                        "fileElementIds": self._ids(chunk), "unmapAction": 0})

    def set_excluded(self, bid, fid, items, excluded):
        for chunk in _batches(items):
            self.post("mapping/inclexcl", {"fileTopElementIds": self._ids(chunk), "buildingFileId": fid,
                                           "buildingId": bid, "exclude": excluded, "excludeType": 0})

    def edit(self, bid, fid, records, target):
        # lots of elements usually get the exact same change, one call per distinct payload is enough
        groups = {}
        for rec_id, rec in records.items():
            payload = {f: rec.get(f) for f in EDIT_FIELDS}
            payload.update(target)
            key = json.dumps(payload, sort_keys=True)
            groups.setdefault(key, (payload, []))[1].append(rec_id)
        for payload, rec_ids in groups.values():
            for chunk in _batches(rec_ids):
                self.post("mapping/update", {"buildingId": bid,
                                             "fileElementIds": [{"id": i, "fileId": fid} for i in chunk],
                                             "editElement": payload})

    def recalculate(self, bid, timeout_s=900, poll_s=5):
        msg = self.post("building/recalculate", {"id": bid, "skipOptoutControl": False})
        if msg:
            # the UI would show these as a confirm popup
            raise ApiError("Recalculate returned warnings the UI would ask to confirm: %s" % str(msg)[:300])
        begin = time.time()
        time.sleep(3)  # give processing a moment to start
        while time.time() - begin < timeout_s:
            cur = self.building(bid)
            # isDirty can lag behind processing
            if not cur.get("processing") and not cur.get("isDirty"):
                return time.time() - begin
            time.sleep(poll_s)
        raise TimeoutError("%s still processing after %ss, giving up" % (bid, timeout_s))
