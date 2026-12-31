"""Isolated W3.9 benchmark. Never writes a Studio report or changes the local profile."""

import argparse
import csv
import ipaddress
import json
import os
import subprocess
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch

from qualify_w3_5 import ROOT, digest, gpu, host_memory, owned_processes, runtime_settings, write

from persianasr import meeting_local
from persianasr.evaluation.inputs import strict_json
from persianasr.meeting_local import OwnedLlamaServer
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, available_ram

OUTPUT = ROOT / "outputs/w3_9-2026-12-06"
BASELINE = ROOT / "docs/product/W3_9_BASELINE_FREEZE.json"
MODEL = "Qwen3.5-4B-Q4_K_M.gguf"
REVISION = "720bb031aae5488eae5d6a78768e6d826662b2ae"
SHA = "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
MAX_GPU = 3584


def read(path):
    return strict_json(path.read_text(encoding="utf-8-sig"))


def gpu_mib():
    return int(gpu().splitlines()[0].split(",")[3].strip())


class OfflineLlamaServer(OwnedLlamaServer):
    def __enter__(self):
        class OfflineProcessAPI:
            def __getattr__(self, name):
                return getattr(subprocess, name)

            def Popen(self, command, *args, **kwargs):
                return subprocess.Popen([*command, "--offline"], *args, **kwargs)

        with patch.object(meeting_local, "subprocess", OfflineProcessAPI()):
            return super().__enter__()


class ResourceGate:
    def __init__(self):
        self.cancel = Event()
        self.violation = None
        self.samples = []

    def watch(self):
        self.process = subprocess.Popen(
            [
                "nvidia-smi",
                "-i",
                "0",
                "--query-gpu=memory.used",
                "--format=csv,noheader,nounits",
                "--loop-ms=200",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.thread = Thread(target=self.sample, daemon=True)
        self.thread.start()

    def sample(self):
        for line in self.process.stdout:
            if not line.strip().isdigit():
                continue
            gpu_used, ram = int(line), available_ram()
            self.samples.append((round(monotonic(), 3), gpu_used, ram))
            if gpu_used > MAX_GPU or ram is None or ram < MIN_AVAILABLE_RAM:
                self.violation = {"gpu_mib": gpu_used, "available_bytes": ram}
                self.cancel.set()
                return

    def check(self):
        if self.violation:
            raise RuntimeError(f"Resource safety limit breached: {self.violation}")
        if self.process.poll() is not None or not self.samples:
            raise RuntimeError("Live GPU/RAM monitor unavailable")
        ram = available_ram()
        if ram is None or ram < MIN_AVAILABLE_RAM:
            self.cancel.set()
            raise RuntimeError("Available physical RAM is below the admission limit")

    def close(self, path):
        self.process.terminate()
        self.process.wait(timeout=5)
        self.thread.join(timeout=3)
        self.process.stdout.close()
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("monotonic_seconds", "gpu_mib", "system_available_bytes"))
            writer.writerows(self.samples)


def configure():
    frozen = read(BASELINE)
    if "frozen_inputs" in frozen:
        pins = frozen["frozen_inputs"]
    else:
        pins = next(
            (
                v
                for v in frozen.values()
                if isinstance(v, dict) and "configs/meeting-demo-profile.json" in v
            ),
            {},
        )
    if not pins:
        raise RuntimeError("No frozen baseline input pins located")
    for path, expected in pins.items():
        if digest(ROOT / path) != expected:
            raise RuntimeError(f"Baseline pin changed: {path}")
    baseline, artifacts = runtime_settings()
    model_path = OUTPUT / "acquisition" / MODEL
    acquisition = read(OUTPUT / "acquisition/manifest.json")
    if model_path.stat().st_size <= 0 or digest(model_path) != SHA:
        raise RuntimeError("Approved GGUF fingerprint mismatch")
    if SHA not in json.dumps(acquisition) or REVISION not in json.dumps(acquisition):
        raise RuntimeError("Approved acquisition pins absent from manifest")

    # Read only the GGUF metadata so the candidate's actual native layer count is used.
    import struct

    def values(stream):
        def unpack(fmt):
            return struct.unpack("<" + fmt, stream.read(struct.calcsize("<" + fmt)))[0]

        def value(kind, keep=False):
            formats = {
                0: "B",
                1: "b",
                2: "H",
                3: "h",
                4: "I",
                5: "i",
                6: "f",
                7: "?",
                10: "Q",
                11: "q",
                12: "d",
            }
            if kind in formats:
                return unpack(formats[kind])
            if kind == 8:
                size = unpack("Q")
                if keep:
                    return stream.read(size).decode("utf-8")
                stream.seek(size, 1)
                return None
            if kind == 9:
                element, count = unpack("I"), unpack("Q")
                if element in formats:
                    stream.seek(count * struct.calcsize("<" + formats[element]), 1)
                else:
                    for _ in range(count):
                        value(element)
                return None
            raise ValueError(f"Unsupported GGUF metadata type {kind}")

        if stream.read(4) != b"GGUF" or unpack("I") != 3:
            raise ValueError("Unexpected GGUF header")
        unpack("Q")
        result = {}
        for _ in range(unpack("Q")):
            key = value(8, keep=True)
            kind = unpack("I")
            capture = key in {"general.architecture", "tokenizer.chat_template"} or key.endswith(
                ".block_count"
            )
            data = value(kind, keep=capture)
            if capture:
                result[key] = data
        return result

    with model_path.open("rb") as stream:
        header = values(stream)
    architecture = header["general.architecture"]
    template = header.pop("tokenizer.chat_template")
    import hashlib

    header["embedded_template_sha256"] = hashlib.sha256(template.encode()).hexdigest()
    layers = header[architecture + ".block_count"] + 1
    candidate = baseline.model_copy(
        update={
            "model_file": model_path.resolve(),
            "model_sha256": SHA,
            "model_id": f"unsloth/Qwen3.5-4B-GGUF@{REVISION}:Q4_K_M",
            "gpu_layers": layers,
        }
    )
    return {"M0": baseline, "M1": candidate}, artifacts, header


def native_request(server, gate, prompt, grammar):
    gate.check()
    started = monotonic()
    response = server.request(
        "/completion",
        {
            "prompt": prompt,
            "n_predict": server.config.output_tokens,
            "temperature": server.config.temperature,
            "seed": server.config.seed,
            "grammar": grammar,
            "stream": False,
            "cache_prompt": False,
        },
    )
    latency_ms = (monotonic() - started) * 1000
    gate.check()
    return response, latency_ms


def sockets(pid):
    listing = subprocess.check_output(
        ["netstat", "-ano", "-p", "tcp"],
        text=True,
        timeout=15,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    result = []
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) != 5 or fields[0] != "TCP" or fields[-1] != str(pid):
            continue
        local, peer, state = fields[1:4]
        for address in (local, peer):
            host = address.rsplit(":", 1)[0].strip("[]")
            ip = ipaddress.ip_address(host)
            if not ip.is_loopback and not (address == "0.0.0.0:0" and address == peer):
                raise RuntimeError(f"Candidate runtime has non-loopback TCP endpoint: {address}")
        result.append({"local": local, "peer": peer, "state": state})
    return result


def run_owned(config, destination, job):
    destination.mkdir(parents=True, exist_ok=False)
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[key] = "1"
    record = {
        "model": config.model_id,
        "context_tokens": config.context_tokens,
        "requested_device": config.gpu_device,
        "requested_gpu_layers": config.gpu_layers,
        "pre": {"gpu": gpu(), **host_memory(), "llama_servers": owned_processes()},
        "result": "blocked",
    }
    if record["pre"]["llama_servers"] or gpu_mib() > 512:
        record["error"] = "Pre-existing llama-server or busy GPU"
        write(destination / "result.json", record)
        return record
    gate = ResourceGate()
    gate.watch()
    record["native_offline_flag"] = "--offline"
    owned = OfflineLlamaServer(
        config.model_copy(update={"diagnostic_directory": destination}), gate.cancel
    )
    try:
        for _ in range(50):
            if gate.samples:
                break
            sleep(0.1)
        gate.check()
        with owned as server:
            record["pid"] = server.process.pid
            record["placement"] = server.placement
            record["live_gpu_mib"] = gpu_mib()
            record["sockets_before_inference"] = sockets(server.process.pid)
            if not record["sockets_before_inference"]:
                raise RuntimeError("The native server loopback listener was not observed")
            if record["live_gpu_mib"] > MAX_GPU:
                raise RuntimeError("Live GPU usage exceeds admission threshold")
            job(server, gate, destination, record)
            record["sockets_after_inference"] = sockets(server.process.pid)
            gate.check()
        record["result"] = "passed"
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        gate.close(destination / "live-samples.csv")
        initial = int(record["pre"]["gpu"].splitlines()[0].split(",")[3].strip())
        for _ in range(25):
            if not owned_processes() and gpu_mib() <= initial + 32:
                break
            sleep(0.2)
        record["post"] = {"gpu": gpu(), **host_memory(), "llama_servers": owned_processes()}
        record["released"] = not record["post"]["llama_servers"] and gpu_mib() <= initial + 32
        record["exit_code"] = owned.process.poll() if owned.process else None
        record["resources_native_sampler"] = getattr(owned, "resource_metrics", None)
        record["resources"] = {
            "peak_gpu_mib": max((row[1] for row in gate.samples), default=None),
            "minimum_system_available_bytes": min(
                (row[2] for row in gate.samples if row[2] is not None), default=None
            ),
            "samples": len(gate.samples),
            "active_violation": gate.violation,
        }
        native = record["resources_native_sampler"]
        record["resource_limits_pass"] = bool(
            native
            and native["peak_gpu_mib"] is not None
            and native["minimum_system_available_bytes"] is not None
            and gate.samples
            and record["resources"]["peak_gpu_mib"] <= MAX_GPU
            and record["resources"]["minimum_system_available_bytes"] >= MIN_AVAILABLE_RAM
            and native["peak_gpu_mib"] <= MAX_GPU
            and native["minimum_system_available_bytes"] >= MIN_AVAILABLE_RAM
            and not gate.violation
        )
        if not record["released"] or not record["resource_limits_pass"]:
            record["result"] = "blocked"
        write(destination / "result.json", record)
    return record


def preflight(server, gate, destination, record):
    import w3_7_experimental as c1

    system = c1.PROMPT + "\n" + c1.TASK["action"]
    sample = "من برگهٔ آزمون را تا دوشنبه آماده می‌کنم."
    payload = {"pass": "action", "context": [[1, 1, sample]], "targets": [[1, ["action"]]]}
    server.system_prompt = system
    rendered = server.prompt(payload)
    enabled = server.request(
        "/apply-template",
        {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "chat_template_kwargs": {"enable_thinking": True},
        },
    )["prompt"]
    grammar = c1.grammar("labels", [("none", "uncertain", "action")])
    prompt_tokens = server.token_count(rendered)
    if prompt_tokens + server.config.output_tokens + server.config.safety_tokens > 4096:
        raise RuntimeError("Preflight prompt exceeds frozen context")
    native, latency = native_request(server, gate, rendered, grammar)
    literal = json.dumps({"echo": sample}, ensure_ascii=False, separators=(",", ":"))
    echo_prompt = server.prompt({"unicode_round_trip": sample})
    echo_grammar = "root ::= " + json.dumps(literal, ensure_ascii=False)
    echo, echo_latency = native_request(server, gate, echo_prompt, echo_grammar)
    write(
        destination / "native-responses.json",
        {
            "nonthinking_prompt": rendered,
            "thinking_control_prompt": enabled,
            "echo_prompt": echo_prompt,
            "compact_grammar": grammar,
            "echo_grammar": echo_grammar,
            "compact_prompt_tokens": prompt_tokens,
            "compact_latency_ms": latency,
            "echo_latency_ms": echo_latency,
            "compact_response": native,
            "echo_response": echo,
        },
    )
    value = strict_json(native["content"])
    markers = ("<think>", "</think>")
    checks = {
        "full_cuda_layer_placement": server.placement[-1]
        == (str(server.config.gpu_layers), str(server.config.gpu_layers)),
        "text_only": sample in rendered,
        "embedded_template_differentiates_nonthinking": (
            rendered != enabled
            and rendered.rsplit("<think>", 1)[-1].lstrip().startswith("</think>")
            and enabled.rstrip().endswith("<think>")
        ),
        "no_emitted_reasoning": not any(
            marker in response.get("content", "")
            for marker in markers
            for response in (native, echo)
        )
        and not any(response.get("reasoning_content") for response in (native, echo)),
        "complete_compact_grammar_output": (
            isinstance(value, dict)
            and set(value) == {"labels"}
            and value["labels"] in [["action"], ["none"], ["uncertain"]]
            and all(
                not (r.get("truncated") or r.get("stopped_limit") or r.get("stop_type") == "limit")
                for r in (native, echo)
            )
        ),
        "unicode_grammar_byte_round_trip": echo["content"] == literal,
    }
    record["checks"] = checks
    if not all(checks.values()):
        raise RuntimeError(
            "Native preflight checks failed: "
            + ", ".join(key for key, passed in checks.items() if not passed)
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["preflight", "freeze", "benchmark"])
    args = parser.parse_args()
    if args.phase != "preflight":
        from w3_9_benchmark import benchmark, freeze

        return freeze() if args.phase == "freeze" else benchmark()
    configs, artifacts, header = configure()
    result = run_owned(configs["M1"], OUTPUT / "preflight", preflight)
    write(
        OUTPUT / "preflight" / "identity.json", {"runtime_and_baseline": artifacts, "gguf": header}
    )
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result["result"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
