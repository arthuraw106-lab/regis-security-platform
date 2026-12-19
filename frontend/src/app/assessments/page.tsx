'use client';

// eslint-disable @typescript-eslint/no-explicit-any
import * as React from 'react';
import { Layout } from '@/components/layout/layout';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import {
  ClipboardCheck, Plus, Edit, Trash2, Check, X, Eye, Copy, Download, Upload, ChevronDown, ChevronUp,
  AlertCircle, CheckCircle, Loader2, GitBranch, Code2, FileText, Search, Filter,
  Play, Pause, RotateCw, Shield, Layers, Activity, XCircle, MoreHorizontal,
  FileSearch, ClipboardList, FileQuestion, FileCheck, AlertTriangle, Wrench, Settings,
  Archive, RefreshCw, Flag, Star, MessageSquare
} from 'lucide-react';
import { useLocale } from '@/components/providers/locale-provider';
import { cn } from '@/lib/utils';
import { useState, useCallback } from 'react';
import { useCurrentProject } from '@/components/providers/project-provider';
import {
  useAssessmentTemplates,
  useCreateAssessmentTemplate,
  useUpdateAssessmentTemplate,
  useDeleteAssessmentTemplate,
  useAssessmentTemplate,
  useAssessments,
  useCreateAssessment,
  useUpdateAssessment,
  useDeleteAssessment,
  useAssessment,
  useApproveAssessmentScope,
  useApproveAssessmentPlan,
  useFindings,
  useCreateFinding,
  useUpdateFinding,
  useDeleteFinding,
  useVerifyFinding,
  useTriageFinding,
  useFinding,
  useEvidence,
  useCreateEvidence,
  useUpdateEvidence,
  useDeleteEvidence,
  useEvidenceItem,
  useReports,
  useCreateReport,
  useUpdateReport,
  useDeleteReport,
  useSubmitReportForReview,
  useApproveReport,
  useReleaseReport,
  useReport,
  useAnalyzerPlugins,
  useCreateAnalyzerPlugin,
  useUpdateAnalyzerPlugin,
  useDeleteAnalyzerPlugin,
  useAnalyzerPlugin,
} from '@/api/hooks';
import {
  AssessmentStatus,
  AssessmentScopeStatus,
  AssessmentPlanStatus,
  FindingStatus,
  FindingSeverity,
  EvidenceStatus,
  ReportStatus,
  AnalyzerPluginStatus,
} from '@/api';
import type { AssessmentTemplateRead as BaseAssessmentTemplateRead, AssessmentRead as BaseAssessmentRead, FindingRead as BaseFindingRead, EvidenceRead as BaseEvidenceRead, ReportRead as BaseReportRead, AnalyzerPluginRead as BaseAnalyzerPluginRead } from '@/api';

type AssessmentTemplateRead = BaseAssessmentTemplateRead & { framework?: string; checklists?: number; checklists_count?: number };
type AssessmentRead = BaseAssessmentRead & { template?: { name: string }; asset_ids?: string[]; scope_status?: string; plan_status?: string };
type FindingRead = BaseFindingRead & { asset?: { name: string }; asset_id?: string; evidence_refs?: string[] };
type EvidenceRead = BaseEvidenceRead & { title?: string; source?: string; status?: string; finding?: { title: string } };
type ReportRead = BaseReportRead & { findings_included?: string[] };
type AnalyzerPluginRead = BaseAnalyzerPluginRead & { supported_frameworks?: string[] };
import { toast } from '@/hooks/use-toast';

export const dynamic = 'force-dynamic';

const assessmentStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  planning: 'secondary',
  scope_approval: 'warning',
  scope_approved: 'success',
  plan_approval: 'warning',
  plan_approved: 'success',
  in_progress: 'default',
  review: 'warning',
  completed: 'success',
  cancelled: 'destructive',
};

const scopeStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  draft: 'secondary',
  pending: 'warning',
  approved: 'success',
  rejected: 'destructive',
};

const planStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  draft: 'secondary',
  pending: 'warning',
  approved: 'success',
  rejected: 'destructive',
};

const findingStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  open: 'default',
  triaged: 'warning',
  investigating: 'default',
  verified: 'success',
  false_positive: 'secondary',
  resolved: 'success',
  rejected: 'destructive',
};

const findingSeverityVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  critical: 'destructive',
  high: 'destructive',
  medium: 'warning',
  low: 'success',
  info: 'secondary',
};

const evidenceStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  collected: 'secondary',
  validated: 'success',
  rejected: 'destructive',
  archived: 'secondary',
};

const reportStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  drafting: 'secondary',
  in_review: 'warning',
  approved: 'success',
  released: 'success',
  archived: 'secondary',
};

const pluginStatusVariants: Record<string, 'default' | 'success' | 'destructive' | 'secondary' | 'warning'> = {
  active: 'success',
  inactive: 'secondary',
  deprecated: 'destructive',
};

interface TemplateFormData {
  name: string;
  description: string;
  framework: string;
  version: string;
  scope_template: Record<string, unknown>;
  plan_template: Record<string, unknown>;
  checklists: Record<string, unknown>[];
}

interface AssessmentFormData {
  name: string;
  description: string;
  template_id: string;
  asset_ids: string[];
  scope: Record<string, unknown>;
  plan: Record<string, unknown>;
}

interface FindingFormData {
  title: string;
  description: string;
  severity: string;
  status: string;
  asset_id: string;
  template_control_id?: string;
  evidence_refs: string[];
  tags: string[];
}

interface EvidenceFormData {
  title: string;
  description: string;
  type: string;
  source: string;
  finding_id?: string;
  content: Record<string, unknown>;
  metadata: Record<string, unknown>;
}

interface ReportFormData {
  title: string;
  description: string;
  type: string;
  template_id?: string;
  sections: Record<string, unknown>[];
  findings_included: string[];
}

interface PluginFormData {
  name: string;
  description: string;
  version: string;
  type: string;
  config_schema: Record<string, unknown>;
  execution_config: Record<string, unknown>;
  supported_frameworks: string[];
}

export default function AssessmentsPage() {
  const { t } = useLocale();
  const currentProject = useCurrentProject();
  const projectId = currentProject?.id;

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedAssessmentId, setSelectedAssessmentId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<
    | 'templates'
    | 'assessments'
    | 'findings'
    | 'evidence'
    | 'reports'
    | 'plugins'
  >('assessments');
  
  // Dialog states
  const [templateDialogOpen, setTemplateDialogOpen] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState(false);
  const [templateForm, setTemplateForm] = useState<TemplateFormData>({
    name: '',
    description: '',
    framework: 'iso27001',
    version: '1.0.0',
    scope_template: {},
    plan_template: {},
    checklists: [],
  });

  const [assessmentDialogOpen, setAssessmentDialogOpen] = useState(false);
  const [editingAssessment, setEditingAssessment] = useState(false);
  const [assessmentForm, setAssessmentForm] = useState<AssessmentFormData>({
    name: '',
    description: '',
    template_id: '',
    asset_ids: [],
    scope: {},
    plan: {},
  });

  const [findingDialogOpen, setFindingDialogOpen] = useState(false);
  const [editingFinding, setEditingFinding] = useState(false);
  const [findingForm, setFindingForm] = useState<FindingFormData>({
    title: '',
    description: '',
    severity: 'medium',
    status: 'open',
    asset_id: '',
    evidence_refs: [],
    tags: [],
  });

  const [evidenceDialogOpen, setEvidenceDialogOpen] = useState(false);
  const [editingEvidence, setEditingEvidence] = useState(false);
  const [evidenceForm, setEvidenceForm] = useState<EvidenceFormData>({
    title: '',
    description: '',
    type: 'document',
    source: 'manual',
    content: {},
    metadata: {},
  });

  const [reportDialogOpen, setReportDialogOpen] = useState(false);
  const [editingReport, setEditingReport] = useState(false);
  const [reportForm, setReportForm] = useState<ReportFormData>({
    title: '',
    description: '',
    type: 'executive',
    sections: [],
    findings_included: [],
  });

  const [pluginDialogOpen, setPluginDialogOpen] = useState(false);
  const [editingPlugin, setEditingPlugin] = useState(false);
  const [pluginForm, setPluginForm] = useState<PluginFormData>({
    name: '',
    description: '',
    version: '1.0.0',
    type: 'scanner',
    config_schema: {},
    execution_config: {},
    supported_frameworks: [],
  });

  // Data state
  const [templates, setTemplates] = useState<AssessmentTemplateRead[]>([]);
  const [assessments, setAssessments] = useState<AssessmentRead[]>([]);
  const [findings, setFindings] = useState<FindingRead[]>([]);
  const [evidenceItems, setEvidenceItems] = useState<EvidenceRead[]>([]);
  const [reports, setReports] = useState<ReportRead[]>([]);
  const [plugins, setPlugins] = useState<AnalyzerPluginRead[]>([]);

  // API hooks - Templates
  const { data: templatesData, loading: templatesLoading, error: templatesError, refetch: refetchTemplates } = useAssessmentTemplates(projectId || '', 1, 50);
  const createTemplateMutation = useCreateAssessmentTemplate(projectId || '');
  const updateTemplateMutation = useUpdateAssessmentTemplate(projectId || '', '');
  const deleteTemplateMutation = useDeleteAssessmentTemplate(projectId || '', '');

  // API hooks - Assessments
  const { data: assessmentsData, loading: assessmentsLoading, error: assessmentsError, refetch: refetchAssessments } = useAssessments(projectId || '', 1, 50, statusFilter || undefined);
  const createAssessmentMutation = useCreateAssessment(projectId || '');
  const updateAssessmentMutation = useUpdateAssessment(projectId || '', '');
  const deleteAssessmentMutation = useDeleteAssessment(projectId || '', '');
  const approveScopeMutation = useApproveAssessmentScope(projectId || '', '');
  const approvePlanMutation = useApproveAssessmentPlan(projectId || '', '');

  // API hooks - Findings
  const { data: findingsData, loading: findingsLoading, error: findingsError, refetch: refetchFindings } = useFindings(selectedAssessmentId || '', projectId || '');
  const createFindingMutation = useCreateFinding(projectId || '', selectedAssessmentId || '');
  const updateFindingMutation = useUpdateFinding(projectId || '', selectedAssessmentId || '', '');
  const deleteFindingMutation = useDeleteFinding(projectId || '', selectedAssessmentId || '', '');
  const verifyFindingMutation = useVerifyFinding(projectId || '', selectedAssessmentId || '', '');
  const triageFindingMutation = useTriageFinding(projectId || '', selectedAssessmentId || '', '');

  // API hooks - Evidence
  const { data: evidenceData, loading: evidenceLoading, error: evidenceError, refetch: refetchEvidence } = useEvidence(selectedAssessmentId || '', projectId || '');
  const createEvidenceMutation = useCreateEvidence(projectId || '', selectedAssessmentId || '');
  const updateEvidenceMutation = useUpdateEvidence(projectId || '', selectedAssessmentId || '', '');
  const deleteEvidenceMutation = useDeleteEvidence(projectId || '', selectedAssessmentId || '', '');

  // API hooks - Reports
  const { data: reportsData, loading: reportsLoading, error: reportsError, refetch: refetchReports } = useReports(selectedAssessmentId || '', projectId || '');
  const createReportMutation = useCreateReport(projectId || '', selectedAssessmentId || '');
  const updateReportMutation = useUpdateReport(projectId || '', selectedAssessmentId || '', '');
  const deleteReportMutation = useDeleteReport(projectId || '', selectedAssessmentId || '', '');
  const submitReportMutation = useSubmitReportForReview(projectId || '', selectedAssessmentId || '', '');
  const approveReportMutation = useApproveReport(projectId || '', selectedAssessmentId || '', '');
  const releaseReportMutation = useReleaseReport(projectId || '', selectedAssessmentId || '', '');

  // API hooks - Plugins
  const { data: pluginsData, loading: pluginsLoading, error: pluginsError, refetch: refetchPlugins } = useAnalyzerPlugins(projectId || '', 1, 50);
  const createPluginMutation = useCreateAnalyzerPlugin(projectId || '');
  const updatePluginMutation = useUpdateAnalyzerPlugin(projectId || '', '');
  const deletePluginMutation = useDeleteAnalyzerPlugin(projectId || '', '');

  // Sync data
  React.useEffect(() => { setTemplates(templatesData?.items || []); }, [templatesData]);
  React.useEffect(() => { setAssessments(assessmentsData?.items || []); }, [assessmentsData]);
  React.useEffect(() => { setFindings(findingsData?.items || []); }, [findingsData]);
  React.useEffect(() => { setEvidenceItems(evidenceData?.items || []); }, [evidenceData]);
  React.useEffect(() => { setReports(reportsData?.items || []); }, [reportsData]);
  React.useEffect(() => { setPlugins(pluginsData?.items || []); }, [pluginsData]);

  // Handlers
  const handleCreateTemplate = useCallback(() => {
    setTemplateForm({
      name: '',
      description: '',
      framework: 'iso27001',
      version: '1.0.0',
      scope_template: {},
      plan_template: {},
      checklists: [],
    });
    setTemplateDialogOpen(true);
    setEditingTemplate(false);
  }, []);

  const handleEditTemplate = useCallback((template: any) => {
    setTemplateForm({
      name: template.name,
      description: template.description || '',
      framework: template.framework,
      version: template.version,
      scope_template: template.scope_template || {},
      plan_template: template.plan_template || {},
      checklists: template.checklists || [],
    });
    setTemplateDialogOpen(true);
    setEditingTemplate(true);
  }, []);

  const handleSaveTemplate = useCallback(async () => {
    if (!projectId) return;
    try {
      if (editingTemplate) {
        // Update template would need template_id - skipping for brevity
        toast({ title: t('common.not_implemented'), variant: 'destructive' });
      } else {
        await createTemplateMutation.mutateAsync(templateForm);
        toast({ title: t('assessments.template_created'), description: t('assessments.template_created_desc') });
        refetchTemplates();
      }
      setTemplateDialogOpen(false);
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [projectId, editingTemplate, templateForm, createTemplateMutation, refetchTemplates, t]);

  const handleDeleteTemplate = useCallback(async (templateId: string) => {
    if (!confirm(t('assessments.delete_template_confirm'))) return;
    try {
      await deleteTemplateMutation.mutateAsync(templateId);
      toast({ title: t('assessments.deleted'), description: t('assessments.deleted_desc') });
      refetchTemplates();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [deleteTemplateMutation, refetchTemplates, t]);

  const handleCreateAssessment = useCallback(() => {
    setAssessmentForm({
      name: '',
      description: '',
      template_id: templates[0]?.id || '',
      asset_ids: [],
      scope: {},
      plan: {},
    });
    setAssessmentDialogOpen(true);
    setEditingAssessment(false);
  }, [templates]);

  const handleEditAssessment = useCallback((assessment: any) => {
    setSelectedAssessmentId(assessment.id);
    setAssessmentForm({
      name: assessment.name,
      description: assessment.description || '',
      template_id: assessment.template_id || '',
      asset_ids: assessment.asset_ids || [],
      scope: assessment.scope || {},
      plan: assessment.plan || {},
    });
    setAssessmentDialogOpen(true);
    setEditingAssessment(true);
  }, []);

  const handleSaveAssessment = useCallback(async () => {
    if (!projectId) return;
    try {
      if (editingAssessment && selectedAssessmentId) {
        // Update assessment would need assessment_id
        toast({ title: t('common.not_implemented'), variant: 'destructive' });
      } else {
        await createAssessmentMutation.mutateAsync(assessmentForm);
        toast({ title: t('assessments.assessment_created'), description: t('assessments.assessment_created_desc') });
        refetchAssessments();
      }
      setAssessmentDialogOpen(false);
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [projectId, editingAssessment, selectedAssessmentId, assessmentForm, createAssessmentMutation, refetchAssessments, t]);

  const handleDeleteAssessment = useCallback(async (assessmentId: string) => {
    if (!confirm(t('assessments.delete_assessment_confirm'))) return;
    try {
      await deleteAssessmentMutation.mutateAsync(assessmentId);
      toast({ title: t('assessments.deleted'), description: t('assessments.deleted_desc') });
      refetchAssessments();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [deleteAssessmentMutation, refetchAssessments, t]);

  const handleApproveScope = useCallback(async (assessmentId: string) => {
    try {
      await approveScopeMutation.mutateAsync({ assessment_id: assessmentId });
      toast({ title: t('assessments.scope_approved'), description: t('assessments.scope_approved_desc') });
      refetchAssessments();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [approveScopeMutation, refetchAssessments, t]);

  const handleApprovePlan = useCallback(async (assessmentId: string) => {
    try {
      await approvePlanMutation.mutateAsync({ assessment_id: assessmentId });
      toast({ title: t('assessments.plan_approved'), description: t('assessments.plan_approved_desc') });
      refetchAssessments();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [approvePlanMutation, refetchAssessments, t]);

  const handleCreateFinding = useCallback(() => {
    if (!selectedAssessmentId) { toast({ title: t('assessments.select_assessment_first'), variant: 'destructive' }); return; }
    setFindingForm({
      title: '',
      description: '',
      severity: 'medium',
      status: 'open',
      asset_id: '',
      evidence_refs: [],
      tags: [],
    });
    setFindingDialogOpen(true);
    setEditingFinding(false);
  }, [selectedAssessmentId, t]);

  const handleSaveFinding = useCallback(async () => {
    if (!projectId || !selectedAssessmentId) return;
    try {
      await createFindingMutation.mutateAsync(findingForm);
      toast({ title: t('assessments.finding_created'), description: t('assessments.finding_created_desc') });
      refetchFindings();
      setFindingDialogOpen(false);
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [projectId, selectedAssessmentId, findingForm, createFindingMutation, refetchFindings, t]);

  const handleVerifyFinding = useCallback(async (findingId: string) => {
    try {
      await verifyFindingMutation.mutateAsync({ finding_id: findingId });
      toast({ title: t('assessments.finding_verified'), description: t('assessments.finding_verified_desc') });
      refetchFindings();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [verifyFindingMutation, refetchFindings, t]);

  const handleTriageFinding = useCallback(async (findingId: string) => {
    try {
      await triageFindingMutation.mutateAsync({ finding_id: findingId });
      toast({ title: t('assessments.finding_triaged'), description: t('assessments.finding_triaged_desc') });
      refetchFindings();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [triageFindingMutation, refetchFindings, t]);

  const handleCreateEvidence = useCallback(() => {
    if (!selectedAssessmentId) { toast({ title: t('assessments.select_assessment_first'), variant: 'destructive' }); return; }
    setEvidenceForm({
      title: '',
      description: '',
      type: 'document',
      source: 'manual',
      content: {},
      metadata: {},
    });
    setEvidenceDialogOpen(true);
    setEditingEvidence(false);
  }, [selectedAssessmentId, t]);

  const handleSaveEvidence = useCallback(async () => {
    if (!projectId || !selectedAssessmentId) return;
    try {
      await createEvidenceMutation.mutateAsync(evidenceForm);
      toast({ title: t('assessments.evidence_created'), description: t('assessments.evidence_created_desc') });
      refetchEvidence();
      setEvidenceDialogOpen(false);
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [projectId, selectedAssessmentId, evidenceForm, createEvidenceMutation, refetchEvidence, t]);

  const handleCreateReport = useCallback(() => {
    if (!selectedAssessmentId) { toast({ title: t('assessments.select_assessment_first'), variant: 'destructive' }); return; }
    setReportForm({
      title: '',
      description: '',
      type: 'executive',
      sections: [],
      findings_included: [],
    });
    setReportDialogOpen(true);
    setEditingReport(false);
  }, [selectedAssessmentId, t]);

  const handleSaveReport = useCallback(async () => {
    if (!projectId || !selectedAssessmentId) return;
    try {
      await createReportMutation.mutateAsync(reportForm);
      toast({ title: t('assessments.report_created'), description: t('assessments.report_created_desc') });
      refetchReports();
      setReportDialogOpen(false);
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [projectId, selectedAssessmentId, reportForm, createReportMutation, refetchReports, t]);

  const handleSubmitReport = useCallback(async (reportId: string) => {
    try {
      await submitReportMutation.mutateAsync({ report_id: reportId });
      toast({ title: t('assessments.report_submitted'), description: t('assessments.report_submitted_desc') });
      refetchReports();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [submitReportMutation, refetchReports, t]);

  const handleApproveReport = useCallback(async (reportId: string) => {
    try {
      await approveReportMutation.mutateAsync({ report_id: reportId });
      toast({ title: t('assessments.report_approved'), description: t('assessments.report_approved_desc') });
      refetchReports();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [approveReportMutation, refetchReports, t]);

  const handleReleaseReport = useCallback(async (reportId: string) => {
    try {
      await releaseReportMutation.mutateAsync({ report_id: reportId });
      toast({ title: t('assessments.report_released'), description: t('assessments.report_released_desc') });
      refetchReports();
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [releaseReportMutation, refetchReports, t]);

  const handleCreatePlugin = useCallback(() => {
    setPluginForm({
      name: '',
      description: '',
      version: '1.0.0',
      type: 'scanner',
      config_schema: {},
      execution_config: {},
      supported_frameworks: [],
    });
    setPluginDialogOpen(true);
    setEditingPlugin(false);
  }, []);

  const handleSavePlugin = useCallback(async () => {
    if (!projectId) return;
    try {
      await createPluginMutation.mutateAsync(pluginForm);
      toast({ title: t('assessments.plugin_created'), description: t('assessments.plugin_created_desc') });
      refetchPlugins();
      setPluginDialogOpen(false);
    } catch (error) {
      toast({ title: t('common.error'), description: error instanceof Error ? error.message : t('common.unknown_error'), variant: 'destructive' });
    }
  }, [projectId, pluginForm, createPluginMutation, refetchPlugins, t]);

  // Filter functions
  const filteredTemplates = templates.filter((t) => t.name.toLowerCase().includes(search.toLowerCase()));
  const filteredAssessments = assessments.filter((a) => {
    const matchesSearch = a.name.toLowerCase().includes(search.toLowerCase()) || a.description?.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = !statusFilter || a.status === statusFilter;
    return matchesSearch && matchesStatus;
  });
  const filteredFindings = findings.filter((f) => f.title.toLowerCase().includes(search.toLowerCase()));
  const filteredEvidence = evidenceItems.filter((e) => e.title?.toLowerCase().includes(search.toLowerCase()));
  const filteredReports = reports.filter((r) => r.title.toLowerCase().includes(search.toLowerCase()));
  const filteredPlugins = plugins.filter((p) => p.name.toLowerCase().includes(search.toLowerCase()));

  if (!projectId) {
    return (
      <Layout>
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold tracking-tight">{t('assessments.title')}</h1>
              <p className="text-muted-foreground">{t('assessments.description')}</p>
            </div>
          </div>
          <Card>
            <CardContent className="py-12 text-center">
              <ClipboardCheck className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
              <h3 className="text-lg font-medium mb-2">{t('assessments.no_project')}</h3>
              <p className="text-muted-foreground">{t('assessments.select_project')}</p>
            </CardContent>
          </Card>
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{t('assessments.title')}</h1>
            <p className="text-muted-foreground">{t('assessments.description')}</p>
          </div>
          {activeTab === 'templates' && (
            <Button onClick={handleCreateTemplate}>
              <Plus className="mr-2 h-4 w-4" />
              {t('assessments.new_template')}
            </Button>
          )}
          {activeTab === 'assessments' && (
            <Button onClick={handleCreateAssessment}>
              <Plus className="mr-2 h-4 w-4" />
              {t('assessments.new_assessment')}
            </Button>
          )}
          {activeTab === 'findings' && selectedAssessmentId && (
            <Button onClick={handleCreateFinding}>
              <Plus className="mr-2 h-4 w-4" />
              {t('assessments.new_finding')}
            </Button>
          )}
          {activeTab === 'evidence' && selectedAssessmentId && (
            <Button onClick={handleCreateEvidence}>
              <Plus className="mr-2 h-4 w-4" />
              {t('assessments.new_evidence')}
            </Button>
          )}
          {activeTab === 'reports' && selectedAssessmentId && (
            <Button onClick={handleCreateReport}>
              <Plus className="mr-2 h-4 w-4" />
              {t('assessments.new_report')}
            </Button>
          )}
          {activeTab === 'plugins' && (
            <Button onClick={handleCreatePlugin}>
              <Plus className="mr-2 h-4 w-4" />
              {t('assessments.new_plugin')}
            </Button>
          )}
        </div>

        {/* Tab Navigation */}
        <Tabs value={activeTab} onValueChange={(v: any) => { setActiveTab(v); setSearch(''); setStatusFilter(''); }} className="w-full">
          <TabsList className="grid w-full grid-cols-6">
            <TabsTrigger value="templates">
              <FileSearch className="w-4 h-4 mr-2" />
              {t('assessments.tab_templates')} ({templates.length})
            </TabsTrigger>
            <TabsTrigger value="assessments">
              <ClipboardCheck className="w-4 h-4 mr-2" />
              {t('assessments.tab_assessments')} ({assessments.length})
            </TabsTrigger>
            <TabsTrigger value="findings" disabled={!selectedAssessmentId}>
              <AlertTriangle className="w-4 h-4 mr-2" />
              {t('assessments.tab_findings')} ({findings.length})
            </TabsTrigger>
            <TabsTrigger value="evidence" disabled={!selectedAssessmentId}>
              <FileQuestion className="w-4 h-4 mr-2" />
              {t('assessments.tab_evidence')} ({evidenceItems.length})
            </TabsTrigger>
            <TabsTrigger value="reports" disabled={!selectedAssessmentId}>
              <FileCheck className="w-4 h-4 mr-2" />
              {t('assessments.tab_reports')} ({reports.length})
            </TabsTrigger>
            <TabsTrigger value="plugins">
              <Wrench className="w-4 h-4 mr-2" />
              {t('assessments.tab_plugins')} ({plugins.length})
            </TabsTrigger>
          </TabsList>

          {/* Templates Tab */}
          <TabsContent value="templates" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('assessments.templates')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <div className="relative w-[250px]">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                      <Input placeholder={t('common.search')} value={search} onChange={(e) => setSearch(e.target.value)} className="pl-10" />
                    </div>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {templatesLoading ? (
                  <div className="flex items-center justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
                ) : templatesError ? (
                  <div className="text-center py-12 text-destructive"><AlertCircle className="w-8 h-8 mx-auto mb-2" /><p>{t('common.error_loading')}</p><Button variant="outline" className="mt-2" onClick={refetchTemplates}><RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}</Button></div>
                ) : filteredTemplates.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground"><FileSearch className="w-12 h-12 mx-auto mb-4 opacity-50" /><p>{t('assessments.no_templates')}</p><Button className="mt-4" onClick={handleCreateTemplate}><Plus className="mr-2 h-4 w-4" /> {t('assessments.create_first')}</Button></div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('assessments.name')}</TableHead>
                        <TableHead>{t('assessments.framework')}</TableHead>
                        <TableHead>{t('assessments.version')}</TableHead>
                        <TableHead>{t('assessments.checklists_count')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredTemplates.map((template) => (
                        <TableRow key={template.id}>
                          <TableCell>
                            <div className="font-medium">{template.name}</div>
                            <div className="text-sm text-muted-foreground">{template.description || '-'}</div>
                          </TableCell>
                          <TableCell><Badge variant="outline">{template.framework}</Badge></TableCell>
                          <TableCell className="font-mono text-sm">{template.version}</TableCell>
                          <TableCell>{template.checklists || 0}</TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon" onClick={() => handleEditTemplate(template)} title={t('actions.edit')}>
                                <Edit className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" onClick={() => handleDeleteTemplate(template.id)} title={t('actions.delete')}>
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Assessments Tab */}
          <TabsContent value="assessments" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('assessments.assessments')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Select value={statusFilter} onValueChange={setStatusFilter}>
                      <SelectTrigger className="w-[180px]"><SelectValue placeholder="All Statuses" /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">All Statuses</SelectItem>
                        <SelectItem value="planning">Planning</SelectItem>
                        <SelectItem value="scope_approval">Scope Approval</SelectItem>
                        <SelectItem value="scope_approved">Scope Approved</SelectItem>
                        <SelectItem value="plan_approval">Plan Approval</SelectItem>
                        <SelectItem value="plan_approved">Plan Approved</SelectItem>
                        <SelectItem value="in_progress">In Progress</SelectItem>
                        <SelectItem value="review">Review</SelectItem>
                        <SelectItem value="completed">Completed</SelectItem>
                        <SelectItem value="cancelled">Cancelled</SelectItem>
                      </SelectContent>
                    </Select>
                    <div className="relative w-[250px]"><Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" /><Input placeholder={t('common.search')} value={search} onChange={(e) => setSearch(e.target.value)} className="pl-10" /></div>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {assessmentsLoading ? (
                  <div className="flex items-center justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
                ) : assessmentsError ? (
                  <div className="text-center py-12 text-destructive"><AlertCircle className="w-8 h-8 mx-auto mb-2" /><p>{t('common.error_loading')}</p><Button variant="outline" className="mt-2" onClick={refetchAssessments}><RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}</Button></div>
                ) : filteredAssessments.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground"><ClipboardCheck className="w-12 h-12 mx-auto mb-4 opacity-50" /><p>{t('assessments.no_assessments')}</p><Button className="mt-4" onClick={handleCreateAssessment}><Plus className="mr-2 h-4 w-4" /> {t('assessments.create_first')}</Button></div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('assessments.name')}</TableHead>
                        <TableHead>{t('assessments.template')}</TableHead>
                        <TableHead>{t('assessments.assets_count')}</TableHead>
                        <TableHead>{t('assessments.status')}</TableHead>
                        <TableHead>{t('assessments.scope_status')}</TableHead>
                        <TableHead>{t('assessments.plan_status')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredAssessments.map((assessment) => (
                        <TableRow key={assessment.id}>
                          <TableCell>
                            <div className="font-medium">{assessment.name}</div>
                            <div className="text-sm text-muted-foreground">{assessment.description || '-'}</div>
                          </TableCell>
                          <TableCell>{assessment.template?.name || assessment.template_id || '-'}</TableCell>
                          <TableCell>{assessment.asset_ids?.length || 0}</TableCell>
                          <TableCell><Badge variant={assessmentStatusVariants[assessment.status] || 'default'}>{t(`status.${assessment.status}`) || assessment.status}</Badge></TableCell>
                          <TableCell><Badge variant={scopeStatusVariants[assessment.scope_status ?? ''] || 'default'}>{assessment.scope_status ? t(`status.${assessment.scope_status}`) || assessment.scope_status : '-'}</Badge></TableCell>
                          <TableCell><Badge variant={planStatusVariants[assessment.plan_status ?? ''] || 'default'}>{assessment.plan_status ? t(`status.${assessment.plan_status}`) || assessment.plan_status : '-'}</Badge></TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button variant="ghost" size="icon" onClick={() => { setSelectedAssessmentId(assessment.id); setActiveTab('findings'); }} title={t('assessments.view_findings')}>
                                <AlertTriangle className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" onClick={() => { setSelectedAssessmentId(assessment.id); setActiveTab('evidence'); }} title={t('assessments.view_evidence')}>
                                <FileQuestion className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" onClick={() => { setSelectedAssessmentId(assessment.id); setActiveTab('reports'); }} title={t('assessments.view_reports')}>
                                <FileCheck className="h-4 w-4" />
                              </Button>
                              <Button variant="ghost" size="icon" onClick={() => handleEditAssessment(assessment)} title={t('actions.edit')}>
                                <Edit className="h-4 w-4" />
                              </Button>
                              {assessment.scope_status === 'pending' && (
                                <Button variant="outline" size="icon" onClick={() => handleApproveScope(assessment.id)} title={t('assessments.approve_scope')}>
                                  <Shield className="h-4 w-4" />
                                </Button>
                              )}
                              {assessment.plan_status === 'pending' && (
                                <Button variant="outline" size="icon" onClick={() => handleApprovePlan(assessment.id)} title={t('assessments.approve_plan')}>
                                  <CheckCircle className="h-4 w-4" />
                                </Button>
                              )}
                              <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" onClick={() => handleDeleteAssessment(assessment.id)} title={t('actions.delete')}>
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* Findings Tab */}
          <TabsContent value="findings" className="space-y-4">
            {selectedAssessmentId ? (
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>{t('assessments.findings')}</CardTitle>
                    <Button onClick={handleCreateFinding}><Plus className="mr-2 h-4 w-4" />{t('assessments.new_finding')}</Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {findingsLoading ? (
                    <div className="flex items-center justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
                  ) : findingsError ? (
                    <div className="text-center py-12 text-destructive"><AlertCircle className="w-8 h-8 mx-auto mb-2" /><p>{t('common.error_loading')}</p><Button variant="outline" className="mt-2" onClick={refetchFindings}><RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}</Button></div>
                  ) : filteredFindings.length === 0 ? (
                    <div className="text-center py-12 text-muted-foreground"><AlertTriangle className="w-12 h-12 mx-auto mb-4 opacity-50" /><p>{t('assessments.no_findings')}</p></div>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t('assessments.title')}</TableHead>
                          <TableHead>{t('assessments.severity')}</TableHead>
                          <TableHead>{t('assessments.status')}</TableHead>
                          <TableHead>{t('assessments.asset')}</TableHead>
                          <TableHead>{t('assessments.evidence_count')}</TableHead>
                          <TableHead className="text-right">{t('actions')}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {filteredFindings.map((finding) => (
                          <TableRow key={finding.id}>
                            <TableCell><div className="font-medium">{finding.title}</div><div className="text-sm text-muted-foreground">{finding.description?.slice(0, 100)}...</div></TableCell>
                            <TableCell><Badge variant={findingSeverityVariants[finding.severity] || 'default'}>{t(`severity.${finding.severity}`) || finding.severity}</Badge></TableCell>
                            <TableCell><Badge variant={findingStatusVariants[finding.status] || 'default'}>{t(`status.${finding.status}`) || finding.status}</Badge></TableCell>
                            <TableCell>{finding.asset?.name || finding.asset_id || '-'}</TableCell>
                            <TableCell>{finding.evidence_refs?.length || 0}</TableCell>
                            <TableCell className="text-right">
                              <div className="flex items-center justify-end gap-1">
                                {finding.status !== 'verified' && (
                                  <Button variant="outline" size="icon" onClick={() => handleVerifyFinding(finding.id)} title={t('assessments.verify')}>
                                    <CheckCircle className="h-4 w-4" />
                                  </Button>
                                )}
                                {finding.status === 'open' && (
                                  <Button variant="outline" size="icon" onClick={() => handleTriageFinding(finding.id)} title={t('assessments.triage')}>
                                    <Flag className="h-4 w-4" />
                                  </Button>
                                )}
                                <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" onClick={() => {}} title={t('actions.delete')}><Trash2 className="h-4 w-4" /></Button>
                              </div>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card><CardContent className="py-12 text-center"><AlertTriangle className="w-12 h-12 mx-auto text-muted-foreground mb-4" /><h3 className="text-lg font-medium mb-2">{t('assessments.select_assessment_findings')}</h3><p className="text-muted-foreground">{t('assessments.select_assessment_findings_desc')}</p></CardContent></Card>
            )}
          </TabsContent>

          {/* Evidence Tab */}
          <TabsContent value="evidence" className="space-y-4">
            {selectedAssessmentId ? (
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>{t('assessments.evidence')}</CardTitle>
                    <Button onClick={handleCreateEvidence}><Plus className="mr-2 h-4 w-4" />{t('assessments.new_evidence')}</Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {evidenceLoading ? (
                    <div className="flex items-center justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
                  ) : evidenceError ? (
                    <div className="text-center py-12 text-destructive"><AlertCircle className="w-8 h-8 mx-auto mb-2" /><p>{t('common.error_loading')}</p><Button variant="outline" className="mt-2" onClick={refetchEvidence}><RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}</Button></div>
                  ) : filteredEvidence.length === 0 ? (
                    <div className="text-center py-12 text-muted-foreground"><FileQuestion className="w-12 h-12 mx-auto mb-4 opacity-50" /><p>{t('assessments.no_evidence')}</p></div>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t('assessments.title')}</TableHead>
                          <TableHead>{t('assessments.type')}</TableHead>
                          <TableHead>{t('assessments.source')}</TableHead>
                          <TableHead>{t('assessments.status')}</TableHead>
                          <TableHead>{t('assessments.finding')}</TableHead>
                          <TableHead className="text-right">{t('actions')}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {filteredEvidence.map((ev) => (
                          <TableRow key={ev.id}>
                            <TableCell><div className="font-medium">{ev.title}</div><div className="text-sm text-muted-foreground">{ev.description?.slice(0, 100)}...</div></TableCell>
                            <TableCell><Badge variant="outline">{ev.type}</Badge></TableCell>
                            <TableCell>{ev.source}</TableCell>
                            <TableCell><Badge variant={evidenceStatusVariants[ev.status ?? ''] || 'default'}>{ev.status ? t(`status.${ev.status}`) || ev.status : '-'}</Badge></TableCell>
                            <TableCell>{ev.finding?.title || ev.finding_id || '-'}</TableCell>
                            <TableCell className="text-right"><div className="flex items-center justify-end gap-1"><Button variant="ghost" size="icon" title={t('actions.view')}><Eye className="h-4 w-4" /></Button><Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" title={t('actions.delete')}><Trash2 className="h-4 w-4" /></Button></div></TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card><CardContent className="py-12 text-center"><FileQuestion className="w-12 h-12 mx-auto text-muted-foreground mb-4" /><h3 className="text-lg font-medium mb-2">{t('assessments.select_assessment_evidence')}</h3><p className="text-muted-foreground">{t('assessments.select_assessment_evidence_desc')}</p></CardContent></Card>
            )}
          </TabsContent>

          {/* Reports Tab */}
          <TabsContent value="reports" className="space-y-4">
            {selectedAssessmentId ? (
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>{t('assessments.reports')}</CardTitle>
                    <Button onClick={handleCreateReport}><Plus className="mr-2 h-4 w-4" />{t('assessments.new_report')}</Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {reportsLoading ? (
                    <div className="flex items-center justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
                  ) : reportsError ? (
                    <div className="text-center py-12 text-destructive"><AlertCircle className="w-8 h-8 mx-auto mb-2" /><p>{t('common.error_loading')}</p><Button variant="outline" className="mt-2" onClick={refetchReports}><RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}</Button></div>
                  ) : filteredReports.length === 0 ? (
                    <div className="text-center py-12 text-muted-foreground"><FileCheck className="w-12 h-12 mx-auto mb-4 opacity-50" /><p>{t('assessments.no_reports')}</p></div>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t('assessments.title')}</TableHead>
                          <TableHead>{t('assessments.type')}</TableHead>
                          <TableHead>{t('assessments.status')}</TableHead>
                          <TableHead>{t('assessments.findings_included')}</TableHead>
                          <TableHead className="text-right">{t('actions')}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {filteredReports.map((report) => (
                          <TableRow key={report.id}>
                            <TableCell><div className="font-medium">{report.title}</div><div className="text-sm text-muted-foreground">{report.description?.slice(0, 100)}...</div></TableCell>
                            <TableCell><Badge variant="outline">{report.type}</Badge></TableCell>
                            <TableCell><Badge variant={reportStatusVariants[report.status] || 'default'}>{t(`status.${report.status}`) || report.status}</Badge></TableCell>
                            <TableCell>{report.findings_included?.length || 0}</TableCell>
                            <TableCell className="text-right">
                              <div className="flex items-center justify-end gap-1">
                                {report.status === 'drafting' && (
                                  <Button variant="outline" size="icon" onClick={() => handleSubmitReport(report.id)} title={t('assessments.submit_review')}>
                                    <MessageSquare className="h-4 w-4" />
                                  </Button>
                                )}
                                {report.status === 'in_review' && (
                                  <Button variant="outline" size="icon" onClick={() => handleApproveReport(report.id)} title={t('assessments.approve')}>
                                    <Shield className="h-4 w-4" />
                                  </Button>
                                )}
                                {report.status === 'approved' && (
                                  <Button variant="outline" size="icon" onClick={() => handleReleaseReport(report.id)} title={t('assessments.release')}>
                                    <Upload className="h-4 w-4" />
                                  </Button>
                                )}
                                <Button variant="ghost" size="icon" title={t('actions.view')}><Eye className="h-4 w-4" /></Button>
                                <Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" title={t('actions.delete')}><Trash2 className="h-4 w-4" /></Button>
                              </div>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card><CardContent className="py-12 text-center"><FileCheck className="w-12 h-12 mx-auto text-muted-foreground mb-4" /><h3 className="text-lg font-medium mb-2">{t('assessments.select_assessment_reports')}</h3><p className="text-muted-foreground">{t('assessments.select_assessment_reports_desc')}</p></CardContent></Card>
            )}
          </TabsContent>

          {/* Plugins Tab */}
          <TabsContent value="plugins" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t('assessments.plugins')}</CardTitle>
                  <div className="flex items-center gap-2">
                    <Button onClick={handleCreatePlugin}><Plus className="mr-2 h-4 w-4" />{t('assessments.new_plugin')}</Button>
                    <div className="relative w-[250px]"><Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" /><Input placeholder={t('common.search')} value={search} onChange={(e) => setSearch(e.target.value)} className="pl-10" /></div>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                {pluginsLoading ? (
                  <div className="flex items-center justify-center py-12"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>
                ) : pluginsError ? (
                  <div className="text-center py-12 text-destructive"><AlertCircle className="w-8 h-8 mx-auto mb-2" /><p>{t('common.error_loading')}</p><Button variant="outline" className="mt-2" onClick={refetchPlugins}><RotateCw className="w-4 h-4 mr-2" /> {t('actions.retry')}</Button></div>
                ) : filteredPlugins.length === 0 ? (
                  <div className="text-center py-12 text-muted-foreground"><Wrench className="w-12 h-12 mx-auto mb-4 opacity-50" /><p>{t('assessments.no_plugins')}</p><Button className="mt-4" onClick={handleCreatePlugin}><Plus className="mr-2 h-4 w-4" /> {t('assessments.create_first')}</Button></div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t('assessments.name')}</TableHead>
                        <TableHead>{t('assessments.type')}</TableHead>
                        <TableHead>{t('assessments.version')}</TableHead>
                        <TableHead>{t('assessments.frameworks')}</TableHead>
                        <TableHead>{t('assessments.status')}</TableHead>
                        <TableHead className="text-right">{t('actions')}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {filteredPlugins.map((plugin) => (
                        <TableRow key={plugin.id}>
                          <TableCell><div className="font-medium">{plugin.name}</div><div className="text-sm text-muted-foreground">{plugin.description?.slice(0, 100)}...</div></TableCell>
                          <TableCell><Badge variant="outline">{plugin.type}</Badge></TableCell>
                          <TableCell className="font-mono text-sm">{plugin.version}</TableCell>
                          <TableCell>{plugin.supported_frameworks?.join(', ') || '-'}</TableCell>
                          <TableCell><Badge variant={pluginStatusVariants[plugin.status] || 'default'}>{t(`status.${plugin.status}`) || plugin.status}</Badge></TableCell>
                          <TableCell className="text-right"><div className="flex items-center justify-end gap-1"><Button variant="ghost" size="icon" title={t('actions.edit')}><Edit className="h-4 w-4" /></Button><Button variant="ghost" size="icon" className="text-destructive hover:text-destructive hover:bg-destructive/10" title={t('actions.delete')}><Trash2 className="h-4 w-4" /></Button></div></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>

        {/* Template Dialog */}
        <Dialog open={templateDialogOpen} onOpenChange={setTemplateDialogOpen}>
          <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
            <DialogHeader><DialogTitle>{editingTemplate ? t('assessments.edit_template') : t('assessments.new_template')}</DialogTitle></DialogHeader>
            <div className="space-y-4 p-4">
              <div className="space-y-2"><Label>{t('assessments.name')}</Label><Input placeholder={t('assessments.name_placeholder')} value={templateForm.name} onChange={(e) => setTemplateForm({...templateForm, name: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.description')}</Label><Textarea placeholder={t('assessments.description_placeholder')} value={templateForm.description} onChange={(e) => setTemplateForm({...templateForm, description: e.target.value})} rows={3} /></div>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>{t('assessments.framework')}</Label>
                  <Select value={templateForm.framework} onValueChange={(v) => setTemplateForm({...templateForm, framework: v})}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('assessments.framework_placeholder')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="iso27001">ISO 27001</SelectItem>
                      <SelectItem value="nist_csf">NIST CSF</SelectItem>
                      <SelectItem value="soc2">SOC 2</SelectItem>
                      <SelectItem value="pci_dss">PCI DSS</SelectItem>
                      <SelectItem value="gdpr">GDPR</SelectItem>
                      <SelectItem value="custom">Custom</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>{t('assessments.version')}</Label>
                  <Input value={templateForm.version} onChange={(e) => setTemplateForm({...templateForm, version: e.target.value})} />
                </div>
              </div>
              <div className="space-y-2"><Label>{t('assessments.scope_template')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(templateForm.scope_template, null, 2)} onChange={(e) => { try { setTemplateForm({...templateForm, scope_template: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
              <div className="space-y-2"><Label>{t('assessments.plan_template')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(templateForm.plan_template, null, 2)} onChange={(e) => { try { setTemplateForm({...templateForm, plan_template: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setTemplateDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSaveTemplate} disabled={createTemplateMutation.loading}>{createTemplateMutation.loading ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />{t('actions.saving')}</> : t('actions.save')}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Assessment Dialog */}
        <Dialog open={assessmentDialogOpen} onOpenChange={setAssessmentDialogOpen}>
          <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
            <DialogHeader><DialogTitle>{editingAssessment ? t('assessments.edit_assessment') : t('assessments.new_assessment')}</DialogTitle></DialogHeader>
            <div className="space-y-4 p-4">
              <div className="space-y-2"><Label>{t('assessments.name')}</Label><Input placeholder={t('assessments.name_placeholder')} value={assessmentForm.name} onChange={(e) => setAssessmentForm({...assessmentForm, name: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.description')}</Label><Textarea placeholder={t('assessments.description_placeholder')} value={assessmentForm.description} onChange={(e) => setAssessmentForm({...assessmentForm, description: e.target.value})} rows={3} /></div>
              <div className="space-y-2">
                <Label>{t('assessments.template')}</Label>
                <Select value={assessmentForm.template_id} onValueChange={(v) => setAssessmentForm({...assessmentForm, template_id: v})}>
                  <SelectTrigger>
                    <SelectValue placeholder={t('assessments.select_template')} />
                  </SelectTrigger>
                  <SelectContent>
                    {templates.map((t) => (
                      <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2"><Label>{t('assessments.assets')}</Label><Input placeholder={t('assessments.asset_ids_placeholder')} value={assessmentForm.asset_ids.join(', ')} onChange={(e) => setAssessmentForm({...assessmentForm, asset_ids: e.target.value.split(',').map(s => s.trim()).filter(Boolean)})} /></div>
              <div className="space-y-2"><Label>{t('assessments.scope')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(assessmentForm.scope, null, 2)} onChange={(e) => { try { setAssessmentForm({...assessmentForm, scope: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
              <div className="space-y-2"><Label>{t('assessments.plan')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(assessmentForm.plan, null, 2)} onChange={(e) => { try { setAssessmentForm({...assessmentForm, plan: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setAssessmentDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSaveAssessment} disabled={createAssessmentMutation.loading}>{createAssessmentMutation.loading ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />{t('actions.saving')}</> : t('actions.save')}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Finding Dialog */}
        <Dialog open={findingDialogOpen} onOpenChange={setFindingDialogOpen}>
          <DialogContent className="max-w-2xl">
            <DialogHeader><DialogTitle>{editingFinding ? t('assessments.edit_finding') : t('assessments.new_finding')}</DialogTitle></DialogHeader>
            <div className="space-y-4 p-4">
              <div className="space-y-2"><Label>{t('assessments.title')}</Label><Input placeholder={t('assessments.finding_title_placeholder')} value={findingForm.title} onChange={(e) => setFindingForm({...findingForm, title: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.description')}</Label><Textarea placeholder={t('assessments.finding_description_placeholder')} value={findingForm.description} onChange={(e) => setFindingForm({...findingForm, description: e.target.value})} rows={4} /></div>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>{t('assessments.severity')}</Label>
                  <Select value={findingForm.severity} onValueChange={(v) => setFindingForm({...findingForm, severity: v})}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('assessments.select_severity')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="critical">Critical</SelectItem>
                      <SelectItem value="high">High</SelectItem>
                      <SelectItem value="medium">Medium</SelectItem>
                      <SelectItem value="low">Low</SelectItem>
                      <SelectItem value="info">Info</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>{t('assessments.status')}</Label>
                  <Select value={findingForm.status} onValueChange={(v) => setFindingForm({...findingForm, status: v})}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('assessments.select_status')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="open">Open</SelectItem>
                      <SelectItem value="triaged">Triaged</SelectItem>
                      <SelectItem value="investigating">Investigating</SelectItem>
                      <SelectItem value="verified">Verified</SelectItem>
                      <SelectItem value="false_positive">False Positive</SelectItem>
                      <SelectItem value="resolved">Resolved</SelectItem>
                      <SelectItem value="rejected">Rejected</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-2"><Label>{t('assessments.asset')}</Label><Input placeholder={t('assessments.asset_id_placeholder')} value={findingForm.asset_id} onChange={(e) => setFindingForm({...findingForm, asset_id: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.tags')}</Label><Input placeholder={t('assessments.tags_placeholder')} value={findingForm.tags.join(', ')} onChange={(e) => setFindingForm({...findingForm, tags: e.target.value.split(',').map(s => s.trim()).filter(Boolean)})} /></div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setFindingDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSaveFinding} disabled={createFindingMutation.loading}>{createFindingMutation.loading ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />{t('actions.saving')}</> : t('actions.save')}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Evidence Dialog */}
        <Dialog open={evidenceDialogOpen} onOpenChange={setEvidenceDialogOpen}>
          <DialogContent className="max-w-2xl">
            <DialogHeader><DialogTitle>{editingEvidence ? t('assessments.edit_evidence') : t('assessments.new_evidence')}</DialogTitle></DialogHeader>
            <div className="space-y-4 p-4">
              <div className="space-y-2"><Label>{t('assessments.title')}</Label><Input placeholder={t('assessments.evidence_title_placeholder')} value={evidenceForm.title} onChange={(e) => setEvidenceForm({...evidenceForm, title: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.description')}</Label><Textarea placeholder={t('assessments.evidence_description_placeholder')} value={evidenceForm.description} onChange={(e) => setEvidenceForm({...evidenceForm, description: e.target.value})} rows={3} /></div>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>{t('assessments.type')}</Label>
                  <Select value={evidenceForm.type} onValueChange={(v) => setEvidenceForm({...evidenceForm, type: v})}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('assessments.select_type')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="document">Document</SelectItem>
                      <SelectItem value="screenshot">Screenshot</SelectItem>
                      <SelectItem value="log">Log</SelectItem>
                      <SelectItem value="config">Configuration</SelectItem>
                      <SelectItem value="interview">Interview</SelectItem>
                      <SelectItem value="other">Other</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label>{t('assessments.source')}</Label>
                  <Select value={evidenceForm.source} onValueChange={(v) => setEvidenceForm({...evidenceForm, source: v})}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('assessments.select_source')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="manual">Manual</SelectItem>
                      <SelectItem value="automated">Automated</SelectItem>
                      <SelectItem value="imported">Imported</SelectItem>
                      <SelectItem value="external">External</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-2"><Label>{t('assessments.content')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(evidenceForm.content, null, 2)} onChange={(e) => { try { setEvidenceForm({...evidenceForm, content: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
              <div className="space-y-2"><Label>{t('assessments.metadata')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(evidenceForm.metadata, null, 2)} onChange={(e) => { try { setEvidenceForm({...evidenceForm, metadata: JSON.parse(e.target.value)}); } catch {} }} rows={4} className="font-mono text-sm" /></div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setEvidenceDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSaveEvidence} disabled={createEvidenceMutation.loading}>{createEvidenceMutation.loading ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />{t('actions.saving')}</> : t('actions.save')}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Report Dialog */}
        <Dialog open={reportDialogOpen} onOpenChange={setReportDialogOpen}>
          <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
            <DialogHeader><DialogTitle>{editingReport ? t('assessments.edit_report') : t('assessments.new_report')}</DialogTitle></DialogHeader>
            <div className="space-y-4 p-4">
              <div className="space-y-2"><Label>{t('assessments.title')}</Label><Input placeholder={t('assessments.report_title_placeholder')} value={reportForm.title} onChange={(e) => setReportForm({...reportForm, title: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.description')}</Label><Textarea placeholder={t('assessments.report_description_placeholder')} value={reportForm.description} onChange={(e) => setReportForm({...reportForm, description: e.target.value})} rows={3} /></div>
              <div className="space-y-2">
                <Label>{t('assessments.type')}</Label>
                <Select value={reportForm.type} onValueChange={(v) => setReportForm({...reportForm, type: v})}>
                  <SelectTrigger>
                    <SelectValue placeholder={t('assessments.select_report_type')} />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="executive">Executive Summary</SelectItem>
                    <SelectItem value="technical">Technical Report</SelectItem>
                    <SelectItem value="compliance">Compliance Report</SelectItem>
                    <SelectItem value="remediation">Remediation Plan</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2"><Label>{t('assessments.sections')}</Label><Textarea placeholder='[{"title": "...", "content": "..."}]' value={JSON.stringify(reportForm.sections, null, 2)} onChange={(e) => { try { setReportForm({...reportForm, sections: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
              <div className="space-y-2"><Label>{t('assessments.findings_included')}</Label><Input placeholder={t('assessments.finding_ids_placeholder')} value={reportForm.findings_included.join(', ')} onChange={(e) => setReportForm({...reportForm, findings_included: e.target.value.split(',').map(s => s.trim()).filter(Boolean)})} /></div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setReportDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSaveReport} disabled={createReportMutation.loading}>{createReportMutation.loading ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />{t('actions.saving')}</> : t('actions.save')}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Plugin Dialog */}
        <Dialog open={pluginDialogOpen} onOpenChange={setPluginDialogOpen}>
          <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
            <DialogHeader><DialogTitle>{editingPlugin ? t('assessments.edit_plugin') : t('assessments.new_plugin')}</DialogTitle></DialogHeader>
            <div className="space-y-4 p-4">
              <div className="space-y-2"><Label>{t('assessments.name')}</Label><Input placeholder={t('assessments.plugin_name_placeholder')} value={pluginForm.name} onChange={(e) => setPluginForm({...pluginForm, name: e.target.value})} /></div>
              <div className="space-y-2"><Label>{t('assessments.description')}</Label><Textarea placeholder={t('assessments.plugin_description_placeholder')} value={pluginForm.description} onChange={(e) => setPluginForm({...pluginForm, description: e.target.value})} rows={3} /></div>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>{t('assessments.version')}</Label>
                  <Input value={pluginForm.version} onChange={(e) => setPluginForm({...pluginForm, version: e.target.value})} />
                </div>
                <div className="space-y-2">
                  <Label>{t('assessments.type')}</Label>
                  <Select value={pluginForm.type} onValueChange={(v) => setPluginForm({...pluginForm, type: v})}>
                    <SelectTrigger>
                      <SelectValue placeholder={t('assessments.select_plugin_type')} />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="scanner">Scanner</SelectItem>
                      <SelectItem value="analyzer">Analyzer</SelectItem>
                      <SelectItem value="enricher">Enricher</SelectItem>
                      <SelectItem value="reporter">Reporter</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-2"><Label>{t('assessments.config_schema')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(pluginForm.config_schema, null, 2)} onChange={(e) => { try { setPluginForm({...pluginForm, config_schema: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
              <div className="space-y-2"><Label>{t('assessments.execution_config')}</Label><Textarea placeholder='{"type": "object", "properties": {...}}' value={JSON.stringify(pluginForm.execution_config, null, 2)} onChange={(e) => { try { setPluginForm({...pluginForm, execution_config: JSON.parse(e.target.value)}); } catch {} }} rows={6} className="font-mono text-sm" /></div>
              <div className="space-y-2"><Label>{t('assessments.supported_frameworks')}</Label><Input placeholder={t('assessments.frameworks_placeholder')} value={pluginForm.supported_frameworks.join(', ')} onChange={(e) => setPluginForm({...pluginForm, supported_frameworks: e.target.value.split(',').map(s => s.trim()).filter(Boolean)})} /></div>
            </div>
            <DialogFooter className="border-t">
              <Button onClick={() => setPluginDialogOpen(false)}>{t('actions.cancel')}</Button>
              <Button onClick={handleSavePlugin} disabled={createPluginMutation.loading}>{createPluginMutation.loading ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />{t('actions.saving')}</> : t('actions.save')}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </Layout>
  );
}