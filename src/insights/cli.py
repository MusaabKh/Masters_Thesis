"""Command-line entry for the insights module.

--input is a JSON file of {scenario_name: {params, outputs, metadata}}.

    python -m insights.cli single  --input <file> --scenario <name> --simulator "NetLogo Cooperation"
    python -m insights.cli compare --input <file> --baseline <name> --alt <name> --simulator "En-ROADS"
    python -m insights.cli bulk    --input <file> --simulator "NetLogo Cooperation" --out <folder>

Add --prompt and --model to change the prompt or the model.
"""

import sys

import json
from pathlib import Path
import io
import argparse

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
except Exception:
    pass
from .backends import OllamaBackend, OpenAICompatibleBackend
from .interpret import interpret_comparison, interpret_scenario

from .prompts import list_prompts

def _load_scenarios(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: expected object of {{scenario_name: {{params,outputs,metadata}}}}")
    return data


def _make_backend(args):
    if args.backend == "openai":
        client = OpenAICompatibleBackend(
            model=args.model,
            base_url=args.base_url,
        )
    elif args.backend == "ollama":
        client = OllamaBackend(model=args.model, base_url=args.base_url)
    else:
        raise SystemExit(f"--backend {args.backend!r}?? use openai or ollama")
    ready, msg = client.is_ready()
    if not ready:
        raise SystemExit(f"[insights] {msg}")
    else:
        print(f"[insights] {msg}")
    return client


def _cmd_single(args):
    scens = _load_scenarios(args.input)
    if args.scenario not in scens:
        raise SystemExit(
            f"scenario {args.scenario!r} isn't in the file ({sorted(scens)})"
        )
    body = scens[args.scenario]
    scenario_data = {"name": args.scenario, **body}
    backend = _make_backend(args)
    result = interpret_scenario(
        scenario_data,
        backend=backend,
        simulator_name=args.simulator,
        prompt_name=args.prompt,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
    )
    # no retry if the backend drops a request
    _emit(result, args)

def _cmd_compare(args):
    scns = _load_scenarios(args.input)
    for nm in (args.baseline, args.alt):
        if (nm not in scns):
            raise SystemExit(
                f"Scenario {nm!r} not found. Available: {sorted(scns)}"
            )
    baseScen = {"name": args.baseline, **scns[args.baseline]}
    altScen = {"name": args.alt, **scns[args.alt]}
    bck = _make_backend(args)
    res = interpret_comparison(
        baseScen, altScen,
        backend=bck,
        simulator_name=args.simulator,
        prompt_name=args.prompt,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
    )
    _emit(res, args)


def _cmd_bulk(args):
    scens = _load_scenarios(args.input)
    backendObj = _make_backend(args)
    outPath = Path(args.out)
    outPath.mkdir(parents=True, exist_ok=True)

    for nm, body in scens.items():
        curScen = {"name": nm, **body}
        print(f"\n[single] {nm} ...")
        r = interpret_scenario(
            curScen, backend=backendObj, simulator_name=args.simulator,
            prompt_name=args.single_prompt, temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
        resPath = outPath / f"single__{_slug(nm)}.json"
        r.save(resPath)
        print(f"  -> {resPath.name}  ({r.llm.latency_s:.1f}s, {r.llm.completion_chars} chars)")
        print("  text:", r.text.replace("\n", " ")[:200] + "...")

    scenNames = list(scens.keys())
    if len(scenNames) < 2: return
    baseName = args.baseline or scenNames[0]
    for otherName in scenNames:
        if (otherName == baseName):
            continue
        blDict = {"name": baseName, **scens[baseName]}
        altDict = {"name": otherName, **scens[otherName]}
        print(f"\n[compare] {baseName} vs {otherName} ...")
        r = interpret_comparison(
            blDict, altDict, backend=backendObj, simulator_name=args.simulator,
            prompt_name=args.compare_prompt, temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
        cmpPath = outPath / f"compare__{_slug(baseName)}__vs__{_slug(otherName)}.json"
        r.save(cmpPath)
        latency = r.llm.latency_s
        chars = r.llm.completion_chars
        print('  -> {}  ({:.1f}s, {} chars)'.format(cmpPath.name, latency, chars))
        print("  text:", r.text.replace("\n", " ")[: 200] + "...")

def _cmd_list_prompts(args):
    # TODO: no pagination, dumps every prompt at once
    for prompt_name in list_prompts():
        print(prompt_name)


def _emit(result , args):
    info = result.llm.extra or dict()
    print("\n"+"=" * 72)
    print(f"simulator : {result.simulator_name}")
    print(f"prompt    : {result.prompt_name}")
    print(f"model     : {result.model}  ({result.backend})")
    n_reason = info.get("reasoning_tokens")
    n_comp = info.get('completion_tokens')
    bits = (', {} tok'.format(n_comp)
          if n_comp is not None else "")
    more = ""
    if n_reason:
        more = f" incl. {n_reason} reasoning"
    else:
        more = ""
    print(f"latency   : {result.llm.latency_s:.1f}s"
          f"   (prompt {result.llm.prompt_chars} ch,"
          f" response {result.llm.completion_chars} ch"
          + bits
          + more
          + ")")
    if info.get("finish_reason")=="length" and not result.text:
        reason_txt = info.get("reasoning_content") or ""
        print(
            'WARNING: model hit max_tokens WHILE STILL THINKING and never '
            'produced visible content. Retry with a larger --max-tokens, '
            "or switch to a non-reasoning model (e.g. qwen2.5:3b).\n"
            f"First 300 chars of its internal reasoning:\n  "
            f"{reason_txt[:300].replace(chr(10), ' ')}"
        )
    print("-" * 72)
    print(result.text or "(empty)")
    print("=" * 72)
    if args.save:
        stuff = result.save(args.save)
        # f-string chokes if save() hands back a Path
        print(f"\nFull result saved -> {stuff}")

def _slug(s):
    import re
    txt = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    out = txt or "x"
    return out

def _add_common(p):
    p.add_argument("--input", type=Path, required=True,
                   help="scenarios.json produced by the what-if panel.")
    p.add_argument("--simulator", required=True,
                   help="Human-readable simulator name (shown to the LLM).")
    # backend flag is shared by both the single and bulk commands
    p.add_argument(
        "--backend", default="openai", choices=["openai", "ollama"],
        help="Which local runner to talk to. 'openai' = any OpenAI-"
             "compatible /v1 server (LM Studio, vLLM, llama-server, ...). "
             "'ollama' = native Ollama API on :11434.",
    )
    p.add_argument(
        "--model", default="qwen/qwen3.5-9b",
        help="Model id as the server exposes it (openai) or the "
             "Ollama tag (ollama). Default matches our current LM "
             "Studio runner.",
    )
    p.add_argument(
        "--base-url", default="http://127.0.0.1:1234/v1",
        help="OpenAI: full /v1 base URL. Ollama: host:port root.",
    )
    p.add_argument("--temperature", type=float, default=0.3)
    p.add_argument(
        "--max-tokens", type=int, default=4096,
        help="Hard cap on completion tokens. Reasoning models (Qwen 3.x, "
             "o1-style) consume a lot of this on silent `thinking` tokens "
             "before producing any visible content; the default is sized "
             "to leave headroom for both.",
    )
    # where the full result json goes, if the user wants it
    p.add_argument("--save", type=Path, default=None,
                   help="Where to save the full result JSON (optional).")


def _parser():
    ap = argparse.ArgumentParser(prog="insights", description=__doc__)
    subs = ap.add_subparsers(dest="cmd", required=True)

    singleCmd = subs.add_parser("single", help="Interpret one scenario.")
    _add_common(singleCmd)
    singleCmd.add_argument("--scenario", required=True)
    singleCmd.add_argument("--prompt", default="scenario_interpret_v1")
    singleCmd.set_defaults(func=_cmd_single)

    cmp_cmd = subs.add_parser("compare", help="Interpret baseline vs alternative.")
    _add_common(cmp_cmd)
    cmp_cmd.add_argument("--baseline", required=True)
    cmp_cmd.add_argument("--alt", required=True)
    cmp_cmd.add_argument("--prompt", default="scenario_compare_v1")
    cmp_cmd.set_defaults(func=_cmd_compare)

    bulkCmd = subs.add_parser("bulk",
                       help="Interpret every scenario and every pair.")
    _add_common(bulkCmd)
    bulkCmd.add_argument("--out", type=Path, required=True,
                   help="Directory to write per-call result JSON files.")
    # baseline resolved later, depends on file order
    bulkCmd.add_argument("--baseline", default=None,
                   help="Scenario name to use as baseline for pairwise "
                        "compares. Defaults to the first in the file.")
    bulkCmd.add_argument("--single-prompt", default="scenario_interpret_v1")
    bulkCmd.add_argument("--compare-prompt", default="scenario_compare_v1")
    bulkCmd.set_defaults(func=_cmd_bulk)

    lst_cmd = subs.add_parser("list-prompts", help="List available prompts.")
    lst_cmd.set_defaults(func=_cmd_list_prompts)
    return ap


def main(argv=None):
    args = _parser().parse_args(argv)
    # unknown subcommand names fall through argparse silently
    args.func(args)


if __name__ == "__main__":
    main()
