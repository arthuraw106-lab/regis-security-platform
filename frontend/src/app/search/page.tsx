'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, RefreshCw, Plus, Edit, Trash2, Eye, Brain, Zap, Network, Filter, ChevronDown, ChevronUp, Download, Upload, AlertTriangle, CheckCircle, XCircle, FileText, Link2, ArrowUpRight, Globe, Hash, Tag } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';
import { RelativeTime } from '@/components/ui/relative-time';
import { MOCK_BASE_TIME_SEARCH, pastMinutes, pastHours, pastDays } from '@/lib/mock-time';

export const dynamic = 'force-dynamic';

const mockSearchResults = [
  { id: 'res-1', title: 'CVE-2024-1234: SQL Injection in User Login', type: 'vulnerability', score: 0.95, source: 'CVE Database', project: 'WebApp Security', snippet: 'Improper neutralization of special elements used in an SQL command leads to authentication bypass...', tags: ['sql', 'injection', 'auth'], lang: 'en', url: 'https://cve.org/CVE-2024-1234' },
  { id: 'res-2', title: 'XSS Prevention Best Practices', type: 'mitigation', score: 0.92, source: 'Security Guidelines', project: 'WebApp Security', snippet: 'Implement Content Security Policy, validate and sanitize all user inputs, use HttpOnly cookies...', tags: ['xss', 'prevention', 'csp'], lang: 'en', url: 'https://owasp.org/xss-prevention' },
  { id: 'res-3', title: 'تغییر مسیر باز (Open Redirect) در OAuth', type: 'vulnerability', score: 0.88, source: 'Persian Security Docs', project: 'Auth Service', snippet: 'اعتبارسنجی نادرست پارامتر redirect_uri در جریان OAuth اجازه می‌دهد مهاجم کاربران را به سایت‌های مخرب هدایت کند...', tags: ['oauth', 'redirect', 'fa'], lang: 'fa', url: 'https://example.com/fa/open-redirect' },
  { id: 'res-4', title: 'Weak JWT Secret Configuration', type: 'finding', score: 0.85, source: 'Code Audit', project: 'Mobile App', snippet: 'JWT signing key uses default/weak secret. Attacker can forge tokens and impersonate users...', tags: ['jwt', 'crypto', 'config'], lang: 'en', url: 'https://example.com/audit/jwt' },
  { id: 'res-5', title: 'CAPEC-123: Authentication Bypass Pattern', type: 'pattern', score: 0.82, source: 'CAPEC', project: 'Auth Service', snippet: 'An attacker bypasses authentication by exploiting a logic flaw in the verification process...', tags: ['auth', 'bypass', 'pattern'], lang: 'en', url: 'https://capec.mitre.org/data/definitions/123.html' },
  { id: 'res-6', title: 'Rate Limiting Bypass via Header Manipulation', type: 'vulnerability', score: 0.79, source: 'Bug Bounty', project: 'API Service', snippet: 'X-Forwarded-For header manipulation allows bypassing IP-based rate limits...', tags: ['rate-limit', 'bypass', 'api'], lang: 'en', url: 'https://example.com/bounty/rate-limit' },
];

const mockSources = [
  { id: 'src-1', name: 'CVE Database', type: 'external', status: 'active', lastSync: pastMinutes(MOCK_BASE_TIME_SEARCH, 30), items: 15420 },
  { id: 'src-2', name: 'CAPEC Patterns', type: 'external', status: 'active', lastSync: pastHours(MOCK_BASE_TIME_SEARCH, 2), items: 587 },
  { id: 'res-3', name: 'Internal Security Guidelines', type: 'internal', status: 'active', lastSync: pastDays(MOCK_BASE_TIME_SEARCH, 1), items: 234 },
  { id: 'res-4', name: 'Persian Security Docs', type: 'internal', status: 'active', lastSync: pastHours(MOCK_BASE_TIME_SEARCH, 6), items: 89 },
  { id: 'res-5', name: 'Bug Bounty Reports', type: 'external', status: 'pending', lastSync: pastDays(MOCK_BASE_TIME_SEARCH, 2), items: 156 },
  { id: 'res-6', name: 'Code Audit Results', type: 'internal', status: 'active', lastSync: pastHours(MOCK_BASE_TIME_SEARCH, 12), items: 42 },
];

const mockCitationIssues = [
  { id: 'cit-1', version: 'v2.1.0', project: 'WebApp Security', issue: 'Broken link to CVE-2023-4567', severity: 'high', found: pastHours(MOCK_BASE_TIME_SEARCH, 4) },
  { id: 'cit-2', version: 'v2.1.0', project: 'Auth Service', issue: 'Missing DOI for OWASP ASVS reference', severity: 'medium', found: pastHours(MOCK_BASE_TIME_SEARCH, 8) },
  { id: 'cit-3', version: 'v1.5.3', project: 'API Service', issue: 'Outdated NIST SP 800-53 revision', severity: 'low', found: pastDays(MOCK_BASE_TIME_SEARCH, 1) },
];

const types = ['vulnerability', 'pattern', 'mitigation', 'finding', 'weakness'];
const scopes = ['all', 'global', 'project', 'personal'];
const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  active: 'success',
  pending: 'warning',
  inactive: 'secondary',
  error: 'destructive',
};

export default function SearchPage() {
  const { t, locale } = useLocale();
  const [query, setQuery] = useState('');
  const [scope, setScope] = useState('all');
  const [typeFilter, setTypeFilter] = useState('');
  const [useSemantic, setUseSemantic] = useState(true);
  const [minScore, setMinScore] = useState(0.5);
  const [activeTab, setActiveTab] = useState('search');
  const [debouncedQuery, setDebouncedQuery] = useState('');

  const filteredResults = mockSearchResults
    .filter((r) => !typeFilter || r.type === typeFilter)
    .filter((r) => r.score >= minScore)
    .filter((r) => {
      if (!debouncedQuery) return true;
      const q = debouncedQuery.toLowerCase();
      return r.title.toLowerCase().includes(q) || r.snippet.toLowerCase().includes(q) || r.tags.some((t) => t.toLowerCase().includes(q));
    });

  const handleSearch = () => {
    setDebouncedQuery(query);
  };

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('search.title')}</h1>
            <p className="text-muted-foreground">{t('search.description')}</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline">
              <Download className="mr-2 h-4 w-4" />
              Export Results
            </Button>
            <Button variant="outline">
              <RefreshCw className="mr-2 h-4 w-4" />
              Reindex
            </Button>
          </div>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="search">{t('search.search')}</TabsTrigger>
            <TabsTrigger value="sources">{t('search.sources')}</TabsTrigger>
            <TabsTrigger value="citations">{t('search.citations')}</TabsTrigger>
            <TabsTrigger value="settings">{t('search.settings')}</TabsTrigger>
          </TabsList>

          <TabsContent value="search" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('search.search_interface')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex flex-wrap gap-4">
                  <div className="relative flex-1 min-w-[300px]">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                    <Input
                      placeholder={t('search.placeholder')}
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                      className="pl-10"
                    />
                  </div>
                  <Select value={scope} onValueChange={setScope}>
                    <SelectTrigger className="w-[160px]">
                      <SelectValue placeholder={t('search.scope')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All</SelectItem>
                      <SelectItem value="global">Global</SelectItem>
                      <SelectItem value="project">Project</SelectItem>
                      <SelectItem value="personal">Personal</SelectItem>
                    </SelectContent>
                  </Select>
                  <Select value={typeFilter} onValueChange={setTypeFilter}>
                    <SelectTrigger className="w-[160px]">
                      <SelectValue placeholder={t('search.filter_type')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">All Types</SelectItem>
                      {types.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={useSemantic}
                        onChange={(e) => setUseSemantic(e.target.checked)}
                        className="rounded border-input"
                      />
                      <span>{t('search.semantic')}</span>
                    </label>
                  </div>
                  <div className="flex items-center gap-2 min-w-[180px]">
                    <label className="text-sm text-muted-foreground">{t('search.min_score')}: {minScore.toFixed(1)}</label>
                    <input
                      type="range"
                      min="0"
                      max="1"
                      step="0.1"
                      value={minScore}
                      onChange={(e) => setMinScore(Number(e.target.value))}
                      className="flex-1"
                    />
                  </div>
                  <Button onClick={handleSearch}>
                    <Search className="mr-2 h-4 w-4" />
                    Search
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('search.results')} ({filteredResults.length})</CardTitle>
                  {debouncedQuery && (
                    <Badge variant="outline">{t('search.showing_for')} \"{debouncedQuery}\"</Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                {filteredResults.length === 0 && !debouncedQuery ? (
                  <div className="text-center py-12 text-muted-foreground">
                    <Brain className="h-12 w-12 mx-auto mb-4 opacity-50" />
                    <p className="text-lg">{t('search.no_query')}</p>
                    <p className="text-sm mt-2">{t('search.no_query_desc')}</p>
                  </div>
                ) : filteredResults.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground">
                    <AlertTriangle className="h-12 w-12 mx-auto mb-4 opacity-50" />
                    <p className="text-lg">{t('search.no_results')}</p>
                    <p className="text-sm mt-2">{t('search.no_results_desc')}</p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {filteredResults.map((result) => (
                      <Card key={result.id} className="border-l-4 border-l-primary hover:border-l-primary/80 transition-colors">
                        <CardContent className="p-4">
                          <div className="flex flex-wrap items-start justify-between gap-4">
                            <div className="flex items-start gap-4 flex-1 min-w-0">
                              <div className="p-2 rounded-lg bg-primary/10">
                                {(() => {
                                  const iconMap: Record<string, React.ComponentType<{ className?: string }>> = {
                                    vulnerability: AlertTriangle,
                                    pattern: Zap,
                                    mitigation: CheckCircle,
                                    finding: Network,
                                    weakness: AlertTriangle,
                                  };
                                  const Icon = iconMap[result.type] || Network;
                                  return <Icon className="h-5 w-5 text-primary" />;
                                })()}
                              </div>
                              <div className="min-w-0">
                                <div className="flex items-center gap-2 flex-wrap">
                                  <span className="font-medium">{result.title}</span>
                                  <Badge variant="outline">{result.type}</Badge>
                                  <Badge variant="secondary" className="font-mono text-xs">{result.source}</Badge>
                                  <Badge variant="secondary">{result.lang === 'fa' ? 'FA' : 'EN'}</Badge>
                                  <Badge variant="outline" className="font-mono tabular-nums">Score: {(result.score * 100).toFixed(0)}%</Badge>
                                </div>
                                <p className="text-sm text-muted-foreground mt-1 line-clamp-2">{result.snippet}</p>
                                <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
                                  <span><strong>{t('search.project')}:</strong> {result.project}</span>
                                </div>
                                <div className="flex flex-wrap gap-1 mt-2">
                                  {result.tags.map((tag) => (
                                    <Badge key={tag} variant="outline" className="text-xs">{tag}</Badge>
                                  ))}
                                </div>
                              </div>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <Button variant="ghost" size="icon" title="Open Source" onClick={() => window.open(result.url, '_blank')}>
                                <ArrowUpRight className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" title="View Details">
                                <Eye className="h-4 w-4" />
                              </Button>
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="sources" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('search.sources_management')}</CardTitle>
                  <Button>
                    <Plus className="mr-2 h-4 w-4" />
                    Add Source
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('search.source_name')}</TableHead>
                        <TableHead>{t('search.source_type')}</TableHead>
                        <TableHead>{t('search.status')}</TableHead>
                        <TableHead>{t('search.items_count')}</TableHead>
                        <TableHead>{t('search.last_sync')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockSources.map((source) => (
                        <TableRow key={source.id}>
                          <TableCell className="font-medium">{source.name}</TableCell>
                          <TableCell><Badge variant="outline">{source.type}</Badge></TableCell>
                          <TableCell><Badge variant={statusVariants[source.status] || 'default'}>{source.status}</Badge></TableCell>
                          <TableCell className="tabular-nums">{source.items.toLocaleString()}</TableCell>
                          <TableCell><RelativeTime date={source.lastSync} locale={locale} /></TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon" title="Sync Now">
                                <RefreshCw className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" title="Edit">
                                <Edit className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" title="View Details">
                                <Eye className="h-4 w-4" />
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="citations" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('search.citation_validation')}</CardTitle>
                  <div className="flex gap-2">
                    <Button variant="outline">
                      <RefreshCw className="mr-2 h-4 w-4" />
                      Validate All
                    </Button>
                    <Button variant="outline">
                      <FileText className="mr-2 h-4 w-4" />
                      Export Report
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {mockCitationIssues.length === 0 ? (
                    <div className="text-center py-12 text-muted-foreground">
                      <CheckCircle className="h-12 w-12 mx-auto mb-4 text-ok" />
                      <p className="text-lg">{t('search.no_citation_issues')}</p>
                    </div>
                  ) : (
                    <>
                      <div className="grid gap-4 md:grid-cols-3">
                        <Card>
                          <CardContent className="p-4 text-center">
                            <p className="text-3xl font-bold text-danger">{mockCitationIssues.filter(i => i.severity === 'high').length}</p>
                            <p className="text-sm text-muted-foreground">{t('search.high_severity')}</p>
                          </CardContent>
                        </Card>
                        <Card>
                          <CardContent className="p-4 text-center">
                            <p className="text-3xl font-bold text-warn">{mockCitationIssues.filter(i => i.severity === 'medium').length}</p>
                            <p className="text-sm text-muted-foreground">{t('search.medium_severity')}</p>
                          </CardContent>
                        </Card>
                        <Card>
                          <CardContent className="p-4 text-center">
                            <p className="text-3xl font-bold text-muted-foreground">{mockCitationIssues.filter(i => i.severity === 'low').length}</p>
                            <p className="text-sm text-muted-foreground">{t('search.low_severity')}</p>
                          </CardContent>
                        </Card>
                      </div>
                      <div className="overflow-x-auto">
                        <Table>
                          <TableHeader>
                            <TableRow>
                              <TableHead>{t('search.version')}</TableHead>
                              <TableHead>{t('search.project')}</TableHead>
                              <TableHead>{t('search.issue')}</TableHead>
                              <TableHead>{t('search.severity')}</TableHead>
                              <TableHead>{t('search.found')}</TableHead>
                              <TableHead className="text-right">{t('actions')}</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {mockCitationIssues.map((issue) => (
                              <TableRow key={issue.id}>
                                <TableCell className="font-mono text-sm">{issue.version}</TableCell>
                                <TableCell>{issue.project}</TableCell>
                                <TableCell>{issue.issue}</TableCell>
                                <TableCell>
                                  <Badge variant={issue.severity === 'high' ? 'destructive' : issue.severity === 'medium' ? 'warning' : 'secondary'}>
                                    {issue.severity}
                                  </Badge>
                                </TableCell>
                                <TableCell><RelativeTime date={issue.found} locale={locale} /></TableCell>
                                <TableCell className="text-right">
                                  <Button variant="ghost" size="icon" title="Fix">
                                    <Edit className="h-4 w-4" />
                                  </Button>
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    </>
                  )}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="settings" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('search.search_settings')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="grid gap-6 md:grid-cols-2">
                  <div className="space-y-4">
                    <h3 className="font-medium">{t('search.indexing_settings')}</h3>
                    <div className="space-y-3">
                      <label className="flex items-center justify-between">
                        <span>{t('search.auto_index')}</span>
                        <input type="checkbox" defaultChecked className="rounded border-input" />
                      </label>
                      <label className="flex items-center justify-between">
                        <span>{t('search.semantic_indexing')}</span>
                        <input type="checkbox" defaultChecked className="rounded border-input" />
                      </label>
                      <label className="flex items-center justify-between">
                        <span>{t('search.keyword_indexing')}</span>
                        <input type="checkbox" defaultChecked className="rounded border-input" />
                      </label>
                      <div>
                        <label className="block text-sm mb-1">{t('search.index_batch_size')}: 100</label>
                        <input type="range" min="10" max="1000" step="10" defaultValue={100} className="w-full" />
                      </div>
                    </div>
                  </div>
                  <div className="space-y-4">
                    <h3 className="font-medium">{t('search.search_behavior')}</h3>
                    <div className="space-y-3">
                      <label className="flex items-center justify-between">
                        <span>{t('search.fuzzy_matching')}</span>
                        <input type="checkbox" defaultChecked className="rounded border-input" />
                      </label>
                      <label className="flex items-center justify-between">
                        <span>{t('search.highlight_results')}</span>
                        <input type="checkbox" defaultChecked className="rounded border-input" />
                      </label>
                      <div>
                        <label className="block text-sm mb-1">{t('search.default_limit')}: 20</label>
                        <input type="range" min="5" max="100" step="5" defaultValue={20} className="w-full" />
                      </div>
                      <div>
                        <label className="block text-sm mb-1">{t('search.semantic_weight')}: 0.7</label>
                        <input type="range" min="0" max="1" step="0.1" defaultValue={0.7} className="w-full" />
                      </div>
                    </div>
                  </div>
                </div>
                <div className="pt-4 border-t flex justify-end gap-2">
                  <Button variant="outline">{t('common.cancel')}</Button>
                  <Button>{t('common.save')}</Button>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}