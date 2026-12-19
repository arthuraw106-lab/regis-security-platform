'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Search, BookOpen, Tag, Filter, ChevronDown, ChevronUp, MoreHorizontal, Eye, Edit, Plus, Download, Upload, Globe, Hash, Link } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';

export const dynamic = 'force-dynamic';

const mockTerms = [
  { id: 'term-1', term: 'SQL Injection', category: 'vulnerability', kind: 'CWE', status: 'verified', source: 'CWE-89', description: 'Improper neutralization of special elements used in an SQL command', tags: ['injection', 'database', 'owasp-top10'], lang: 'en' },
  { id: 'term-2', term: 'Cross-Site Scripting', category: 'vulnerability', kind: 'CWE', status: 'verified', source: 'CWE-79', description: 'Improper neutralization of input during web page generation', tags: ['xss', 'web', 'owasp-top10'], lang: 'en' },
  { id: 'term-3', term: 'تزریق SQL', category: 'vulnerability', kind: 'CWE', status: 'verified', source: 'CWE-89', description: 'حرفه‌ای‌سازی نادرست عناصر ویژه در دستور SQL', tags: ['تزریق', 'پایگاه‌داده', 'owasp-top10'], lang: 'fa' },
  { id: 'term-4', term: 'Path Traversal', category: 'vulnerability', kind: 'CWE', status: 'pending', source: 'CWE-22', description: 'Improper limitation of a pathname to a restricted directory', tags: ['path', 'filesystem', 'directory-traversal'], lang: 'en' },
  { id: 'term-5', term: 'Buffer Overflow', category: 'vulnerability', kind: 'CWE', status: 'verified', source: 'CWE-120', description: 'Copying data into a buffer without checking size', tags: ['memory', 'c', 'cpp'], lang: 'en' },
  { id: 'term-6', term: 'Authentication Bypass', category: 'weakness', kind: 'CAPEC', status: 'pending', source: 'CAPEC-123', description: 'Circumventing authentication mechanisms', tags: ['auth', 'bypass', 'access-control'], lang: 'en' },
];

const categories = ['vulnerability', 'weakness', 'attack-pattern', 'mitigation', 'tool'];
const kinds = ['CWE', 'CAPEC', 'CVE', 'CPE', 'CUSTOM'];
const statuses = ['verified', 'pending', 'rejected', 'deprecated'];

export default function DictionaryPage() {
  const { t } = useLocale();
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [kindFilter, setKindFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [langFilter, setLangFilter] = useState('');
  const [activeTab, setActiveTab] = useState('search');

  const filteredTerms = mockTerms.filter((term) => {
    const matchesSearch = term.term.toLowerCase().includes(search.toLowerCase()) ||
      term.description.toLowerCase().includes(search.toLowerCase()) ||
      term.source.toLowerCase().includes(search.toLowerCase()) ||
      term.tags.some((tag) => tag.toLowerCase().includes(search.toLowerCase()));
    const matchesCategory = !categoryFilter || term.category === categoryFilter;
    const matchesKind = !kindFilter || term.kind === kindFilter;
    const matchesStatus = !statusFilter || term.status === statusFilter;
    const matchesLang = !langFilter || term.lang === langFilter;
    return matchesSearch && matchesCategory && matchesKind && matchesStatus && matchesLang;
  });

  const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
    verified: 'success',
    pending: 'warning',
    rejected: 'destructive',
    deprecated: 'secondary',
  };

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('dictionary.title')}</h1>
            <p className="text-muted-foreground">{t('dictionary.description')}</p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline">
              <Download className="mr-2 h-4 w-4" />
              Export
            </Button>
            <Button variant="outline">
              <Upload className="mr-2 h-4 w-4" />
              Import
            </Button>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              {t('dictionary.new_term')}
            </Button>
          </div>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList>
            <TabsTrigger value="search">{t('dictionary.search')}</TabsTrigger>
            <TabsTrigger value="categories">{t('dictionary.categories')}</TabsTrigger>
            <TabsTrigger value="terms">{t('dictionary.all_terms')}</TabsTrigger>
          </TabsList>

          <TabsContent value="search" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('dictionary.search_terms')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex flex-wrap gap-4">
                  <div className="relative flex-1 min-w-[250px]">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                    <Input
                      placeholder={t('dictionary.search_placeholder')}
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      className="pl-10"
                    />
                  </div>
                  <Select value={categoryFilter} onValueChange={setCategoryFilter}>
                    <SelectTrigger className="w-[160px]">
                      <SelectValue placeholder={t('dictionary.filter_category')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">All Categories</SelectItem>
                      {categories.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <Select value={kindFilter} onValueChange={setKindFilter}>
                    <SelectTrigger className="w-[140px]">
                      <SelectValue placeholder={t('dictionary.filter_kind')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">All Kinds</SelectItem>
                      {kinds.map((k) => <SelectItem key={k} value={k}>{k}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <Select value={statusFilter} onValueChange={setStatusFilter}>
                    <SelectTrigger className="w-[140px]">
                      <SelectValue placeholder={t('dictionary.filter_status')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">All Statuses</SelectItem>
                      {statuses.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <Select value={langFilter} onValueChange={setLangFilter}>
                    <SelectTrigger className="w-[100px]">
                      <SelectValue placeholder="Lang" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">All</SelectItem>
                      <SelectItem value="en">EN</SelectItem>
                      <SelectItem value="fa">FA</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>{t('dictionary.results')} ({filteredTerms.length})</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {filteredTerms.map((term) => (
                    <Card key={term.id} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex flex-wrap items-start justify-between gap-4">
                          <div className="flex items-start gap-4 flex-1 min-w-0">
                            <div className="p-2 rounded-lg bg-primary/10">
                              <BookOpen className="h-5 w-5 text-primary" />
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="font-medium">{term.term}</span>
                                <Badge variant="outline">{term.source}</Badge>
                                <Badge variant="outline" className="font-mono text-xs">{term.kind}</Badge>
                                <Badge variant={statusVariants[term.status] || 'default'}>
                                  {t(`dictionary.${term.status}`) || term.status}
                                </Badge>
                                <Badge variant="secondary">{term.lang === 'fa' ? 'FA' : 'EN'}</Badge>
                              </div>
                              <p className="text-sm text-muted-foreground mt-1 line-clamp-2">{term.description}</p>
                              <div className="flex flex-wrap gap-1 mt-2">
                                {term.tags.map((tag) => (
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

          <TabsContent value="categories" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('dictionary.categories_overview')}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {categories.map((cat) => {
                    const count = mockTerms.filter((t) => t.category === cat).length;
                    return (
                      <Card key={cat} className="border-l-4 border-l-primary">
                        <CardContent className="p-4">
                          <div className="flex items-center justify-between">
                            <div>
                              <p className="font-medium capitalize">{cat}</p>
                              <p className="text-sm text-muted-foreground">{count} terms</p>
                            </div>
                            <Badge variant="outline">{count}</Badge>
                          </div>
                        </CardContent>
                      </Card>
                    );
                  })}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="terms" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <CardTitle>{t('dictionary.all_terms')}</CardTitle>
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
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('dictionary.term')}</TableHead>
                        <TableHead>{t('dictionary.category')}</TableHead>
                        <TableHead>{t('dictionary.kind')}</TableHead>
                        <TableHead>{t('dictionary.source')}</TableHead>
                        <TableHead>{t('dictionary.status')}</TableHead>
                        <TableHead>{t('dictionary.lang')}</TableHead>
                        <TableHead>{t('dictionary.tags')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredTerms.map((term) => (
                        <TableRow key={term.id}>
                          <TableCell className="font-medium">{term.term}</TableCell>
                          <TableCell><Badge variant="outline">{term.category}</Badge></TableCell>
                          <TableCell><Badge variant="outline" className="font-mono text-xs">{term.kind}</Badge></TableCell>
                          <TableCell className="font-mono text-sm">{term.source}</TableCell>
                          <TableCell><Badge variant={statusVariants[term.status] || 'default'}>{term.status}</Badge></TableCell>
                          <TableCell><Badge variant="secondary">{term.lang}</Badge></TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              {term.tags.slice(0, 3).map((tag) => (
                                <Badge key={tag} variant="secondary" className="text-xs">{tag}</Badge>
                              ))}
                              {term.tags.length > 3 && <Badge variant="secondary" className="text-xs">+{term.tags.length - 3}</Badge>}
                            </div>
                          </TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon"><Eye className="h-4 w-4" /></Button>
                              <Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button>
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
        </Tabs>
      </div>
    </Layout>
  );
}