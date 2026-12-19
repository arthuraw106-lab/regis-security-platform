'use client';

import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { Search, RefreshCw, Shield, User, Key, Database, Globe, Bell, Palette, Languages, Save, Loader2, Eye, Edit, Trash2, Plus, Download, Upload, ChevronDown, ChevronUp, CheckCircle, XCircle, AlertTriangle, Wrench, Terminal, Server, Network } from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState } from 'react';
import { RelativeTime } from '@/components/ui/relative-time';
import { MOCK_BASE_TIME_SETTINGS, past, pastHours, pastDays } from '@/lib/mock-time';

export const dynamic = 'force-dynamic';

const mockUsers = [
  { id: 'user-1', name: 'Admin User', email: 'admin@regis.local', role: 'Admin', status: 'active', lastLogin: pastMinutes(MOCK_BASE_TIME_SETTINGS, 30), mfa: true },
  { id: 'user-2', name: 'Security Analyst', email: 'analyst@regis.local', role: 'Analyst', status: 'active', lastLogin: pastHours(MOCK_BASE_TIME_SETTINGS, 2), mfa: true },
  { id: 'user-3', name: 'Operator', email: 'operator@regis.local', role: 'Operator', status: 'active', lastLogin: pastDays(MOCK_BASE_TIME_SETTINGS, 1), mfa: false },
  { id: 'user-4', name: 'Viewer', email: 'viewer@regis.local', role: 'Viewer', status: 'inactive', lastLogin: pastDays(MOCK_BASE_TIME_SETTINGS, 7), mfa: false },
];

const mockApiKeys = [
  { id: 'key-1', name: 'CI/CD Pipeline', prefix: 'sk_live_', lastUsed: pastHours(MOCK_BASE_TIME_SETTINGS, 1), scopes: ['runs:read', 'runs:write', 'findings:read'], status: 'active' },
  { id: 'key-2', name: 'Monitoring Integration', prefix: 'sk_live_', lastUsed: pastDays(MOCK_BASE_TIME_SETTINGS, 1), scopes: ['runs:read', 'metrics:read'], status: 'active' },
  { id: 'key-3', name: 'Legacy Script', prefix: 'sk_live_', lastUsed: pastDays(MOCK_BASE_TIME_SETTINGS, 30), scopes: ['*'], status: 'revoked' },
];

const mockIntegrations = [
  { id: 'int-1', name: 'GitHub', type: 'vcs', status: 'connected', config: { org: 'regis-security', repos: 12 }, lastSync: pastMinutes(MOCK_BASE_TIME_SETTINGS, 15) },
  { id: 'int-2', name: 'GitLab', type: 'vcs', status: 'disconnected', config: { url: 'https://gitlab.example.com' }, lastSync: null },
  { id: 'int-3', name: 'Slack', type: 'notification', status: 'connected', config: { workspace: 'regis-sec', channels: ['#alerts', '#findings'] }, lastSync: pastMinutes(MOCK_BASE_TIME_SETTINGS, 5) },
  { id: 'int-4', name: 'Jira', type: 'ticketing', status: 'connected', config: { project: 'SEC', issueTypes: ['Bug', 'Task'] }, lastSync: pastHours(MOCK_BASE_TIME_SETTINGS, 1) },
  { id: 'int-5', name: 'Datadog', type: 'monitoring', status: 'error', config: { apiKey: '***', site: 'datadoghq.com' }, lastSync: pastDays(MOCK_BASE_TIME_SETTINGS, 2) },
];

function pastMinutes(base: number, minutes: number): string {
  return new Date(base - minutes * 60 * 1000).toISOString();
}

const statusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  active: 'success',
  inactive: 'secondary',
  revoked: 'destructive',
  connected: 'success',
  disconnected: 'secondary',
  error: 'destructive',
};

export default function SettingsPage() {
  const { t, locale, setLocale } = useLocale();
  const [activeTab, setActiveTab] = useState('general');
  const [saving, setSaving] = useState(false);
  const [theme, setTheme] = useState('system');
  const [notifications, setNotifications] = useState({ email: true, slack: true, inApp: true, criticalOnly: false });

  const handleSave = async () => {
    setSaving(true);
    await new Promise((r) => setTimeout(r, 1000));
    setSaving(false);
  };

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('settings.title')}</h1>
            <p className="text-muted-foreground">{t('settings.description')}</p>
          </div>
          <Button onClick={handleSave} disabled={saving}>
            <Save className="mr-2 h-4 w-4" />
            {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
            {t('settings.save_changes')}
          </Button>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList className="grid w-full grid-cols-7">
            <TabsTrigger value="general">{t('settings.general')}</TabsTrigger>
            <TabsTrigger value="appearance">{t('settings.appearance')}</TabsTrigger>
            <TabsTrigger value="notifications">{t('settings.notifications')}</TabsTrigger>
            <TabsTrigger value="users">{t('settings.users')}</TabsTrigger>
            <TabsTrigger value="api">{t('settings.api_keys')}</TabsTrigger>
            <TabsTrigger value="integrations">{t('settings.integrations')}</TabsTrigger>
            <TabsTrigger value="advanced">{t('settings.advanced')}</TabsTrigger>
          </TabsList>

          <TabsContent value="general" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('settings.general_settings')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <label className="text-sm font-medium">{t('settings.app_name')}</label>
                    <Input defaultValue="REGIS" placeholder="REGIS" />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium">{t('settings.timezone')}</label>
                    <Select>
                      <SelectTrigger>
                        <SelectValue placeholder="UTC" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="UTC">UTC</SelectItem>
                        <SelectItem value="America/New_York">Eastern Time</SelectItem>
                        <SelectItem value="America/Los_Angeles">Pacific Time</SelectItem>
                        <SelectItem value="Europe/London">London</SelectItem>
                        <SelectItem value="Europe/Paris">Paris</SelectItem>
                        <SelectItem value="Asia/Tokyo">Tokyo</SelectItem>
                        <SelectItem value="Asia/Dubai">Dubai</SelectItem>
                        <SelectItem value="Asia/Tehran">Tehran</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium">{t('settings.date_format')}</label>
                    <Select>
                      <SelectTrigger>
                        <SelectValue placeholder="YYYY-MM-DD" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="YYYY-MM-DD">YYYY-MM-DD</SelectItem>
                        <SelectItem value="DD/MM/YYYY">DD/MM/YYYY</SelectItem>
                        <SelectItem value="MM/DD/YYYY">MM/DD/YYYY</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium">{t('settings.default_language')}</label>
                    <Select value={locale} onValueChange={setLocale}>
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="en">English</SelectItem>
                        <SelectItem value="fa">فارسی</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="border-t pt-6 space-y-4">
                  <h3 className="text-lg font-medium">{t('settings.security')}</h3>
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium">{t('settings.mfa_required')}</p>
                        <p className="text-sm text-muted-foreground">{t('settings.mfa_required_desc')}</p>
                      </div>
                      <Switch defaultChecked />
                    </div>
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium">{t('settings.session_timeout')}</p>
                        <p className="text-sm text-muted-foreground">{t('settings.session_timeout_desc')}</p>
                      </div>
                      <Select defaultValue="24h">
                        <SelectTrigger className="w-[140px]">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="1h">1 Hour</SelectItem>
                          <SelectItem value="8h">8 Hours</SelectItem>
                          <SelectItem value="24h">24 Hours</SelectItem>
                          <SelectItem value="7d">7 Days</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium">{t('settings.password_policy')}</p>
                        <p className="text-sm text-muted-foreground">{t('settings.password_policy_desc')}</p>
                      </div>
                      <Switch defaultChecked />
                    </div>
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium">{t('settings.audit_logging')}</p>
                        <p className="text-sm text-muted-foreground">{t('settings.audit_logging_desc')}</p>
                      </div>
                      <Switch defaultChecked />
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="appearance" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('settings.appearance')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-2">
                  <label className="text-sm font-medium">{t('settings.theme')}</label>
                  <div className="flex gap-4">
                    {['light', 'dark', 'system'].map((t) => (
                      <label key={t} className="flex items-center gap-2 cursor-pointer">
                        <input type="radio" name="theme" value={t} checked={theme === t} onChange={(e) => setTheme(e.target.value)} className="sr-only" />
                        <div className={cn(
                          'p-4 border-2 rounded-lg transition-all',
                          theme === t ? 'border-primary bg-primary/5' : 'border-border hover:border-primary/50'
                        )}>
                          <span className="capitalize">{t}</span>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>

                <div className="border-t pt-6 space-y-2">
                  <label className="text-sm font-medium">{t('settings.accent_color')}</label>
                  <div className="flex gap-3 flex-wrap">
                    {['blue', 'indigo', 'purple', 'pink', 'red', 'orange', 'amber', 'yellow', 'lime', 'green', 'emerald', 'teal', 'cyan', 'sky'].map((color) => (
                      <button key={color} className={cn(
                        'w-10 h-10 rounded-lg border-2 transition-all',
                        `bg-${color}-500`,
                        `border-${color}-500`
                      )} />
                    ))}
                  </div>
                </div>

                <div className="border-t pt-6 space-y-2">
                  <label className="text-sm font-medium">{t('settings.compact_mode')}</label>
                  <Switch />
                  <p className="text-sm text-muted-foreground">{t('settings.compact_mode_desc')}</p>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="notifications" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('settings.notification_preferences')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-4">
                  {[
                    { key: 'email', label: t('settings.email_notifications'), desc: t('settings.email_notifications_desc') },
                    { key: 'slack', label: t('settings.slack_notifications'), desc: t('settings.slack_notifications_desc') },
                    { key: 'inApp', label: t('settings.in_app_notifications'), desc: t('settings.in_app_notifications_desc') },
                    { key: 'criticalOnly', label: t('settings.critical_only'), desc: t('settings.critical_only_desc') },
                  ].map(({ key, label, desc }) => (
                    <div key={key} className="flex items-center justify-between">
                      <div>
                        <p className="font-medium">{label}</p>
                        <p className="text-sm text-muted-foreground">{desc}</p>
                      </div>
                      <Switch checked={notifications[key as keyof typeof notifications]} onCheckedChange={(v) => setNotifications({ ...notifications, [key]: v })} />
                    </div>
                  ))}
                </div>

                <div className="border-t pt-6">
                  <h3 className="text-lg font-medium mb-4">{t('settings.event_subscriptions')}</h3>
                  <div className="grid gap-4 md:grid-cols-2">
                    {[
                      'run.started', 'run.completed', 'run.failed',
                      'approval.requested', 'approval.decided',
                      'finding.created', 'finding.resolved',
                      'agent.registered', 'agent.heartbeat_missed',
                    ].map((event) => (
                      <label key={event} className="flex items-center gap-2 cursor-pointer">
                        <input type="checkbox" defaultChecked className="rounded border-input" />
                        <span className="text-sm font-mono">{event}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="users" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('settings.user_management')}</CardTitle>
                  <Button>
                    <Plus className="mr-2 h-4 w-4" />
                    {t('settings.invite_user')}
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('settings.user')}</TableHead>
                        <TableHead>{t('settings.email')}</TableHead>
                        <TableHead>{t('settings.role')}</TableHead>
                        <TableHead>{t('settings.status')}</TableHead>
                        <TableHead>{t('settings.mfa')}</TableHead>
                        <TableHead>{t('settings.last_login')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockUsers.map((user, i) => (
                        <TableRow key={i}>
                          <TableCell>
                            <div className="flex items-center gap-3">
                              <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center">
                                <User className="h-4 w-4 text-primary" />
                              </div>
                              <span className="font-medium">{user.name}</span>
                            </div>
                          </TableCell>
                          <TableCell>{user.email}</TableCell>
                          <TableCell><Badge variant="outline">{user.role}</Badge></TableCell>
                          <TableCell><Badge variant={user.status === 'active' ? 'success' : 'secondary'}>{user.status}</Badge></TableCell>
                          <TableCell>
                            <Badge variant={user.mfa ? 'success' : 'secondary'}>
                              {user.mfa ? t('settings.enabled') : t('settings.disabled')}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-muted-foreground text-sm"><RelativeTime date={user.lastLogin} locale={locale} /></TableCell>
                          <TableCell className="text-right">
                            <Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button>
                            <Button variant="ghost" size="icon"><Trash2 className="h-4 w-4" /></Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="api" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('settings.api_keys')}</CardTitle>
                  <Button>
                    <Plus className="mr-2 h-4 w-4" />
                    {t('settings.create_key')}
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('settings.name')}</TableHead>
                        <TableHead>{t('settings.prefix')}</TableHead>
                        <TableHead>{t('settings.scopes')}</TableHead>
                        <TableHead>{t('settings.last_used')}</TableHead>
                        <TableHead>{t('settings.status')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {mockApiKeys.map((key, i) => (
                        <TableRow key={i}>
                          <TableCell className="font-medium">{key.name}</TableCell>
                          <TableCell className="font-mono text-sm">{key.prefix}****</TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              {key.scopes.map((s) => <Badge key={s} variant="outline" className="text-xs">{s}</Badge>)}
                            </div>
                          </TableCell>
                          <TableCell className="text-muted-foreground text-sm">{key.lastUsed ? <RelativeTime date={key.lastUsed} locale={locale} /> : t('settings.never')}</TableCell>
                          <TableCell><Badge variant={statusVariants[key.status] || 'default'}>{key.status}</Badge></TableCell>
                          <TableCell className="text-right">
                            <Button variant="ghost" size="icon"><Eye className="h-4 w-4" /></Button>
                            <Button variant="ghost" size="icon"><Trash2 className="h-4 w-4" /></Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="integrations" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('settings.integrations')}</CardTitle>
                  <Button>
                    <Plus className="mr-2 h-4 w-4" />
                    {t('settings.add_integration')}
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {mockIntegrations.map((int, i) => (
                    <Card key={i} className="border-l-4 border-l-primary">
                      <CardContent className="p-4">
                        <div className="flex flex-wrap items-center justify-between gap-4">
                          <div className="flex items-center gap-4 flex-1 min-w-0">
                            <div className="p-2 rounded-lg bg-primary/10">
                              {(() => {
                                switch (int.type) {
                                  case 'vcs': return <Network className="h-5 w-5 text-primary" />;
                                  case 'notification': return <Bell className="h-5 w-5 text-primary" />;
                                  case 'ticketing': return <Wrench className="h-5 w-5 text-primary" />;
                                  case 'monitoring': return <Server className="h-5 w-5 text-primary" />;
                                  default: return <Terminal className="h-5 w-5 text-primary" />;
                                }
                              })()}
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span className="font-medium">{int.name}</span>
                                <Badge variant="outline">{int.type}</Badge>
                                <Badge variant={statusVariants[int.status] || 'default'}>{int.status}</Badge>
                              </div>
                              <p className="text-sm text-muted-foreground mt-1">
                                {int.lastSync ? t('settings.last_synced') + ' ' + <RelativeTime date={int.lastSync} locale={locale} /> : t('settings.never_synced')}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <Button variant="outline" size="sm">
                              {int.status === 'connected' ? t('settings.disconnect') : t('settings.connect')}
                            </Button>
                            <Button variant="ghost" size="icon"><Edit className="h-4 w-4" /></Button>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="advanced" className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle>{t('settings.advanced')}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-4">
                  <h3 className="text-lg font-medium">{t('settings.database')}</h3>
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.db_host')}</label>
                      <Input defaultValue="localhost" />
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.db_port')}</label>
                      <Input defaultValue="5432" type="number" />
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.db_name')}</label>
                      <Input defaultValue="regis" />
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.db_pool_size')}</label>
                      <Input defaultValue="20" type="number" />
                    </div>
                  </div>
                </div>

                <div className="border-t pt-6 space-y-4">
                  <h3 className="text-lg font-medium">{t('settings.redis')}</h3>
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.redis_host')}</label>
                      <Input defaultValue="localhost" />
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.redis_port')}</label>
                      <Input defaultValue="6379" type="number" />
                    </div>
                  </div>
                </div>

                <div className="border-t pt-6 space-y-4">
                  <h3 className="text-lg font-medium">{t('settings.logging')}</h3>
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.log_level')}</label>
                      <Select defaultValue="info">
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="debug">Debug</SelectItem>
                          <SelectItem value="info">Info</SelectItem>
                          <SelectItem value="warn">Warning</SelectItem>
                          <SelectItem value="error">Error</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.log_format')}</label>
                      <Select defaultValue="json">
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="json">JSON</SelectItem>
                          <SelectItem value="text">Text</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.log_retention')}</label>
                      <Select defaultValue="30d">
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="7d">7 Days</SelectItem>
                          <SelectItem value="30d">30 Days</SelectItem>
                          <SelectItem value="90d">90 Days</SelectItem>
                          <SelectItem value="1y">1 Year</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-medium">{t('settings.log_destination')}</label>
                      <Select defaultValue="stdout">
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="stdout">Stdout</SelectItem>
                          <SelectItem value="file">File</SelectItem>
                          <SelectItem value="syslog">Syslog</SelectItem>
                          <SelectItem value="datadog">Datadog</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                </div>

                <div className="border-t pt-6 space-y-4">
                  <h3 className="text-lg font-medium">{t('settings.feature_flags')}</h3>
                  <div className="grid gap-4 md:grid-cols-2">
                    {[
                      { key: 'new_dashboard', label: t('settings.ff_new_dashboard'), desc: t('settings.ff_new_dashboard_desc') },
                      { key: 'enhanced_approvals', label: t('settings.ff_enhanced_approvals'), desc: t('settings.ff_enhanced_approvals_desc') },
                      { key: 'ai_summaries', label: t('settings.ff_ai_summaries'), desc: t('settings.ff_ai_summaries_desc') },
                      { key: 'beta_integrations', label: t('settings.ff_beta_integrations'), desc: t('settings.ff_beta_integrations_desc') },
                    ].map(({ key, label, desc }) => (
                      <div key={key} className="flex items-center justify-between">
                        <div>
                          <p className="font-medium">{label}</p>
                          <p className="text-sm text-muted-foreground">{desc}</p>
                        </div>
                        <Switch defaultChecked={['new_dashboard', 'enhanced_approvals'].includes(key)} />
                      </div>
                    ))}
                  </div>
                </div>

                <div className="border-t pt-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-lg font-medium">{t('settings.danger_zone')}</h3>
                      <p className="text-sm text-muted-foreground">{t('settings.danger_zone_desc')}</p>
                    </div>
                    <Button variant="destructive">
                      <Trash2 className="mr-2 h-4 w-4" />
                      {t('settings.delete_all_data')}
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}