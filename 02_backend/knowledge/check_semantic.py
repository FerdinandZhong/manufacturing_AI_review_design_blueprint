#!/usr/bin/env python3
"""Consistency check of the Vehicle NPI Ossie semantic layer. Standard library plus PyYAML.

Mirrors the Ossie 0.2.0.dev0 subset accepted by unstructured-data-ai-ready-v2's
semantic_pipeline_v2.core.normalize(): allowed keys, identifiers, non-empty
definitions, ANSI_SQL expressions, keys, joins and the metric grammar
(SUM/COUNT/AVG/MIN/MAX over table.column, COUNT(DISTINCT ...), a single-table
CASE WHEN, or a ratio of two declared metrics). Then checks the Layer 4 ontology and the mapping document.
This is not the official Apache Ossie validator. Exit code 1 on any error.
Run: python 02_backend/knowledge/check_semantic.py
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
MODELS = ["npi.ossie.yaml"]
ONTOLOGY, MAPPING, REGISTRY = "npi_ontology.yaml", "npi_model.mapping.yaml", "semantic_context.yaml"
VERSION = "0.2.0.dev0"
IDENT = re.compile(r"[A-Za-z_]\w*")
BUILTIN = {"String", "Integer", "Decimal", "Boolean", "Date"}
DATATYPES = {"String", "Integer", "Decimal", "Boolean", "Date", "DateTime", "Opaque"}
AGG = re.compile(r"(SUM|COUNT|AVG|MIN|MAX)\((DISTINCT\s+)?([A-Za-z_]\w*)\.([A-Za-z_]\w*)\)", re.I)
RATIO = re.compile(r"([A-Za-z_]\w*)\s*/\s*([A-Za-z_]\w*)")
CASE = re.compile(r"(SUM|COUNT|AVG|MIN|MAX)\((DISTINCT\s+)?CASE\s+WHEN\s+(.+?)\s+THEN\s+(.+?)\s+END\)", re.I | re.S)
COLUMN = re.compile(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b")
KEYS = {
    "model": {"version", "name", "description", "ai_context", "datasets", "relationships", "metrics", "custom_extensions"},
    "dataset": {"name", "source", "description", "ai_context", "primary_key", "unique_keys", "fields", "custom_extensions"},
    "field": {"name", "expression", "label", "description", "ai_context", "datatype", "custom_extensions", "dimension"},
    "relationship": {"name", "from", "to", "from_columns", "to_columns", "custom_extensions"},
    "metric": {"name", "expression", "description", "ai_context", "datatype", "custom_extensions"},
}


def load(name):
    with (ROOT / name).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def snake(name):
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Z])", "_", name).lower()


def check_model(name, model, errors):
    err = lambda msg: errors.append(f"{name}: {msg}")
    if model.get("version") != VERSION:
        err(f"version must be {VERSION}")
    for key in set(model) - KEYS["model"]:
        err(f"unsupported model key {key!r}")
    if not IDENT.fullmatch(str(model.get("name", ""))):
        err("invalid model name")

    def expressions(value, where):
        if not isinstance(value, dict) or set(value) != {"dialects"} or not value["dialects"]:
            err(f"{where}: expression must be {{dialects: [...]}}")
            return []
        out = []
        for entry in value["dialects"]:
            if set(entry) != {"dialect", "expression"} or entry["dialect"] != "ANSI_SQL":
                err(f"{where}: only ANSI_SQL dialect entries are allowed")
            else:
                out.append(str(entry["expression"]).strip())
        return out

    tables = {}
    for table in model.get("datasets") or []:
        where = f"dataset {table.get('name')}"
        for key in set(table) - KEYS["dataset"]:
            err(f"{where}: unsupported key {key!r}")
        if not IDENT.fullmatch(str(table.get("name", ""))) or not str(table.get("description", "")).strip():
            err(f"{where}: needs an identifier name and a description")
        fields = set()
        for field in table.get("fields") or []:
            fwhere = f"{where}.{field.get('name')}"
            for key in set(field) - KEYS["field"]:
                err(f"{fwhere}: unsupported key {key!r}")
            if not IDENT.fullmatch(str(field.get("name", ""))) or not str(field.get("description", "")).strip():
                err(f"{fwhere}: needs an identifier name and a description")
            if field.get("datatype") not in DATATYPES:
                err(f"{fwhere}: datatype must be one of {sorted(DATATYPES)}")
            for expr in expressions(field.get("expression"), fwhere):
                if not IDENT.fullmatch(expr):
                    err(f"{fwhere}: field expression must be a plain column name")
            if field.get("name") in fields:
                err(f"{fwhere}: duplicate field")
            fields.add(field.get("name"))
        if not set(table.get("primary_key") or []) <= fields:
            err(f"{where}: dangling primary key")
        if table.get("name") in tables:
            err(f"{where}: duplicate dataset")
        tables[table.get("name")] = fields
    for rel in model.get("relationships") or []:
        where = f"relationship {rel.get('name')}"
        for key in set(rel) - KEYS["relationship"]:
            err(f"{where}: unsupported key {key!r}")
        if not rel.get("from_columns") or len(rel.get("from_columns") or []) != len(rel.get("to_columns") or []):
            err(f"{where}: from_columns and to_columns must be non-empty and the same length")
        for side in ("from", "to"):
            if rel.get(side) not in tables or not set(rel.get(f"{side}_columns") or []) <= tables.get(rel.get(side), set()):
                err(f"{where}: dangling {side} side")
    metrics = {item.get("name") for item in model.get("metrics") or []}
    for metric in model.get("metrics") or []:
        where = f"metric {metric.get('name')}"
        for key in set(metric) - KEYS["metric"]:
            err(f"{where}: unsupported key {key!r}")
        if not str(metric.get("description", "")).strip():
            err(f"{where}: needs a description")
        for expr in expressions(metric.get("expression"), where):
            agg, ratio, case = AGG.fullmatch(expr), RATIO.fullmatch(expr), CASE.fullmatch(expr)
            if case:  # single-table CASE WHEN: every qualified column must be on one declared table
                refs = set(COLUMN.findall(case.group(3) + " " + case.group(4)))
                if len({table for table, _ in refs}) != 1 or any(col not in tables.get(table, set()) for table, col in refs):
                    err(f"{where}: CASE WHEN must read declared fields of one table")
            elif agg:
                if agg.group(4) not in tables.get(agg.group(3), set()):
                    err(f"{where}: {agg.group(3)}.{agg.group(4)} is not a declared field")
            elif ratio:
                if not {ratio.group(1), ratio.group(2)} <= metrics:
                    err(f"{where}: a ratio must divide two declared metrics")
            else:
                err(f"{where}: unsupported metric expression {expr!r}")
    return tables, metrics


def check_ontology(onto, errors):
    err = lambda msg: errors.append(f"{ONTOLOGY}: {msg}")
    if onto.get("version") != VERSION:
        err(f"version must be {VERSION}")
    for key in set(onto) - {"version", "name", "description", "ai_context", "ontology"}:
        err(f"unsupported top-level key {key!r}")
    items = onto.get("ontology") or []
    concepts = {item.get("concept"): item for item in items}
    known = BUILTIN | set(concepts)
    rels = {}
    for item in items:
        name = item.get("concept")
        if item.get("type") not in {"ValueType", "EntityType"}:
            err(f"{name}: type must be ValueType or EntityType")
        for parent in item.get("extends") or []:
            if parent not in known:
                err(f"{name}: extends unknown {parent}")
        names = set()
        for rel in item.get("relationships") or []:
            names.add(rel.get("name"))
            for role in rel.get("roles") or []:
                if role.get("concept") not in known:
                    err(f"{name}.{rel.get('name')}: role names unknown concept {role.get('concept')}")
            if rel.get("multiplicity") not in {"OneToOne", "ManyToOne", "OneToMany", "ManyToMany"}:
                err(f"{name}.{rel.get('name')}: invalid multiplicity")
        for key in item.get("identify_by") or []:
            if key not in names:
                err(f"{name}: identify_by names unknown relationship {key}")
        rels[name] = names
    context = onto.get("ai_context") or {}
    for section in ("concept_labels", "concept_synonyms"):
        for name in context.get(section) or {}:
            if name not in concepts:
                err(f"ai_context.{section} names unknown concept {name}")
    for key in context.get("relationship_synonyms") or {}:
        owner, _, rel = key.partition(".")
        if rel not in rels.get(owner, set()):
            err(f"ai_context.relationship_synonyms names unknown relationship {key}")
    return concepts, rels


def check_mapping(mapping, model, tables, metrics, concepts, rels, errors):
    err = lambda msg: errors.append(f"{MAPPING}: {msg}")
    if mapping.get("version") != VERSION:
        err(f"version must be {VERSION}")
    if (mapping.get("semantic_model_ref") or {}).get("name") != model.get("name"):
        err("semantic_model_ref does not name the semantic model")
    joins = {rel.get("name") for rel in model.get("relationships") or []}

    def expression(expr, where):
        table, _, column = str(expr).partition(".")
        if column not in tables.get(table, set()):
            err(f"{where}: {expr} is not a Dataset.Field of the semantic model")

    def walk(node, concept, where):
        for ref in node.get("referent_mappings") or []:
            expression(ref.get("expression"), where)
        if node.get("expression"):
            expression(node["expression"], where)

    for entry in mapping.get("concept_mappings") or []:
        concept = entry.get("concept")
        if concept not in concepts:
            err(f"unknown concept {concept}")
            continue
        if entry.get("metric") and entry["metric"] not in metrics:
            err(f"{concept}: unknown metric {entry['metric']}")
        for obj in entry.get("object_mappings") or []:
            walk(obj, concept, concept)
        for link in entry.get("link_mappings") or []:
            walk(link.get("object_mapping") or {}, concept, concept)
            for child in link.get("children") or []:
                where = f"{concept}.{child.get('relationship')}"
                if child.get("relationship") not in rels.get(concept, set()):
                    err(f"{where}: relationship is not declared on the concept")
                for join in child.get("via") or []:
                    if join not in joins:
                        err(f"{where}: via names unknown model relationship {join}")
                walk(child.get("object_mapping") or {}, concept, where)


def main():
    errors = []
    checked = {name: (load(name), *check_model(name, load(name), errors)) for name in MODELS}
    model, tables, metrics = checked[MODELS[0]]
    concepts, rels = check_ontology(load(ONTOLOGY), errors)
    check_mapping(load(MAPPING), model, tables, metrics, concepts, rels, errors)
    # NPI-specific: context entities read declared datasets; asset relations target declared classes.
    context = load(REGISTRY)
    for entity in context.get("entities") or []:
        for dataset in entity.get("datasets") or []:
            if dataset not in tables:
                errors.append(f"{REGISTRY}: entity {entity.get('id')} names unknown dataset {dataset}")
    assets = load("ontology.yaml")
    for rel in assets.get("relations") or []:
        for side in ("from", "to"):
            if rel.get(side) not in (assets.get("classes") or {}):
                errors.append(f"ontology.yaml: relation {rel.get('rel')} names undeclared class {rel.get(side)}")
    for line in errors:
        print("ERROR", line)
    counts = {name: (len(tables_), len(metrics_)) for name, (_, tables_, metrics_) in checked.items()}
    print(f"{len(errors)} error(s); datasets/metrics per model {counts}; ontology concepts {len(concepts)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
