/* Semantic canvas: Workspace "Model" / Helios Ask look. Table-node cards (top accent bar, name, grey meta line,
   optional field rows with a key marker), dagre-routed curved edges, grey/blue edge states, dotted background,
   controls bottom-right. Ported to TypeScript from Helios Flow.jsx / TableNode.jsx (not the prebuilt canvas.js).
   Read-only: nodes cannot be dragged into a new meaning. dagre ranks the graph, so `lane`, `band` and `anchor`
   are accepted for compatibility but no longer constrain the layout.
   The same file is used by the AML and Vehicle NPI frontends; keep it app-agnostic. */
import { useEffect, useMemo, useRef, useState } from 'react'
import { Background, BackgroundVariant, Controls, MarkerType, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import './SemanticCanvas.css'
import { layout } from './semantic/layout'
import { RoutedEdge } from './semantic/RoutedEdge'
import { TableNode, type TableData } from './semantic/TableNode'

export type CanvasKind = 'dataset' | 'metric' | 'concept' | 'value' | 'index' | 'evidence' | 'computed' | 'external'
export type LinkKind = 'join' | 'relation' | 'binding' | 'computes' | 'retrieval' | 'curated'

export interface CanvasNode {
  id: string
  kind: CanvasKind
  label: string
  sub?: string        // source table, datatype or other one-line context
  badge?: string      // short count such as "6 fields"
  fields?: string[]   // dataset field names; shown as rows when the card is opened (click)
  keys?: string[]     // subset of `fields` that are primary-key fields
  lane?: number       // ignored since the dagre layout; kept so callers need no change
  band?: number       // ignored, see lane
  anchor?: string     // ignored, see lane
}
export interface CanvasLink { id: string; source: string; target: string; kind: LinkKind; label?: string }

const KIND_NAME: Record<CanvasKind, string> = {
  dataset: 'Dataset', metric: 'Metric', concept: 'Concept', value: 'Value',
  index: 'Index', evidence: 'Evidence', computed: 'Computed', external: 'External',
}
// Top accent bar per kind: Workspace blue for datasets, its green/amber tokens for computed/metric.
const KIND_COLOR: Record<CanvasKind, string> = {
  dataset: '#2d62df', metric: '#b98a1d', concept: '#5a6ea8', value: '#8793a8',
  index: '#7a5bd0', evidence: '#0f7b8a', computed: '#13866d', external: '#9aa5b8',
}
const LINK_STYLE: Record<LinkKind, { name: string; dash?: string }> = {
  join: { name: 'Declared join' },
  relation: { name: 'Ontology relationship' },
  binding: { name: 'Mapped to field', dash: '2 4' },
  computes: { name: 'Metric reads', dash: '6 4' },
  retrieval: { name: 'Retrieval path', dash: '6 4' },
  curated: { name: 'Curated reference', dash: '6 4' },
}
const GREY = '#9aa5b8', BLUE = '#2d62df', DIM = '#cfd6e4'

const nodeTypes = { table: TableNode }
const edgeTypes = { routed: RoutedEdge }

export function SemanticCanvas({ nodes, links, selected, onSelect, path, ariaLabel, height = 480, direction = 'LR', translate = (text: string) => text }: {
  nodes: CanvasNode[]
  links: CanvasLink[]
  selected: string
  onSelect: (id: string) => void
  path?: { nodes: Set<string>; links: Set<string> }   // highlighted traversal, e.g. an intent's concepts
  ariaLabel: string
  height?: number
  direction?: 'LR' | 'TB'   // TB suits narrow panels
  translate?: (text: string) => string   // UI language for legend and kind names
}) {
  const vertical = direction === 'TB'
  const [opened, setOpened] = useState<Set<string>>(new Set())
  const box = useRef<HTMLDivElement>(null)
  // Layout once per graph shape; selection and path changes only restyle.
  const graphKey = nodes.map(n => n.id).join('|') + '#' + links.map(l => l.id).join('|') + (vertical ? 'TB' : 'LR')
  const { positions, routes } = useMemo(() => layout(nodes.map(n => n.id), links, vertical),
    [graphKey])
  const hasPath = Boolean(path && path.nodes.size)
  const flowNodes: Node<TableData>[] = nodes.map(n => ({
    id: n.id, type: 'table', position: positions[n.id] || { x: 0, y: 0 }, draggable: false,
    style: { width: 220, ['--sc-kind' as string]: KIND_COLOR[n.kind] },
    data: { ...n, kindName: translate(KIND_NAME[n.kind]), keyLabel: translate('key'), vertical, open: opened.has(n.id), selected: n.id === selected,
      onPath: Boolean(path?.nodes.has(n.id)), dimmed: hasPath && !path!.nodes.has(n.id) && n.id !== selected },
    ariaLabel: `${KIND_NAME[n.kind]} ${n.label}`,
    zIndex: opened.has(n.id) ? 9 : 0,
  }))
  const flowEdges: Edge[] = links.filter(l => positions[l.source] && positions[l.target]).map(l => {
    const touches = l.source === selected || l.target === selected
    const onPath = Boolean(path?.links.has(l.id))
    const hit = touches || onPath
    const dim = hasPath && !hit
    const color = hit ? BLUE : dim ? DIM : GREY
    return {
      // With a highlighted path, label only the path; otherwise label the selected node's links.
      id: l.id, source: l.source, target: l.target, type: 'routed', data: { points: routes[l.id] || [] }, interactionWidth: 14,
      label: (hasPath ? onPath : touches) ? l.label : undefined, zIndex: hit ? 5 : 0,
      className: `sc-edge sc-edge-${l.kind}`,
      style: { stroke: color, strokeWidth: hit ? 3 : dim ? 1 : 1.2, opacity: dim ? 0.35 : 1, strokeDasharray: LINK_STYLE[l.kind].dash },
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
      labelBgPadding: [3, 1] as [number, number], labelBgBorderRadius: 4,
      labelStyle: { fontSize: 9.5, fontWeight: 600, fill: '#586275' },
      labelBgStyle: { fill: '#ffffff', fillOpacity: 0.92 },
    }
  })
  // The library writes English titles on its control buttons; set them in the page language.
  const zoomIn = translate('Zoom in'), zoomOut = translate('Zoom out'), fitView = translate('Fit view'), controls = translate('Canvas controls')
  useEffect(() => {
    const set = (selector: string, text: string) => box.current?.querySelectorAll(selector).forEach(el => { el.setAttribute('title', text); el.setAttribute('aria-label', text) })
    set('.react-flow__controls-zoomin', zoomIn); set('.react-flow__controls-zoomout', zoomOut); set('.react-flow__controls-fitview', fitView)
    box.current?.querySelector('.react-flow__controls')?.setAttribute('aria-label', controls)
  }, [zoomIn, zoomOut, fitView, controls, graphKey])
  const click = (id: string) => {
    onSelect(id)
    if (nodes.find(n => n.id === id)?.fields?.length) setOpened(prev => { const next = new Set(prev); if (!next.delete(id)) next.add(id); return next })
  }
  const kinds = [...new Set(nodes.map(n => n.kind))]
  const linkKinds = [...new Set(links.map(l => l.kind))]
  return <div className="sc-root">
    <div className="sc-stage" ref={box} style={{ height }} aria-label={ariaLabel} role="group">
      {/* Remount when the graph changes (lens or direction switch) so fitView frames the new layout. */}
      <ReactFlow key={graphKey} nodes={flowNodes} edges={flowEdges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} fitView fitViewOptions={{ padding: 0.12, maxZoom: 1 }}
        minZoom={0.15} maxZoom={2} nodesDraggable={false} nodesConnectable={false} elementsSelectable
        onNodeClick={(_, node) => click(node.id)} proOptions={{ hideAttribution: true }}>
        <Background variant={BackgroundVariant.Dots} gap={20} size={1} color="#e3e7ef" />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
    <div className="sc-legend" aria-label={translate('Legend')}>
      {kinds.map(kind => <span key={kind} className="sc-legend-item"><span className={`sc-swatch k-${kind}`} style={{ ['--sc-kind' as string]: KIND_COLOR[kind] }} />{translate(KIND_NAME[kind])}</span>)}
      {linkKinds.map(kind => <span key={kind} className="sc-legend-item"><svg width="28" height="8" aria-hidden="true"><line x1="0" y1="4" x2="28" y2="4" stroke={GREY} strokeWidth="2" strokeDasharray={LINK_STYLE[kind].dash} /></svg>{translate(LINK_STYLE[kind].name)}</span>)}
      {hasPath && <span className="sc-legend-item"><svg width="28" height="8" aria-hidden="true"><line x1="0" y1="4" x2="28" y2="4" stroke={BLUE} strokeWidth="3" /></svg>{translate('Selected path')}</span>}
    </div>
    {/* Keyboard and screen-reader access to the same selection as the canvas. */}
    <div className="sc-list" role="listbox" aria-label={`${ariaLabel}: ${translate('items')}`}>
      {nodes.map(n => <button key={n.id} type="button" role="option" aria-selected={n.id === selected}
        className={n.id === selected ? 'is-selected' : ''} onClick={() => click(n.id)}>
        <span className="sc-swatch" style={{ ['--sc-kind' as string]: KIND_COLOR[n.kind] }} />{n.label}
      </button>)}
    </div>
  </div>
}
