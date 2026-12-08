import uuid
import json
from pathlib import Path
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

class ProvenanceStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / 'index.jsonl'

    @staticmethod
    def new_run_id():
        return uuid.uuid4().hex[:12]

    @staticmethod
    def utctimenow():
        return datetime.now(timezone.utc).isoformat(timespec='seconds')

    def append(self, record):
        path = self.root / ('%s.json' % record.run_id)
        path.write_text(json.dumps(asdict(record), indent=2, default=str), encoding='utf-8')
        summary = dict(run_id=record.run_id, scenario=record.scenario, status=record.status,
                       started_at=record.started_at, adapter=record.adapter_name,
                       cache_hit=record.cache_hit)
        # no lock, two processes appending at the same time could interleave lines
        with self.index.open('a', encoding='utf-8') as f:
            f.write(json.dumps(summary) + '\n')
        return path

    def load(self, run_id):
        return RunRecord(**json.loads((self.root / ('%s.json' % run_id)).read_text(encoding='utf-8')))


@dataclass
class RunRecord:
    run_id: str
    adapter_name: str
    adapter_version: str
    scenario: str
    seed: int
    started_at: str
    finished_at: str
    duration_s: float
    requested_parameters: dict
    observed_parameters: dict
    outputs: dict
    status: str
    # fields from here on didn't exist in the early records
    notes: list = field(default_factory=list)
    run_length: float = None
    warmup: float = None
    run_info: dict = field(default_factory=dict)
    framework_version: str = None
    cache_hit: bool = False
    source_run_id: str = None
