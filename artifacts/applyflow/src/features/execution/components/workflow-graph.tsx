import { memo, useMemo } from 'react';
import { Background, Controls, Handle, MarkerType, Position, ReactFlow, type Edge, type Node, type NodeProps } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { statusLabel } from '@/lib/analysis';
import { cn } from '@/lib/utils';
import { computeLayout } from '../layout';
import { fmtMs } from '../format';
import { StatusGlyph, statusRing } from './status-glyph';

export type GraphStep = { key: string; title: string; purpose: string; dependencies: string[]; status: string; attempts: number; durationMs: number | null; checkpoint: boolean; errorCode?: string | null };

type StepNodeData = GraphStep & { index: number; selected: boolean; current: boolean; onSelect: (k: string) => void };
type StepNodeT = Node<StepNodeData, 'step'>;

const StepNode = memo(function StepNode({ data }: NodeProps<StepNodeT>) {
  return (
    <div className="w-[212px]">
      <Handle type="target" position={Position.Left} isConnectable={false} className="!h-1.5 !w-1.5 !border-0 !bg-border" />
      <button
        type="button"
        onClick={() => data.onSelect(data.key)}
        aria-pressed={data.selected}
        aria-label={`Step ${data.index + 1}, ${data.title}: ${statusLabel(data.status)}${data.purpose ? `, ${data.purpose}` : ''}${data.attempts > 0 ? `, ${data.attempts} attempts` : ''}`}
        data-testid={`node-step-${data.key}`}
        className={cn(
          'nodrag nopan block w-full rounded-lg border-[1.5px] bg-card px-3 py-2.5 text-left shadow-xs transition-[box-shadow,transform] focus-visible:outline-2',
          statusRing(data.status),
          data.selected && 'ring-2 ring-ring ring-offset-2 ring-offset-background',
        )}
      >
        <span className="flex items-center justify-between gap-2">
          <span className="font-mono text-[10px] text-muted-foreground">{String(data.index + 1).padStart(2, '0')}</span>
          {data.current && <span className="rounded bg-accent px-1 font-mono text-[9px] uppercase tracking-wider text-accent-foreground">current</span>}
        </span>
        <span className="mt-0.5 block truncate text-[13px] font-medium">{data.title}</span>
        {data.purpose && <span className="mt-1 line-clamp-2 block text-[10px] leading-snug text-muted-foreground">{data.purpose}</span>}
        <span className="mt-1.5 flex items-center justify-between gap-2 text-[11px]">
          <span className="inline-flex items-center gap-1"><StatusGlyph status={data.status} />{statusLabel(data.status)}</span>
          <span className="font-mono text-muted-foreground">{data.durationMs != null ? fmtMs(data.durationMs) : ''}</span>
        </span>
        {data.errorCode && <span className="mt-1 block truncate font-mono text-[10px] text-destructive">{data.errorCode}</span>}
        {(data.attempts > 0 || data.checkpoint) && (
          <span className="mt-1 flex gap-1.5 font-mono text-[10px] text-muted-foreground">
            {data.attempts > 0 && <span>{data.attempts} {data.attempts === 1 ? 'attempt' : 'attempts'}</span>}
            {data.checkpoint && <span>checkpoint</span>}
          </span>
        )}
      </button>
      <Handle type="source" position={Position.Right} isConnectable={false} className="!h-1.5 !w-1.5 !border-0 !bg-border" />
    </div>
  );
});

const nodeTypes = { step: StepNode };

export function WorkflowGraph({ steps, selectedKey, currentKey, onSelect, label }: {
  steps: GraphStep[]; selectedKey: string | null; currentKey: string | null; onSelect: (k: string) => void; label: string;
}) {
  // Positions depend only on the definition shape, so live updates never move or recenter nodes.
  const shapeKey = steps.map((s) => `${s.key}<${s.dependencies.join(',')}`).join('|');
  const layout = useMemo(() => computeLayout(steps.map((s) => ({ step_key: s.key, dependencies: s.dependencies }))), [shapeKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const nodes: StepNodeT[] = steps.map((s, i) => ({
    id: s.key, type: 'step', position: { x: layout[s.key]?.x ?? i * 250, y: layout[s.key]?.y ?? 0 },
    data: { ...s, index: i, selected: s.key === selectedKey, current: s.key === currentKey, onSelect },
    draggable: false, selectable: false, focusable: false,
  }));
  const keys = new Set(steps.map((s) => s.key));
  const edges: Edge[] = steps.flatMap((s) => s.dependencies.filter((d) => keys.has(d)).map((d) => ({
    id: `${d}->${s.key}`, source: d, target: s.key, type: 'smoothstep',
    markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14 },
    animated: false,
  })));

  return (
    <div className="af-flow h-[380px] w-full md:h-[440px]" role="group" aria-label={label} data-testid="graph-workflow">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.18 }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        zoomOnScroll={false}
        preventScrolling={false}
        panOnScroll={false}
        minZoom={0.4}
        maxZoom={1.6}
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={18} size={1} />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}
