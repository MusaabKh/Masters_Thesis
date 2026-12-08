import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .prompts import load_prompt, render_comparison_context, render_single_scenario_context
from .backends import LLMResponse


def interpret_comparison(baseline, alternative, *, backend, simulator_name,
                         prompt_name='scenario_compare_v1', max_tokens=500, temperature=0.3,
                         schema=None, metric_labels=None, hidden_outputs=(), breakdown=None):
    prompt = load_prompt(prompt_name)
    ctx = render_comparison_context(baseline, alternative, simulator_name=simulator_name, schema=schema,
                                    metric_labels=metric_labels, hidden_outputs=hidden_outputs,
                                    breakdown=breakdown)
    return _run(prompt, ctx, backend, simulator_name, max_tokens, temperature)


def interpret_scenario(scenario, *, backend, simulator_name, prompt_name='scenario_interpret_v1',
                       max_tokens=400, temperature=0.3, schema=None, metric_labels=None, hidden_outputs=()):
    prompt = load_prompt(prompt_name)
    ctx = render_single_scenario_context(scenario, simulator_name=simulator_name, schema=schema,
                                         metric_labels=metric_labels, hidden_outputs=hidden_outputs)
    return _run(prompt, ctx, backend, simulator_name, max_tokens, temperature)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


@dataclass(frozen=True)
class InterpretResult:
    text: str
    simulator_name: str
    prompt_name: str
    model: str
    backend: str
    rendered_system: str
    rendered_user: str
    context: dict
    llm: LLMResponse
    created_at: str = field(default_factory=_now)

    def to_dict(self):
        return asdict(self)

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # numpy floats etc. end up in here, hence default=str
        text = json.dumps(self.to_dict(), indent=2, ensure_ascii=False, default=str)
        path.write_text(text, encoding='utf-8')
        return path


def _run(prompt, ctx, backend, simulator_name, max_tokens, temperature):
    sys_prompt, user_prompt = prompt.render(ctx)
    resp = backend.generate(user_prompt, system=sys_prompt, max_tokens=max_tokens, temperature=temperature)
    return InterpretResult(resp.text, simulator_name, prompt.name, backend.model, backend.name,
                           sys_prompt, user_prompt, dict(ctx), resp)
