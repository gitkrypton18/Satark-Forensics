"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph3D, { type ForceGraphMethods } from "react-force-graph-3d";
import SpriteText from "three-spritetext";
import type { GraphData, GraphNode } from "@/lib/api";
import { KIND_COLOR, RISK_RING } from "@/components/graph/graph-view";

/** WebGL force graph (Three.js). Loaded only on demand; reports failure so the caller can fall back to 2D. */
export default function Graph3D({ data, selected, onSelect, height, onFail }: {
  data: GraphData; selected: string | null; onSelect: (node: GraphNode | null) => void; height: number; onFail: () => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const fg = useRef<ForceGraphMethods | undefined>(undefined);
  const graphData = useMemo(() => ({
    nodes: data.nodes.map((n) => ({ ...n })),
    links: data.edges.map((e) => ({ source: e.source, target: e.target, weight: e.weight })),
  }), [data]);

  useEffect(() => {
    const on = (event: ErrorEvent) => { if (/webgl|three/i.test(event.message)) onFail(); };
    window.addEventListener("error", on);
    return () => window.removeEventListener("error", on);
  }, [onFail]);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const watch = new ResizeObserver(([entry]) => setWidth(Math.max(200, Math.round(entry.contentRect.width))));
    watch.observe(el);
    return () => watch.disconnect();
  }, []);

  return (
    <div ref={box} className="size-full">
      <ForceGraph3D
        ref={fg}
        onEngineStop={() => fg.current?.zoomToFit(400, 60)}
        cooldownTicks={120}
        graphData={graphData}
        width={width}
        height={height}
        backgroundColor="rgba(0,0,0,0)"
        nodeLabel={(n) => `${(n as GraphNode).role ?? (n as GraphNode).kind}: ${(n as GraphNode).label}`}
        nodeColor={(n) => ((n as GraphNode).id === selected ? "#ffffff" : (n as GraphNode).risk ? RISK_RING[(n as GraphNode).risk as string] : KIND_COLOR[(n as GraphNode).kind] ?? "#6b7280")}
        nodeVal={(n) => 2 + Math.min(((n as GraphNode).jobs ?? 1) * 2, 14)}
        nodeThreeObjectExtend
        nodeThreeObject={(n) => {
          const node = n as GraphNode;
          if (!(node.id === selected || (node.jobs ?? 0) >= 2)) return undefined as never;
          const sprite = new SpriteText(node.label.length > 28 ? `${node.label.slice(0, 27)}…` : node.label, 3, "#e5e7eb");
          sprite.position.set(0, 7, 0);
          return sprite;
        }}
        linkColor={() => "#64748b"}
        linkOpacity={0.5}
        linkDirectionalParticles={(l) => Math.min(((l as { weight: number }).weight ?? 1), 3)}
        linkDirectionalParticleWidth={1.2}
        onNodeClick={(n) => onSelect(n as GraphNode)}
        onBackgroundClick={() => onSelect(null)}
        showNavInfo={false}
      />
    </div>
  );
}
