
import datetime, json, sys;
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from sim_framework.adapters.madaster import buildings
from sim_framework.adapters.madaster.platform import MadasterClient
from sim_framework.adapters.madaster.state import Snapshot

HERE = Path(__file__).parent


def log(msg, **data):
    # append-only log next to this script: log.txt (prose) and events.jsonl (data)
    t = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    print("[%s] %s" % (t, msg), flush=True)
    with open(HERE / "log.txt", "a", encoding="utf-8") as f:
        f.write("[%s] %s\n" % (t, msg))
    if data:
        with open(HERE / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": t, "msg": msg, **data}, default=str) + "\n")


CLT = "addc20fc-c67a-4b00-a016-235c57668e36"
bp = buildings.paths("S0_sandbox")
snap = Snapshot.load(bp["snapshot"])
sandbxo = snap.object_id;
out = Path(__file__).parent / "raw"; out.mkdir(exist_ok=True)
with MadasterClient(sandbxo, browser="cdp") as c:
    prod = c.get('commodity/product/{}'.format(CLT))
    (out / "clt_product.json").write_text(json.dumps(prod, indent=1), encoding="utf-8")
    log("read CLT product record", product=CLT, top_keys=list(prod.keys()))
    # elements linked to CLT, from the snapshot
    print(type(snap),[a for a in dir(snap) if not a.startswith("_")])
