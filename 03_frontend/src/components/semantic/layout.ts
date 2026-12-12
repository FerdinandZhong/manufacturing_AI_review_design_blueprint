// Ported from the Workspace Flow.jsx layout(): dagre ranks the graph and returns the bend points of every edge.
import dagre from '@dagrejs/dagre'

export const NODE_W = 220
export const NODE_H = 60   // collapsed card height; an opened field list overlays the canvas, as in Workspace

export interface Pt { x: number; y: number }
export interface Laid { positions: Record<string, Pt>; routes: Record<string, Pt[]> }

export function layout(ids: string[], edges: { id: string; source: string; target: string }[], vertical: boolean): Laid {
  const graph = new dagre.graphlib.Graph({ multigraph: true })
  graph.setGraph({ rankdir: vertical ? 'TB' : 'LR', ranksep: 70, nodesep: 36, marginx: 20, marginy: 20 })
  graph.setDefaultEdgeLabel(() => ({}))
  ids.forEach(id => graph.setNode(id, { width: NODE_W, height: NODE_H }))
  const known = new Set(ids)
  const valid = edges.filter(e => known.has(e.source) && known.has(e.target) && e.source !== e.target)
  valid.forEach(e => graph.setEdge(e.source, e.target, {}, e.id))
  dagre.layout(graph)
  const positions: Record<string, Pt> = {}
  ids.forEach(id => { const at = graph.node(id); positions[id] = { x: at.x - NODE_W / 2, y: at.y - NODE_H / 2 } })
  const routes: Record<string, Pt[]> = {}
  valid.forEach(e => { routes[e.id] = (graph.edge(e.source, e.target, e.id)?.points || []).slice(1, -1) })
  return { positions, routes }
}
