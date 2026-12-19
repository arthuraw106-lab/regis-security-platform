'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, Play, Pause, RefreshCw, Filter, ChevronDown, ChevronUp, MoreHorizontal, Eye, Settings, Download, XCircle, AlertCircle } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState, useCallback } from 'react';
import { useCurrentProject } from '@/components/providers/project-provider';
import { useTaskRuns, useCancelTaskRun, usePauseTaskRun, useResumeTaskRun } from '@/api/hooks';
import { TaskRunStatus } from '@/api';
import { toast } from '@/hooks/use-toast';
import Link from 'next/link';
import { RelativeTime } from '@/components/ui/relative-time';

export const dynamic = 'force-dynamic';

const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  queued: 'secondary',
  running: 'default',
  waiting: 'warning',
  succeeded: 'success',
  failed: 'destructive',
  cancelled: 'destructive',
  pending: 'secondary',
  completed: 'success',
  waiting_approval: 'warning',
};

export default function RunsPage() {
  const { t, locale } = useLocale();
  const currentProject = useCurrentProject();
  const projectId = currentProject?.id;
  
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [projectFilter, setProjectFilter] = useState('');
  const [activeTab, setActiveTab] = useState<'active' | 'completed' | 'all'>('active');

  // API hooks
  const { data: runsResponse, loading: runsLoading, error: runsError, refetch: refetchRuns } = useTaskRuns(projectId || '', 1, 50, undefined, statusFilter || undefined);
  const runs = runsResponse?.items || [];
  const cancelRunMutation = useCancelTaskRun(projectId || '');
  const pauseRunMutation = usePauseTaskRun(projectId || '');
  const resumeRunMutation = useResumeTaskRun(projectId || '');

  // Filter runs
  const filteredRuns = runs.filter((run) => {
    const matchesSearch = run.task_name?.toLowerCase().includes(search.toLowerCase()) ||
      run.project_name?.toLowerCase().includes(search.toLowerCase()) ||
      run.agent_name?.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = !statusFilter || run.status === statusFilter;
    const matchesProject = !projectFilter || run.project_name === projectFilter;
    const matchesTab = activeTab === 'all' || 
      (activeTab === 'active' && ['running', 'waiting', 'waiting_approval', 'queued', 'pending'].includes(run.status)) || 
      (activeTab === 'completed' && ['succeeded', 'completed', 'failed', 'cancelled'].includes(run.status));
    return matchesSearch && matchesStatus && matchesProject && matchesTab;
  });

  const projects = [...new Set(runs.map((r) => r.project_name).filter(Boolean))] as string[];

  const handleCancelRun = useCallback(async (runId: string) => {
    if (!confirm(t('runs.cancel_confirm'))) return;
    try {
      await cancelRunMutation.mutateAsync(runId);
      toast({ title: t('runs.cancelled'), description: t('runs.cancelled_desc') });
      refetchRuns();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [cancelRunMutation, refetchRuns, t]);

  const handlePauseRun = useCallback(async (runId: string) => {
    try {
      await pauseRunMutation.mutateAsync(runId);
      toast({ title: t('runs.paused'), description: t('runs.paused_desc') });
      refetchRuns();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [pauseRunMutation, refetchRuns, t]);

  const handleResumeRun = useCallback(async (runId: string) => {
    try {
      await resumeRunMutation.mutateAsync(runId);
      toast({ title: t('runs.resumed'), description: t('runs.resumed_desc') });
      refetchRuns();
    } catch (error) {
      toast({ 
        title: t('common.error'), 
        description: error instanceof Error ? error.message : t('common.unknown_error'),
        variant: 'destructive' 
      });
    }
  }, [resumeRunMutation, refetchRuns, t]);

  if (!projectId) {
    return (
      <Layout>
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold tracking-tight">{t('runs.title')}</h1>
              <p className="text-muted-foreground">{t('runs.description')}</p>
            </div>
          </div>
          <Card>
            <CardContent className="py-12 text-center">
              <Play className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
              <h3 className="text-lg font-medium mb-2">{t('runs.no_project')}</h3>
              <p className="text-muted-foreground">{t('runs.select_project')}</p>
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
            <h1 className="text-3xl font-bold tracking-tight">{t('runs.title')}</h1>
            <p className="text-muted-foreground">{t('runs.description')}</p>
          </div>
          <Button disabled>
            <Play className="mr-2 h-4 w-4" />
            {t('runs.new')}
          </Button>
        </div>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <CardTitle>{t('runs.list')}</CardTitle>
              <div className="flex items-center gap-2">
                <Tabs value={activeTab} onValueChange={(v: 'active' | 'completed' | 'all') => setActiveTab(v)} className="hidden sm:flex">
                  <TabsList>
                    <TabsTrigger value="active">{t('runs.active')}</TabsTrigger>
                    <TabsTrigger value="completed">{t('runs.completed')}</TabsTrigger>
                    <TabsTrigger value="all">{t('runs.all')}</TabsTrigger>
                  </TabsList>
                </Tabs>
                <Select value={statusFilter} onValueChange={setStatusFilter}>
                  <SelectTrigger className="w-[160px]">
                    <SelectValue placeholder={t('runs.filter_status')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">All Statuses</SelectItem>
                    <SelectItem value="pending">Pending</SelectItem>
                    <SelectItem value="queued">Queued</SelectItem>
                    <SelectItem value="running">Running</SelectItem>
                    <SelectItem value="waiting_approval">Waiting Approval</SelectItem>
                    <SelectItem value="completed">Completed</SelectItem>
                    <SelectItem value="succeeded">Succeeded</SelectItem>
                    <SelectItem value="failed">Failed</SelectItem>
                    <SelectItem value="cancelled">Cancelled</SelectItem>
                  </SelectContent>
                </Select>
                <Select value={projectFilter} onValueChange={setProjectFilter}>
                  <SelectTrigger className="w-[160px]">
                    <SelectValue placeholder={t('runs.filter_project')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">All Projects</SelectItem>
                    {projects.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}
                  </SelectContent>
                </Select>
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                  <Input
                    placeholder={t('common.search')}
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    className="pl-10 w-[250px]"
                  />
                </div>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {runsLoading ? (
              <div className="flex items-center justify-center py-12">
                <RefreshCw className="w-8 h-8 animate-spin text-primary" />
              </div>
            ) : runsError ? (
              <div className="text-center py-12 text-destructive">
                <AlertCircle className="w-8 h-8 mx-auto mb-2" />
                <p>{t('common.error_loading')}</p>
                <Button variant="outline" className="mt-2" onClick={refetchRuns}>
                  <RefreshCw className="w-4 h-4 mr-2" /> {t('actions.retry')}
                </Button>
              </div>
            ) : filteredRuns.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                <Play className="w-12 h-12 mx-auto mb-4 opacity-50" />
                <p>{t('runs.no_runs')}</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t('runs.task')}</TableHead>
                      <TableHead>{t('runs.project')}</TableHead>
                      <TableHead>{t('runs.agent')}</TableHead>
                      <TableHead>{t('runs.status')}</TableHead>
                      <TableHead>{t('runs.started')}</TableHead>
                      <TableHead>{t('runs.completed')}</TableHead>
                      <TableHead>{t('runs.cost')}</TableHead>
                      <TableHead>{t('runs.tokens')}</TableHead>
                      <TableHead className="text-right">{t('actions')}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {filteredRuns.map((run) => (
                      <TableRow key={run.id}>
                        <TableCell className="font-medium">{run.task_name || 'Unknown Task'}</TableCell>
                        <TableCell>
                          <Badge variant="outline">{run.project_name || '-'}</Badge>
                        </TableCell>
                        <TableCell>{run.agent_name || '-'}</TableCell>
                        <TableCell>
                          <Badge variant={statusVariants[run.status] || 'default'}>
                            {t(`status.${run.status}`) || run.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {run.started_at ? <RelativeTime date={run.started_at} locale={locale} /> : '-'}
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {run.completed_at ? <RelativeTime date={run.completed_at} locale={locale} /> : '-'}
                        </TableCell>
                        <TableCell className="tabular-nums">
                          {run.cost_usd ? `$${run.cost_usd.toFixed(4)}` : '-'}
                        </TableCell>
                        <TableCell className="tabular-nums">
                          {run.tokens_used ? Number(run.tokens_used).toLocaleString() : '-'}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex items-center justify-end gap-1">
                            <Link href={`/runs/${run.id}`}>
                              <Button variant="ghost" size="icon" title={t('actions.view')}>
                                <Eye className="h-4 w-4" />
                              </Button>
                            </Link>
                            {['running', 'pending', 'queued', 'waiting_approval'].includes(run.status) && (
                              <>
                                <Button variant="ghost" size="icon" onClick={() => handlePauseRun(run.id)} title={t('actions.pause')}>
                                  <Pause className="h-4 w-4" />
                                </Button>
                                <Button variant="ghost" size="icon" onClick={() => handleCancelRun(run.id)} title={t('actions.cancel')}>
                                  <XCircle className="h-4 w-4" />
                                </Button>
                              </>
                            )}
                            {run.status === 'paused' && (
                              <Button variant="ghost" size="icon" onClick={() => handleResumeRun(run.id)} title={t('actions.resume')}>
                                <Play className="h-4 w-4" />
                              </Button>
                            )}
                            <Button variant="ghost" size="icon" title={t('actions.settings')}>
                              <Settings className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="icon" title={t('actions.download')}>
                              <Download className="h-4 w-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}