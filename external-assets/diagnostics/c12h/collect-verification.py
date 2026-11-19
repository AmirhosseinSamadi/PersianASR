import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from persianasr.config import AppConfig
from persianasr.meeting import AnalysisContent, AnalysisInput, verify
from persianasr.meeting_local import LocalLLMConfig

P = Path('external-assets/diagnostics/c12h')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def minimum(samples):
    return min((s['system']['available'] for s in samples), default=None)


prior = read(P / 'preservation-manifest.json')
changed = [x['file'] for x in prior if not Path(x['file']).exists() or sha(x['file']) != x['sha256']]
frozen = read(P / 'final-source/manifest.json')
frozen_changes = [x['file'] for x in frozen if sha(x['file']) != x['sha256']]
rows = read(P / 'human-review-package/comparison.json')
phases, extraction_F, counts = [], {}, {}
for folder in ('baseline-g-runtime', 'candidate-final'):
    runs = [read(P / folder / (x['case'] + '.json')) for x in rows]
    counts[folder] = {
        'pipeline_runs': len(runs),
        'native_loads': sum(len(x['native_observations']) for x in runs),
        'synthesis_and_audit_calls': sum(len(x['metrics']['synthesis']['calls']) for x in runs),
        'failed_native_calls': [],
    }
    for run in runs:
        assert not run['replayed_extraction']
        verify(AnalysisContent.model_validate_json(json.dumps(run['content'])),
               AnalysisInput.model_validate_json(json.dumps(run['source'])))
        maps = [m['memory'] for server in run['native_observations'] for m in server['maps']]
        assert maps and all(m['gguf_mapped_virtual_bytes'] == 0 and
                            m['gguf_resident_bytes'] == 0 and m['unqueried_pages'] == 0 for m in maps)
        assert all(server['placement'] == [['37', '37']] for server in run['native_observations'])
        events = run['events']
        calls = [c for server in run['native_observations'] for c in server['calls']]
        windows = {k: [c[k] for c in calls] for k in
                   ('estimated_prompt_window', 'estimated_generation_window')}
        init = []
        for index, event in enumerate(events):
            if event['stage'] == 'native_launch':
                end = next(x['time'] for x in events[index + 1:] if x['stage'] == 'model_ready')
                init.extend(s for s in run['samples'] if event['time'] <= s['time'] <= end)
        phase = {
            'run': folder, 'case': run['case'],
            'before_load_bytes': run['memory_before']['available'],
            'initialization_sampled_min_bytes': minimum(init),
            'ready_checkpoints_available_bytes': [e['system']['available'] for e in events
                                                 if e['stage'] == 'ready_checkpoint'],
            'before_call_available_bytes': [c['system_before']['available'] for c in calls],
            'acceptance_before_cleanup_available_bytes': [e['system']['available'] for e in events
                                                          if e['stage'] == 'acceptance_before_cleanup'],
            'after_cleanup_bytes': run['memory_after']['available'],
            'whole_pipeline_min_bytes': min(run['system_memory']['available_min'],
                                            run['metrics']['minimum_system_available_bytes']),
            'peak_child_working_set_bytes': max(run['system_memory']['working_set_peak'],
                                                run['metrics']['peak_ram_bytes']),
            'peak_child_private_bytes': max(run['system_memory']['private_peak'],
                                            run['metrics']['peak_private_bytes']),
        }
        for key, ranges in windows.items():
            phase[key + '_sampled_min_bytes'] = minimum(
                [s for s in run['samples'] if any(a <= s['time'] <= b for a, b in ranges)])
        phases.append(phase)
        for call in run['metrics']['synthesis']['calls']:
            if call['status'] != 'completed':
                counts[folder]['failed_native_calls'].append({
                    'case': run['case'], 'stage': call['stage'], 'error': call.get('error'),
                    'raw_preserved': call.get('raw') is not None,
                })
        if folder == 'candidate-final' and next(x for x in rows if x['case'] == run['case'])['suite'] == 'original':
            old = read(Path('external-assets/diagnostics/c12f/final-v2') / (run['case'] + '.json'))
            extraction_F[run['case']] = {k: run['content'][k] == old['content'][k]
                                        for k in ('findings', 'decisions', 'action_items')}
            assert run['source'] == old['source']
        assert all(not c['completion'].get('truncated', False) for c in calls if c['status'] == 'completed')

write(P / 'memory-checkpoints.json', {
    'method': '100 ms timeline and 200 ms runtime sampler; prompt/generation windows estimated from native timings; sampled peaks are not allocator peaks. Exact ready/pre-call/pre-cleanup checkpoints retained.',
    'phases': phases,
})
proof = {
    'observed_utc': datetime.now(timezone.utc).isoformat(),
    'preserved_files_examined': len(prior),
    'changed_preserved_files': changed,
    'expected_intentional_change_only': [str(Path(x)).replace('\\', '/') for x in changed] == ['src/persianasr/meeting_synthesis.py'],
    'final_source_hash_mismatches': frozen_changes,
    'original_F_source_and_extraction_comparison': extraction_F,
    'full_analysis_content_schema_and_evidence_validation_passed': 38,
    'runtime_counts': counts,
    'all_observed_model_mappings_zero_and_placement_37_of_37': True,
    'production_generation_enabled_default': AppConfig().meeting_generation_enabled,
    'synthesis_enabled_default': LocalLLMConfig.model_fields['synthesis'].default,
    'minimum_ram_requirement_bytes': 2147483648,
    'human_review': 'pending',
}
log_checks = []
for folder in ('baseline-g-runtime', 'candidate-final', 'studio-native'):
    logs = list((P / folder / 'native').glob('*.log')) if folder != 'studio-native' else list((P / folder).glob('*.log'))
    for path in logs:
        text = path.read_text(encoding='utf-8', errors='replace')
        patterns = {
            'context_4096': r'llama_context: n_ctx\s+= 4096',
            'one_sequence': r'llama_context: n_seq_max\s+= 1',
            'batch_128': r'llama_context: n_batch\s+= 128',
            'microbatch_64': r'llama_context: n_ubatch\s+= 64',
            'kv_gpu_576_mib': r'CUDA0 KV buffer size =\s+576.00 MiB',
            'offload_37_of_37': r'offloaded 37/37 layers to GPU',
            'cache_disabled': r'prompt cache is disabled',
        }
        checks = {k: bool(re.search(pattern, text)) for k, pattern in patterns.items()}
        assert all(checks.values()), (str(path), checks)
        log_checks.append({'file': str(path), **checks})
proof['native_log_settings_verified'] = log_checks
form = read(P / 'human-review-package/reviewer-responses.blank.json')
assert len(form['cases']) == 19 and all(c['human_review_status'] == 'pending' and all(v is None for v in c['judgments'].values()) for c in form['cases'])
proof['blank_independent_review_fields'] = sum(len(c['judgments']) for c in form['cases'])
write(P / 'verification.json', proof)
print(json.dumps({k: v for k, v in proof.items() if k != 'native_log_settings_verified'}, indent=2))
print('native_logs_passed', len(log_checks))
print('candidate_phase_minima', {k: min(x[k] for x in phases if x['run'] == 'candidate-final' and x[k] is not None)
                               for k in ('before_load_bytes', 'initialization_sampled_min_bytes',
                                         'estimated_prompt_window_sampled_min_bytes',
                                         'estimated_generation_window_sampled_min_bytes', 'after_cleanup_bytes')})
