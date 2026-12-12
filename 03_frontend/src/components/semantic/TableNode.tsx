// Ported from Helios TableNode / Workspace Model TableNode: head (name + grey meta line), optional field rows with a key marker.
import { memo } from 'react'
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import type { CanvasNode } from '../SemanticCanvas'

export type TableData = CanvasNode & {
  kindName: string; keyLabel: string; vertical: boolean
  selected: boolean; dimmed: boolean; onPath: boolean; open: boolean
} & Record<string, unknown>

export const TableNode = memo(function TableNode({ data }: NodeProps<Node<TableData>>) {
  const cls = `pf-table-node k-${data.kind}${data.selected ? ' selected' : ''}${data.onPath ? ' s-hit' : ''}${data.dimmed ? ' dimmed' : ''}${data.open ? ' open' : ''}`
  const meta = [data.badge, data.sub].filter(Boolean).join(' · ')
  return <div className={cls} data-node-kind={data.kind} title={data.sub ? `${data.label}\n${data.sub}` : data.label}>
    <Handle type="target" position={data.vertical ? Position.Top : Position.Left} />
    <div className="pf-table-head">
      <strong>{data.label}</strong>
      <span className="sc-meta"><span className="sc-meta-text">{meta}</span><span className="sc-badge">{data.kindName}</span></span>
    </div>
    {data.open && data.fields && <ul className="pf-table-fields">{data.fields.map(f =>
      <li key={f}><span>{f}</span>{data.keys?.includes(f) && <em>{data.keyLabel}</em>}</li>)}</ul>}
    <Handle type="source" position={data.vertical ? Position.Bottom : Position.Right} />
  </div>
})
