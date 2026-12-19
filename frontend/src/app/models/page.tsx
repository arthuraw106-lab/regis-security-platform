'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, RefreshCw, Shield, Zap, DollarSign, Wifi, WifiOff, CheckCircle, AlertCircle, Plus, Edit, Trash2, BarChart2, Eye } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';

export const dynamic = 'force-dynamic';

const mockProviders = [
  { id: 'prov-1', name: 'OpenAI', status: 'healthy', models: 12, rateLimit: '85%', breaker: 'closed', latency: '245ms' },
  { id: 'prov-2', name: 'Anthropic', status: 'healthy', models: 8, rateLimit: '42%', breaker: 'closed', latency: '312ms' },
  { id: 'prov-3', name: 'Local (Ollama)', status: 'degraded', models: 5, rateLimit: '10%', breaker: 'open', latency: '1.2s' },
  { id: 'prov-4', name: 'Azure OpenAI', status: 'healthy', models: 6, rateLimit: '67%', breaker: 'closed', latency: '189ms' },
];

const mockModels = [
  { id: 'model-1', name: 'gpt-4-turbo', provider: 'OpenAI', capabilities: ['tools', 'vision', 'function_calling', 'structured_output'], context: '128k', inputPrice: '$10.00', outputPrice: '$30.00', status: 'active', assignedAgents: 3 },
  { id: 'model-2', name: 'gpt-4', provider: 'OpenAI', capabilities: ['tools', 'function_calling', 'structured_output'], context: '8k', inputPrice: '$30.00', outputPrice: '$60.00', status: 'active', assignedAgents: 1 },
  { id: 'model-3', name: 'claude-3-opus', provider: 'Anthropic', capabilities: ['tools', 'vision', 'function_calling', 'structured_output'], context: '200k', inputPrice: '$15.00', outputPrice: '$75.00', status: 'active', assignedAgents: 2 },
  { id: 'model-4', name: 'claude-3-sonnet', provider: 'Anthropic', capabilities: ['tools', 'vision', 'function_calling', 'structured_output'], context: '200k', inputPrice: '$3.00', outputPrice: '$15.00', status: 'active', assignedAgents: 1 },
  { id: 'model-5', name: 'llama-3-70b', provider: 'Local (Ollama)', capabilities: ['tools', 'function_calling'], context: '8k', inputPrice: '$0.00', outputPrice: '$0.00', status: 'degraded', assignedAgents: 0 },
  { id: 'model-6', name: 'gpt-4-turbo-azure', provider: 'Azure OpenAI', capabilities: ['tools', 'vision', 'function_calling', 'structured_output'], context: '128k', inputPrice: '$10.00', outputPrice: '$30.00', status: 'active', assignedAgents: 2 },
];

const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  healthy: 'success',
  degraded: 'warning',
  down: 'destructive',
  active: 'success',
  inactive: 'secondary',
};

export default function ModelsPage() {
  const { t } = useLocale();
  const [search, setSearch] = useState('');
  const [providerFilter, setProviderFilter] = useState('');
  const [activeTab, setActiveTab] = useState('models');

  const providers = [...new Set(mockModels.map((m) => m.provider))];
  const filteredModels = mockModels.filter((model) => {
    const matchesSearch = model.name.toLowerCase().includes(search.toLowerCase()) ||
      model.provider.toLowerCase().includes(search.toLowerCase());
    const matchesProvider = !providerFilter || model.provider === providerFilter;
    return matchesSearch && matchesProvider;
  });

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('models.title')}</h1>
            <p className="text-muted-foreground">{t('models.description')}</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline">
              <RefreshCw className="mr-2 h-4 w-4" />
              {t('models.refresh_health')}
            </Button>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              {t('models.add_model')}
            </Button>
          </div>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="providers">{t('models.providers')}</TabsTrigger>
            <TabsTrigger value="models">{t('models.models')}</TabsTrigger>
            <TabsTrigger value="health">{t('models.health')}</TabsTrigger>
            <TabsTrigger value="credentials">{t('models.credentials')}</TabsTrigger>
            <TabsTrigger value="comparison">{t('models.comparison')}</TabsTrigger>
          </TabsList>

          <TabsContent value="providers" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('models.providers')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                  {mockProviders.map((provider) => (
                    <Card key={provider.id} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="font-medium">{provider.name}</p>
                            <p className="text-sm text-muted-foreground">{provider.models} {t('models.models_count')}</p>
                          </div>
                          <Badge variant={statusVariants[provider.status] || 'default'}>
                            {t(`models.${provider.status}`) || provider.status}
                          </Badge>
                        </div>
                        <div className="mt-4 grid grid-cols-2 gap-4 text-sm">
                          <div>
                            <p className="text-muted-foreground">{t('models.rate_limit')}</p>
                            <p className="font-mono">{provider.rateLimit}</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">{t('models.latency')}</p>
                            <p className="font-mono">{provider.latency}</p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">{t('models.breaker')}</p>
                            <p className={cn('font-mono', provider.breaker === 'open' ? 'text-destructive' : 'text-ok')}>
                              {provider.breaker}
                            </p>
                          </div>
                          <div>
                            <p className="text-muted-foreground">{t('models.assigned_agents')}</p>
                            <p className="font-mono">-</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="models" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('models.models_table')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Select value={providerFilter} onValueChange={setProviderFilter}>
                      <SelectTrigger className="w-[180px]">
                        <SelectValue placeholder={t('models.filter_provider')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Providers</SelectItem>
                        {providers.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}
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
                        <TableHead>{t('models.name')}</TableHead>
                        <TableHead>{t('models.provider')}</TableHead>
                        <TableHead>{t('models.capabilities')}</TableHead>
                        <TableHead>{t('models.context')}</TableHead>
                        <TableHead>{t('models.input_price')}</TableHead>
                        <TableHead>{t('models.output_price')}</TableHead>
                        <TableHead>{t('models.status')}</TableHead>
                        <TableHead>{t('models.assigned_agents')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredModels.map((model) => (
                        <TableRow key={model.id}>
                          <TableCell className="font-mono font-medium">{model.name}</TableCell>
                          <TableCell>
                            <Badge variant="outline">{model.provider}</Badge>
                          </TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              {model.capabilities.map((cap) => (
                                <Badge key={cap} variant="secondary" className="text-xs">{cap}</Badge>
                              ))}
                            </div>
                          </TableCell>
                          <TableCell className="font-mono text-sm">{model.context}</TableCell>
                          <TableCell className="font-mono tabular-nums">{model.inputPrice}/1M</TableCell>
                          <TableCell className="font-mono tabular-nums">{model.outputPrice}/1M</TableCell>
                          <TableCell>
                            <Badge variant={statusVariants[model.status] || 'default'}>
                              {t(`models.${model.status}`) || model.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="tabular-nums">{model.assignedAgents}</TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon" title="View Details">
                                <Eye className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" title="Edit">
                                <Edit className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" title="Delete">
                                <Trash2 className="h-4 w-4" />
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

          <TabsContent value="health" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('models.health')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {mockProviders.map((provider) => (
                    <Card key={provider.id}>
                      <CardHeader>
                        <div className="flex items-center justify-between">
                          <CardTitle>{provider.name}</CardTitle>
                          <Badge variant={statusVariants[provider.status] || 'default'}>
                            {provider.status}
                          </Badge>
                        </div>
                      </CardHeader>
                      <CardContent className="space-y-3">
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-muted-foreground">{t('models.circuit_breaker')}</span>
                          <Badge variant={provider.breaker === 'open' ? 'destructive' : 'success'}>
                            {provider.breaker}
                          </Badge>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-muted-foreground">{t('models.rate_limit')}</span>
                          <div className="flex items-center gap-2">
                            <div className="w-32 h-2 bg-muted rounded-full overflow-hidden">
                              <div className="h-full bg-primary" style={{ width: provider.rateLimit }} />
                            </div>
                            <span className="text-sm font-mono">{provider.rateLimit}</span>
                          </div>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-muted-foreground">{t('models.latency')}</span>
                          <span className="font-mono">{provider.latency}</span>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-muted-foreground">{t('models.models_count')}</span>
                          <span className="font-mono">{provider.models}</span>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-muted-foreground">{t('models.last_check')}</span>
                          <span className="text-sm text-muted-foreground">Just now</span>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="credentials" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('models.credentials')}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground mb-4">{t('models.credentials_desc')}</p>
                <div className="space-y-3">
                  {mockProviders.map((provider) => (
                    <Card key={provider.id} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="font-medium">{provider.name}</p>
                            <p className="text-sm text-muted-foreground">API Key configured ••••••••sk-xyz</p>
                          </div>
                          <Button variant="outline" size="sm">Rotate</Button>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="comparison" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('models.comparison')}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground mb-4">{t('models.comparison_desc')}</p>
                <div className="flex gap-4 mb-6">
                  <Select>
                    <SelectTrigger className="w-[300px]">
                      <SelectValue placeholder="Select Model A" />
                    </SelectTrigger>
                    <SelectContent>
                      {mockModels.map((m) => <SelectItem key={m.id} value={m.id}>{m.name} ({m.provider})</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <Select>
                    <SelectTrigger className="w-[300px]">
                      <SelectValue placeholder="Select Model B" />
                    </SelectTrigger>
                    <SelectContent>
                      {mockModels.map((m) => <SelectItem key={m.id} value={m.id}>{m.name} ({m.provider})</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <Button>
                    <BarChart2 className="mr-2 h-4 w-4" />
                    Run Comparison
                  </Button>
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <Card>
                    <CardHeader>
                      <CardTitle>Comparison Results</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="text-muted-foreground">Select two models and click "Run Comparison" to see side-by-side results.</p>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader>
                      <CardTitle>History</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="text-muted-foreground">No comparison runs yet.</p>
                    </CardContent>
                  </Card>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}