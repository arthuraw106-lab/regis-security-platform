'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableFooter, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, RefreshCw, DollarSign, TrendingUp, TrendingDown, Clock, CheckCircle, XCircle, AlertTriangle, BarChart, PieChart, Download, Upload, Calendar, Filter } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';

export const dynamic = 'force-dynamic';

const mockCostData = [
  { project: 'WebApp Security', agent: 'Code Reviewer', model: 'gpt-4-turbo', runs: 45, tokens: '1.2M', cost: '$245.50', avgLatency: '2.3s', successRate: '94%' },
  { project: 'API Service', agent: 'Scanner', model: 'claude-3-opus', runs: 28, tokens: '890k', cost: '$189.20', avgLatency: '3.1s', successRate: '89%' },
  { project: 'Mobile App', agent: 'Auditor', model: 'gpt-4', runs: 12, tokens: '340k', cost: '$67.80', avgLatency: '1.8s', successRate: '92%' },
  { project: 'Data Pipeline', agent: 'Analyzer', model: 'gpt-4-turbo', runs: 8, tokens: '210k', cost: '$42.10', avgLatency: '2.7s', successRate: '87%' },
  { project: 'Auth Service', agent: 'Code Reviewer', model: 'gpt-4-turbo', runs: 15, tokens: '420k', cost: '$84.30', avgLatency: '2.1s', successRate: '96%' },
];

const mockFindingsTrends = [
  { period: 'Week 1', critical: 2, high: 8, medium: 15, low: 22, resolved: 18 },
  { period: 'Week 2', critical: 1, high: 5, medium: 12, low: 18, resolved: 22 },
  { period: 'Week 3', critical: 3, high: 7, medium: 10, low: 15, resolved: 19 },
  { period: 'Week 4', critical: 0, high: 4, medium: 8, low: 12, resolved: 15 },
];

const mockAgentPerformance = [
  { agent: 'Code Reviewer', runs: 60, successRate: '95%', avgDuration: '2m 15s', avgCost: '$0.42', findingsFound: 45, falsePositives: 3 },
  { agent: 'Scanner', runs: 28, successRate: '89%', avgDuration: '4m 32s', avgCost: '$0.18', findingsFound: 32, falsePositives: 5 },
  { agent: 'Auditor', runs: 12, successRate: '92%', avgDuration: '3m 45s', avgCost: '$0.56', findingsFound: 18, falsePositives: 1 },
  { agent: 'Analyzer', runs: 8, successRate: '87%', avgDuration: '1m 55s', avgCost: '$0.12', findingsFound: 12, falsePositives: 2 },
];

const mockRetrievalQuality = [
  { query: 'SQL injection patterns', relevant: 42, retrieved: 50, precision: '84%', recall: '78%', f1: '81%' },
  { query: 'XSS bypass techniques', relevant: 35, retrieved: 40, precision: '87%', recall: '80%', f1: '83%' },
  { query: 'Auth bypass methods', relevant: 28, retrieved: 32, precision: '87%', recall: '82%', f1: '85%' },
  { query: 'Crypto vulnerabilities', relevant: 15, retrieved: 20, precision: '75%', recall: '68%', f1: '71%' },
];

export default function AnalyticsPage() {
  const { t } = useLocale();
  const [dateRange, setDateRange] = useState('30d');
  const [activeTab, setActiveTab] = useState('overview');

  const totalCost = mockCostData.reduce((sum, d) => sum + parseFloat(d.cost.replace('$', '')), 0);
  const totalRuns = mockCostData.reduce((sum, d) => sum + d.runs, 0);
  const avgSuccessRate = Math.round(mockCostData.reduce((sum, d) => sum + parseFloat(d.successRate), 0) / mockCostData.length);

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('analytics.title')}</h1>
            <p className="text-muted-foreground">{t('analytics.description')}</p>
          </div>
          <div className="flex items-center gap-2">
            <Select value={dateRange} onValueChange={setDateRange}>
              <SelectTrigger className="w-[140px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="7d">Last 7 days</SelectItem>
                <SelectItem value="30d">Last 30 days</SelectItem>
                <SelectItem value="90d">Last 90 days</SelectItem>
                <SelectItem value="custom">Custom range</SelectItem>
              </SelectContent>
            </Select>
            <Button variant="outline">
              <Download className="mr-2 h-4 w-4" />
              Export Report
            </Button>
            <Button>
              <RefreshCw className="mr-2 h-4 w-4" />
              Refresh
            </Button>
          </div>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="overview">{t('analytics.overview')}</TabsTrigger>
            <TabsTrigger value="costs">{t('analytics.costs')}</TabsTrigger>
            <TabsTrigger value="performance">{t('analytics.performance')}</TabsTrigger>
            <TabsTrigger value="findings">{t('analytics.findings')}</TabsTrigger>
            <TabsTrigger value="retrieval">{t('analytics.retrieval')}</TabsTrigger>
            <TabsTrigger value="agents">{t('analytics.agents')}</TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium">{t('analytics.total_cost')}</CardTitle>
                  <DollarSign className="h-4 w-4 text-primary" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">${totalCost.toFixed(2)}</div>
                  <p className="text-xs text-muted-foreground">{t('analytics.vs_last_period')}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium">{t('analytics.total_runs')}</CardTitle>
                  <TrendingUp className="h-4 w-4 text-ok" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">{totalRuns}</div>
                  <p className="text-xs text-muted-foreground">{t('analytics.vs_last_period')}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium">{t('analytics.success_rate')}</CardTitle>
                  <CheckCircle className="h-4 w-4 text-ok" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">{avgSuccessRate}%</div>
                  <p className="text-xs text-muted-foreground">{t('analytics.vs_last_period')}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium">{t('analytics.avg_latency')}</CardTitle>
                  <Clock className="h-4 w-4 text-accent-primary" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">2.4s</div>
                  <p className="text-xs text-muted-foreground">{t('analytics.vs_last_period')}</p>
                </CardContent>
              </Card>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>{t('analytics.cost_by_model')}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="aspect-video bg-muted/50 rounded-lg border flex items-center justify-center">
                    <p className="text-muted-foreground">{t('analytics.chart_placeholder')}</p>
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>{t('analytics.runs_over_time')}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="aspect-video bg-muted/50 rounded-lg border flex items-center justify-center">
                    <p className="text-muted-foreground">{t('analytics.chart_placeholder')}</p>
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="costs" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('analytics.cost_breakdown')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('analytics.project')}</TableHead>
                        <TableHead>{t('analytics.agent')}</TableHead>
                        <TableHead>{t('analytics.model')}</TableHead>
                        <TableHead>{t('analytics.runs')}</TableHead>
                        <TableHead>{t('analytics.tokens')}</TableHead>
                        <TableHead>{t('analytics.cost')}</TableHead>
                        <TableHead>{t('analytics.avg_latency')}</TableHead>
                        <TableHead>{t('analytics.success_rate')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockCostData.map((data, i) => (
                        <TableRow key={i}>
                          <TableCell>
                            <Badge variant="outline">{data.project}</Badge>
                          </TableCell>
                          <TableCell>{data.agent}</TableCell>
                          <TableCell className="font-mono text-sm">{data.model}</TableCell>
                          <TableCell className="tabular-nums">{data.runs}</TableCell>
                          <TableCell className="tabular-nums">{data.tokens}</TableCell>
                          <TableCell className="tabular-nums font-mono">{data.cost}</TableCell>
                          <TableCell className="tabular-nums">{data.avgLatency}</TableCell>
                          <TableCell><Badge variant="success">{data.successRate}</Badge></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                    <TableFooter>
                      <TableRow>
                        <TableHead colSpan={5} className="text-right">Total</TableHead>
                        <TableHead className="tabular-nums font-mono">${totalCost.toFixed(2)}</TableHead>
                        <TableHead></TableHead>
                        <TableHead></TableHead>
                      </TableRow>
                    </TableFooter>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="performance" className="space-y-4">
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>{t('analytics.latency_distribution')}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="aspect-video bg-muted/50 rounded-lg border flex items-center justify-center">
                    <p className="text-muted-foreground">{t('analytics.chart_placeholder')}</p>
                  </div>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>{t('analytics.token_usage')}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="aspect-video bg-muted/50 rounded-lg border flex items-center justify-center">
                    <p className="text-muted-foreground">{t('analytics.chart_placeholder')}</p>
                  </div>
                </CardContent>
              </Card>
            </div>
            <Card>
              <CardHeader>
                <CardTitle>{t('analytics.refusal_fallback_rates')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('analytics.model')}</TableHead>
                        <TableHead>{t('analytics.refusal_rate')}</TableHead>
                        <TableHead>{t('analytics.fallback_rate')}</TableHead>
                        <TableHead>{t('analytics.avg_retries')}</TableHead>
                        <TableHead>{t('analytics.timeout_rate')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      <TableRow><TableCell>gpt-4-turbo</TableCell><TableCell>2.1%</TableCell><TableCell>0.5%</TableCell><TableCell>1.2</TableCell><TableCell>0.3%</TableCell></TableRow>
                      <TableRow><TableCell>claude-3-opus</TableCell><TableCell>1.8%</TableCell><TableCell>0.3%</TableCell><TableCell>1.1</TableCell><TableCell>0.2%</TableCell></TableRow>
                      <TableRow><TableCell>gpt-4</TableCell><TableCell>3.2%</TableCell><TableCell>0.8%</TableCell><TableCell>1.5</TableCell><TableCell>0.5%</TableCell></TableRow>
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="findings" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('analytics.findings_trends')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="aspect-video bg-muted/50 rounded-lg border flex items-center justify-center">
                  <p className="text-muted-foreground">{t('analytics.chart_placeholder')}</p>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>{t('analytics.findings_by_severity')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('analytics.period')}</TableHead>
                        <TableHead><Badge variant="destructive">Critical</Badge></TableHead>
                        <TableHead><Badge variant="destructive">High</Badge></TableHead>
                        <TableHead><Badge variant="warning">Medium</Badge></TableHead>
                        <TableHead><Badge variant="secondary">Low</Badge></TableHead>
                        <TableHead><Badge variant="success">{t('analytics.resolved')}</Badge></TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockFindingsTrends.map((trend, i) => (
                        <TableRow key={i}>
                          <TableCell>{trend.period}</TableCell>
                          <TableCell className="tabular-nums text-destructive">{trend.critical}</TableCell>
                          <TableCell className="tabular-nums text-destructive">{trend.high}</TableCell>
                          <TableCell className="tabular-nums text-warn">{trend.medium}</TableCell>
                          <TableCell className="tabular-nums text-muted-foreground">{trend.low}</TableCell>
                          <TableCell className="tabular-nums text-ok">{trend.resolved}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="retrieval" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('analytics.retrieval_quality')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('analytics.query')}</TableHead>
                        <TableHead>{t('analytics.relevant')}</TableHead>
                        <TableHead>{t('analytics.retrieved')}</TableHead>
                        <TableHead>{t('analytics.precision')}</TableHead>
                        <TableHead>{t('analytics.recall')}</TableHead>
                        <TableHead>{t('analytics.f1')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockRetrievalQuality.map((q, i) => (
                        <TableRow key={i}>
                          <TableCell className="font-mono text-sm">{q.query}</TableCell>
                          <TableCell className="tabular-nums">{q.relevant}</TableCell>
                          <TableCell className="tabular-nums">{q.retrieved}</TableCell>
                          <TableCell><Badge variant="success">{q.precision}</Badge></TableCell>
                          <TableCell><Badge variant="outline">{q.recall}</Badge></TableCell>
                          <TableCell><Badge variant="outline">{q.f1}</Badge></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="agents" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('analytics.agent_performance')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('analytics.agent')}</TableHead>
                        <TableHead>{t('analytics.runs')}</TableHead>
                        <TableHead>{t('analytics.success_rate')}</TableHead>
                        <TableHead>{t('analytics.avg_duration')}</TableHead>
                        <TableHead>{t('analytics.avg_cost')}</TableHead>
                        <TableHead>{t('analytics.findings_found')}</TableHead>
                        <TableHead>{t('analytics.false_positives')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockAgentPerformance.map((agent, i) => (
                        <TableRow key={i}>
                          <TableCell className="font-medium">{agent.agent}</TableCell>
                          <TableCell className="tabular-nums">{agent.runs}</TableCell>
                          <TableCell><Badge variant="success">{agent.successRate}</Badge></TableCell>
                          <TableCell className="tabular-nums">{agent.avgDuration}</TableCell>
                          <TableCell className="tabular-nums font-mono">{agent.avgCost}</TableCell>
                          <TableCell className="tabular-nums">{agent.findingsFound}</TableCell>
                          <TableCell className="tabular-nums text-warn">{agent.falsePositives}</TableCell>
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