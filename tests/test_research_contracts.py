"""Regression tests for evidence, review and controller failure modes found in the prompt audit."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BIN = Path(__file__).resolve().parents[1] / 'bin'
sys.path.insert(0, str(BIN))
from _common import atomic_write_json, read_jsonl, sha256_file
import _bench_fixtures as fixtures
import exp_runner
import eval_guard
import knowledge
import orchestrator
import paper_audit
import research_contracts as contracts
import state
import sync_agents
import dashboard_data
import live_events
from live_runtime import run_tracked


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='contract_test_')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for directory in ('bin', 'method', 'src', 'literature', 'experiments', 'paper/figures'):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        (self.root / 'bin/_common.py').write_text('# isolated lab marker', encoding='utf-8')
        for rel in contracts.REVIEW_INPUTS['method']:
            (self.root / rel).write_text('Synthetic input with sufficient content for a controller fixture.', encoding='utf-8')
        atomic_write_json(self.root / 'research_state.json', state.DEFAULT_STATE)

    def test_managed_agent_cannot_advance_or_set_gate_in_process_or_child(self):
        state.update_state(self.root, {'topic': 'toy', 'target_metric': 'score'})
        with state.managed_agent_scope():
            self.assertFalse(orchestrator.advance_stage(self.root)[0])
            for update in ({'stage': 'method'}, {'gate_decision': 'GO'}):
                with self.assertRaises(ValueError):
                    state.update_state(self.root, update)
            state.update_state(self.root, {'notes': 'artifact complete'})
            rc, _, output = run_tracked([sys.executable, str(BIN / 'state.py'), '--root', str(self.root), 'set', 'stage=done'],
                                        self.root, source='harness', agent='fixture', task='ownership')
        self.assertNotEqual(rc, 0, output)
        self.assertEqual(state.load_state(self.root)['stage'], 'intake')

    def test_controller_stops_if_external_stage_changes_during_dispatch(self):
        state.update_state(self.root, {'stage': 'lit_review'})
        def changed(*args, **kwargs):
            doc = state.load_state(self.root)
            doc['stage'] = 'gap_analysis'
            atomic_write_json(self.root / 'research_state.json', doc)
            return 0, ''
        with mock.patch.object(orchestrator, '_dispatch_backend', side_effect=changed):
            self.assertEqual(orchestrator.run_loop(self.root, backend='claude', hitl_mode='checkpoints', max_steps=1), 1)
        self.assertEqual(state.load_state(self.root)['stage'], 'gap_analysis')

    def test_advance_compares_state_version_before_commit(self):
        def concurrent_change(*args, **kwargs):
            state.update_state(self.root, {'notes': 'concurrent edit'})
            return True, []
        with mock.patch.object(orchestrator, 'check_stage_exit_gate', side_effect=concurrent_change):
            ok, stage_name, errors = orchestrator.advance_stage(self.root)
        self.assertFalse(ok)
        self.assertEqual(stage_name, 'intake')
        self.assertIn('State changed', ' '.join(errors))

    def test_review_requires_scores_thresholds_and_resolved_findings(self):
        good = {'scores': {f'D{i}': 4 for i in range(1, 7)}, 'issues': [], 'recommendation': 'GO'}
        self.assertEqual(contracts.assess_review(good), ('GO', []))
        cases = [None, {'scores': {'D1': 5}, 'issues': [], 'recommendation': 'GO'}]
        for change in ({'scores': {f'D{i}': 1 for i in range(1, 7)}},
                       {'scores': {f'D{i}': 3.5 for i in range(1, 7)}},
                       {'scores': {'D1': float('nan')}},
                       {'issues': [{'severity': 'major', 'evidence_span': 'proposal:3 quote', 'fix': 'correct proof'}]},
                       {'issues': [{'severity': 'minor'}]}, {'issues': None}):
            cases.append({**good, **change})
        for case in cases:
            with self.subTest(case=case):
                self.assertEqual(contracts.assess_review(case)[0], 'NO-GO')
        self.assertEqual(contracts.assess_review({'scores': {'D4': 4}, 'issues': [], 'recommendation': 'GO'}, mode='fast')[0], 'GO')
        self.assertEqual(contracts.assess_review(None, mode='fast')[0], 'NO-GO')

    def test_debate_ignores_raw_go_and_binds_review_to_current_inputs(self):
        with mock.patch.object(orchestrator, '_dispatch_backend', return_value=(0, 'D1:1 D2:1\nVERDICT: GO')):
            result = orchestrator.run_debate(self.root, rounds=1, critic_backend='codex')
        self.assertEqual(result['verdict'], 'NO-GO')
        self.assertTrue((self.root / 'method/critic_review.md').read_text(encoding='utf-8').rstrip().endswith('VERDICT: NO-GO'))
        good = json.dumps({'scores': {f'D{i}': 4 for i in range(1, 7)}, 'issues': [], 'recommendation': 'GO'})
        with mock.patch.object(orchestrator, '_dispatch_backend', return_value=(0, good)):
            result = orchestrator.run_debate(self.root, rounds=1, critic_backend='codex')
        self.assertEqual(result['verdict'], 'GO')
        state.update_state(self.root, {'stage': 'critic_gate'})
        self.assertTrue(orchestrator.check_stage_exit_gate(self.root, 'critic_gate')[0])
        (self.root / 'method/proposal.md').write_text('Changed after review', encoding='utf-8')
        self.assertFalse(orchestrator.check_stage_exit_gate(self.root, 'critic_gate')[0])

    def test_fast_gate_does_not_accept_pending_or_bare_go(self):
        for decision in ('pending', 'GO'):
            state.update_state(self.root, {'stage': 'critic_gate', 'gate_decision': decision})
            self.assertFalse(orchestrator.check_stage_exit_gate(self.root, 'critic_gate', audit_mode='fast')[0])

    def test_dispatch_passes_explicit_models_and_read_only_critic_tools(self):
        for backend, model in [('codex', 'fixture-codex-model'), ('claude', 'fixture-claude-model')]:
            with mock.patch.dict('os.environ', {f'CV_LAB_MODEL_{backend.upper()}': model}), mock.patch.object(orchestrator, 'run_tracked', return_value=(0, False, '{}')) as process:
                orchestrator._dispatch_backend(self.root, 'critic_gate', 'review inputs', backend=backend, runner_cmd=None, write_access=False)
                command = process.call_args.args[0]
                self.assertEqual(command[command.index('--model') + 1], model)
                if backend == 'codex':
                    self.assertEqual(command[command.index('-s') + 1], 'read-only')
                else:
                    self.assertEqual(command[command.index('--tools') + 1], 'Read,Glob,Grep')

    def test_mirrored_role_does_not_invent_default_model(self):
        folder = self.root / '.claude/agents'
        folder.mkdir(parents=True)
        (folder / 'critic-gate.md').write_text('---\nname: critic-gate\ndescription: "Review: exact evidence"\n---\n\nRead artifacts.\n', encoding='utf-8')
        sync_agents.sync_roles(self.root)
        mirror = (self.root / '.agents/roles/critic-gate.md').read_text(encoding='utf-8')
        self.assertIn('runtime model unknown', mirror)
        self.assertNotIn('`sonnet`', mirror)
        self.assertTrue(mirror.endswith('Read artifacts.\n'))

    def test_snapshot_recomputes_integrity_and_history_uses_declared_baseline(self):
        state.update_state(self.root, {'gate_decision': 'GO', 'multi_seed_verified': True})
        snapshot = live_events.build_snapshot(self.root)
        self.assertFalse(snapshot['review_integrity']['ok'])
        self.assertFalse(snapshot['verification']['ok'])
        rows = [dict(experiment='baseline', is_baseline=True, run_id='b1', metric_key='val_map', metric_value=40, returncode=0),
                dict(experiment='baseline', is_baseline=True, run_id='b2', metric_key='val_map', metric_value=50, returncode=0),
                dict(experiment='candidate', run_id='c', baseline_run_id='b1', metric_key='val_map', metric_value=45, returncode=0),
                dict(experiment='candidate2', run_id='c2', baseline_run_id='missing', metric_key='val_map', metric_value=46, returncode=0)]
        (self.root / 'experiments/trajectory.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
        annotated = list(dashboard_data.annotated_runs(self.root))
        self.assertEqual(annotated[2]['comparison']['delta'], 5)
        self.assertEqual(annotated[2]['comparison']['pairing'], 'declared')
        self.assertIsNone(annotated[3]['comparison']['delta'])

    def test_fake_source_is_unverified_and_attested_quotes_invalidate_on_edit(self):
        fact = knowledge.add_verified_fact(self.root, claim='A plausible but unsupported technical claim', source='missing/paper.md')
        self.assertEqual(fact['status'], 'unverified')
        with self.assertRaises(ValueError):
            knowledge.add_verified_fact(self.root, claim=fact['claim'], source=fact['source'], status='supported')
        evidence_path = self.root / 'literature/source.txt'
        evidence_path.write_text('Observed score is 42.0 on the synthetic validation set.', encoding='utf-8')
        evidence = {'artifact': 'literature/source.txt', 'sha256': sha256_file(evidence_path), 'locator': 'line 1',
                    'quote': 'Observed score is 42.0', 'reviewer': 'synthetic reviewer'}
        supported = knowledge.add_verified_fact(self.root, claim=fact['claim'], source='literature/source.txt', status='supported', evidence=[evidence])
        self.assertEqual(supported['status'], 'supported')
        evidence_path.write_text('Changed evidence', encoding='utf-8')
        self.assertEqual(knowledge.lookup_knowledge(self.root, 'plausible unsupported')['facts'][0]['status'], 'unverified')
        bad_quote = {**evidence, 'sha256': sha256_file(evidence_path), 'quote': 'not in document'}
        self.assertTrue(contracts.validate_evidence(self.root, bad_quote))

    def test_typed_hypothesis_allowed_but_fake_sources_and_universal_claim_blocked(self):
        fixtures.claims(self.root)
        path = self.root / 'method/proposal.md'
        path.write_text('[SELF-GENERATED] [CLAIM:C1] Changing the toy loss may improve validation score.', encoding='utf-8')
        self.assertTrue(knowledge.check_doc_grounding(path)['passed'])
        for text in ('[SELF-GENERATED] Proposed gain [SOURCE: missing.md]', 'Our algorithm always converges to the global optimum.',
                     'Baseline mAP 99.9 [VERIFIED-RUN: missing]', '[CLAIM:C1] Different statement.'):
            path.write_text(text, encoding='utf-8')
            self.assertFalse(knowledge.check_doc_grounding(path)['passed'], text)

    def test_missing_date_is_not_fresh_and_missing_budget_never_passes(self):
        index = self.root / 'shared/papers/index.jsonl'
        index.parent.mkdir(parents=True)
        index.write_text(json.dumps({'title': 'Toy paper'}) + '\n', encoding='utf-8')
        self.assertFalse(knowledge.lookup_knowledge(self.root, 'Toy')['papers'][0]['fresh'])
        for baseline in (True, False):
            self.assertTrue(exp_runner._check_budget_fairness(self.root, {'val_map': 50}, is_baseline=baseline,
                            fair_budget=True, max_params_m=None, max_flops_g=None, max_epochs=None))

    def make_confirmatory_pair(self):
        # Fully synthetic measured process outputs; no GPU, remote LLM or real research involved.
        for name, expression in [('baseline', '42.5'), ('candidate', "99 if 'CV_LAB_SEED' not in os.environ else 45 + .2 * s")]:
            (self.root / 'src' / f'{name}.py').write_text(
                "import os,json,pathlib\ns=int(os.environ.get('CV_LAB_SEED','0'))\n"
                + f"value={expression}\n"
                + "pathlib.Path(os.environ['CV_LAB_METRICS_PATH']).write_text(json.dumps(dict(val_map=value,params_m=10,flops_g=20,epochs=10)))\n", encoding='utf-8')
        (self.root / 'src/eval.py').write_text('# synthetic immutable evaluation marker\n', encoding='utf-8')
        eval_guard.lock_eval(self.root, ['src/eval.py'])
        self.assertEqual(exp_runner.run_experiment(self.root, 'baseline', [sys.executable, 'src/baseline.py'], is_baseline=True,
                         metric_key='val_map', seeds=[0,1,2], fair_budget=True, protocol_file=fixtures.protocol(self.root, 'baseline')), 0)
        baseline = read_jsonl(self.root / 'experiments/trajectory.jsonl')[-1]['run_id']
        self.assertEqual(exp_runner.run_experiment(self.root, 'candidate', [sys.executable, 'src/candidate.py'],
                         metric_key='val_map', require_baseline=True, fair_budget=True), 0)
        self.assertFalse(state.load_state(self.root)['multi_seed_verified'])
        self.assertEqual(exp_runner.run_experiment(self.root, 'candidate', [sys.executable, 'src/candidate.py'],
                         metric_key='val_map', require_baseline=True, fair_budget=True, seeds=[0,1,2],
                         protocol_file=fixtures.protocol(self.root, 'candidate', baseline)), 0)
        return baseline, state.load_state(self.root)['best_run_id']

    def test_exact_candidate_verification_uses_new_mean_and_invalidates_tampered_artifacts(self):
        self.make_confirmatory_pair()
        doc = state.load_state(self.root)
        self.assertEqual(doc['best_value'], 45.2)  # replaces cherry-picked exploratory 99
        self.assertTrue(contracts.verified_best_run(self.root, doc)[0])
        claim_path = self.root / 'method/claims.json'
        claim_original = claim_path.read_text(encoding='utf-8')
        altered_claim = json.loads(claim_original)
        altered_claim['claims'][0]['falsification']['failure_rule'] = 'post-hoc easier rule'
        atomic_write_json(claim_path, altered_claim)
        self.assertFalse(contracts.verified_best_run(self.root, state.load_state(self.root))[0])
        claim_path.write_text(claim_original, encoding='utf-8')
        self.assertEqual(orchestrator.evaluate_outer_loop(self.root)['decision'], 'CONCLUDE')
        state.update_state(self.root, {'baseline_value': 1000})
        self.assertEqual(orchestrator.evaluate_outer_loop(self.root)['baseline_value'], 42.5)
        self.assertEqual(orchestrator.evaluate_outer_loop(self.root)['decision'], 'CONCLUDE')
        eval_file = self.root / 'src/eval.py'
        eval_original = eval_file.read_text(encoding='utf-8')
        eval_file.write_text('# changed evaluation', encoding='utf-8')
        self.assertFalse(contracts.verified_best_run(self.root, state.load_state(self.root))[0])
        self.assertNotEqual(orchestrator.evaluate_outer_loop(self.root)['decision'], 'CONCLUDE')
        eval_file.write_text(eval_original, encoding='utf-8')
        best = next(r for r in read_jsonl(self.root / 'experiments/trajectory.jsonl') if r['run_id'] == doc['best_run_id'])
        self.assertTrue(contracts.validate_run_artifacts(self.root, {**best, 'command': ['changed-command']}))
        for relative in (best['metrics_file'], best['protocol_file']):
            path = self.root / relative
            original = path.read_text(encoding='utf-8')
            path.write_text('{}', encoding='utf-8')
            self.assertFalse(contracts.verified_best_run(self.root, doc)[0])
            path.write_text(original, encoding='utf-8')
        self.assertEqual(exp_runner.run_experiment(self.root, 'new_single', [sys.executable, 'src/candidate.py'],
                         metric_key='val_map', fair_budget=True), 0)
        self.assertFalse(state.load_state(self.root)['multi_seed_verified'])
        state.update_state(self.root, {'multi_seed_verified': True})  # stale compatibility flag cannot open gate
        self.assertNotEqual(orchestrator.evaluate_outer_loop(self.root)['decision'], 'CONCLUDE')

    def test_strict_paper_binds_rows_including_cited_ours_and_requires_real_figure_review(self):
        baseline, candidate = self.make_confirmatory_pair()
        state.update_state(self.root, {'gate_decision': 'GO'})
        tex_path = self.root / 'paper/main.tex'
        tex_path.write_text('\\begin{document}\n\\begin{tabular}{lc}\nBaseline & 42.5 \\\\\nOurs & 45.2 \\\\\n\\end{tabular}\n\\end{document}', encoding='utf-8')
        fixtures.paper_sources(self.root, baseline, candidate)
        passed, errors, _ = paper_audit.audit_paper(self.root)
        self.assertTrue(passed, errors)
        original = tex_path.read_text(encoding='utf-8')
        # Swapping valid numbers used to pass the global bag-of-numbers check.
        for changed in (original.replace('42.5', 'TEMP').replace('45.2', '42.5').replace('TEMP', '45.2'),
                        original.replace('Ours & 45.2', r'Ours \cite{external} & 88.8')):
            tex_path.write_text(changed, encoding='utf-8')
            self.assertTrue(paper_audit.check_table_sources(self.root, changed))
            self.assertFalse(paper_audit.audit_paper(self.root)[0])
        tex_path.write_text(original, encoding='utf-8')
        (self.root / 'paper/figures/figure.png').write_bytes(b'not-an-image')
        self.assertFalse(paper_audit._valid_figure_magic(self.root / 'paper/figures/figure.png'))
        self.assertTrue(paper_audit.check_figure_review(self.root, self.root / 'paper/figures/figure.png'))

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'PyTorch absent; AMP device/dtype checks not exercised')
    def test_cpu_amp_reports_actual_dtype_and_handles_explicit_unused_parameters(self):
        import torch
        from src.sanity import check_forward_and_gradients
        class Model(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.linear = torch.nn.Linear(2, 1)
                self.unused = torch.nn.Parameter(torch.ones(1))
            def forward(self, x):
                return self.linear(x)
        model = Model()
        args = (model, torch.ones(2,2), torch.zeros(2,1), torch.nn.MSELoss())
        with self.assertRaises(RuntimeError):
            check_forward_and_gradients(*args)
        result = check_forward_and_gradients(*args, use_amp=True, amp_dtype=torch.bfloat16, allow_missing_grad=('unused',))
        self.assertTrue(result['amp_enabled'])
        self.assertEqual(result['amp_dtype'], 'torch.bfloat16')
        with self.assertRaises(ValueError):
            check_forward_and_gradients(*args, use_amp=True, amp_dtype=torch.float16)


if __name__ == '__main__':
    unittest.main()
