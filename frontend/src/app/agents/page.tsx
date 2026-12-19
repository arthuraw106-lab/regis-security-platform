'use client';

import * as React from 'react';
import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { 
  Bot, Plus, Edit, Trash2, Check, X, Eye, Copy, Download, Upload, ChevronDown, ChevronUp, 
  AlertCircle, CheckCircle, Loader2, GitBranch, Code2, FileText, Search, Filter, 
  Play, Pause, RotateCw, Zap, Shield, Layers, Activity, XCircle, MoreHorizontal 
} from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState, useCallback } from 'react';
import { useCurrentProject } from '@/components/providers/project-provider';
import { 
  useAgents, 
  useCreateAgent, 
  useUpdateAgent, 
  useDeleteAgent,
  useAgentVersions,
  useCreateAgentVersion,
  useValidateAgentVersion,
  useApproveAgentVersion,
  useRetireAgentVersion,
  useAgentRuns,
  useCreateAgentRun,
  useCancelAgentRun,
  useAgent
} from '@/api/hooks';
import { AgentStatus, AgentVersionStatus, AgentRunStatus } from '@/api';
import { toast } from '@/hooks/use-toast';
import { RelativeTime } from '@/components/ui/relative-time';

export const dynamic = 'force-dynamic';

const agentStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  active: 'success',
  draft: 'secondary',
  retired: 'destructive',
};

const versionStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  validating: 'warning',
  valid: 'success',
  invalid: 'destructive',
  approved: 'success',
  draft: 'secondary',
  retired: 'destructive',
};

const runStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  pending: 'secondary',
  running: 'default',
  completed: 'success',
  failed: 'destructive',
  cancelled: 'destructive',
  waiting_approval: 'warning',
};

interface VersionFormData {
  version: string;
  config: Record<string, any>;
}

export default function AgentsPage() {
  const { t, locale } = useLocale();
  const currentProject = useCurrentProject();
  const projectId = currentProject?.id;
  
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [versionDialogOpen, setVersionDialogOpen] = useState(false);
  const [editingVersion, setEditingVersion] = useState(false);
  const [versionForm, setVersionForm] = useState<VersionFormData>({
    version: '',
    config: {
      model: 'gpt-4-turbo',
      systemPrompt: '',
      tools: [],
      skills: [],
      memoryPolicy: 'standard',
      limits: { maxTokens: 4096, maxCost: 10, timeout: 300 },
      schemas: { input: {}, output: {} },
    },
  });
  const [agentVersions, setAgentVersions] = useState<any[]>([]);
  const [agentRuns, setAgentRuns] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState<'agents' | 'versions' | 'runs'>('agents');
  const [runDialogOpen, setRunDialogOpen] = useState(false);
  const [runInput, setRunInput] = useState({ input_data: {} });

  // API hooks
  const { data: agents = [], loading: agentsLoading, error: agentsError, refetch: refetchAgents } = useAgents(projectId || '', 1, 50, statusFilter || undefined);
  const createAgentMutation = useCreateAgent(projectId || '');
  const updateAgentMutation = useUpdateAgent(projectId || '', '');
  const deleteAgentMutation = useDeleteAgent(projectId || '', '');
  const { data: versions = [], loading: versionsLoading, refetch: refetchVersions } = useAgentVersions(selectedAgentId || '', projectId || '');
  const createVersionMutation = useCreateAgentVersion(projectId || '', selectedAgentId || '');
  const validateVersionMutation = useValidateAgentVersion(projectId || '', selectedAgentId || '');
  const approveVersionMutation = useApproveAgentVersion(projectId || '', selectedAgentId || '');
  const retireVersionMutation = useRetireAgentVersion(projectId || '', selectedAgentId || '');
  const { data: runs = [], loading: runsLoading, refetch: refetchRuns } = useAgentRuns(selectedAgentId || '', projectId || '');
  const createRunMutation = useCreateAgentRun(projectId || '', selectedAgentId || '');
  const cancelRunMutation = useCancelAgentRun(projectId || '', selectedAgentId || '');

  // Handlers
  const handleCreateAgent = useCallback(() => {
    setSelectedAgentId(null);
    setVersionForm({
      version: '',
      config: {
        model: 'gpt-4-turbo',
        systemPrompt: '',
        tools: [],
        skills: [],
        memoryPolicy: 'standard',
        limits: { maxTokens: 4096, maxCost: 10, timeout: 300 },
        schemas: { input: {}, output: {} },
      },
    });
    setVersionDialogOpen(true);
    setEditingVersion(false);
    setActiveTab('agents');
  }, []);

  const handleEditAgent = useCallback((agent: any) => {
    setSelectedAgentId(agent.id);
    setVersionForm({
      version: '',
      config: {
        model: agent.current_version || 'gpt-4-turbo',
        systemPrompt: '',
        tools: [],
        skills: [],
        memoryPolicy: 'standard',
        limits: { maxTokens: 4096, maxCost: 10, timeout: 300 },
        schemas: { input: {}, output: {} },
      },
    });
    setVersionDialogOpen(true);
    setEditingVersion(false);
    setActiveTab('agents');
  }, []);

  const handleCreateVersion = useCallback((agent: any) => {
    setSelectedAgentId(agent.id);
    const versionNum = (agent.versions?.length || 0) + 1;
    setVersionForm({
      version: `v${versionNum}.0.0`,
      config: {
        model: 'gpt-4-turbo',
        systemPrompt: '',
        tools: [],
        skills: [],
        memoryPolicy: 'standard',
        limits: { maxTokens: 4096, maxCost: 10, timeout: 300 },
        schemas: { input: {}, output: {} },
      },
    });
    setVersionDialogOpen(true);
    setEditingVersion(true);
    setActiveTab('versions');
  }, []);

  const handleSaveAgent = useCallback(async () => {
    if (!projectId) return;
    
    try {
      if (editingVersion && selectedAgentId) {
        // Create new version
        await createVersionMutation.mutateAsync({ 
          version: versionForm.version, 
          config: versionForm.config 
        });
        toast({ title: t('agents.version_created'), description: t('agents.version_created_desc') });
        refetchVersions();
      } else {
        // Create new agent
        await createAgentMutation.mutateAsync({ 
          name: versionForm.config.name || 'Unnamed Agent', 
          description: versionForm.config.description || '' 
        });
        toast({ title: t('agents.agent_created'), description: t('agents.agent_created_desc') });
        refetchAgents();
      }
      setVersionDialogOpen(false);
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [projectId, editingVersion, selectedAgentId, versionForm, createVersionMutation, createAgentMutation, refetchVersions, refetchAgents, t]);

  const handleValidate = useCallback(async () => {
    if (!selectedAgentId || !versionForm.version) return;
    try {
      await validateVersionMutation.mutateAsync({ version_id: versionForm.version });
      toast({ title: t('agents.validated'), description: t('agents.validated_desc') });
      refetchVersions();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [selectedAgentId, versionForm.version, validateVersionMutation, refetchVersions, t]);

  const handleApprove = useCallback(async (versionId: string) => {
    try {
      await approveVersionMutation.mutateAsync({ version_id: versionId });
      toast({ title: t('agents.approved'), description: t('agents.approved_desc') });
      refetchVersions();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [approveVersionMutation, refetchVersions, t]);

  const handleRetire = useCallback(async (versionId: string) => {
    if (!confirm(t('agents.retire_confirm'))) return;
    try {
      await retireVersionMutation.mutateAsync({ version_id: versionId });
      toast({ title: t('agents.retired'), description: t('agents.retired_desc') });
      refetchVersions();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [retireVersionMutation, refetchVersions, t]);

  const handleRunAgent = useCallback(() => {
    setRunInput({ input_data: {} });
    setRunDialogOpen(true);
  }, []);

  const handleStartRun = useCallback(async () => {
    if (!selectedAgentId) return;
    try {
      await createRunMutation.mutateAsync({ 
        input_data: runInput.input_data,
        version_id: versionForm.version || undefined 
      });
      toast({ title: t('agents.run_started'), description: t('agents.run_started_desc') });
      setRunDialogOpen(false);
      refetchRuns();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [selectedAgentId, runInput, versionForm.version, createRunMutation, refetchRuns, t]);

  const handleCancelRun = useCallback(async (runId: string) => {
    if (!confirm(t('agents.cancel_run_confirm'))) return;
    try {
      await cancelRunMutation.mutateAsync(runId);
      toast({ title: t('agents.run_cancelled'), description: t('agents.run_cancelled_desc') });
      refetchRuns();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [cancelRunMutation, refetchRuns, t]);

  const handleDeleteAgent = useCallback(async (agentId: string) => {
    if (!confirm(t('agents.delete_confirm'))) return;
    try {
      await deleteAgentMutation.mutateAsync(agentId);
      toast({ title: t('agents.deleted'), description: t('agents.deleted_desc') });
      refetchAgents();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [deleteAgentMutation, refetchAgents, t]);

  // Filter agents
  const filteredAgents = agents.filter((agent) => {
    const matchesSearch = agent.name.toLowerCase().includes(search.toLowerCase()) ||
      agent.description?.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = !statusFilter || agent.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  if (!projectId) {
    return (
      <Layout>
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold tracking-tight">{t('agents.title')}</h1>
              <p className="text-muted-foreground">{t('agents.description')}</p>
            </div>
          </div>
          <Card>
            <CardContent className="py-12 text-center">
              <Bot className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
              <h3 className="text-lg font-medium mb-2">{t('agents.no_project')}</h3>
              <p className="text-muted-foreground">{t('agents.select_project')}</p>
            </CardContent>
          </Card>
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('agents.title')}</h1>
            <p className="text-muted-foreground">{t('agents.description')}</p>
          </div>
          <Button onClick={handleCreateAgent}>
            <Plus className="mr-2 h-4 w-4" />
            {t('agents.new')}
          </Button>
        </div>

        {/* Tab Navigation */}
        <Tabs value={activeTab} onValueChange={(v: 'agents' | 'versions' | 'runs') => setActiveTab(v)} className="w-full">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="agents">
              <Bot className="w-4 h-4 mr-2" />
              {t('agents.tab_agents')} ({agents.length})
            </TabsTrigger>
            <TabsTrigger value="versions" disabled={!selectedAgentId}>
              <GitBranch className="w-4 h-4 mr-2" />
              {t('agents.tab_versions')} ({versions?.length || 0})
            </TabsTrigger>
            <TabsTrigger value="runs" disabled={!selectedAgentId}>
              <Play className="w-4 h-4 mr-2" />
              {t('agents.tab_runs')} ({runs?.length || 0})
            </TabsTrigger>
          </TabsList>

          {/* Agents Tab */}
          <TabsContent value="agents" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('agents.definitions')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Select value={statusFilter} onValueChange={setStatusFilter}>
                      <SelectTrigger className="w-[180px]">
                        <SelectValue placeholder="All Statuses" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Statuses</SelectItem>
                        <SelectItem value="active">Active</SelectItem>
                        <SelectItem value="draft">Draft</SelectItem>
                        <SelectItem value="retired">Retired</SelectItem>
                      </SelectContent>
                    </Select>
                    <div className="relative w-[250px]">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                      <Input
                        placeholder={t('common.search')}
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        className="pl-10"
                      />
                    </div>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {agentsLoading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="w-8 h-8 animate-spin text-primary" />
                  </div>
                ) : agentsError ? (
                  <div className="text-center py-12 text-destructive">
                    <AlertCircle className="w-8 h-8 mx-auto mb-2" />
                    <p>{t('common.error_loading')}</p>
                    <Button variant="outline" className="mt-2" onClick={refetchAgents}>
                      <RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}
                    </Button>
                  </div>
                ) : filteredAgents.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground">
                    <Bot className="w-12 h-12 mx-auto mb-4 opacity-50" />
                    <p>{t('agents.no_agents')}</p>
                    <Button className="mt-4" onClick={handleCreateAgent}>
                      <Plus className="mr-2 h-4 w-4" /> {t('agents.create_first')}
                    </Button>
                  </div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('agents.name')}</TableHead>
                        <TableHead>{t('agents.role')}</TableHead>
                        <TableHead>{t('agents.current_version')}</TableHead>
                        <TableHead>{t('agents.status')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredAgents.map((agent) => (
                        <TableRow key={agent.id}>
                          <TableCell>
                            <div className="font-medium">{agent.name}</div>
                            <div className="text-sm text-muted-foreground">{agent.description || '-'}</div>
                          </TableCell>
                          <TableCell>
                            <Badge variant="outline">{agent.role_template_id || 'custom'}</Badge>
                          </TableCell>
                          <TableCell>
                            {agent.current_version ? (
                              <span className="font-mono text-sm">{agent.current_version}</span>
                            ) : (
                              <span className="text-muted-foreground">-</span>
                            )}
                          </TableCell>
                          <TableCell>
                            <Badge variant={agentStatusVariants[agent.status] || 'default'}>
                              {t(`status.${agent.status}`) || agent.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon" onClick={() => handleCreateVersion(agent)} title={t('agents.new_version')}>
                                <GitBranch className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" onClick={() => handleEditAgent(agent)} title={t('actions.edit')}>
                                <Edit className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" onClick={handleRunAgent} title={t('agents.run_agent')}>
                                <Play className="h-4 w-4" />
                              </Button>
                              <Button 
                                variant="ghost" 
                                size="icon" 
                                className="text-destructive hover:text-destructive hover:bg-destructive/10"
                                onClick={() => handleDeleteAgent(agent.id)}
                                title={t('actions.delete')}
                              >
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Versions Tab */}
          <TabsContent value="versions" className="space-y-4">
            {selectedAgentId ? (
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>{t('agents.versions')}</CardTitle>
                    <Button onClick={() => handleCreateVersion({ id: selectedAgentId, versions: versions || [] })}>
                      <GitBranch className="mr-2 h-4 w-4" />
                      {t('agents.new_version')}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {versionsLoading ? (
                    <div className="flex items-center justify-center py-12">
                      <Loader2 className="w-8 h-8 animate-spin text-primary" />
                    </div>
                  ) : !versions || versions.length === 0 ? (
                    <div className="text-center py-12 text-muted-foreground">
                      <GitBranch className="w-12 h-12 mx-auto mb-4 opacity-50" />
                      <p>{t('agents.no_versions')}</p>
                    </div>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t('agents.version')}</TableHead>
                          <TableHead>{t('agents.status')}</TableHead>
                          <TableHead>{t('agents.validation_errors')}</TableHead>
                          <TableHead>{t('agents.approved_at')}</TableHead>
                          <TableHead>{t('agents.retired_at')}</TableHead>
                          <TableHead className="text-right">{t('actions')}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {versions.map((version) => (
                          <TableRow key={version.id}>
                            <TableCell className="font-mono">{version.version}</TableCell>
                            <TableCell>
                              <Badge variant={versionStatusVariants[version.status] || 'default'}>
                                {t(`status.${version.status}`) || version.status}
                              </Badge>
                            </TableCell>
                            <TableCell>
                              {version.validation_errors && version.validation_errors.length > 0 ? (
                                <Badge variant="destructive">{version.validation_errors.length} errors</Badge>
                              ) : (
                                <span className="text-muted-foreground">-</span>
                              )}
                            </TableCell>
                            <TableCell>
                              {version.approved_at ? <RelativeTime date={version.approved_at} locale={locale} /> : '-'}
                            </TableCell>
                            <TableCell>
                              {version.retired_at ? <RelativeTime date={version.retired_at} locale={locale} /> : '-'}
                            </TableCell>
                            <TableCell className="text-right">
                              <div className="flex items-center justify-end gap-1">
                                {version.status === 'draft' || version.status === 'invalid' ? (
                                  <Button variant="outline" size="icon" onClick={() => handleValidate()} title={t('agents.validate')}>
                                    <CheckCircle className="h-4 w-4" />
                                  </Button>
                                ) : null}
                                {version.status === 'valid' ? (
                                  <Button variant="outline" size="icon" onClick={() => handleApprove(version.id)} title={t('agents.approve')}>
                                    <Shield className="h-4 w-4" />
                                  </Button>
                                ) : null}
                                {version.status === 'approved' ? (
                                  <Button variant="destructive" size="icon" onClick={() => handleRetire(version.id)} title={t('agents.retire')}>
                                    <XCircle className="h-4 w-4" />
                                  </Button>
                                ) : null}
                                <Button variant="ghost" size="icon" title={t('actions.view')}>
                                  <Eye className="h-4 w-4" />
                                </Button>
                              </div>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <CardContent className="py-12 text-center">
                  <GitBranch className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
                  <h3 className="text-lg font-medium mb-2">{t('agents.select_agent_versions')}</h3>
                  <p className="text-muted-foreground">{t('agents.select_agent_versions_desc')}</p>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Runs Tab */}
          <TabsContent value="runs" className="space-y-4">
            {selectedAgentId ? (
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>{t('agents.runs')}</CardTitle>
                    <Button onClick={handleRunAgent}>
                      <Play className="mr-2 h-4 w-4" />
                      {t('agents.new_run')}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {runsLoading ? (
                    <div className="flex items-center justify-center py-12">
                      <Loader2 className="w-8 h-8 animate-spin text-primary" />
                    </div>
                  ) : !runs || runs.length === 0 ? (
                    <div className="text-center py-12 text-muted-foreground">
                      <Activity className="w-12 h-12 mx-auto mb-4 opacity-50" />
                      <p>{t('agents.no_runs')}</p>
                    </div>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t('agents.run_id')}</TableHead>
                          <TableHead>{t('agents.version')}</TableHead>
                          <TableHead>{t('agents.status')}</TableHead>
                          <TableHead>{t('agents.started_at')}</TableHead>
                          <TableHead>{t('agents.completed_at')}</TableHead>
                          <TableHead>{t('agents.cost_usd')}</TableHead>
                          <TableHead>{t('agents.tokens')}</TableHead>
                          <TableHead className="text-right">{t('actions')}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {runs.map((run) => (
                          <TableRow key={run.id}>
                            <TableCell className="font-mono text-sm">{run.id.slice(0, 8)}...</TableCell>
                            <TableCell className="font-mono text-sm">{run.version_id}</TableCell>
                            <TableCell>
                              <Badge variant={runStatusVariants[run.status] || 'default'}>
                                {t(`status.${run.status}`) || run.status}
                              </Badge>
                            </TableCell>
                            <TableCell>
                              {run.started_at ? <RelativeTime date={run.started_at} locale={locale} /> : '-'}
                            </TableCell>
                            <TableCell>
                              {run.completed_at ? <RelativeTime date={run.completed_at} locale={locale} /> : '-'}
                            </TableCell>
                            <TableCell className="tabular-nums">
                              {run.cost_usd ? `$${run.cost_usd.toFixed(4)}` : '-'}
                            </TableCell>
                            <TableCell className="tabular-nums">
                              <span className="text-muted-foreground">-</span>
                            </TableCell>
                            <TableCell className="text-right">
                              <div className="flex items-center justify-end gap-1">
                                {run.status === 'running' || run.status === 'pending' ? (
                                  <Button variant="outline" size="icon" onClick={() => handleCancelRun(run.id)} title={t('agents.cancel')}>
                                    <XCircle className="h-4 w-4" />
                                  </Button>
                                ) : null}
                                <Button variant="ghost" size="icon" title={t('actions.view')}>
                                  <Eye className="h-4 w-4" />
                                </Button>
                              </div>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <CardContent className="py-12 text-center">
                  <Activity className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
                  <h3 className="text-lg font-medium mb-2">{t('agents.select_agent_runs')}</h3>
                  <p className="text-muted-foreground">{t('agents.select_agent_runs_desc')}</p>
                </CardContent>
              </Card>
            )}
          </TabsContent>
        </Tabs>

        {/* Agent/Version Dialog */}
        <Dialog open={versionDialogOpen} onOpenChange={setVersionDialogOpen}>
          <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>
                {editingVersion ? t('agents.new_version') : selectedAgentId ? t('agents.edit_agent') : t('agents.new_agent')}
              </DialogTitle>
            </DialogHeader>
            <Tabs defaultValue="identity" className="w-full">
              <TabsList className="grid w-full grid-cols-5">
                <TabsTrigger value="identity">{t('agents.name')}</TabsTrigger>
                <TabsTrigger value="model">{t('agents.model')}</TabsTrigger>
                <TabsTrigger value="tools">{t('agents.tools')}</TabsTrigger>
                <TabsTrigger value="schemas">{t('agents.schemas')}</TabsTrigger>
                <TabsTrigger value="limits">{t('agents.limits')}</TabsTrigger>
              </TabsList>

              <TabsContent value="identity" className="space-y-4 p-4">
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="name">{t('agents.name')}</Label>
                    <Input
                      id="name"
                      placeholder={t('agents.name_placeholder')}
                      defaultValue={!editingVersion ? '' : undefined}
                      disabled={editingVersion}
                      onChange={(e) => setVersionForm({ ...versionForm, config: { ...versionForm.config, name: e.target.value } })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="role">{t('agents.role')}</Label>
                    <Select>
                      <SelectTrigger id="role">
                        <SelectValue placeholder={t('agents.role_placeholder')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="security_reviewer">{t('agents.role_security')}</SelectItem>
                        <SelectItem value="scanner">{t('agents.role_scanner')}</SelectItem>
                        <SelectItem value="auditor">{t('agents.role_auditor')}</SelectItem>
                        <SelectItem value="custom">{t('agents.role_custom')}</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="description">{t('agents.description_label')}</Label>
                  <Textarea
                    id="description"
                    placeholder={t('agents.description_placeholder')}
                    rows={3}
                    disabled={editingVersion}
                    onChange={(e) => setVersionForm({ ...versionForm, config: { ...versionForm.config, description: e.target.value } })}
                  />
                </div>
              </TabsContent>

              <TabsContent value="model" className="space-y-4 p-4">
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="model">{t('agents.model')}</Label>
                    <Select
                      value={versionForm.config.model}
                      onValueChange={(v) => setVersionForm({ ...versionForm, config: { ...versionForm.config, model: v } })}
                    >
                      <SelectTrigger id="model">
                        <SelectValue placeholder={t('agents.model_placeholder')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="gpt-4-turbo">GPT-4 Turbo</SelectItem>
                        <SelectItem value="gpt-4">GPT-4</SelectItem>
                        <SelectItem value="claude-3-opus">Claude 3 Opus</SelectItem>
                        <SelectItem value="claude-3-sonnet">Claude 3 Sonnet</SelectItem>
                        <SelectItem value="gpt-3.5-turbo">GPT-3.5 Turbo</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label>{t('agents.capabilities')}</Label>
                    <div className="flex flex-wrap gap-2">
                      {['tools', 'structured_output', 'vision', 'function_calling'].map((cap) => (
                        <Badge key={cap} variant="outline">{cap}</Badge>
                      ))}
                    </div>
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="systemPrompt">{t('agents.system_prompt')}</Label>
                  <Textarea
                    id="systemPrompt"
                    placeholder={t('agents.system_prompt_placeholder')}
                    value={versionForm.config.systemPrompt}
                    onChange={(e) => setVersionForm({ ...versionForm, config: { ...versionForm.config, systemPrompt: e.target.value } })}
                    rows={8}
                    className="font-mono text-sm"
                  />
                </div>
              </TabsContent>

              <TabsContent value="tools" className="space-y-4 p-4">
                <div className="flex items-center justify-between">
                  <Label>{t('agents.available_tools')}</Label>
                  <Button variant="outline" size="sm">{t('agents.add_tool')}</Button>
                </div>
                <div className="space-y-2">
                  {['read_file', 'write_file', 'execute_code', 'web_search', 'run_shell', 'http_request'].map((tool) => (
                    <div key={tool} className="flex items-center justify-between p-3 border rounded-md">
                      <div className="flex items-center gap-3">
                        <input type="checkbox" className="h-4 w-4" 
                          checked={versionForm.config.tools?.includes(tool)}
                          onChange={(e) => setVersionForm({ 
                            ...versionForm, 
                            config: { 
                              ...versionForm.config, 
                              tools: e.target.checked 
                                ? [...(versionForm.config.tools || []), tool]
                                : (versionForm.config.tools || []).filter(t => t !== tool)
                            }
                          })}
                        />
                        <Code2 className="h-4 w-4" />
                        <span className="font-mono">{tool}</span>
                      </div>
                      <Select>
                        <SelectTrigger className="w-[150px]">
                          <SelectValue placeholder={t('agents.access_level')} />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="read">{t('agents.read_only')}</SelectItem>
                          <SelectItem value="write">{t('agents.read_write')}</SelectItem>
                          <SelectItem value="admin">{t('agents.admin')}</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  ))}
                </div>
              </TabsContent>

              <TabsContent value="schemas" className="space-y-4 p-4">
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label>{t('agents.input_schema')}</Label>
                    <Textarea
                      placeholder='{"type": "object", "properties": {...}}'
                      value={JSON.stringify(versionForm.config.schemas?.input || {}, null, 2)}
                      onChange={(e) => {
                        try {
                          const parsed = JSON.parse(e.target.value);
                          setVersionForm({ 
                            ...versionForm, 
                            config: { 
                              ...versionForm.config, 
                              schemas: { ...versionForm.config.schemas, input: parsed } 
                            } 
                          });
                        } catch {}
                      }}
                      rows={10}
                      className="font-mono text-sm"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>{t('agents.output_schema')}</Label>
                    <Textarea
                      placeholder='{"type": "object", "properties": {...}}'
                      value={JSON.stringify(versionForm.config.schemas?.output || {}, null, 2)}
                      onChange={(e) => {
                        try {
                          const parsed = JSON.parse(e.target.value);
                          setVersionForm({ 
                            ...versionForm, 
                            config: { 
                              ...versionForm.config, 
                              schemas: { ...versionForm.config.schemas, output: parsed } 
                            } 
                          });
                        } catch {}
                      }}
                      rows={10}
                      className="font-mono text-sm"
                    />
                  </div>
                </div>
                <Button variant="outline" onClick={handleValidate} disabled={!editingVersion || !versionForm.version}>
                  <CheckCircle className="mr-2 h-4 w-4" />
                  {t('agents.validate')}
                </Button>
              </TabsContent>

              <TabsContent value="limits" className="space-y-4 p-4">
                <div className="grid gap-4 md:grid-cols-3">
                  <div className="space-y-2">
                    <Label>{t('agents.max_tokens')}</Label>
                    <Input 
                      type="number" 
                      value={versionForm.config.limits?.maxTokens}
                      onChange={(e) => setVersionForm({ 
                        ...versionForm, 
                        config: { 
                          ...versionForm.config, 
                          limits: { ...versionForm.config.limits, maxTokens: parseInt(e.target.value) } 
                        } 
                      })} 
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>{t('agents.max_cost')}</Label>
                    <Input 
                      type="number" 
                      step="0.01"
                      value={versionForm.config.limits?.maxCost}
                      onChange={(e) => setVersionForm({ 
                        ...versionForm, 
                        config: { 
                          ...versionForm.config, 
                          limits: { ...versionForm.config.limits, maxCost: parseFloat(e.target.value) } 
                        } 
                      })} 
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>{t('agents.timeout')}</Label>
                    <Input 
                      type="number" 
                      value={versionForm.config.limits?.timeout}
                      onChange={(e) => setVersionForm({ 
                        ...versionForm, 
                        config: { 
                          ...versionForm.config, 
                          limits: { ...versionForm.config.limits, timeout: parseInt(e.target.value) } 
                        } 
                      })} 
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>{t('agents.memory_policy')}</Label>
                  <Select
                    value={versionForm.config.memoryPolicy}
                    onValueChange={(v) => setVersionForm({ ...versionForm, config: { ...versionForm.config, memoryPolicy: v } })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder={t('agents.memory_policy_placeholder')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="standard">{t('agents.memory_standard')}</SelectItem>
                      <SelectItem value="extended">{t('agents.memory_extended')}</SelectItem>
                      <SelectItem value="minimal">{t('agents.memory_minimal')}</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </TabsContent>
            </Tabs>
            <DialogFooter className="border-t">
              {editingVersion && (
                <>
                  <Button variant="outline" onClick={handleValidate} disabled={!versionForm.version}>
                    <CheckCircle className="mr-2 h-4 w-4" />
                    {t('agents.validate')}
                  </Button>
                </>
              )}
              <Button onClick={() => setVersionDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSaveAgent} disabled={createAgentMutation.loading || createVersionMutation.loading}>
                {createAgentMutation.loading || createVersionMutation.loading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {t('actions.saving')}
                  </>
                ) : editingVersion ? (
                  t('agents.create_version')
                ) : (
                  t('actions.save')
                )}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Run Dialog */}
        <Dialog open={runDialogOpen} onOpenChange={setRunDialogOpen}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>{t('agents.new_run')}</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label>{t('agents.input_data')}</Label>
                <Textarea
                  placeholder='{"key": "value"}'
                  value={JSON.stringify(runInput.input_data, null, 2)}
                  onChange={(e) => {
                    try {
                      const parsed = JSON.parse(e.target.value);
                      setRunInput({ input_data: parsed });
                    } catch {}
                  }}
                  rows={10}
                  className="font-mono text-sm"
                />
              </div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setRunDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleStartRun} disabled={createRunMutation.loading}>
                {createRunMutation.loading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {t('actions.starting')}
                  </>
                ) : (
                  <>
                    <Play className="mr-2 h-4 w-4" />
                    {t('agents.start_run')}
                  </>
                )}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </Layout>
  );
}