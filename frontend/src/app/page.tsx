'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { LayoutDashboard, FolderKanban, Bot, Cpu, AlertTriangle, Clock, CheckCircle, XCircle } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { RelativeTime } from '@/components/ui/relative-time';

export const dynamic = 'force-dynamic';

// Generate timestamps once at module level (server-side) for consistency
const baseTime = new Date('2026-12-19T05:00:00.000Z').getTime();

const stats = [
  { label: 'nav.projects', value: '12', icon: FolderKanban, color: 'text-primary' },
  { label: 'nav.agents', value: '8', icon: Bot, color: 'text-accent-primary' },
  { label: 'nav.models', value: '5', icon: Cpu, color: 'text-ok' },
  { label: 'Active Runs', value: '3', icon: LayoutDashboard, color: 'text-running' },
];

const recentRuns = [
  { id: 'run-1', task: 'Security Assessment', agent: 'Code Reviewer', status: 'succeeded', duration: '2m 34s', cost: '$0.42', started: new Date(baseTime - 1000 * 60 * 51).toISOString() },
  { id: 'run-2', task: 'Vulnerability Scan', agent: 'Scanner', status: 'running', duration: '1m 12s', cost: '$0.18', started: new Date(baseTime - 1000 * 60 * 2).toISOString() },
  { id: 'run-3', task: 'Compliance Check', agent: 'Auditor', status: 'failed', duration: '45s', cost: '$0.09', started: new Date(baseTime - 1000 * 60 * 10).toISOString() },
  { id: 'run-4', task: 'Dependency Audit', agent: 'Analyzer', status: 'queued', duration: '-', cost: '-', started: new Date(baseTime - 1000 * 60 * 15).toISOString() },
];

const pendingApprovals = [
  { id: 'appr-1', kind: 'Tool Execution', operation: 'run_shell_command', target: 'production-server', risk: 'High - production write', expires: new Date(baseTime + 1000 * 60 * 30).toISOString() },
  { id: 'appr-2', kind: 'Model Override', operation: 'use_model', target: 'gpt-4-turbo', risk: 'Medium - cost increase', expires: new Date(baseTime + 1000 * 60 * 60 * 2).toISOString() },
];

export default function DashboardPage() {
  const { t, locale } = useLocale();
  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('nav.dashboard')}</h1>
            <p className="text-muted-foreground">{t('common.loading')}</p>
          </div>
          <Button variant="outline" size="sm">
            <LayoutDashboard className="mr-2 h-4 w-4" />
            Refresh
          </Button>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {stats.map((stat) => (
            <Card key={stat.label}>
              <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                <CardTitle className="text-sm font-medium">{stat.label}</CardTitle>
                <stat.icon className={cn('h-4 w-4', stat.color)} />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{stat.value}</div>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Recent Runs</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {recentRuns.map((run) => (
                  <div key={run.id} className="flex items-center justify-between py-2 border-b last:border-0">
                    <div className="flex items-center gap-3">
                      <div className={cn('h-2 w-2 rounded-full', run.status === 'succeeded' && 'bg-ok', run.status === 'running' && 'bg-running animate-pulse', run.status === 'failed' && 'bg-danger', run.status === 'queued' && 'bg-muted-foreground')} />
                      <div>
                        <p className="font-medium">{run.task}</p>
                        <p className="text-sm text-muted-foreground">
                          {run.agent} • <RelativeTime date={run.started} locale={locale} />
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 text-sm">
                      <Badge variant={run.status === 'succeeded' ? 'success' : run.status === 'running' ? 'default' : run.status === 'failed' ? 'destructive' : 'secondary'}>
                        {run.status}
                      </Badge>
                      <span className="tabular-nums">{run.duration}</span>
                      <span className="tabular-nums text-muted-foreground">{run.cost}</span>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Pending Approvals</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {pendingApprovals.map((approval) => (
                  <div key={approval.id} className="flex items-center justify-between py-2 border-b last:border-0">
                    <div>
                      <p className="font-medium">{approval.kind}</p>
                      <p className="text-sm text-muted-foreground">{approval.operation} on {approval.target}</p>
                      <p className="text-xs text-warn">{approval.risk}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="warning">
                        Expires <RelativeTime date={approval.expires} locale={locale} />
                      </Badge>
                      <Button size="sm" variant="outline">Review</Button>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-3">
              <Button asChild>
                <a href="/projects/new">New Project</a>
              </Button>
              <Button asChild variant="outline">
                <a href="/agents/new">Create Agent</a>
              </Button>
              <Button asChild variant="outline">
                <a href="/tasks/new">Start Run</a>
              </Button>
              <Button asChild variant="outline">
                <a href="/approvals">Review Approvals</a>
              </Button>
              <Button asChild variant="outline">
                <a href="/models">Manage Models</a>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}