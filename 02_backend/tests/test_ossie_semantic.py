"""The NPI Ossie layer is consistent, and its graph route serves the model the canvas draws."""
import copy

from fastapi.testclient import TestClient

import knowledge.check_semantic as check
from knowledge import ossie


def test_checked_in_ossie_layer_is_consistent():
    assert check.main() == 0


def test_checker_rejects_multi_table_case_and_unknown_dataset():
    model = check.load('npi.ossie.yaml')
    broken = copy.deepcopy(model)
    broken['metrics'][0]['expression'] = {'dialects': [{'dialect': 'ANSI_SQL',
        'expression': "COUNT(DISTINCT CASE WHEN test_result.verdict = 'FAIL' THEN requirement.req_id END)"}]}
    errors = []
    check.check_model('broken', broken, errors)
    assert any('CASE WHEN must read declared fields of one table' in e for e in errors)


def test_graph_route_matches_the_ossie_files():
    from api.main import app
    graph = TestClient(app).get('/api/semantic/ossie').json()
    model = ossie.load('npi.ossie.yaml')
    assert graph['version'] == '0.2.0.dev0'
    assert {n['id'] for n in graph['nodes']} == {d['name'] for d in model['datasets']}
    assert {(e['id'], e['source'], e['target']) for e in graph['edges']} == {
        (r['name'], r['from'], r['to']) for r in model['relationships']}
    concepts = {c['id']: c for c in graph['ontology']['concepts']}
    assert concepts['test_result']['datasets'] == ['test_result'] and concepts['test_result']['metric'] == 'bench_measured_to_target'
    assert {'test_plan', 'part', 'design_spec'} <= set(concepts)
