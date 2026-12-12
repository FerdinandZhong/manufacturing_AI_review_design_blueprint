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


def _ext(node):
    import json
    return next((json.loads(e['data']) for e in node.get('custom_extensions') or [] if e.get('vendor_name') == 'HELIOS'), {})


def test_workspace_alignment_keeps_base_structure_and_roles():
    model = ossie.load('npi.ossie.yaml')
    assert (len(model['datasets']), len(model['relationships']), len(model['metrics'])) == (9, 8, 7)
    fk = {(d['name'], f['name']) for d in model['datasets'] for f in d['fields'] if _ext(f).get('role') == 'foreign_key'}
    assert len(fk) == 11
    assert 'dataset' not in _ext(next(m for m in model['metrics'] if m['name'] == 'bench_measured_to_target'))
    concepts = {c['id']: c for c in _ext(model)['concepts']}
    assert len(concepts) == 9 and {'风险分数', 'part number'} <= set(concepts['risk_score']['synonyms'] + concepts['part']['synonyms'])
    assert 'reference data' in concepts['reference_measurement']['synonyms']
    assert len(_ext(model)['subject_areas']) == 4


def test_part_maps_name_qty_and_unit_cost():
    mapping = ossie.load('npi_model.mapping.yaml')
    part = next(c for c in mapping['concept_mappings'] if c['concept'] == 'Part')
    exprs = {ch['relationship']: ch['object_mapping']['expression'] for lm in part['link_mappings'] for ch in lm['children'] if 'expression' in ch['object_mapping']}
    assert {k: exprs[k] for k in ('name', 'qty', 'unit_cost')} == {'name': 'bom_item.name', 'qty': 'bom_item.qty', 'unit_cost': 'bom_item.unit_cost'}
    onto = next(i for i in ossie.load('npi_ontology.yaml')['ontology'] if i['concept'] == 'Part')
    assert {'name', 'qty', 'unit_cost'} <= {r['name'] for r in onto['relationships']}


# Bare generic words that would hijack running UI prose through the phrase matcher. Shown nowhere.
_UNTRANSLATED_ON_PURPOSE = {'each', 'mol', 'currency', 'Standard', 'Stage', 'Part', 'Specification'}


def test_every_displayed_model_string_has_zh_and_zh_tw():
    import json
    from pathlib import Path
    model = ossie.load('npi.ossie.yaml')
    top = _ext(model)
    strings = set()
    for d in model['datasets']:
        strings |= {d['description'], _ext(d).get('label')}
        for f in d['fields']:
            strings |= {f['label'], f['description'], _ext(f).get('unit'), _ext(f).get('role')}
    for m in model['metrics']:
        strings |= {m['description'], _ext(m).get('label'), _ext(m).get('grain'), _ext(m).get('unit'), m['name'].replace('_', ' ')}
    for a in top['subject_areas']:
        strings |= {a['label'], a['description']}
    for c in top['concepts']:
        strings |= {c['label'], c['definition']}
    strings -= {None, ''} | _UNTRANSLATED_ON_PURPOSE
    locales = Path(__file__).resolve().parents[2] / 'shared' / 'locales'
    for name in ('zh.json', 'zh-TW.json'):
        catalog = json.loads((locales / name).read_text(encoding='utf-8'))
        assert sorted(s for s in strings if not catalog.get(s)) == [], name
