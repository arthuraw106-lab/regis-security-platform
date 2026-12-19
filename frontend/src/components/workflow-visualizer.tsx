"use client";

import React, { useMemo, useCallback, useEffect, useState } from "react";
import ReactFlow, {
  Node,
  Edge,
  Background,
  Controls,
  MiniMap,
  Handle,
  Position,
  MarkerType,
  useReactFlow,
  addEdge,
  Connection,
  applyNodeChanges,
  applyEdgeChanges,
  NodeChange,
  EdgeChange,
  ConnectionLineType,
  EdgeProps,
  SmoothStepEdge,
} from "react-flow-renderer";
import "react-flow-renderer/dist/style.css";

import {
  Loader2,
  CheckCircle,
  XCircle,
  AlertCircle,
  PlayCircle,
  PauseCircle,
  GitBranch,
  Search,
  Shield,
  Layers,
  RefreshCw,
  Zap,
} from "lucide-react";
import { cn } from "@/lib/utils";

export interface WorkflowNodeData {
  label: string;
  nodeType: "skill" | "verification" | "aggregation" | "task" | "conditional" | "parallel";
  skillName?: string;
  status: "pending" | "waiting" | "scheduled" | "running" | "completed" | "failed" | "cancelled" | "skipped";
  error?: string;
  output?: Record<string, unknown>;
  config?: Record<string, unknown>;
  dependsOn: string[];
}

export interface WorkflowEdgeData {
  animated?: boolean;
}

export type WorkflowNode = Node<WorkflowNodeData>;
export type WorkflowEdge = Edge<WorkflowEdgeData>;

const NODE_TYPE_ICONS: Record<string, React.ReactNode> = {
  skill: <GitBranch className="w-4 h-4" />,
  verification: <Shield className="w-4 h-4" />,
  aggregation: <Layers className="w-4 h-4" />,
  task: <PlayCircle className="w-4 h-4" />,
  conditional: <Search className="w-4 h-4" />,
  parallel: <Zap className="w-4 h-4" />,
};

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-gray-100 border-gray-300 text-gray-700",
  waiting: "bg-blue-50 border-blue-200 text-blue-700",
  scheduled: "bg-yellow-50 border-yellow-200 text-yellow-700",
  running: "bg-blue-50 border-blue-200 text-blue-700 animate-pulse",
  completed: "bg-green-50 border-green-200 text-green-700",
  failed: "bg-red-50 border-red-200 text-red-700",
  cancelled: "bg-gray-50 border-gray-200 text-gray-500",
  skipped: "bg-gray-50 border-gray-200 text-gray-400",
};

const STATUS_ICONS: Record<string, React.ReactNode> = {
  pending: <span className="w-2 h-2 rounded-full bg-gray-400" />,
  waiting: <span className="w-2 h-2 rounded-full bg-blue-400 animate-pulse" />,
  scheduled: <span className="w-2 h-2 rounded-full bg-yellow-400" />,
  running: <Loader2 className="w-4 h-4 animate-spin text-blue-500" />,
  completed: <CheckCircle className="w-4 h-4 text-green-500" />,
  failed: <XCircle className="w-4 h-4 text-red-500" />,
  cancelled: <AlertCircle className="w-4 h-4 text-gray-500" />,
  skipped: <PauseCircle className="w-4 h-4 text-gray-400" />,
};

interface WorkflowNodeProps {
  data: WorkflowNodeData;
  selected?: boolean;
}

export function WorkflowNodeComponent({ data, selected }: WorkflowNodeProps) {
  const { label, nodeType, skillName, status, error, dependsOn } = data;
  const Icon = NODE_TYPE_ICONS[nodeType] || <GitBranch className="w-4 h-4" />;
  const StatusIcon = STATUS_ICONS[status];
  const statusClass = STATUS_COLORS[status] || STATUS_COLORS.pending;

  return (
    <div
      className={cn(
        "relative min-w-[180px] max-w-[280px] rounded-lg border p-3 transition-all duration-200",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500",
        statusClass,
        selected && "ring-2 ring-blue-500 shadow-lg"
      )}
      style={{ boxShadow: selected ? "0 10px 40px -10px rgba(0,0,0,0.3)" : undefined }}
    >
      <div className="absolute -top-2 -right-2 flex items-center gap-1">
        {StatusIcon}
      </div>

      <div className="flex items-center gap-2 mb-2">
        <span className="inline-flex items-center justify-center w-6 h-6 rounded bg-primary/10 text-primary">
          {Icon}
        </span>
        <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
          {nodeType}
        </span>
      </div>

      <h3 className="font-semibold text-sm truncate">{label}</h3>

      {skillName && (
        <p className="text-xs text-muted-foreground font-mono mt-1 truncate">{skillName}</p>
      )}

      {dependsOn.length > 0 && (
        <div className="mt-2 pt-2 border-t border-current/20">
          <p className="text-xs text-muted-foreground">
            Depends on: <span className="font-mono">{dependsOn.join(", ")}</span>
          </p>
        </div>
      )}

      {error && (
        <div className="mt-2 p-2 rounded bg-red-50 border border-red-200">
          <p className="text-xs text-red-700 flex items-center gap-1">
            <AlertCircle className="w-3 h-3" />
            {error}
          </p>
        </div>
      )}

      <Handle type="target" position={Position.Top} className="w-3 h-3 bg-primary" />
      <Handle type="source" position={Position.Bottom} className="w-3 h-3 bg-primary" />
    </div>
  );
}

// Custom edge component for animated edges
function AnimatedSmoothStepEdge(props: EdgeProps<WorkflowEdgeData>) {
  return (
    <SmoothStepEdge
      {...props}
      markerEnd="arrowclosed"
      style={{ 
        strokeWidth: 2, 
        strokeDasharray: props.animated ? "5,5" : undefined,
        strokeDashoffset: props.animated ? 0 : undefined,
      }}
    />
  );
}

interface WorkflowVisualizerProps {
  initialNodes: WorkflowNode[];
  initialEdges: WorkflowEdge[];
  onNodeClick?: (node: WorkflowNode) => void;
  onEdgeClick?: (edge: WorkflowEdge) => void;
  selectedNodeId?: string;
  className?: string;
  showMiniMap?: boolean;
  showControls?: boolean;
  showBackground?: boolean;
  fitView?: boolean;
  layoutDirection?: "TB" | "LR";
}

export function WorkflowVisualizer({
  initialNodes,
  initialEdges,
  onNodeClick,
  onEdgeClick,
  selectedNodeId,
  className,
  showMiniMap = true,
  showControls = true,
  showBackground = true,
  fitView = true,
  layoutDirection = "TB",
}: WorkflowVisualizerProps) {
  const [nodes, setNodes] = useState<WorkflowNode[]>(initialNodes);
  const [edges, setEdges] = useState<WorkflowEdge[]>(initialEdges);

  const { fitView: doFitView } = useReactFlow();

  const nodeTypes = useMemo(
    () => ({
      workflow: WorkflowNodeComponent,
    }),
    []
  );

  const edgeTypes = useMemo(
    () => ({
      smoothstep: AnimatedSmoothStepEdge,
      default: AnimatedSmoothStepEdge,
    }),
    []
  );

  const onNodesChange = useCallback(
    (changes: NodeChange[]) => {
      setNodes((nds) => applyNodeChanges(changes, nds));
    },
    []
  );

  const onEdgesChange = useCallback(
    (changes: EdgeChange[]) => {
      setEdges((eds) => applyEdgeChanges(changes, eds));
    },
    []
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      setEdges((eds) => addEdge({ ...connection, type: "smoothstep" }, eds));
    },
    []
  );

  const handleNodeClick = useCallback(
    (_event: React.MouseEvent, node: WorkflowNode) => {
      onNodeClick?.(node);
    },
    [onNodeClick]
  );

  const handleEdgeClick = useCallback(
    (_event: React.MouseEvent, edge: WorkflowEdge) => {
      onEdgeClick?.(edge);
    },
    [onEdgeClick]
  );

  // Fit view on mount if needed
  useEffect(() => {
    if (fitView) {
      doFitView({ duration: 500 });
    }
  }, [doFitView, fitView]);

  // Update when initial nodes/edges change
  useEffect(() => {
    setNodes(initialNodes);
  }, [initialNodes]);

  useEffect(() => {
    setEdges(initialEdges);
  }, [initialEdges]);

  return (
    <div className={cn("w-full h-full", className)}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        onNodeClick={handleNodeClick}
        onEdgeClick={handleEdgeClick}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        connectionLineType={ConnectionLineType.SmoothStep}
        fitView={false}
        attributionPosition="bottom-left"
      >
        {showBackground && <Background color="#e5e7eb" gap={16} />}
        {showControls && <Controls />}
        {showMiniMap && (
          <MiniMap
            nodeColor={(node: WorkflowNode) => {
              const data = node.data as WorkflowNodeData;
              return data.status === "completed"
                ? "#22c55e"
                : data.status === "failed"
                ? "#ef4444"
                : data.status === "running"
                ? "#3b82f6"
                : "#94a3b8";
            }}
            maskColor="rgba(0,0,0,0.1)"
          />
        )}
      </ReactFlow>
    </div>
  );
}

// Helper to convert backend nodes to frontend format
export function convertBackendNodes(
  backendNodes: Array<{
    node_id: string;
    name: string;
    node_type: string;
    skill_name: string | null;
    params: Record<string, unknown>;
    depends_on: string[];
    status: string;
    error: string | null;
    output: Record<string, unknown> | null;
  }>
): WorkflowNode[] {
  return backendNodes.map((n, index) => ({
    id: n.node_id,
    position: { x: (index % 4) * 300, y: Math.floor(index / 4) * 200 },
    type: "workflow",
    data: {
      label: n.name,
      nodeType: n.node_type as WorkflowNodeData["nodeType"],
      skillName: n.skill_name || undefined,
      status: n.status as WorkflowNodeData["status"],
      error: n.error || undefined,
      output: n.output || undefined,
      config: n.params,
      dependsOn: n.depends_on,
    },
  }));
}

// Helper to convert backend edges to frontend format
export function convertBackendEdges(
  backendEdges: Array<{ from: string; to: string }>
): WorkflowEdge[] {
  return backendEdges.map((e, i) => ({
    id: `edge-${i}`,
    source: e.from,
    target: e.to,
    type: "smoothstep",
    animated: true,
    style: { strokeWidth: 2 },
    markerEnd: "arrowclosed",
  }));
}