import datetime as dt
import gzip
import hashlib
import json
import os
from dataclasses import dataclass, field

# fields we watch on every element and layer
TRACKED = ["commodityId", "classificationRefId", "isExcluded", "phase", "volume", "area", "length",
           "weight", "quantity", "lifeSpan", "inputPercentageReuse", "outputPercentageReuse",
           "detachabilityConnectionType", "detachabilityConnectionTypeDetail", "detachabilityAccessibility",
           "detachabilityIntersection", "detachabilityProductEdge", "dgnbDetachability", "dgnbMaterialSeparability"]
# everything above goes through the edit call, except these two
EDITABLE = [f for f in TRACKED if f not in ("commodityId", "isExcluded")]
# top level settings of the building
BUILDING_SETTINGS = ["materialClassificationType", "buildingUsageName", "grossFloorArea", "calculationArea",
                     "expectedLifespanBuilding", "detachabilitySystem"]


def canonical(rec):
    res = {}
    for name in TRACKED:
        val = rec.get(name)
        if name == "isExcluded":
            val = bool(val)
        elif isinstance(val, float):
            val = round(val, 9)  # float noise from the API
        res[name] = val
    return res


def keyed(state):
    items = {}
    for fname, fstate in state["files"].items():
        for eid, el in fstate["elements"].items():
            items["%s|%s" % (fname, eid)] = {"file": fname, "id": eid, "top": el.get("topParentId") or eid,
                                            "layer": False, "name": el.get("name"), "fields": canonical(el)}
        for lid, layer in fstate["layers"].items():
            items["%s|layer|%s" % (fname, lid)] = {"file": fname, "id": lid,
                                                  "top": layer.get("_parent") or layer.get("topParentId"),
                                                  "layer": True, "name": layer.get("materialNames"),
                                                  "fields": canonical(layer)}
    return items


def diff(snapshot, items, keys=None):
    if keys is None:
        keys = set(snapshot.items) | set(items)
    res = {}
    for key in keys:
        old, new = snapshot.items.get(key), items.get(key)
        if old is None or new is None:
            # added or deleted since the snapshot
            res[key] = {"_presence": (old is not None, new is not None)}
            continue
        changes = {name: (old["fields"][name], new["fields"][name])
                   for name in TRACKED if old["fields"][name] != new["fields"][name]}
        if changes:
            res[key] = changes
    return res


def read_items(client, snapshot, keys):
    keys = list(keys)  # could be a generator
    elem_ids, top_ids = {}, {}
    for key in keys:
        item = snapshot.items[key]
        if item["layer"]:
            top_ids.setdefault(item["file"], set()).add(item["top"])
        else:
            elem_ids.setdefault(item["file"], set()).add(item["id"])
    items = {}
    for fname, ids in elem_ids.items():
        for eid, rec in client.element_records(snapshot.object_id, snapshot.files[fname], ids).items():
            items["%s|%s" % (fname, eid)] = {"file": fname, "id": eid, "top": rec.get("topParentId") or eid,
                                            "layer": False, "name": rec.get("name"), "fields": canonical(rec)}
    for fname, tops in top_ids.items():
        # layers come back per top element, siblings included
        for lid, layer in client.layers_of(snapshot.files[fname], tops).items():
            items["%s|layer|%s" % (fname, lid)] = {"file": fname, "id": lid, "top": layer["_parent"],
                                                  "layer": True, "name": layer.get("materialNames"),
                                                  "fields": canonical(layer)}
    wanted = set(keys)
    return {k: v for k, v in items.items() if k in wanted}


@dataclass
class Snapshot:
    name: str
    object_id: str
    files: dict
    items: dict
    building: dict
    reference_kpis: dict = field(default_factory=dict)
    created: str = ""

    @property
    def fingerprint(self):
        # hash over the tracked fields and the building settings, to catch a damaged snapshot file
        s = json.dumps({"items": {k: v["fields"] for k, v in self.items.items()}, "building": self.building},
                       sort_keys=True)
        return hashlib.sha256(s.encode()).hexdigest()

    @classmethod
    def from_state(cls, name, object_id, state, reference_kpis=None):
        files = {fname: fstate["file"]["fileId"] for fname, fstate in state["files"].items()}
        # settings that don't apply to this building come back as None
        building = {k: state["building"].get(k) for k in BUILDING_SETTINGS}
        return cls(name, object_id, files, keyed(state), building, dict(reference_kpis or {}),
                   dt.datetime.now().isoformat(timespec="seconds"))

    def save(self, folder):
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "%s.snapshot.json.gz" % self.name)
        data = dict(name=self.name, object_id=self.object_id, files=self.files, items=self.items,
                    building=self.building, reference_kpis=self.reference_kpis, created=self.created,
                    fingerprint=self.fingerprint)
        with gzip.open(path, "wt", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False)
        return path

    @classmethod
    def load(cls, path):
        with gzip.open(path, "rt", encoding="utf-8") as fp:
            data = json.load(fp)
        snap = cls(data["name"], data["object_id"], data["files"], data["items"], data["building"],
                   data.get("reference_kpis", {}), data.get("created", ""))
        if data.get("fingerprint") and data["fingerprint"] != snap.fingerprint:
            raise ValueError("fingerprint doesn't match, %s is corrupt" % path)
        return snap


def restore(client, snapshot, journal, *, keys=None, max_rounds=3, log=print):
    # a few rounds, because fixing a link can knock other fields over
    oid = snapshot.object_id
    all_items = keys is None
    if all_items:
        targets = list(snapshot.items)
        entry = journal.begin(oid, "restore", ["<all>"], {"snapshot": snapshot.name})
    else:
        targets = sorted(set(keys))
        entry = journal.begin(oid, "restore", targets, {"snapshot": snapshot.name})

    def current():
        if all_items:
            return keyed(client.read_state(oid))
        return read_items(client, snapshot, targets)

    nfixed = 0
    for round_ in range(1, max_rounds + 1):
        changes = diff(snapshot, current(), targets)
        if not changes:
            journal.done(entry, rounds=round_ - 1, fixed=nfixed)
            return {"rounds": round_ - 1, "fixed": nfixed, "remaining": {}}
        log("  restore round %d: %d element(s)/layer(s) differ" % (round_, len(changes)))
        # links first, top level elements before layers
        for is_layer in (False, True):
            newlinks, delinks = {}, {}
            for key, change in changes.items():
                if "commodityId" not in change:
                    continue
                item = snapshot.items[key]
                if item["layer"] != is_layer:
                    continue
                pid = change["commodityId"][0]
                link = (item["id"], item["top"])
                if pid:
                    newlinks.setdefault((item["file"], pid), []).append(link)
                else:
                    delinks.setdefault(item["file"], []).append(link)
            for (fname, pid), links in newlinks.items():
                client.relink(oid, snapshot.files[fname], links, pid)
                nfixed += len(links)
            for fname, links in delinks.items():
                client.unlink(oid, snapshot.files[fname], links)
                nfixed += len(links)
        # then isExcluded
        for key, change in changes.items():
            if "isExcluded" in change:
                item = snapshot.items[key]
                client.set_excluded(oid, snapshot.files[item["file"]], [(item["id"], item["top"])],
                                    change["isExcluded"][0])
                nfixed += 1
        # everything else, one call per identical edit
        toedit = {}
        for key, change in changes.items():
            want = {f: v[0] for f, v in change.items() if f in EDITABLE}
            if want:
                toedit.setdefault(json.dumps(want, sort_keys=True), []).append(key)
        for blob, ks in toedit.items():
            for fname, recs in edit_records(client, snapshot, ks).items():
                client.edit(oid, snapshot.files[fname], recs, json.loads(blob))
                nfixed += len(recs)
    remaining = diff(snapshot, current(), targets)
    journal.done(entry, rounds=max_rounds, fixed=nfixed, remaining=len(remaining))
    return {"rounds": max_rounds, "fixed": nfixed, "remaining": remaining}


def edit_records(client, snapshot, keys):
    elements, layers = {}, {}
    for key in keys:
        item = snapshot.items[key]
        if item["layer"]:
            layers.setdefault(item["file"], {}).setdefault(item["top"], []).append(item["id"])
        else:
            elements.setdefault(item["file"], []).append(item["id"])
    records = {}
    for fname, ids in elements.items():
        records.setdefault(fname, {}).update(client.element_records(snapshot.object_id, snapshot.files[fname], ids))
    for fname, by_top in layers.items():
        found = client.layers_of(snapshot.files[fname], list(by_top))
        # the other layers under the same top element come back too, drop them
        keep = set()
        for ids in by_top.values():
            keep.update(ids)
        records.setdefault(fname, {}).update({k: v for k, v in found.items() if k in keep})
    return records


class Journal:
    # log of what we changed, so after a crash we still know what needs restoring

    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)

    def _append(self, entry):
        entry["time"] = dt.datetime.now().isoformat(timespec="seconds")
        with open(self.path, "a", encoding="utf-8") as fp:
            fp.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    def begin(self, object_id, op, keys, detail):
        stamp = dt.datetime.now().timestamp()
        id_ = hashlib.sha1(("%s%s%s%d" % (object_id, op, stamp, len(keys))).encode()).hexdigest()[:12]
        self._append({"entry": id_, "state": "begin", "object": object_id, "op": op, "keys": keys, "detail": detail})
        return id_

    def done(self, entry_id, **info):
        self._append({"entry": entry_id, "state": "done", **info})

    def entries(self):
        if not os.path.exists(self.path):
            return []
        lines = open(self.path, encoding="utf-8").readlines()
        return [json.loads(line) for line in lines if line.strip()]

    def _replay(self, object_id):
        touched = set()  # keys changed by an op since the last good restore
        open_ops = {}  # begun but never marked done
        started = {}
        for rec in self.entries():
            if rec["state"] == "begin":
                if rec.get("object") != object_id:
                    continue
                started[rec["entry"]] = rec
                if rec.get("op") == "restore":  # restores don't add keys to put back
                    continue
                touched |= set(rec.get("keys", []))
                open_ops[rec["entry"]] = rec
            elif rec["state"] == "done" and rec["entry"] in started:
                start = started[rec["entry"]]
                open_ops.pop(rec["entry"], None)
                if start.get("op") == "restore" and not rec.get("remaining"):
                    fixed = set(start.get("keys", []))
                    if "<all>" in fixed:  # whole building restored
                        touched = set()
                        open_ops.clear()
                    else:
                        touched -= fixed
                        open_ops = {k: v for k, v in open_ops.items() if set(v.get("keys", [])) - fixed}
        return touched, open_ops

    def touched_keys(self, object_id):
        return self._replay(object_id)[0]

    def open_entries(self, object_id):
        return list(self._replay(object_id)[1].values())
