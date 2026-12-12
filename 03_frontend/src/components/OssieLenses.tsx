import { useEffect, useMemo, useState } from 'react'
import { t } from '../i18n'
import { getOssieGraph } from '../api'
import type { OssieGraph, SemanticContext } from '../api'
import { SemanticCanvas, type CanvasLink, type CanvasNode } from './SemanticCanvas'

export type Lens = 'context' | 'model' | 'metrics' | 'ontology'

const CONTEXT_KIND: Record<string, CanvasNode['kind']> = {
  structured: 'dataset', computed: 'computed', semantic: 'concept', external: 'external', multimodal: 'evidence',
}
const CONTEXT_LINK: Record<string, CanvasLink['kind']> = {
  exact_key: 'join', curated_reference: 'curated', source_locator: 'retrieval',
}

/** The predefined question context (semantic_context.yaml) on the shared canvas. Active edges are the highlighted path. */
export function ContextCanvas({ data, selected, onSelect }: { data: SemanticContext; selected: string; onSelect: (id: string) => void }) {
  const nodes = useMemo<CanvasNode[]>(() => data.graph.nodes.map(n => ({
    id: n.id, kind: CONTEXT_KIND[n.kind] || 'concept', label: t(n.label), sub: t(n.source), lane: n.column,
  })), [data])
  const links = useMemo<CanvasLink[]>(() => data.graph.edges.map(e => ({
    id: e.id, source: e.from, target: e.to, kind: CONTEXT_LINK[e.kind] || 'curated', label: t(e.label),
  })), [data])
  const path = useMemo(() => {
    const active = new Set(data.active_edges)
    const ends = data.graph.edges.filter(e => active.has(e.id)).flatMap(e => [e.from, e.to])
    return { nodes: new Set(ends), links: active }
  }, [data])
  return <SemanticCanvas nodes={nodes} links={links} selected={selected} onSelect={onSelect} path={path}
    ariaLabel={t('Semantic relationships between program records and external multimodal evidence')} height={460} translate={t} />
}

function project(graph: OssieGraph, lens: Exclude<Lens, 'context'>): { nodes: CanvasNode[]; links: CanvasLink[] } {
  const dataset = (n: OssieGraph['nodes'][number], lane?: number): CanvasNode =>
    ({ id: n.id, kind: 'dataset', label: t(n.label), sub: n.source, badge: `${n.fields.length} ${t('fields')}`, lane, fields: n.fields.map(f => f.name), keys: n.primary_key })
  if (lens === 'model') {
    return {
      nodes: graph.nodes.map(n => dataset(n)),
      // Joins point from the referenced (parent) dataset to the referencing one, so parents sit left.
      links: graph.edges.map(e => ({ id: e.id, source: e.target, target: e.source, kind: 'join' })),
    }
  }
  if (lens === 'metrics') {
    const read = new Set(graph.metrics.map(m => m.dataset).filter(Boolean))
    const ratio = (m: OssieGraph['metrics'][number]) => !m.dataset && m.expression.includes('/')
    return {
      nodes: [
        ...graph.nodes.filter(n => read.has(n.id)).map(n => dataset(n, 0)),
        ...graph.metrics.map(m => ({ id: `metric:${m.id}`, kind: 'metric' as const, label: t(m.id.replaceAll('_', ' ')), sub: m.expression, lane: ratio(m) ? 2 : 1 })),
      ],
      links: [
        ...graph.metrics.filter(m => m.dataset).map(m => ({ id: `reads:${m.id}`, source: m.dataset, target: `metric:${m.id}`, kind: 'computes' as const, label: t(m.grain || 'reads') })),
        ...graph.metrics.filter(ratio).flatMap(m => m.expression.split('/').map(part => part.trim())
          .filter(part => graph.metrics.some(x => x.id === part))
          .map(part => ({ id: `ratio:${m.id}:${part}`, source: `metric:${part}`, target: `metric:${m.id}`, kind: 'computes' as const, label: t('ratio') }))),
      ],
    }
  }
  return {
    nodes: graph.ontology.concepts.map(c => ({ id: c.id, kind: (c.metric ? 'computed' : c.datasets.length ? 'concept' : 'value') as CanvasNode['kind'],
      label: t(c.label), sub: c.datasets.length ? `→ ${c.datasets.join(', ')}` : c.metric ? `metric ${c.metric}` : t('no table') })),
    links: graph.ontology.relations.map(r => ({ id: `rel:${r.id}:${r.source}`, source: r.source, target: r.target, kind: 'relation' as const,
      label: `${r.id}${r.multiplicity ? ` · ${r.multiplicity.replace('To', ':').toLowerCase()}` : ''}` })),
  }
}

/** Ossie model, metrics and ontology lenses with their own inspector. */
export function OssieExplorer({ lens }: { lens: Exclude<Lens, 'context'> }) {
  const [graph, setGraph] = useState<OssieGraph | null>(null)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState('requirement')
  useEffect(() => {
    const controller = new AbortController()
    getOssieGraph(controller.signal).then(setGraph).catch(() => { if (!controller.signal.aborted) setError(t('The Ossie model is unavailable.')) })
    return () => controller.abort()
  }, [])
  const view = useMemo(() => graph ? project(graph, lens) : { nodes: [], links: [] }, [graph, lens])
  if (error) return <p role="alert" className="reader-notice reader-error">{error}</p>
  if (!graph) return <p role="status" className="reader-notice">{t('Loading the Ossie model…')}</p>
  const current = view.nodes.some(n => n.id === selected) ? selected : view.nodes[0]?.id || ''
  const dataset = graph.nodes.find(n => n.id === current)
  const metric = graph.metrics.find(m => `metric:${m.id}` === current)
  const concept = graph.ontology.concepts.find(c => c.id === current)
  return <div className="ossie-explorer">
    <p className="semantic-canvas-legend">{lens === 'model' ? t('Datasets and declared joins of the Ossie 0.2.0.dev0 model. Joins run from the referenced dataset to the one that references it.')
      : lens === 'metrics' ? t('Each Ossie metric with the dataset it reads and its grain. The ratio divides two declared metrics.')
      : t('Concepts and relationships of the Layer 4 ontology, each with the dataset it is mapped to.')}
      <code className="ossie-version">Ossie {graph.version} · {graph.model} · {graph.ontology.name}</code></p>
    <div className="ossie-layout">
      <SemanticCanvas nodes={view.nodes} links={view.links} selected={current} onSelect={setSelected}
        ariaLabel={lens === 'ontology' ? t('NPI ontology') : t('Ossie model')} height={lens === 'metrics' ? 560 : 480} translate={t} />
      <aside className="semantic-inspector ossie-inspector" aria-live="polite" aria-label={t('Selected node details')}>
        {dataset && lens !== 'ontology' ? <>
          <span className="eyebrow">{t('Dataset')} · {dataset.source}</span><h3>{t(dataset.label)}</h3><p>{t(dataset.description)}</p>
          <table className="ossie-fields"><tbody>{dataset.fields.map(f => <tr key={f.name} title={t(f.description)}>
            <td><code>{f.name}</code>{dataset.primary_key.includes(f.name) ? ' 🔑' : ''}</td><td>{f.datatype}</td><td>{t(f.role)}</td></tr>)}</tbody></table>
          <ul>{graph.edges.filter(e => e.source === dataset.id || e.target === dataset.id).map(e => <li key={e.id}><code>{e.from_field} → {e.to_field}</code></li>)}</ul>
        </> : metric ? <>
          <span className="eyebrow">{t('Metric')}</span><h3>{t(metric.id.replaceAll('_', ' '))}</h3><p>{t(metric.description)}</p>
          <pre className="ossie-formula">{metric.expression}</pre>
          <dl><dt>{t('Grain')}</dt><dd>{t(metric.grain || '—')}</dd><dt>{t('Unit')}</dt><dd>{t(metric.unit || '—')}</dd></dl>
        </> : concept ? <>
          <span className="eyebrow">{t('Concept')}</span><h3>{t(concept.label)}</h3><p>{t(concept.definition)}</p>
          {concept.synonyms.length > 0 && <p className="ossie-synonyms">{concept.synonyms.map(s => <span key={s}>{s}</span>)}</p>}
          <ul>{graph.ontology.relations.filter(r => r.source === concept.id || r.target === concept.id).map(r => <li key={`${r.id}${r.source}`}>
            <strong>{r.source} {r.id} {r.target}</strong> ({r.multiplicity}){r.description ? ` ${t(r.description)}` : ''}</li>)}</ul>
          <p>{t('Mapped to')}: <strong>{concept.datasets.join(', ') || (concept.metric ? `metric ${concept.metric}` : t('no table'))}</strong></p>
        </> : null}
      </aside>
    </div>
  </div>
}
