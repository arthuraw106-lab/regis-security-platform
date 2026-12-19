'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, AlertTriangle, Shield, Key, Clock, Check, X, Eye, MoreHorizontal, ChevronDown, ChevronUp } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';
import { RelativeTime } from '@/components/ui/relative-time';
import { MOCK_BASE_TIME_APPROVALS, pastHours, pastDays, futureMinutes, futureHours, futureDays } from '@/lib/mock-time';

export const dynamic = 'force-dynamic';

const mockApprovals = [
  { id: 'appr-1', kind: 'Tool Execution', operation: 'run_shell_command', params: { command: 'kubectl apply -f deployment.yaml', env: 'production' }, target: 'production-cluster', risk: 'High - production write', project: 'WebApp Security', requester: 'Code Reviewer', expires: futureMinutes(MOCK_BASE_TIME_APPROVALS, 30), status: 'pending' },
  { id: 'appr-2', kind: 'Model Override', operation: 'use_model', params: { model: 'gpt-4-turbo', reason: 'Need larger context' }, target: 'gpt-4-turbo', risk: 'Medium - cost increase 3x', project: 'API Service', requester: 'Scanner', expires: futureHours(MOCK_BASE_TIME_APPROVALS, 2), status: 'pending' },
  { id: 'appr-3', kind: 'Scope Expansion', operation: 'expand_scope', params: { new_assets: ['api.new-service.com'] }, target: 'project-scope', risk: 'High - new attack surface', project: 'Mobile App', requester: 'Auditor', expires: futureDays(MOCK_BASE_TIME_APPROVALS, 1), status: 'pending' },
  { id: 'appr-4', kind: 'Data Export', operation: 'export_findings', params: { format: 'pdf', include_unreviewed: true }, target: 'findings-db', risk: 'Low - read only', project: 'Data Pipeline', requester: 'Analyzer', expires: pastHours(MOCK_BASE_TIME_APPROVALS, 1), status: 'expired' },
  { id: 'appr-5', kind: 'Tool Execution', operation: 'web_search', params: { query: 'CVE-2024-1234 exploit', max_results: 10 }, target: 'internet', risk: 'Low - external query', project: 'Auth Service', requester: 'Code Reviewer', expires: pastHours(MOCK_BASE_TIME_APPROVALS, 2), status: 'approved' },
];

const kindIcons: Record<string, React.ComponentType<{ className?: string }>> = {
  'Tool Execution': AlertTriangle,
  'Model Override': Shield,
  'Scope Expansion': Key,
  'Data Export': Clock,
};

const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  pending: 'warning',
  approved: 'success',
  rejected: 'destructive',
  expired: 'secondary',
};

export default function ApprovalsPage() {
  const { t, locale } = useLocale();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [kindFilter, setKindFilter] = useState('');
  const [activeTab, setActiveTab] = useState('pending');

  const filteredApprovals = mockApprovals.filter((approval) => {
    const matchesSearch = approval.operation.toLowerCase().includes(search.toLowerCase()) ||
      approval.target.toLowerCase().includes(search.toLowerCase()) ||
      approval.project.toLowerCase().includes(search.toLowerCase()) ||
      approval.requester.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = !statusFilter || approval.status === statusFilter;
    const matchesKind = !kindFilter || approval.kind === kindFilter;
    const matchesTab = activeTab === 'all' || approval.status === activeTab || (activeTab === 'mine' && false); // TODO: implement 'mine' filter
    return matchesSearch && matchesStatus && matchesKind && matchesTab;
  });

  const kinds = [...new Set(mockApprovals.map((a) => a.kind))];

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('approvals.title')}</h1>
            <p className="text-muted-foreground">{t('approvals.description')}</p>
          </div>
        </div>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <CardTitle>{t('approvals.queue')}</CardTitle>
              <div className="flex items-center gap-2">
                <Tabs value={activeTab} onValueChange={setActiveTab} className="hidden sm:flex">
                  <TabsList>
                    <TabsTrigger value="pending">{t('approvals.pending')}</TabsTrigger>
                    <TabsTrigger value="approved">{t('approvals.approved')}</TabsTrigger>
                    <TabsTrigger value="rejected">{t('approvals.rejected')}</TabsTrigger>
                    <TabsTrigger value="mine">{t('approvals.mine')}</TabsTrigger>
                    <TabsTrigger value="all">{t('approvals.all')}</TabsTrigger>
                  </TabsList>
                </Tabs>
                <Select value={statusFilter} onValueChange={setStatusFilter}>
                  <SelectTrigger className="w-[160px]">
                    <SelectValue placeholder={t('approvals.filter_status')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">All Statuses</SelectItem>
                    <SelectItem value="pending">Pending</SelectItem>
                    <SelectItem value="approved">Approved</SelectItem>
                    <SelectItem value="rejected">Rejected</SelectItem>
                    <SelectItem value="expired">Expired</SelectItem>
                  </SelectContent>
                </Select>
                <Select value={kindFilter} onValueChange={setKindFilter}>
                  <SelectTrigger className="w-[180px]">
                    <SelectValue placeholder={t('approvals.filter_kind')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">All Kinds</SelectItem>
                    {kinds.map((k) => <SelectItem key={k} value={k}>{k}</SelectItem>)}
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
            <div className="space-y-3">
              {filteredApprovals.map((approval) => (
                <Card key={approval.id} className="border-l-4 border-l-primary">
                  <CardContent className="p-4">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div className="flex items-start gap-4 flex-1 min-w-0">
                        <div className="p-2 rounded-lg bg-primary/10">
                          {(() => {
                            const Icon = kindIcons[approval.kind] || AlertTriangle;
                            return <Icon className="h-5 w-5 text-primary" />;
                          })()}
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="font-medium">{approval.kind}</span>
                            <Badge variant={statusVariants[approval.status] || 'default'}>
                              {t(`approvals.${approval.status}`) || approval.status}
                            </Badge>
                          </div>
                          <p className="text-sm text-muted-foreground font-mono">{approval.operation}</p>
                          <p className="text-sm text-muted-foreground">{approval.params ? JSON.stringify(approval.params).slice(0, 100) + '...' : ''}</p>
                          <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
                            <span><strong>{t('approvals.project')}:</strong> {approval.project}</span>
                            <span><strong>{t('approvals.requester')}:</strong> {approval.requester}</span>
                            <span><strong>{t('approvals.target')}:</strong> {approval.target}</span>
                          </div>
                        </div>
                      </div>
                      <div className="flex flex-col items-end gap-2 shrink-0">
                        <div className="text-right">
                          <p className="text-xs text-muted-foreground">{t('approvals.expires')}</p>
                          <p className={cn('font-mono', approval.status === 'expired' ? 'text-destructive' : approval.status === 'pending' && new Date(approval.expires).getTime() - MOCK_BASE_TIME_APPROVALS < 1000 * 60 * 60 ? 'text-warn' : '')}>
                            <RelativeTime date={approval.expires} locale={locale} />
                          </p>
                        </div>
                        <Badge variant="outline" className="text-warn">{approval.risk}</Badge>
                        {approval.status === 'pending' && (
                          <div className="flex gap-2">
                            <Button size="sm" variant="destructive" onClick={() => { /* reject */ }}>
                              <X className="mr-1 h-3 w-3" />
                              {t('approvals.reject')}
                            </Button>
                            <Button size="sm" onClick={() => { /* approve */ }}>
                              <Check className="mr-1 h-3 w-3" />
                              {t('approvals.approve')}
                            </Button>
                          </div>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}