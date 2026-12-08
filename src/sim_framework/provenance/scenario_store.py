import re
import json
import os, shutil
import datetime as dt

def find_correct_study(s):
    # odd characters out, and keep it short (windows paths)
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("_")[:80]


class ScenarioStore:
    def __init__(self, root):
        self.root = root
        self.scen_dir = os.path.join(root, "scenarios")
        self.study_dir = os.path.join(root, "studies")
        os.makedirs(self.scen_dir, exist_ok=True)
        os.makedirs(self.study_dir, exist_ok=True)

    def save_scenario(self, name, *, adapter, baseline, parameters, outputs, run_id,
                      observed=None, notes="", tags=None, metadata=None):
        dest = os.path.join(self.scen_dir, find_correct_study(name) + ".json")
        rec = {"name": name, "adapter": adapter, "baseline": baseline, "parameters": dict(parameters),
               "observed": dict(observed or {}), "outputs": dict(outputs),
               "run_id": run_id, "notes": notes, "tags": list(tags or []),
               "metadata": dict(metadata or {}),
               "saved_at": dt.datetime.now().isoformat(timespec="seconds")}
        with open(dest, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=2, ensure_ascii=False, default=str)
        return dest

    def list_scenarios(self):
        out = []
        for fn in sorted(os.listdir(self.scen_dir)):
            if fn.endswith(".json"):
                with open(os.path.join(self.scen_dir, fn), encoding="utf-8") as f:
                    out.append(json.load(f))
        return out

    def delete_scenario(self, name):
        path = os.path.join(self.scen_dir, find_correct_study(name) + ".json")
        if not os.path.exists(path):
            return False
        os.remove(path)
        return True

    def new_study(self, kind, spec, label=""):
        study_id = "%s_%s" % (dt.datetime.now().strftime('%Y%m%d-%H%M%S'), kind)
        if label:
            study_id += "_" + find_correct_study(label)
        folder = os.path.join(self.study_dir, study_id)
        os.makedirs(folder, exist_ok=True)
        record = {"id": study_id, "kind": kind, "label": label, "spec": dict(spec),
                  "created": dt.datetime.now().isoformat(timespec="seconds"),
                  "status": "running", "rows": []}
        with open(os.path.join(folder, "study.json"), "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, default=str)
        return study_id

    def folder(self, study_id):
        return os.path.join(self.study_dir, study_id)

    def update_study(self, study_id, **fields):
        data = self.load_study(study_id)
        data.update(fields)
        with open(os.path.join(self.folder(study_id), "study.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    def load_study(self, study_id):
        with open(os.path.join(self.folder(study_id), "study.json"), encoding="utf-8") as f:
            return json.load(f)

    def list_studies(self):
        return sorted(os.listdir(self.study_dir))

    def delete_study(self, study_id):
        path = self.folder(study_id)
        # careful with rmtree: study_id could be ".." or similar, only go one level under study_dir
        if os.path.dirname(os.path.abspath(path)) != os.path.abspath(self.study_dir) or \
                not os.path.isfile(os.path.join(path, "study.json")):
            return False
        shutil.rmtree(path)
        return True
