import hashlib
import json
from pathlib import Path

P = Path('external-assets/diagnostics/c12h')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


rows = read(P / 'human-review-package/comparison.json')
proof = read(P / 'verification.json')
phases = read(P / 'memory-checkpoints.json')['phases']
roots = read(P / 'fallback-root-causes.json')


def table(suite):
    lines = ['| Case | Baseline → candidate | Seconds, baseline → candidate | Minimum RAM GiB, baseline → candidate | Source regions retained |',
             '|---|---|---:|---:|---:|']
    for r in rows:
        if r['suite'] != suite:
            continue
        name = lambda s: 'draft' if s == 'draft' else 'fallback'
        lines.append(f"| `{r['case']}` | {name(r['baseline_status'])} → {name(r['candidate_status'])} | "
                     f"{r['seconds_before']:.3f} → {r['seconds_after']:.3f} | "
                     f"{r['resources']['before']['minimum_available_ram_bytes'] / 1024**3:.3f} → "
                     f"{r['resources']['after']['minimum_available_ram_bytes'] / 1024**3:.3f} | "
                     f"{r['covered_source_regions']}/{r['source_regions']} |")
    return '\n'.join(lines)


resource_lines = ['| Measurement across 19 cases | Baseline | Candidate |', '|---|---:|---:|']
aggregates = {}
for label, folder in [('before', 'baseline-g-runtime'), ('after', 'candidate-final')]:
    pp = [r for r in phases if r['run'] == folder]
    aggregates[label] = {
        'minimum_available_ram_bytes': min(r['whole_pipeline_min_bytes'] for r in pp),
        'peak_child_working_set_bytes': max(r['peak_child_working_set_bytes'] for r in pp),
        'peak_child_private_bytes': max(r['peak_child_private_bytes'] for r in pp),
        'peak_gpu_mib': max(r['resources'][label]['peak_gpu_mib'] for r in rows),
        'total_pipeline_seconds': sum(r['seconds_before' if label == 'before' else 'seconds_after'] for r in rows),
    }
for title, field in [('Minimum available physical RAM', 'minimum_available_ram_bytes'),
                     ('Peak child working set', 'peak_child_working_set_bytes'),
                     ('Peak child private bytes (commit, not resident RAM)', 'peak_child_private_bytes')]:
    values = [aggregates[x][field] for x in ('before', 'after')]
    resource_lines.append('| ' + title + ' | ' + ' | '.join(f'{v:,} bytes ({v / 1024**3:.3f} GiB)' for v in values) + ' |')
resource_lines.append('| Peak whole-device VRAM | 3063 MiB | 3063 MiB |')

pp = [r for r in phases if r['run'] == 'candidate-final']
checkpoints = {
    'before_loading': min(r['before_load_bytes'] for r in pp),
    'during_initialization': min(r['initialization_sampled_min_bytes'] for r in pp),
    'model_ready': min(v for r in pp for v in r['ready_checkpoints_available_bytes']),
    'before_native_call': min(v for r in pp for v in r['before_call_available_bytes']),
    'estimated_prompt_evaluation': min(r['estimated_prompt_window_sampled_min_bytes'] for r in pp),
    'estimated_token_generation': min(r['estimated_generation_window_sampled_min_bytes'] for r in pp),
    'acceptance_before_cleanup': min(v for r in pp for v in r['acceptance_before_cleanup_available_bytes']),
    'after_cleanup': min(r['after_cleanup_bytes'] for r in pp),
}
checkpoint_lines = ['| Candidate checkpoint/phase, minimum over all cases | Available bytes | GiB |', '|---|---:|---:|']
for label, value in checkpoints.items():
    checkpoint_lines.append(f'| {label.replace("_", " ")} | {value:,} | {value / 1024**3:.3f} |')

report = Path('docs/C1_2H_QUALITY_GATE_RECOVERY.md')
text = report.read_text(encoding='utf-8')
substitutions = {
    '__LEGACY_ERRORS__': '\n\n'.join(f"### `{r['case']}`\n\n```json\n{json.dumps(r['legacy_exact_rejections'], ensure_ascii=False, indent=2)}\n```" for r in roots),
    '__ORIGINAL_TABLE__': table('original'),
    '__HELDOUT_TABLE__': table('heldout'),
    '__RESOURCE_TABLE__': '\n'.join(resource_lines),
    '__CHECKPOINT_TABLE__': '\n'.join(checkpoint_lines),
}
for key, value in substitutions.items():
    text = text.replace(key, value)
assert '__ORIGINAL_TABLE__' not in text
report.write_text(text, encoding='utf-8')

historical = []
for r in rows:
    if r['suite'] != 'original':
        continue
    case = r['case']
    path = Path('external-assets/diagnostics/c12f/final-v2') / (case + '.json')
    original = read(path)
    inputs = read(P / 'baseline/inputs' / (case + '.json'))
    historical.append({
        'case': case, 'original_F_file': str(path),
        'original_F_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'original_F_source': original['source'],
        'original_F_returned_content': original['content'],
        'original_F_synthesis_diagnostics_with_raw_candidates': original['metrics']['synthesis'],
        'reference_annotations_not_independent_human_gold': {k: inputs.get(k) for k in
                                                           ('reference_decisions', 'reference_actions', 'reference_summary')},
        'agent_edited_report_used_as_reference': False,
    })
write(P / 'human-review-package/original-F-raw-cases.json', historical)
old_md = ['# شش رد اصلی F — متن خام پیش از بازگشت', '',
          'این خروجی‌ها تاریخی‌اند؛ دو ستون صفحهٔ اصلی، اجرای تازه با تنظیم G را مقایسه می‌کنند.',
          'متن کامل منبع و نگاشت شاهدهای همین اجرای تاریخی در original-F-raw-cases.json است.',
          'هیچ داوری مستقل انسانی انجام نشده است. خطای کنترل‌گر و خطای مدل را جدا بررسی کنید.', '']
for r in roots:
    old_md.extend([f"## {r['case']}", '', 'تشخیص دقیق اصلی:', '',
                   '```json', json.dumps(r['legacy_exact_rejections'], ensure_ascii=False, indent=2), '```', ''])
    for index, attempt in enumerate(r['attempts'], 1):
        old_md.extend([f'### تلاش {index}', '', '```json', json.dumps(attempt['raw_candidate'], ensure_ascii=False, indent=2), '```', ''])
(P / 'human-review-package/original-F-rejections.fa.md').write_text('\n'.join(old_md), encoding='utf-8')

status = {
    'phase': 'C1.2H', 'date': '2026-11-14',
    'status': 'investigation_complete_partial_quality_recovery_not_accepted_for_production',
    'production_generation_enabled': False, 'production_defaults_changed': False,
    'following_phase_started': False, 'quality_acceptance_passed': False,
    'independent_human_review': 'pending',
    'model': {'id': 'Qwen/Qwen3-4B-GGUF', 'revision': 'bc640142c66e1fdd12af0bd68f40445458f3869b',
              'quantization': 'Q4_K_M', 'sha256': '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5'},
    'runtime': {'version': 'b12244', 'commit': 'd5bbcd1f31dba754f716a26c3a4784502a6b9ede',
                'server_sha256': 'dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6',
                'diagnostic_configuration': read(P / 'candidate-final/provider.json'),
                'actual_native_settings_verified_in_log_count': len(proof['native_log_settings_verified']),
                'actual_gpu_layers_offloaded': '37/37', 'actual_context_tokens': 4096,
                'actual_parallel_slots': 1, 'actual_gpu_kv_mib': 576,
                'actual_host_prompt_cache': 'disabled', 'gguf_mapped_and_resident_bytes': 0,
                'cpu_fallback_observed': False, 'ASR_LLM_exclusion_unchanged': True,
                'native_runs': proof['runtime_counts'], 'final_cleanup': read(P / 'final-instance-check.json')},
    'evaluation': {},
    'recovered_original_cases': ['short', 'ambiguous', 'multi_topic'],
    'regressed_original_cases': ['revised'],
    'remaining_original_fallbacks': ['revised', 'asr_errors', 'long', 'real_asr'],
    'remaining_heldout_fallbacks': ['history_shift', 'source_instruction', 'duration_conflict'],
    'original_six_fallback_root_causes': [{k: v for k, v in r.items() if k not in ('source', 'attempts')} for r in roots],
    'factual_integrity': {
        'matched_cases_with_identical_decisions_actions_findings': sum(all(r['preservation'].values()) for r in rows),
        'original_F_extraction_identical_cases': len(proof['original_F_source_and_extraction_comparison']),
        'source_regions_retained': sum(r['covered_source_regions'] for r in rows),
        'source_regions_total': sum(r['source_regions'] for r in rows),
        'long_source_regions_retained': 242, 'long_source_regions_total': 242,
        'real_ASR_source_regions_retained': 24,
        'candidate_structural_and_evidence_reference_passes': 19,
        'original_reference_decisions_preserved': {'matched': 6, 'total': 6, 'basis': 'exact extraction equality to F reference-tested output'},
        'original_reference_actions_preserved': {'matched': 4, 'total': 4, 'basis': 'exact extraction equality to F reference-tested output'},
        'semantic_topic_coverage': None, 'unsupported_claim_count': None,
        'incorrect_owner_count': None, 'incorrect_deadline_count': None,
        'independent_Persian_writing_score': None,
        'machine_draft_is_not_human_approval': True,
        'accepted_exact_source_substring_claims': 17, 'accepted_summary_claims': 27,
        'agent_diagnostic_style_issues_not_human_judgments': {
            'multi_topic': 'first-person source quote remains',
            'temporary_plan': 'awkward Persian word order',
            'ambiguous': 'unnecessary unsupported stylistic qualification: به طور مطلوبی'},
        'historical_reports_and_original_transcripts_preserved': True,
        'decision_action_extraction_behavior_changed': False,
    },
    'resources': {
        'memory_acceptance_scope': 'all 19 candidate diagnostic cases in measured Windows session; conditional, not production acceptance',
        'minimum_required_available_bytes': 2147483648, 'minimum_threshold_changed': False,
        'all_candidate_case_memory_gates_passed': all(r['resources']['after']['ram_gate_passed'] for r in rows),
        'baseline_aggregate': aggregates['before'], 'candidate_aggregate': aggregates['after'],
        'candidate_checkpoint_min_available_bytes': checkpoints,
        'sampling_limitations': '100 ms target system timeline, 200 ms runtime sampler; prompt/decode windows estimated from native timings; no guarantee about shorter unsampled spikes',
        'memory_change_attribution': 'same G configuration and similar native peaks; Windows background load drift prevents claiming synthesis memory savings',
        'studio_resources': read(next((P / 'studio-native').glob('*resources.json')))['metrics'],
    },
    'tests': {
        'python_ordinary': {'passed': 665, 'deselected': 11, 'seconds': 54.54},
        'javascript': {'passed': 126, 'failed': 0, 'seconds': 1.0204048},
        'native_CPU_runtime_no_download': {'passed': 7, 'deselected': 669, 'seconds': 22.50},
        'ruff': 'passed: src scripts tests',
        'optional_real_model_GPU_media_tests_not_run': 4,
        'native_quality_pipeline_runs': 38, 'baseline_candidate_native_loads': 52,
        'source_fixture_regression_cases_unchanged_and_passing': 16,
        'new_ASR_accuracy_test_run': False,
    },
    'studio_acceptance': read(P / 'studio-acceptance.json'),
    'human_review_package': {
        'directory': str(P / 'human-review-package'), 'cases': 19, 'blank_judgment_fields': 171,
        'nonblank_judgments': 0, 'reviewed_cases': 0,
        'guide': 'docs/C1_2H_REVIEW_GUIDE.fa.md', 'comparison': 'docs/C1_2H_BEFORE_AFTER.fa.md',
        'original_F_raw_outputs_included_separately': True,
        'agent_edited_report_used_as_reference': False, 'previous_human_records_changed': False,
        'browser_layout_and_blank_fields_checked': True,
    },
    'preservation': {k: proof[k] for k in ('preserved_files_examined', 'changed_preserved_files',
                                         'expected_intentional_change_only', 'final_source_hash_mismatches')},
    'changes': [
        'Persian synthesis prompt, source salience ordering and contiguous continuation grouping',
        'numeric parsing, discrete alternatives and material-limit preservation',
        'narrow person/doer validation; added uncertainty, causality and deadline guards',
        'strict claim JSON shape; exact topic normalization; full source coverage without disjoint-ID restriction',
        'source-paired conservative audit and precise repair diagnostics; no audit bypass',
        'fallback prioritization with explicit non-success status; raw candidates and per-claim diagnostics preserved',
        'frozen heldout fixtures, regression coverage and diagnostic/reviewer tooling',
    ],
    'blockers': [
        'Independent Persian factual and writing review remains pending',
        'Four original and three heldout native syntheses still fall back, including revised-decision regression',
        'Historical replacement, non-approval and contradiction audits show apparent false negatives; valid model rejections also remain',
        'Real-ASR output limit and omitted material coverage; long case missing discussion/causal errors',
        'Accepted output remains quotation-heavy with known Persian/style issues; unsupported semantic claim count unmeasured',
        'Memory feasibility remains conditional on isolated G configuration and shared Windows load; production defaults unchanged',
    ],
    'recommendation': 'Keep production disabled. Independently review the frozen packet. Separately scope history/uncertainty/contradiction audit calibration and concise evidence-grounded real-ASR synthesis, requiring recovery of revised/long/real workloads before any enablement proposal. Stop after H.',
    'new_model_downloads': 0, 'dependency_installations': 0, 'external_LLM_API_calls': 0,
    'per_case_comparison': rows,
}
for suite in ('original', 'heldout'):
    rr = [r for r in rows if r['suite'] == suite]
    status['evaluation'][suite] = {
        'case_count': len(rr), 'independently_human_approved': 0,
        'baseline': {'accepted_model_drafts': sum(r['baseline_status'] == 'draft' for r in rr),
                     'conservative_fallbacks': sum(r['baseline_status'] != 'draft' for r in rr)},
        'candidate': {'accepted_model_drafts': sum(r['candidate_status'] == 'draft' for r in rr),
                      'conservative_fallbacks': sum(r['candidate_status'] != 'draft' for r in rr)},
        'fallback_counted_as_LLM_success': False,
        'heldout_provenance': 'agent-authored, frozen before tuning; not independent human reference' if suite == 'heldout' else None,
    }
write('docs/C1_2H_STATUS.json', status)
print('Created H report, status and historical F review supplements.')
