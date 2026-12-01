import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  FileText,
  FlaskConical,
  Mic,
  Plus,
  Search,
  Trash2,
  ArrowRight,
  AlertTriangle,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import type { ConsultationSummary, DashboardStats, DemoScenario } from '../types/clinical';
import { ApprovalBadge, RecordOriginBadge } from '../components/StatusBadge';

interface DashboardPageProps {
  onNewConsultation: () => void;
  onOpenConsultation: (id: string) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  onNewConsultation,
  onOpenConsultation,
}) => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [consultations, setConsultations] = useState<ConsultationSummary[]>([]);
  const [scenarios, setScenarios] = useState<DemoScenario[]>([]);
  const [search, setSearch] = useState('');
  const [originFilter, setOriginFilter] = useState<'all' | 'real' | 'demo'>('all');
  const [loading, setLoading] = useState(true);
  const [launchingDemo, setLaunchingDemo] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [dash, list, demoList] = await Promise.all([
        api.getDashboard(),
        api.listConsultations({
          q: search.trim() || undefined,
          is_demo: originFilter === 'all' ? undefined : originFilter === 'demo',
        }),
        api.listDemoScenarios(),
      ]);
      setStats(dash);
      setConsultations(list);
      setScenarios(demoList);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [originFilter]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadData();
  };

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!window.confirm('Delete this consultation record and its stored audio permanently?')) return;
    await api.deleteConsultation(id);
    loadData();
  };

  const handleLaunchDemo = async (key: string) => {
    setLaunchingDemo(key);
    try {
      const created = await api.createDemoConsultation(key, true);
      onOpenConsultation(created.id);
    } finally {
      setLaunchingDemo(null);
    }
  };

  const chartData = stats
    ? [
        { name: 'Supported', count: stats.verification_breakdown.SUPPORTED || 0, color: '#059669' },
        { name: 'Partial', count: stats.verification_breakdown.PARTIALLY_SUPPORTED || 0, color: '#d97706' },
        { name: 'Unsupported', count: stats.verification_breakdown.UNSUPPORTED || 0, color: '#e11d48' },
        { name: 'Contradicted', count: stats.verification_breakdown.CONTRADICTED || 0, color: '#b91c1c' },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Top Action Row */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">OPD Clinical Scribe Dashboard</h1>
          <p className="text-sm text-slate-500">
            Manage Hinglish &amp; regional OPD consultations, review evidence-linked SOAP notes, and verify flagged findings.
          </p>
        </div>
        <button
          type="button"
          onClick={onNewConsultation}
          className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-teal-800 transition-colors"
        >
          <Plus className="h-4 w-4" />
          New Consultation
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Total Consultations</span>
            <FileText className="h-4 w-4 text-teal-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{stats?.total_consultations ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">
            {stats?.real_consultations ?? 0} Clinical • {stats?.demo_consultations ?? 0} Demo
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Consultations Processed</span>
            <Mic className="h-4 w-4 text-sky-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{stats?.processed_consultations ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">SOAP notes generated with evidence</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Pending Clinical Reviews</span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-amber-700">{stats?.pending_reviews ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">Awaiting doctor verification &amp; sign-off</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Doctor Approved</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-emerald-700">{stats?.approved_consultations ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">Finalized &amp; ready for FHIR export</p>
        </div>
      </div>

      {/* Main Content Grid: Consultation History + Analytics/Quick Demo */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Consultation History Table */}
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white shadow-2xs overflow-hidden">
          <div className="border-b border-slate-200 p-4 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-bold text-slate-900">Consultation History</h2>
            <div className="flex flex-wrap items-center gap-2">
              <form onSubmit={handleSearchSubmit} className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search patient, title, doctor..."
                  className="w-52 rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs focus:border-teal-500 focus:bg-white focus:outline-none"
                />
              </form>
              <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                {(['all', 'real', 'demo'] as const).map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setOriginFilter(f)}
                    className={`rounded-md px-2.5 py-1 font-medium capitalize transition-colors ${
                      originFilter === f
                        ? 'bg-white text-slate-900 shadow-2xs'
                        : 'text-slate-500 hover:text-slate-800'
                    }`}
                  >
                    {f === 'real' ? 'Clinical' : f}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {loading ? (
            <div className="p-10 text-center text-xs text-slate-500">Loading consultations...</div>
          ) : consultations.length === 0 ? (
            <div className="p-10 text-center space-y-2">
              <p className="text-sm font-medium text-slate-700">No consultations found</p>
              <p className="text-xs text-slate-500">
                Start a new consultation by uploading/recording audio, or try a synthetic Hinglish demo scenario on the right.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50/70 text-[11px] uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5 font-semibold">Patient &amp; Encounter</th>
                    <th className="px-4 py-2.5 font-semibold">Type</th>
                    <th className="px-4 py-2.5 font-semibold">Evidence Audit</th>
                    <th className="px-4 py-2.5 font-semibold">Status</th>
                    <th className="px-4 py-2.5 text-right font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {consultations.map((c) => (
                    <tr
                      key={c.id}
                      onClick={() => onOpenConsultation(c.id)}
                      className="cursor-pointer hover:bg-slate-50/80 transition-colors"
                    >
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{c.patient_name}</p>
                        <p className="text-[11px] text-slate-500">
                          {c.title} • {c.language_mode.replace('_', '-')}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <RecordOriginBadge isDemo={c.is_demo} />
                      </td>
                      <td className="px-4 py-3">
                        {c.total_statements > 0 ? (
                          <div className="flex items-center gap-2">
                            <span className="text-emerald-700 font-medium">
                              {c.supported_count}/{c.total_statements} ok
                            </span>
                            {c.flagged_count > 0 && (
                              <span className="inline-flex items-center gap-0.5 rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700 border border-rose-200">
                                <AlertTriangle className="h-2.5 w-2.5" />
                                {c.flagged_count} flagged
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <ApprovalBadge status={c.approval_status} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onOpenConsultation(c.id);
                            }}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-teal-700 hover:bg-teal-50"
                          >
                            Review
                            <ArrowRight className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={(e) => handleDelete(c.id, e)}
                            className="rounded-md p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            title="Delete consultation"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right Column: Verification Chart + Demo Launcher */}
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
            <h2 className="text-sm font-bold text-slate-900">Statement Verification Overview</h2>
            <p className="text-xs text-slate-500 mb-3">
              Independent evidence audit across all processed SOAP statements
            </p>
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: '8px',
                      border: '1px solid #e2e8f0',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                    {chartData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 space-y-3">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-indigo-700" />
              <h2 className="text-sm font-bold text-indigo-950">Synthetic Demo Mode</h2>
            </div>
            <p className="text-xs text-indigo-900/80">
              Launch a clearly labeled synthetic Hinglish or Tamil-English OPD consultation with pre-aligned evidence and unsupported-finding audit examples.
            </p>
            <div className="space-y-2">
              {scenarios.slice(0, 4).map((sc) => (
                <button
                  key={sc.key}
                  type="button"
                  disabled={launchingDemo !== null}
                  onClick={() => handleLaunchDemo(sc.key)}
                  className="flex w-full items-center justify-between rounded-lg border border-indigo-200 bg-white px-3 py-2 text-left text-xs hover:border-indigo-400 hover:bg-indigo-50/40 transition-colors disabled:opacity-50"
                >
                  <div className="min-w-0 pr-2">
                    <p className="font-semibold text-slate-900 truncate">{sc.title}</p>
                    <p className="text-[11px] text-slate-500">
                      {sc.language_mode.replace('_', '-')} • {sc.segment_count} turns
                    </p>
                  </div>
                  <span className="shrink-0 font-semibold text-indigo-700">
                    {launchingDemo === sc.key ? 'Loading...' : 'Run →'}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
