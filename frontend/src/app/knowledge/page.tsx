'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, RefreshCw, Plus, Edit, Trash2, Eye, Brain, Zap, Network, Filter, ChevronDown, ChevronUp, Download, Upload, AlertTriangle, CheckCircle, XCircle } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';
import { RelativeTime } from '@/components/ui/relative-time';
import { MOCK_BASE_TIME_KNOWLEDGE, pastMinutes, pastHours, pastDays } from '@/lib/mock-time';

export const dynamic = 'force-dynamic';

const mockKnowledgeNodes = [
  { id: 'node-1', label: 'CVE-2024-1234', type: 'vulnerability', status: 'verified', confidence: 95, project: 'WebApp Security', tags: ['injection', 'sql'], lastUpdated: pastHours(MOCK_BASE_TIME_KNOWLEDGE, 2) },
  { id: 'node-2', label: 'Authentication Bypass Pattern', type: 'pattern', status: 'pending', confidence: 78, project: 'Auth Service', tags: ['auth', 'bypass'], lastUpdated: pastDays(MOCK_BASE_TIME_KNOWLEDGE, 1) },
  { id: 'node-3', label: 'API Rate Limiting', type: 'mitigation', status: 'verified', confidence: 92, project: 'API Service', tags: ['rate-limit', 'dos'], lastUpdated: pastHours(MOCK_BASE_TIME_KNOWLEDGE, 6) },
  { id: 'node-4', label: 'Weak JWT Secret', type: 'finding', status: 'verified', confidence: 88, project: 'Mobile App', tags: ['jwt', 'crypto'], lastUpdated: pastHours(MOCK_BASE_TIME_KNOWLEDGE, 12) },
  { id: 'node-5', label: 'Path Traversal in Upload', type: 'vulnerability', status: 'pending', confidence: 82, project: 'Data Pipeline', tags: ['path-traversal', 'upload'], lastUpdated: pastDays(MOCK_BASE_TIME_KNOWLEDGE, 2) },
];

const mockRelationships = [
  { id: 'rel-1', source: 'CVE-2024-1234', target: 'SQL Injection', type: 'exploits', confidence: 90 },
  { id: 'rel-2', source: 'Authentication Bypass Pattern', target: 'Weak JWT Secret', type: 'causes', confidence: 85 },
  { id: 'rel-3', source: 'API Rate Limiting', target: 'DoS Attack', type: 'mitigates', confidence: 95 },
];

const mockReviewQueue = [
  { id: 'rev-1', node: 'New XSS Variant', type: 'vulnerability', submittedBy: 'Scanner Agent', project: 'WebApp Security', confidence: 75, submitted: pastMinutes(MOCK_BASE_TIME_KNOWLEDGE, 30) },
  { id: 'rev-2', node: 'OAuth Misconfiguration', type: 'finding', submittedBy: 'Auditor Agent', project: 'Auth Service', confidence: 82, submitted: pastHours(MOCK_BASE_TIME_KNOWLEDGE, 2) },
  { id: 'rev-3', node: 'Deprecated Crypto Algorithm', type: 'weakness', submittedBy: 'Code Reviewer', project: 'Mobile App', confidence: 88, submitted: pastHours(MOCK_BASE_TIME_KNOWLEDGE, 6) },
];

const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  verified: 'success',
  pending: 'warning',
  rejected: 'destructive',
  draft: 'secondary',
};

const typeIcons: Record<string, React.ComponentType<{ className?: string }>> = {
  vulnerability: AlertTriangle,
  pattern: Zap,
  mitigation: CheckCircle,
  finding: Network,
  weakness: AlertTriangle,
};

export default function KnowledgePage() {
  const { t, locale } = useLocale();
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [projectFilter, setProjectFilter] = useState('');
  const [activeTab, setActiveTab] = useState('graph');

  const projects = [...new Set(mockKnowledgeNodes.map((n) => n.project))];
  const types = [...new Set(mockKnowledgeNodes.map((n) => n.type))];

  const filteredNodes = mockKnowledgeNodes.filter((node) => {
    const matchesSearch = node.label.toLowerCase().includes(search.toLowerCase()) ||
      node.tags.some((tag) => tag.toLowerCase().includes(search.toLowerCase()));
    const matchesType = !typeFilter || node.type === typeFilter;
    const matchesStatus = !statusFilter || node.status === statusFilter;
    const matchesProject = !projectFilter || node.project === projectFilter;
    return matchesSearch && matchesType && matchesStatus && matchesProject;
  });

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('knowledge.title')}</h1>
            <p className="text-muted-foreground">{t('knowledge.description')}</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline">
              <Download className="mr-2 h-4 w-4" />
              Export Graph
            </Button>
            <Button variant="outline">
              <Upload className="mr-2 h-4 w-4" />
              Import
            </Button>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              Add Node
            </Button>
          </div>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="graph">{t('knowledge.graph')}</TabsTrigger>
            <TabsTrigger value="nodes">{t('knowledge.nodes')}</TabsTrigger>
            <TabsTrigger value="review">{t('knowledge.review')}</TabsTrigger>
            <TabsTrigger value="relationships">{t('knowledge.relationships')}</TabsTrigger>
          </TabsList>

          <TabsContent value="graph" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('knowledge.graph_explorer')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Button variant="outline">
                      <RefreshCw className="mr-2 h-4 w-4" />
                      Refresh
                    </Button>
                    <Button variant="outline">
                      <Eye className="mr-2 h-4 w-4" />
                      Fullscreen
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <div className="aspect-video bg-muted/50 rounded-lg border flex items-center justify-center">
                  <div className="text-center text-muted-foreground">
                    <Brain className="h-12 w-12 mx-auto mb-4 opacity-50" />
                    <p className="text-lg">{t('knowledge.graph_placeholder')}</p>
                    <p className="text-sm mt-2">{t('knowledge.graph_placeholder_desc')}</p>
                    <div className="mt-4 flex gap-2 justify-center">
                      <Button variant="outline" size="sm">Load Graph</Button>
                      <Button variant="outline" size="sm">Settings</Button>
                    </div>
                  </div>
                </div>
                <div className="mt-4 grid gap-4 md:grid-cols-4">
                  <Card>
                    <CardContent className="p-4 text-center">
                      <p className="text-3xl font-bold text-primary">{mockKnowledgeNodes.length}</p>
                      <p className="text-sm text-muted-foreground">{t('knowledge.total_nodes')}</p>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardContent className="p-4 text-center">
                      <p className="text-3xl font-bold text-accent-primary">{mockRelationships.length}</p>
                      <p className="text-sm text-muted-foreground">{t('knowledge.total_edges')}</p>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardContent className="p-4 text-center">
                      <p className="text-3xl font-bold text-ok">{mockKnowledgeNodes.filter(n => n.status === 'verified').length}</p>
                      <p className="text-sm text-muted-foreground">{t('knowledge.verified')}</p>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardContent className="p-4 text-center">
                      <p className="text-3xl font-bold text-warn">{mockKnowledgeNodes.filter(n => n.status === 'pending').length}</p>
                      <p className="text-sm text-muted-foreground">{t('knowledge.pending_review')}</p>
                    </CardContent>
                  </Card>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="nodes" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('knowledge.nodes_list')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Select value={typeFilter} onValueChange={setTypeFilter}>
                      <SelectTrigger className="w-[160px]">
                        <SelectValue placeholder={t('knowledge.filter_type')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Types</SelectItem>
                        {types.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}
                      </SelectContent>
                    </Select>
                    <Select value={statusFilter} onValueChange={setStatusFilter}>
                      <SelectTrigger className="w-[140px]">
                        <SelectValue placeholder={t('knowledge.filter_status')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Statuses</SelectItem>
                        <SelectItem value="verified">Verified</SelectItem>
                        <SelectItem value="pending">Pending</SelectItem>
                        <SelectItem value="rejected">Rejected</SelectItem>
                        <SelectItem value="draft">Draft</SelectItem>
                      </SelectContent>
                    </Select>
                    <Select value={projectFilter} onValueChange={setProjectFilter}>
                      <SelectTrigger className="w-[160px]">
                        <SelectValue placeholder={t('knowledge.filter_project')} />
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
                <div className="space-y-3">
                  {filteredNodes.map((node) => (
                    <Card key={node.id} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex flex-wrap items-start justify-between gap-4">
                          <div className="flex items-start gap-4 flex-1 min-w-0">
                            <div className="p-2 rounded-lg bg-primary/10">
                              {(() => {
                                const Icon = typeIcons[node.type] || Network;
                                return <Icon className="h-5 w-5 text-primary" />;
                              })()}
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="font-medium">{node.label}</span>
                                <Badge variant="outline">{node.type}</Badge>
                                <Badge variant={statusVariants[node.status] || 'default'}>
                                  {t(`knowledge.${node.status}`) || node.status}
                                </Badge>
                              </div>
                              <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
                                <span><strong>{t('knowledge.confidence')}:</strong> <span className={cn('font-mono', node.confidence >= 90 ? 'text-ok' : node.confidence >= 70 ? 'text-warn' : 'text-danger')}>{node.confidence}%</span></span>
                                <span><strong>{t('knowledge.project')}:</strong> {node.project}</span>
                              </div>
                              <div className="flex flex-wrap gap-1 mt-2">
                                {node.tags.map((tag) => (
                                  <Badge key={tag} variant="outline" className="text-xs">{tag}</Badge>
                                ))}
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <Button variant="ghost" size="icon" title="View Details">
                              <Eye className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="icon" title="Edit">
                              <Edit className="h-4 w-4" />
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

          <TabsContent value="review" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('knowledge.review_queue')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {mockReviewQueue.map((item) => (
                    <Card key={item.id} className="border-l-4 border-l-warn">
                      <CardContent className="p-4">
                        <div className="flex flex-wrap items-start justify-between gap-4">
                          <div className="flex items-start gap-4 flex-1 min-w-0">
                            <div className="p-2 rounded-lg bg-warn/10">
                              <AlertTriangle className="h-5 w-5 text-warn" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span className="font-medium">{item.node}</span>
                                <Badge variant="outline">{item.type}</Badge>
                              </div>
                              <p className="text-sm text-muted-foreground mt-1">Submitted by {item.submittedBy} • {item.project}</p>
                              <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
                                <span><strong>{t('knowledge.confidence')}:</strong> <span className={cn('font-mono', item.confidence >= 80 ? 'text-ok' : 'text-warn')}>{item.confidence}%</span></span>
                                <span><strong>{t('knowledge.submitted')}:</strong> <RelativeTime date={item.submitted} locale={locale} /></span>
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <Button variant="outline" size="sm">
                              <XCircle className="mr-1 h-3 w-3" />
                              Reject
                            </Button>
                            <Button size="sm">
                              <CheckCircle className="mr-1 h-3 w-3" />
                              Approve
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

          <TabsContent value="relationships" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('knowledge.relationships_list')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('knowledge.source')}</TableHead>
                        <TableHead>{t('knowledge.relationship')}</TableHead>
                        <TableHead>{t('knowledge.target')}</TableHead>
                        <TableHead>{t('knowledge.confidence')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockRelationships.map((rel) => (
                        <TableRow key={rel.id}>
                          <TableCell className="font-medium">{rel.source}</TableCell>
                          <TableCell><Badge variant="outline">{rel.type}</Badge></TableCell>
                          <TableCell className="font-medium">{rel.target}</TableCell>
                          <TableCell className="tabular-nums">{rel.confidence}%</TableCell>
                          <TableCell className="text-right">
                            <Button variant="ghost" size="icon"><Eye className="h-4 w-4" /></Button>
                          </TableCell>
                        </TableRow>
                      ))}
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