// Ported from the Workspace RoutedEdge: quadratic curve through the dagre bend points, straight into the target.
import { BaseEdge, type EdgeProps } from '@xyflow/react'
import type { Pt } from './layout'

export function RoutedEdge({ id, sourceX, sourceY, targetX, targetY, data, markerEnd, style, interactionWidth, label, labelStyle, labelBgStyle, labelBgPadding, labelBgBorderRadius }: EdgeProps) {
  const points: Pt[] = [{ x: sourceX, y: sourceY }, ...((data?.points as Pt[] | undefined) || []), { x: targetX, y: targetY }]
  let path = `M ${points[0].x},${points[0].y}`
  for (let i = 1; i < points.length - 1; i++) {
    const mid = { x: (points[i].x + points[i + 1].x) / 2, y: (points[i].y + points[i + 1].y) / 2 }
    path += ` Q ${points[i].x},${points[i].y} ${mid.x},${mid.y}`
  }
  path += ` L ${targetX},${targetY}`
  const at = points[Math.floor((points.length - 1) / 2)], next = points[Math.floor((points.length - 1) / 2) + 1]
  return <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} interactionWidth={interactionWidth}
    label={label} labelX={(at.x + next.x) / 2} labelY={(at.y + next.y) / 2}
    labelStyle={labelStyle} labelBgStyle={labelBgStyle} labelBgPadding={labelBgPadding} labelBgBorderRadius={labelBgBorderRadius} />
}
