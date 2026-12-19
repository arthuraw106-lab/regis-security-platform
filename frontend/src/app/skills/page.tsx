'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, RefreshCw, Plus, Edit, Trash2, Play, Pause, CheckCircle, AlertCircle, Clock, BarChart, Download, Upload } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';
import { RelativeTime } from '@/components/ui/relative-time';
import { MOCK_BASE_TIME_SKILLS, pastHours, pastDays } from '@/lib/mock-time';

export const dynamic = 'force-dynamic';

const mockSkills = [
  { id: 'skill-1', name: 'Vulnerability Scanner', version: 'v1.2.0', status: 'active', description: 'Scans for known vulnerabilities in code and dependencies', tools: ['nmap', 'semgrep', 'bandit'], health: 95, lastRun: pastHours(MOCK_BASE_TIME_SKILLS, 2) },
  { id: 'skill-2', name: 'Code Analyzer', version: 'v2.0.0', status: 'testing', description: 'Static analysis for security patterns', tools: ['eslint', 'sonarqube', 'codeql'], health: 87, lastRun: pastDays(MOCK_BASE_TIME_SKILLS, 1) },
  { id: 'skill-3', name: 'Compliance Checker', version: 'v1.5.0', status: 'active', description: 'Checks compliance against standards', tools: ['opa', 'terraform', 'kics'], health: 92, lastRun: pastHours(MOCK_BASE_TIME_SKILLS, 6) },
  { id: 'skill-4', name: 'Secret Detector', version: 'v0.9.0', status: 'validating', description: 'Detects secrets in code and config', tools: ['trufflehog', 'gitleaks'], health: 78, lastRun: pastDays(MOCK_BASE_TIME_SKILLS, 2) },
  { id: 'skill-5', name: 'Dependency Auditor', version: 'v1.0.0', status: 'draft', description: 'Audits dependencies for vulnerabilities', tools: ['npm audit', 'snyk', 'dependabot'], health: 0, lastRun: null },
];

const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  active: 'success',
  testing: 'warning',
  validating: 'warning',
  draft: 'secondary',
  retired: 'destructive',
};

const mockTools = [
  { id: 'tool-1', name: 'nmap', type: 'cli', version: '7.94', status: 'available', description: 'Network discovery and security auditing' },
  { id: 'tool-2', name: 'semgrep', type: 'cli', version: '1.45', status: 'available', description: 'Fast static analysis for finding bugs' },
  { id: 'tool-3', name: 'bandit', type: 'cli', version: '1.7.5', status: 'available', description: 'Security linter for Python code' },
  { id: 'tool-4', name: 'eslint', type: 'cli', version: '8.56', status: 'available', description: 'JavaScript/TypeScript linter' },
  { id: 'tool-5', name: 'codeql', type: 'cli', version: '2.12', status: 'available', description: 'Semantic code analysis engine' },
  { id: 'tool-6', name: 'trufflehog', type: 'cli', version: '3.55', status: 'available', description: 'Secret detection in repositories' },
  { id: 'tool-7', name: 'gitleaks', type: 'cli', version: '8.18', status: 'available', description: 'Secret detection and prevention' },
  { id: 'tool-8', name: 'opa', type: 'cli', version: '0.58', status: 'available', description: 'Open Policy Agent for policy enforcement' },
  { id: 'tool-9', name: 'kics', type: 'cli', version: '1.6', status: 'available', description: 'Infrastructure as Code security scanner' },
];

const toolStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  available: 'success',
  unavailable: 'destructive',
  installing: 'warning',
};

export default function SkillsPage() {
  const { t, locale } = useLocale();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [activeTab, setActiveTab] = useState('skills');

  const filteredSkills = mockSkills.filter((skill) => {
    const matchesSearch = skill.name.toLowerCase().includes(search.toLowerCase()) ||
      skill.description.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = !statusFilter || skill.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  const filteredTools = mockTools.filter((tool) => {
    const matchesSearch = tool.name.toLowerCase().includes(search.toLowerCase()) ||
      tool.description.toLowerCase().includes(search.toLowerCase());
    return matchesSearch;
  });

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('skills.title')}</h1>
            <p className="text-muted-foreground">{t('skills.description')}</p>
          </div>
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            {t('skills.new')}
          </Button>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="skills">{t('skills.skills')}</TabsTrigger>
            <TabsTrigger value="tools">{t('skills.tools')}</TabsTrigger>
            <TabsTrigger value="registry">{t('skills.registry')}</TabsTrigger>
          </TabsList>

          <TabsContent value="skills" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('skills.skills_list')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Select value={statusFilter} onValueChange={setStatusFilter}>
                      <SelectTrigger className="w-[160px]">
                        <SelectValue placeholder={t('skills.filter_status')} />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Statuses</SelectItem>
                        <SelectItem value="active">Active</SelectItem>
                        <SelectItem value="testing">Testing</SelectItem>
                        <SelectItem value="validating">Validating</SelectItem>
                        <SelectItem value="draft">Draft</SelectItem>
                        <SelectItem value="retired">Retired</SelectItem>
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
                  {filteredSkills.map((skill) => (
                    <Card key={skill.id} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex flex-wrap items-start justify-between gap-4">
                          <div className="flex items-start gap-4 flex-1 min-w-0">
                            <div className="p-2 rounded-lg bg-primary/10">
                              <BarChart className="h-5 w-5 text-primary" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span className="font-medium">{skill.name}</span>
                                <Badge variant="outline" className="font-mono text-xs">{skill.version}</Badge>
                                <Badge variant={statusVariants[skill.status] || 'default'}>
                                  {t(`skills.${skill.status}`) || skill.status}
                                </Badge>
                              </div>
                              <p className="text-sm text-muted-foreground mt-1">{skill.description}</p>
                              <div className="flex flex-wrap items-center gap-4 mt-2 text-sm text-muted-foreground">
                                <span><strong>{t('skills.tools')}:</strong> {skill.tools.join(', ')}</span>
                                <span><strong>{t('skills.health')}:</strong> <span className={cn('font-mono', skill.health >= 90 ? 'text-ok' : skill.health >= 70 ? 'text-warn' : 'text-danger')}>{skill.health}%</span></span>
                                <span><strong>{t('skills.last_run')}:</strong> {skill.lastRun ? <RelativeTime date={skill.lastRun} locale={locale} /> : t('skills.never')}</span>
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            {skill.status === 'active' && (
                              <Button variant="outline" size="sm">
                                <Pause className="mr-1 h-3 w-3" />
                                Pause
                              </Button>
                            )}
                            {skill.status !== 'active' && (
                              <Button variant="outline" size="sm">
                                <Play className="mr-1 h-3 w-3" />
                                Activate
                              </Button>
                            )}
                            <Button variant="ghost" size="icon" title="Edit">
                              <Edit className="h-4 w-4" />
                            </Button>
                            <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" title="Delete">
                              <Trash2 className="h-4 w-4" />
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

          <TabsContent value="tools" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('skills.tools_list')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <div className="relative">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                      <Input
                        placeholder={t('common.search')}
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        className="pl-10 w-[250px]"
                      />
                    </div>
                    <Button variant="outline">
                      <RefreshCw className="mr-2 h-4 w-4" />
                      Check Availability
                    </Button>
                    <Button>
                      <Plus className="mr-2 h-4 w-4" />
                      Add Tool
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('skills.name')}</TableHead>
                        <TableHead>{t('skills.type')}</TableHead>
                        <TableHead>{t('skills.version')}</TableHead>
                        <TableHead>{t('skills.status')}</TableHead>
                        <TableHead>{t('skills.description')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredTools.map((tool) => (
                        <TableRow key={tool.id}>
                          <TableCell className="font-mono font-medium">{tool.name}</TableCell>
                          <TableCell>
                            <Badge variant="outline">{tool.type}</Badge>
                          </TableCell>
                          <TableCell className="font-mono text-sm">{tool.version}</TableCell>
                          <TableCell>
                            <Badge variant={toolStatusVariants[tool.status] || 'default'}>
                              {t(`skills.${tool.status}`) || tool.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-muted-foreground">{tool.description}</TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon" title="Edit">
                                <Edit className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" title="Remove">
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

          <TabsContent value="registry" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('skills.registry')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex gap-4">
                  <Button>
                    <Upload className="mr-2 h-4 w-4" />
                    Import Skill
                  </Button>
                  <Button variant="outline">
                    <Download className="mr-2 h-4 w-4" />
                    Export Registry
                  </Button>
                </div>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {mockSkills.map((skill) => (
                    <Card key={skill.id} className="border-l-4 border-l-primary">
                      <CardHeader>
                        <div className="flex items-center justify-between">
                          <CardTitle>{skill.name}</CardTitle>
                          <Badge variant={statusVariants[skill.status] || 'default'}>
                            {skill.status}
                          </Badge>
                        </div>
                      </CardHeader>
                      <CardContent className="space-y-3">
                        <p className="text-sm text-muted-foreground">{skill.description}</p>
                        <div className="flex flex-wrap gap-1">
                          {skill.tools.map((tool) => (
                            <Badge key={tool} variant="secondary" className="text-xs">{tool}</Badge>
                          ))}
                        </div>
                        <div className="flex items-center justify-between pt-2 border-t">
                          <span className="text-sm text-muted-foreground">Health: <span className={cn('font-mono', skill.health >= 90 ? 'text-ok' : skill.health >= 70 ? 'text-warn' : 'text-danger')}>{skill.health}%</span></span>
                          <Badge variant="outline" className="font-mono text-xs">{skill.version}</Badge>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}