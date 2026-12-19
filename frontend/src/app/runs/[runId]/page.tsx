"use client";

import React, { useEffect, useState, useMemo, useCallback } from "react";
import { Layout } from "@/components/layout/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import {
  Search,
  Play,
  Pause,
  RefreshCw,
  Filter,
  ChevronDown,
  ChevronUp,
  MoreHorizontal,
  Eye,
  Settings,
  Download,
  Loader2,
  CheckCircle,
  XCircle,
  AlertCircle,
  AlertTriangle,
  Info,
  Wifi,
  WifiOff,
  RotateCcw,
  Share2,
  Trash2,
  Edit,
  Copy,
  Terminal,
  FileText,
  GitBranch,
  Shield,
  Layers,
  Zap,
  Clock,
  DollarSign,
  Activity,
  X,
} from "lucide-react";
import { useLocale } from "@/components/providers/locale-provider";
import { cn } from "@/lib/utils";
import { useCurrentProject } from "@/components/providers/project-provider";
import { useTaskRunWithRealtime, useTaskRunNodes, usePlanNode, useNodeAttempts, useCancelTaskRun, usePauseTaskRun, useResumeTaskRun } from "@/api/hooks";
import { useRealtimeStore } from "@/stores/realtime-store";
import { WorkflowVisualizer, convertBackendNodes, convertBackendEdges, type WorkflowNode, type WorkflowEdge } from "@/components/workflow-visualizer";
import { RelativeTime } from "@/components/ui/relative-time";

const STATUS_LABELS: Record<string, string> = {
  pending: "Pending",
  waiting: "Waiting",
  scheduled: "Scheduled",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
  skipped: "Skipped",
};

const STATUS_BADGE_VARIANTS: Record<string, "default" | "secondary" | "destructive" | "outline" | "success" | "warning" | "info"> = {
  pending: "secondary",
  waiting: "warning",
  scheduled: "warning",
  running: "default",
  completed: "success",
  failed: "destructive",
  cancelled: "destructive",
  skipped: "secondary",
};

const getNodeIcon = (nodeType: string) => {
  switch (nodeType) {
    case "skill": return <GitBranch className="w-4 h-4" />;
    case "verification": return <Shield className="w-4 h-4" />;
    case "aggregation": return <Layers className="w-4 h-4" />;
    default: return <Activity className="w-4 h-4" />;
  }
};

const getStatusBadge = (status: string) => (
  <Badge variant={STATUS_BADGE_VARIANTS[status] || "outline"}>
    {STATUS_LABELS[status] || status}
  </Badge>
);

interface BackendNode {
  id: string;
  project_id: string;
  task_run_id: string;
  node_id: string;
  node_type: string;
  skill_name: string | null;
  skill_version: string | null;
  params: Record<string, unknown>;
  depends_on: string[];
  max_retries: number;
  retry_delay_ms: number;
  timeout_ms: number;
  status: string;
  output: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  attempt_count: number;
  created_at: string;
  updated_at: string;
}

interface BackendAttempt {
  id: string;
  project_id: string;
  task_run_id: string;
  node_id: string;
  attempt_number: number;
  status: string;
  input_params: Record<string, unknown>;
  output: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  executor: string | null;
  mcp_token_id: string | null;
  sandbox_id: string | null;
  created_at: string;
  updated_at: string;
}

interface BackendTaskRun {
  id: string;
  project_id: string;
  task_id: string;
  plan_snapshot: Record<string, unknown>;
  status: string;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  budget_used_usd: number;
  triggered_by: string | null;
  trigger_type: string | null;
  created_at: string;
  updated_at: string;
}

function convertBackendNodeToVisualizer(node: BackendNode): WorkflowNode {
  return {
    id: node.node_id,
    type: "workflow",
    position: { x: 0, y: 0 }, // Will be auto-laid out
    data: {
      label: node.skill_name || node.node_id,
      nodeType: node.node_type as "skill" | "verification" | "aggregation" | "task" | "conditional" | "parallel",
      skillName: node.skill_name || undefined,
      status: node.status as "pending" | "waiting" | "scheduled" | "running" | "completed" | "failed" | "cancelled" | "skipped",
      error: node.error || undefined,
      output: node.output || undefined,
      config: node.params,
      dependsOn: node.depends_on,
    },
  };
}

function convertBackendAttemptToVisualizer(attempt: BackendAttempt) {
  return attempt;
}

export default function RunDetailPage({ params }: { params: { runId: string } }) {
  const { t, locale } = useLocale();
  const [selectedNode, setSelectedNode] = useState<WorkflowNode | null>(null);
  const [activeTab, setActiveTab] = useState("graph");
  const currentProject = useCurrentProject();
  const projectId = currentProject?.id || "";

  // Use the real API hooks
  const taskRunQuery = useTaskRunWithRealtime(projectId, params.runId);
  const nodesQuery = useTaskRunNodes(projectId, params.runId);
  const cancelMutation = useCancelTaskRun(projectId);
  const pauseMutation = usePauseTaskRun(projectId);
  const resumeMutation = useResumeTaskRun(projectId);

  const { isConnected, connectionError, loading: taskRunLoading, error: taskRunError, data: taskRunData } = taskRunQuery;
  const { data: nodesData, loading: nodesLoading, error: nodesError } = nodesQuery;

  // Get state from store (for realtime updates)
  const events = useRealtimeStore((state) => state.events);
  const taskRuns = useRealtimeStore((state) => state.taskRuns);
  const nodesStore = useRealtimeStore((state) => state.nodes);
  const attemptsStore = useRealtimeStore((state) => state.attempts);

  // Get current task run (from realtime store or query)
  const currentTaskRun = taskRuns.get(params.runId) || taskRunData;

  // Convert nodes for visualizer
  const visualizerNodes = useMemo(() => {
    if (!nodesData) return [];
    return (nodesData as BackendNode[]).map(convertBackendNodeToVisualizer);
  }, [nodesData]);

  const visualizerEdges = useMemo(() => {
    if (!nodesData) return [];
    const edges: WorkflowEdge[] = [];
    (nodesData as BackendNode[]).forEach((node) => {
      node.depends_on.forEach((dep) => {
        edges.push({ id: `${dep}-${node.node_id}`, source: dep, target: node.node_id });
      });
    });
    return edges;
  }, [nodesData]);

  // Get attempts for selected node
  const attemptsQuery = useNodeAttempts(projectId || "proj-1", params.runId, selectedNode?.id || "");
  const { data: attemptsData } = attemptsQuery;

  // Connect on mount
  useEffect(() => {
    // The useTaskRunWithRealtime hook auto-connects
    // We just need to ensure projectId is set
    // In a real app, projectId would come from context or URL
  }, [params.runId]);

  const handleNodeClick = useCallback((node: WorkflowNode) => {
    setSelectedNode(node);
    setActiveTab("details");
  }, []);

  const handleCancel = useCallback(async () => {
    if (confirm("Are you sure you want to cancel this task run?")) {
      await cancelMutation.mutateAsync(params.runId);
    }
  }, [cancelMutation, params.runId]);

  const handlePause = useCallback(async () => {
    await pauseMutation.mutateAsync(params.runId);
  }, [pauseMutation, params.runId]);

  const handleResume = useCallback(async () => {
    await resumeMutation.mutateAsync(params.runId);
  }, [resumeMutation, params.runId]);

  // Loading state
  if (taskRunLoading || nodesLoading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-[60vh]">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
        </div>
      </Layout>
    );
  }

  // Error state
  if (taskRunError || nodesError) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-[60vh] text-center">
          <AlertCircle className="w-12 h-12 text-destructive mx-auto mb-4" />
          <h2 className="text-xl font-semibold">Failed to load task run</h2>
          <p className="text-muted-foreground mt-2">
            {taskRunError?.message || nodesError?.message || "Unknown error"}
          </p>
          <Button onClick={() => taskRunQuery.refetch()} className="mt-4">
            <RotateCcw className="w-4 h-4 mr-2" /> Retry
          </Button>
        </div>
      </Layout>
    );
  }

  if (!currentTaskRun) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-[60vh] text-center">
          <AlertCircle className="w-12 h-12 text-destructive mx-auto mb-4" />
          <h2 className="text-xl font-semibold">Task run not found</h2>
          <p className="text-muted-foreground mt-2">The requested task run could not be found.</p>
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Task Run: {params.runId}</h1>
            <p className="text-muted-foreground">Task: {currentTaskRun.task_id} • Project: {currentTaskRun.project_id}</p>
          </div>
          <div className="flex items-center gap-3">
            <div className={cn("flex items-center gap-2 px-3 py-1 rounded-lg border", isConnected ? "bg-green-50 border-green-200 text-green-700" : "bg-red-50 border-red-200 text-red-700")}>
              {isConnected ? <Wifi className="w-4 h-4" /> : <WifiOff className="w-4 h-4" />}
              <span className="text-sm font-medium">{isConnected ? "Connected" : "Disconnected"}</span>
            </div>
            <Badge variant={STATUS_BADGE_VARIANTS[currentTaskRun.status] || "outline"} className="text-sm">
              <span className="flex items-center gap-1">
                {currentTaskRun.status === "running" && <Loader2 className="w-3 h-3 animate-spin" />}
                {currentTaskRun.status === "completed" && <CheckCircle className="w-3 h-3" />}
                {currentTaskRun.status === "failed" && <XCircle className="w-3 h-3" />}
                {STATUS_LABELS[currentTaskRun.status] || currentTaskRun.status}
              </span>
            </Badge>
            {currentTaskRun.status === "running" && (
              <>
                <Button variant="outline" size="icon" title="Pause" onClick={handlePause}>
                  <Pause className="h-4 w-4" />
                </Button>
                <Button variant="outline" size="icon" title="Cancel" onClick={handleCancel}>
                  <XCircle className="h-4 w-4" />
                </Button>
              </>
            )}
            {currentTaskRun.status === "paused" && (
              <Button variant="outline" size="icon" title="Resume" onClick={handleResume}>
                <Play className="h-4 w-4" />
              </Button>
            )}
            <Button variant="outline" size="icon" title="Refresh" onClick={() => { taskRunQuery.refetch(); nodesQuery.refetch(); }}>
              <RefreshCw className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="icon" title="Share">
              <Share2 className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Connection Error */}
        {connectionError && (
          <Card className="border-red-200 bg-red-50">
            <CardContent className="flex items-center gap-3 p-4">
              <AlertTriangle className="w-5 h-5 text-red-500" />
              <span className="text-red-700">{connectionError.message}</span>
              <Button variant="ghost" size="sm" onClick={() => { taskRunQuery.refetch(); nodesQuery.refetch(); }}>
                <RotateCcw className="w-3 h-3 mr-1" /> Retry
              </Button>
            </CardContent>
          </Card>
        )}

        {/* Tabs */}
        <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
          <TabsList className="grid w-full grid-cols-4">
            <TabsTrigger value="graph">
              <GitBranch className="w-4 h-4 mr-2" /> Graph
            </TabsTrigger>
            <TabsTrigger value="nodes">
              <Layers className="w-4 h-4 mr-2" /> Nodes
            </TabsTrigger>
            <TabsTrigger value="attempts">
              <Activity className="w-4 h-4 mr-2" /> Attempts
            </TabsTrigger>
            <TabsTrigger value="events">
              <Terminal className="w-4 h-4 mr-2" /> Events
            </TabsTrigger>
          </TabsList>

          {/* Graph Tab */}
          <TabsContent value="graph" className="space-y-4">
            <Card className="h-[600px]">
              <CardHeader>
                <CardTitle>Execution Graph</CardTitle>
              </CardHeader>
              <CardContent className="h-full p-0">
                <WorkflowVisualizer
                  initialNodes={visualizerNodes}
                  initialEdges={visualizerEdges}
                  onNodeClick={handleNodeClick}
                  showMiniMap
                  showControls
                  showBackground
                  fitView
                />
              </CardContent>
            </Card>

            {/* Selected Node Details */}
            {selectedNode && (
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle className="flex items-center gap-2">
                    {getNodeIcon(selectedNode.data.nodeType)}
                    {selectedNode.data.label}
                  </CardTitle>
                  <Button variant="ghost" size="icon" onClick={() => setSelectedNode(null)}>
                    <X className="w-4 h-4" />
                  </Button>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div className="p-3 rounded-lg bg-muted/50">
                      <p className="text-xs text-muted-foreground">Status</p>
                      <p className="font-medium">{getStatusBadge(selectedNode.data.status)}</p>
                    </div>
                    <div className="p-3 rounded-lg bg-muted/50">
                      <p className="text-xs text-muted-foreground">Type</p>
                      <p className="font-medium capitalize">{selectedNode.data.nodeType}</p>
                    </div>
                    {selectedNode.data.skillName && (
                      <div className="p-3 rounded-lg bg-muted/50">
                        <p className="text-xs text-muted-foreground">Skill</p>
                        <p className="font-mono text-sm">{selectedNode.data.skillName}</p>
                      </div>
                    )}
                    <div className="p-3 rounded-lg bg-muted/50">
                      <p className="text-xs text-muted-foreground">Dependencies</p>
                      <p className="font-medium">{selectedNode.data.dependsOn.length}</p>
                    </div>
                  </div>

                  {selectedNode.data.error && (
                    <div className="p-3 rounded-lg bg-red-50 border border-red-200">
                      <p className="text-sm text-red-700 flex items-center gap-2">
                        <AlertCircle className="w-4 h-4" />
                        <strong>Error:</strong> {selectedNode.data.error}
                      </p>
                    </div>
                  )}

                  {selectedNode.data.output && (
                    <div>
                      <p className="text-sm font-medium mb-2">Output</p>
                      <pre className="p-3 rounded-lg bg-muted/50 text-xs overflow-auto max-h-64">
                        {JSON.stringify(selectedNode.data.output, null, 2)}
                      </pre>
                    </div>
                  )}

                  {selectedNode.data.config && (
                    <div>
                      <p className="text-sm font-medium mb-2">Configuration</p>
                      <pre className="p-3 rounded-lg bg-muted/50 text-xs overflow-auto max-h-64">
                        {JSON.stringify(selectedNode.data.config, null, 2)}
                      </pre>
                    </div>
                  )}
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Nodes Tab */}
          <TabsContent value="nodes" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>Plan Nodes</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Name</TableHead>
                        <TableHead>Type</TableHead>
                        <TableHead>Skill</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Depends On</TableHead>
                        <TableHead>Duration</TableHead>
                        <TableHead className="text-right">Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {nodesData ? (nodesData as BackendNode[]).map((node) => (
                        <TableRow key={node.node_id}>
                          <TableCell className="font-medium">{node.skill_name || node.node_id}</TableCell>
                          <TableCell>
                            <Badge variant="outline" className="gap-1">
                              {getNodeIcon(node.node_type)}
                              {node.node_type}
                            </Badge>
                          </TableCell>
                          <TableCell className="font-mono text-sm">{node.skill_name || "-"}</TableCell>
                          <TableCell>{getStatusBadge(node.status)}</TableCell>
                          <TableCell className="font-mono text-sm">{node.depends_on.join(", ") || "-"}</TableCell>
                          <TableCell className="tabular-nums">
                            {node.started_at && node.completed_at
                              ? `${((new Date(node.completed_at).getTime() - new Date(node.started_at).getTime()) / 1000).toFixed(1)}s`
                              : node.started_at
                              ? "Running..."
                              : "-"}
                          </TableCell>
                          <TableCell className="text-right">
                            <Button variant="ghost" size="icon" onClick={() => handleNodeClick(visualizerNodes.find(n => n.id === node.node_id)!)} disabled={!visualizerNodes.find(n => n.id === node.node_id)}>
                              <Eye className="h-4 w-4" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      )) : (
                        <TableRow>
                          <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">
                            No nodes found
                          </TableCell>
                        </TableRow>
                      )}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Attempts Tab */}
          <TabsContent value="attempts" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>Execution Attempts</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Node</TableHead>
                        <TableHead>Attempt</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Executor</TableHead>
                        <TableHead>Duration</TableHead>
                        <TableHead>Started</TableHead>
                        <TableHead>Completed</TableHead>
                        <TableHead className="text-right">Output</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {attemptsData ? (attemptsData as BackendAttempt[]).map((attempt) => (
                        <TableRow key={attempt.id}>
                          <TableCell>{attempt.node_id}</TableCell>
                          <TableCell className="tabular-nums">#{attempt.attempt_number}</TableCell>
                          <TableCell>{getStatusBadge(attempt.status)}</TableCell>
                          <TableCell className="font-mono text-sm">{attempt.executor || "-"}</TableCell>
                          <TableCell className="tabular-nums">
                            {attempt.duration_ms ? `${(attempt.duration_ms / 1000).toFixed(1)}s` : "-"}
                          </TableCell>
                          <TableCell>{attempt.started_at ? <RelativeTime date={attempt.started_at} locale={locale} showTimeOnly /> : "−"}</TableCell>
                          <TableCell>
                            {attempt.completed_at
                              ? <RelativeTime date={attempt.completed_at} locale={locale} showTimeOnly />
                              : "−"}
                          </TableCell>
                          <TableCell className="text-right">
                            {attempt.output && (
                              <Button variant="ghost" size="icon" title="View Output">
                                <FileText className="h-4 w-4" />
                              </Button>
                            )}
                          </TableCell>
                        </TableRow>
                      )) : (
                        <TableRow>
                          <TableCell colSpan={8} className="text-center py-8 text-muted-foreground">
                            No attempts found
                          </TableCell>
                        </TableRow>
                      )}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Events Tab */}
          <TabsContent value="events" className="space-y-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>Realtime Events</CardTitle>
                <Badge variant="outline">{events.length} events</Badge>
              </CardHeader>
              <CardContent>
                <div className="max-h-[400px] overflow-y-auto space-y-2">
                  {events.length === 0 ? (
                    <div className="text-center py-8 text-muted-foreground">
                      <Terminal className="w-12 h-12 mx-auto mb-4 opacity-50" />
                      <p>No events yet. Events will appear here in real-time.</p>
                    </div>
                  ) : (
                    events.slice().reverse().map((event, index) => (
                      <div
                        key={`${event.sequence}-${index}`}
                        className="p-3 rounded-lg bg-muted/50 border border-muted/50 text-sm font-mono"
                      >
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs text-muted-foreground">
                            <RelativeTime date={event.timestamp} locale={locale} showTimeOnly />
                          </span>
                          <Badge variant="outline" className="text-xs">
                            {event.event_type}
                          </Badge>
                          <span className="text-xs text-muted-foreground">
                            Seq: {event.sequence}
                          </span>
                        </div>
                        <pre className="text-xs text-muted-foreground max-h-32 overflow-auto">
                          {JSON.stringify(event.payload, null, 2)}
                        </pre>
                      </div>
                    ))
                  )}
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}