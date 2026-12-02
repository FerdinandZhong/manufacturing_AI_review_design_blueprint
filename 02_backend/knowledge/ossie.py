"""Read-only graph projection of the Vehicle NPI Ossie model, Layer 4 ontology and mapping.

Same response shape as the AML /api/semantic/graph, so both apps draw it with one canvas.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
import re
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent


@lru_cache(maxsize=None)
def load(name):
    return yaml.safe_load((ROOT / name).read_text(encoding='utf-8'))


def concept_id(name):
    """DesignSpec -> design_spec; matches the checker and the AML projection."""
    return re.sub(r'(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Z])', '_', name).lower()


def _helios(item):
    for extension in item.get('custom_extensions') or []:
        if extension.get('vendor_name') == 'HELIOS':
            try:
                data = json.loads(extension.get('data') or '{}')
                return data if isinstance(data, dict) else {}
            except ValueError:
                return {}
    return {}


def _expression(item):
    return ((item.get('expression') or {}).get('dialects') or [{}])[0].get('expression', '')


def _bindings():
    found = {}

    def walk(node, out):
        if isinstance(node, dict):
            expr = node.get('expression')
            if isinstance(expr, str) and '.' in expr:
                out.add(expr.partition('.')[0])
            for value in node.values():
                walk(value, out)
        elif isinstance(node, list):
            for value in node:
                walk(value, out)

    for entry in load('npi_model.mapping.yaml').get('concept_mappings') or []:
        datasets = set()
        walk(entry.get('object_mappings') or [], datasets)
        found[concept_id(entry['concept'])] = {'datasets': sorted(datasets), 'metric': entry.get('metric')}
    return found


def model_graph():
    model, onto = load('npi.ossie.yaml'), load('npi_ontology.yaml')
    names = {d['name'] for d in model.get('datasets') or []}
    context = onto.get('ai_context') or {}
    labels, synonyms = context.get('concept_labels') or {}, context.get('concept_synonyms') or {}
    entities = [item for item in onto.get('ontology') or [] if item.get('type') == 'EntityType']
    entity_names = {item['concept'] for item in entities}
    bindings = _bindings()
    relations = []
    for item in entities:
        for rel in item.get('relationships') or []:
            target = ((rel.get('roles') or [{}])[0]).get('concept')
            if target in entity_names:
                relations.append({'id': rel['name'], 'source': concept_id(item['concept']), 'target': concept_id(target),
                                  'description': rel.get('description', ''), 'multiplicity': rel.get('multiplicity', '')})
    return {
        'version': model.get('version'),
        'model': model.get('name'),
        'nodes': [{
            'id': d['name'], 'label': d['name'].replace('_', ' ').capitalize(), 'source': d.get('source', ''),
            'description': d.get('description', ''), 'primary_key': d.get('primary_key') or [],
            'fields': [{'name': f['name'], 'description': f.get('description', ''), 'label': f.get('label', f['name']),
                        'datatype': f.get('datatype', ''), 'role': _helios(f).get('role', ''),
                        'is_time': bool((f.get('dimension') or {}).get('is_time'))} for f in d.get('fields') or []],
        } for d in model.get('datasets') or []],
        'edges': [{
            'id': r['name'], 'source': r['from'], 'target': r['to'],
            'from_field': f"{r['from']}.{r['from_columns'][0]}", 'to_field': f"{r['to']}.{r['to_columns'][0]}",
            'description': _helios(r).get('description', ''), 'kind': 'declared_join',
        } for r in model.get('relationships') or [] if r['from'] in names and r['to'] in names],
        'metrics': [{
            'id': m['name'], 'description': m.get('description', ''), 'expression': _expression(m),
            'datatype': m.get('datatype', ''), 'dataset': _helios(m).get('dataset', ''), 'grain': _helios(m).get('grain', ''),
            'unit': _helios(m).get('unit', ''), 'concept': _helios(m).get('concept', ''),
        } for m in model.get('metrics') or []],
        'ontology': {
            'version': onto.get('version'), 'name': onto.get('name'),
            'concepts': [{'id': concept_id(item['concept']), 'label': labels.get(item['concept'], item['concept']),
                          'definition': item.get('description', ''), 'synonyms': list(synonyms.get(item['concept']) or []),
                          **bindings.get(concept_id(item['concept']), {'datasets': [], 'metric': None})} for item in entities],
            'relations': relations,
        },
    }


if __name__ == '__main__':
    graph = model_graph()
    assert graph['version'] == '0.2.0.dev0' and len(graph['nodes']) == 9 and graph['edges']
    print('NPI Ossie graph OK', len(graph['nodes']), 'datasets', len(graph['metrics']), 'metrics')
