import React, { useEffect } from "react";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  Node,
  Edge
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

interface Props {
  initialNodes: any[];
  initialEdges: any[];
}

export const FlowCanvas: React.FC<Props> = ({ initialNodes, initialEdges }) => {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  useEffect(() => {
    setNodes(
      (initialNodes || []).map((n) => ({
        ...n,
        style: {
          background: "#ffffff",
          border: "1.5px solid #1e3a8a",
          borderRadius: "8px",
          padding: "8px 12px",
          fontSize: "12px",
          fontWeight: 600,
          width: 175
        }
      }))
    );
    setEdges(
      (initialEdges || []).map((e) => ({
        ...e,
        animated: false,
        style: { stroke: "#334155", strokeWidth: 2 }
      }))
    );
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  return (
    <div className="h-[380px] w-full rounded-lg border border-slate-300 bg-white">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        fitView
      >
        <Background />
        <Controls />
        <MiniMap />
      </ReactFlow>
    </div>
  );
};
