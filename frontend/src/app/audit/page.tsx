'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, RefreshCw, Shield, AlertTriangle, CheckCircle, XCircle, Clock, User, FileText, Download, Upload, Filter, ChevronDown, ChevronUp, MoreHorizontal, Eye, Edit, Trash2, Calendar } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';
import { RelativeTime } from '@/components/ui/relative-time';
import { MOCK_BASE_TIME_AUDIT, pastMinutes, pastHours, pastDays } from '@/lib/mock-time';

export const dynamic = 'force-dynamic';

const mockAuditLogs = [
  { id: 'audit-1', timestamp: pastMinutes(MOCK_BASE_TIME_AUDIT, 5), actor: 'system', action: 'run.started', resource: 'run-abc123', project: 'WebApp Security', status: 'success', details: { agent: 'Code Reviewer', model: 'gpt-4-turbo' }, ip: '10.0.0.1' },
  { id: 'audit-2', timestamp: pastMinutes(MOCK_BASE_TIME_AUDIT, 15), actor: 'user:admin', action: 'approval.decided', resource: 'approval-xyz789', project: 'API Service', status: 'success', details: { decision: 'approve', runId: 'run-def456' }, ip: '192.168.1.50' },
  { id: 'audit-3', timestamp: pastMinutes(MOCK_BASE_TIME_AUDIT, 30), actor: 'system', action: 'agent.registered', resource: 'agent-scanner', project: 'Mobile App', status: 'success', details: { version: '2.1.0', capabilities: ['scan', 'analyze'] }, ip: '10.0.0.2' },
  { id: 'audit-4', timestamp: pastHours(MOCK_BASE_TIME_AUDIT, 2), actor: 'user:analyst', action: 'model.config.updated', resource: 'model-gpt4', project: 'Auth Service', status: 'success', details: { field: 'temperature', old: 0.7, new: 0.3 }, ip: '192.168.1.45' },
  { id: 'audit-5', timestamp: pastHours(MOCK_BASE_TIME_AUDIT, 5), actor: 'system', action: 'run.failed', resource: 'run-ghi789', project: 'Data Pipeline', status: 'failure', details: { error: 'Model timeout after 120s', agent: 'Analyzer' }, ip: '10.0.0.3' },
  { id: 'audit-6', timestamp: pastDays(MOCK_BASE_TIME_AUDIT, 1), actor: 'user:admin', action: 'skill.deployed', resource: 'skill-code-review', project: 'WebApp Security', status: 'success', details: { version: '1.0.0' }, ip: '192.168.1.50' },
  { id: 'audit-7', timestamp: pastDays(MOCK_BASE_TIME_AUDIT, 2), actor: 'system', action: 'knowledge.node.created', resource: 'node-new-xss', project: 'API Service', status: 'success', details: { type: 'vulnerability', confidence: 85 }, ip: '10.0.0.1' },
  { id: 'audit-8', timestamp: pastDays(MOCK_BASE_TIME_AUDIT, 3), actor: 'user:operator', action: 'approval.escalated', resource: 'approval-abc123', project: 'Mobile App', status: 'success', details: { reason: 'Requires security review' }, ip: '192.168.1.55' },
];

const mockCompliance = [
  { standard: 'SOC 2 Type II', status: 'compliant', lastAudit: '2024-01-15', nextAudit: '2025-01-15', findings: 0 },
  { standard: 'ISO 27001', status: 'compliant', lastAudit: '2024-03-20', nextAudit: '2025-03-20', findings: 2 },
  { standard: 'GDPR', status: 'compliant', lastAudit: '2024-02-10', nextAudit: '2025-02-10', findings: 1 },
  { standard: 'HIPAA', status: 'pending', lastAudit: '2023-11-05', nextAudit: '2024-11-05', findings: 5 },
  { standard: 'PCI DSS', status: 'non-compliant', lastAudit: '2023-08-15', nextAudit: '2024-08-15', findings: 12 },
];

const mockSecurityEvents = [
  { id: 'sec-1', timestamp: pastMinutes(MOCK_BASE_TIME_AUDIT, 10), type: 'failed_login', severity: 'low', actor: 'unknown', details: '5 failed login attempts for user:admin', sourceIp: '203.0.113.45' },
  { id: 'sec-2', timestamp: pastHours(MOCK_BASE_TIME_AUDIT, 1), type: 'permission_change', severity: 'medium', actor: 'user:admin', details: 'Granted admin role to user:analyst', sourceIp: '192.168.1.50' },
  { id: 'sec-3', timestamp: pastHours(MOCK_BASE_TIME_AUDIT, 6), type: 'data_export', severity: 'high', actor: 'user:operator', details: 'Exported 5000 findings from project WebApp Security', sourceIp: '192.168.1.55' },
  { id: 'sec-4', timestamp: pastDays(MOCK_BASE_TIME_AUDIT, 1), type: 'api_abuse', severity: 'medium', actor: 'system', details: 'Rate limit exceeded for API key: sk-***-abcd', sourceIp: '10.0.0.5' },
];

const actionCategories = ['run', 'approval', 'agent', 'model', 'skill', 'knowledge', 'project', 'user', 'system'];
const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  success: 'success',
  failure: 'destructive',
  pending: 'warning',
};

const severityVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  low: 'secondary',
  medium: 'warning',
  high: 'destructive',
  critical: 'destructive',
};

export default function AuditPage() {
  const { t, locale } = useLocale();
  const [search, setSearch] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [projectFilter, setProjectFilter] = useState('');
  const [actorFilter, setActorFilter] = useState('');
  const [activeTab, setActiveTab] = useState('logs');

  const projects = [...new Set(mockAuditLogs.map((l) => l.project))];
  const actors = [...new Set(mockAuditLogs.map((l) => l.actor))];

  const filteredLogs = mockAuditLogs.filter((log) => {
    const matchesSearch = log.id.toLowerCase().includes(search.toLowerCase()) ||
      log.action.toLowerCase().includes(search.toLowerCase()) ||
      log.resource.toLowerCase().includes(search.toLowerCase()) ||
      JSON.stringify(log.details).toLowerCase().includes(search.toLowerCase());
    const matchesAction = !actionFilter || log.action.startsWith(actionFilter);
    const matchesStatus = !statusFilter || log.status === statusFilter;
    const matchesProject = !projectFilter || log.project === projectFilter;
    const matchesActor = !actorFilter || log.actor === actorFilter;
    return matchesSearch && matchesAction && matchesStatus && matchesProject && matchesActor;
  });

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('audit.title')}</h1>
            <p className="text-muted-foreground">{t('audit.description')}</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline">
              <Download className="mr-2 h-4 w-4" />
              Export Logs
            </Button>
            <Button variant="outline">
              <RefreshCw className="mr-2 h-4 w-4" />
              Refresh
            </Button>
          </div>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="logs">{t('audit.audit_logs')}</TabsTrigger>
            <TabsTrigger value="compliance">{t('audit.compliance')}</TabsTrigger>
            <TabsTrigger value="security">{t('audit.security_events')}</TabsTrigger>
            <TabsTrigger value="access">{t('audit.access_control')}</TabsTrigger>
          </TabsList>

          <TabsContent value="logs" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('audit.audit_logs')}</CardTitle>
                  <div className="flex flex-wrap items-center gap-2">
                    <Select value={actionFilter} onValueChange={setActionFilter}>
                      <SelectTrigger className="w-[160px]">
                        <SelectValue placeholder={t('audit.filter_action')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Actions</SelectItem>
                        {actionCategories.map((a) => <SelectItem key={a} value={a}>{a}</SelectItem>)}
                      </SelectContent>
                    </Select>
                    <Select value={statusFilter} onValueChange={setStatusFilter}>
                      <SelectTrigger className="w-[120px]">
                        <SelectValue placeholder={t('audit.filter_status')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All</SelectItem>
                        <SelectItem value="success">Success</SelectItem>
                        <SelectItem value="failure">Failure</SelectItem>
                        <SelectItem value="pending">Pending</SelectItem>
                      </SelectContent>
                    </Select>
                    <Select value={projectFilter} onValueChange={setProjectFilter}>
                      <SelectTrigger className="w-[160px]">
                        <SelectValue placeholder={t('audit.filter_project')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Projects</SelectItem>
                        {projects.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}
                      </SelectContent>
                    </Select>
                    <Select value={actorFilter} onValueChange={setActorFilter}>
                      <SelectTrigger className="w-[140px]">
                        <SelectValue placeholder={t('audit.filter_actor')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Actors</SelectItem>
                        {actors.map((a) => <SelectItem key={a} value={a}>{a}</SelectItem>)}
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
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('audit.timestamp')}</TableHead>
                        <TableHead>{t('audit.actor')}</TableHead>
                        <TableHead>{t('audit.action')}</TableHead>
                        <TableHead>{t('audit.resource')}</TableHead>
                        <TableHead>{t('audit.project')}</TableHead>
                        <TableHead>{t('audit.status')}</TableHead>
                        <TableHead>{t('audit.details')}</TableHead>
                        <TableHead>{t('audit.ip')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredLogs.map((log) => (
                        <TableRow key={log.id}>
                          <TableCell className="font-mono text-sm whitespace-nowrap"><RelativeTime date={log.timestamp} locale={locale} /></TableCell>
                          <TableCell>
                            <Badge variant={log.actor.startsWith('user:') ? 'outline' : 'secondary'}>
                              {log.actor}
                            </Badge>
                          </TableCell>
                          <TableCell className="font-mono text-sm">{log.action}</TableCell>
                          <TableCell className="font-mono text-sm">{log.resource}</TableCell>
                          <TableCell><Badge variant="outline">{log.project}</Badge></TableCell>
                          <TableCell><Badge variant={statusVariants[log.status] || 'default'}>{log.status}</Badge></TableCell>
                          <TableCell>
                            <pre className="text-xs font-mono text-muted-foreground max-w-xs overflow-hidden text-ellipsis whitespace-nowrap">
                              {JSON.stringify(log.details)}
                            </pre>
                          </TableCell>
                          <TableCell className="font-mono text-sm">{log.ip}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="compliance" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('audit.compliance_status')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('audit.standard')}</TableHead>
                        <TableHead>{t('audit.status')}</TableHead>
                        <TableHead>{t('audit.last_audit')}</TableHead>
                        <TableHead>{t('audit.next_audit')}</TableHead>
                        <TableHead>{t('audit.open_findings')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockCompliance.map((c, i) => (
                        <TableRow key={i}>
                          <TableCell className="font-medium">{c.standard}</TableCell>
                          <TableCell>
                            <Badge variant={c.status === 'compliant' ? 'success' : c.status === 'pending' ? 'warning' : 'destructive'}>
                              {c.status}
                            </Badge>
                          </TableCell>
                          <TableCell>{c.lastAudit}</TableCell>
                          <TableCell>{c.nextAudit}</TableCell>
                          <TableCell className="tabular-nums">{c.findings}</TableCell>
                          <TableCell className="text-right">
                            <Button variant="ghost" size="icon"><Eye className="h-4 w-4" /></Button>
                            <Button variant="ghost" size="icon"><FileText className="h-4 w-4" /></Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>{t('audit.compliance_summary')}</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-4">
                <Card>
                  <CardContent className="p-4 text-center">
                    <p className="text-3xl font-bold text-ok">{mockCompliance.filter(c => c.status === 'compliant').length}</p>
                    <p className="text-sm text-muted-foreground">{t('audit.compliant')}</p>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="p-4 text-center">
                    <p className="text-3xl font-bold text-warn">{mockCompliance.filter(c => c.status === 'pending').length}</p>
                    <p className="text-sm text-muted-foreground">{t('audit.pending')}</p>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="p-4 text-center">
                    <p className="text-3xl font-bold text-destructive">{mockCompliance.filter(c => c.status === 'non-compliant').length}</p>
                    <p className="text-sm text-muted-foreground">{t('audit.non_compliant')}</p>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="p-4 text-center">
                    <p className="text-3xl font-bold text-primary">{mockCompliance.reduce((sum, c) => sum + c.findings, 0)}</p>
                    <p className="text-sm text-muted-foreground">{t('audit.total_findings')}</p>
                  </CardContent>
                </Card>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="security" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('audit.security_events')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {mockSecurityEvents.map((event) => (
                    <Card key={event.id} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex flex-wrap items-start justify-between gap-4">
                          <div className="flex items-start gap-4 flex-1 min-w-0">
                            <div className="p-2 rounded-lg bg-primary/10">
                              <Shield className="h-5 w-5 text-primary" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span className="font-medium">{event.type.replace('_', ' ')}</span>
                                <Badge variant={severityVariants[event.severity] || 'default'}>
                                  {event.severity}
                                </Badge>
                              </div>
                              <p className="text-sm text-muted-foreground mt-1">{event.details}</p>
                              <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
                                <span><strong>{t('audit.actor')}:</strong> {event.actor}</span>
                                <span><strong>{t('audit.source_ip')}:</strong> {event.sourceIp}</span>
                                <span><strong>{t('audit.timestamp')}:</strong> <RelativeTime date={event.timestamp} locale={locale} /></span>
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <Button variant="ghost" size="icon" title="Investigate">
                              <Eye className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="icon" title="Mark Reviewed">
                              <CheckCircle className="h-4 w-4" />
                            </Button>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="access" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('audit.access_control')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('audit.role')}</TableHead>
                        <TableHead>{t('audit.users')}</TableHead>
                        <TableHead>{t('audit.permissions')}</TableHead>
                        <TableHead>{t('audit.last_reviewed')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      <TableRow>
                        <TableCell className="font-medium">Admin</TableCell>
                        <TableCell className="tabular-nums">2</TableCell>
                        <TableCell>Full access</TableCell>
                        <TableCell>2024-01-15</TableCell>
                        <TableCell className="text-right"><Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button></TableCell>
                      </TableRow>
                      <TableRow>
                        <TableCell className="font-medium">Analyst</TableCell>
                        <TableCell className="tabular-nums">5</TableCell>
                        <TableCell>Read runs, findings, approve</TableCell>
                        <TableCell>2024-01-10</TableCell>
                        <TableCell className="text-right"><Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button></TableCell>
                      </TableRow>
                      <TableRow>
                        <TableCell className="font-medium">Operator</TableCell>
                        <TableCell className="tabular-nums">8</TableCell>
                        <TableCell>Run agents, view logs</TableCell>
                        <TableCell>2024-01-20</TableCell>
                        <TableCell className="text-right"><Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button></TableCell>
                      </TableRow>
                      <TableRow>
                        <TableCell className="font-medium">Viewer</TableCell>
                        <TableCell className="tabular-nums">12</TableCell>
                        <TableCell>Read-only</TableCell>
                        <TableCell>2024-02-01</TableCell>
                        <TableCell className="text-right"><Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button></TableCell>
                      </TableRow>
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}