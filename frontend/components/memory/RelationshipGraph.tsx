'use client';

import { useMemo, useState } from 'react';
import type { Memory } from '@/types/memory';

interface RelationshipGraphProps {
  memories: Memory[];
}

interface Node {
  id: string;
  label: string;
  x: number;
  y: number;
  type: string;
  size: number;
}

interface Edge {
  from: string;
  to: string;
}

export function RelationshipGraph({ memories }: RelationshipGraphProps) {
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);

  const { nodes, edges } = useMemo(() => {
    const nodeMap = new Map<string, Node>();
    const edgeList: Edge[] = [];

    memories.slice(0, 30).forEach((m, i) => {
      const angle = (i / Math.min(memories.length, 30)) * Math.PI * 2;
      const radius = 80 + (m.importance / 5) * 20;
      const x = 140 + Math.cos(angle) * radius;
      const y = 110 + Math.sin(angle) * radius;

      nodeMap.set(m.id, {
        id: m.id,
        label: m.content.slice(0, 20) + (m.content.length > 20 ? '...' : ''),
        x,
        y,
        type: m.category,
        size: 3 + m.importance * 0.6,
      });

      m.related_ids.forEach((rid) => {
        if (nodeMap.has(rid)) {
          edgeList.push({ from: m.id, to: rid });
        }
      });
    });

    return { nodes: Array.from(nodeMap.values()), edges: edgeList };
  }, [memories]);

  if (nodes.length === 0) {
    return (
      <div className="flex h-[230px] items-center justify-center">
        <p className="text-[12px] text-white/20">Not enough data to show connections</p>
      </div>
    );
  }

  const connectedToHovered = new Set<string>();
  if (hoveredNode) {
    edges.forEach((e) => {
      if (e.from === hoveredNode) connectedToHovered.add(e.to);
      if (e.to === hoveredNode) connectedToHovered.add(e.from);
    });
  }

  return (
    <div className="memory-scale-in rounded-xl border border-white/[0.04] bg-white/[0.02] p-4">
      <svg viewBox="0 0 280 220" className="w-full" style={{ height: '220px' }}>
        {edges.map((e, i) => {
          const fromNode = nodes.find((n) => n.id === e.from);
          const toNode = nodes.find((n) => n.id === e.to);
          if (!fromNode || !toNode) return null;
          const isHighlighted = hoveredNode && (e.from === hoveredNode || e.to === hoveredNode);
          return (
            <line
              key={i}
              x1={fromNode.x}
              y1={fromNode.y}
              x2={toNode.x}
              y2={toNode.y}
              stroke={isHighlighted ? 'rgba(139, 124, 248, 0.3)' : 'rgba(255,255,255,0.04)'}
              strokeWidth={isHighlighted ? 1.5 : 0.5}
            />
          );
        })}
        {nodes.map((n) => {
          const isHovered = hoveredNode === n.id;
          const isConnected = connectedToHovered.has(n.id);
          const dimmed = hoveredNode && !isHovered && !isConnected;
          return (
            <g
              key={n.id}
              className="graph-node cursor-pointer"
              onMouseEnter={() => setHoveredNode(n.id)}
              onMouseLeave={() => setHoveredNode(null)}
              style={{
                animationDelay: `${Math.random() * 6}s`,
                opacity: dimmed ? 0.2 : 1,
                transition: 'opacity 200ms ease',
              }}
            >
              <circle
                cx={n.x}
                cy={n.y}
                r={isHovered ? n.size + 1.5 : n.size}
                fill={isHovered ? 'rgba(139, 124, 248, 0.5)' : 'rgba(255,255,255,0.12)'}
                style={{ transition: 'r 200ms ease, fill 200ms ease' }}
              />
              {isHovered && (
                <text
                  x={n.x}
                  y={n.y - n.size - 5}
                  textAnchor="middle"
                  className="fill-white/50"
                  style={{ fontSize: '8px', fontFamily: 'var(--font-sans)' }}
                >
                  {n.label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
