import React, { useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Cpu,
  Database,
  Mic,
  Play,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import type { EvaluationReport, SystemStatus } from '../types/clinical';

export const SettingsEvaluationPage: React.FC = () => {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [evalReport, setEvalReport] = useState<EvaluationReport | null>(null);
  const [runningEval, setRunningEval] = useState(false);

  useEffect(() => {
    api.getSystemStatus().then(setStatus).catch(() => {});
  }, []);

  const handleRunEval = async () => {
    setRunningEval(true);
    try {
      const report = await api.runEvaluation();
      setEvalReport(report);
    } finally {
      setRunningEval(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">System Configuration &amp; Reproducible Evaluation</h1>
        <p className="text-sm text-slate-500">
          Inspect live Speech-to-Text, LLM provider configuration, and execute the automated clinical evaluation benchmark.
        </p>
      </div>

      {/* System Status Cards */}
      {status && (
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Mic className="h-4 w-4 text-teal-600" />
                Speech-to-Text (ASR)
              </span>
              {status.stt_available ? (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Active
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-700">
                  <ShieldAlert className="h-3.5 w-3.5" /> Setup Needed
                </span>
              )}
            </div>
            <p className="text-sm font-bold text-slate-900">{status.stt_active_provider}</p>
            {status.stt_setup_message && (
              <p className="text-xs text-slate-600 leading-relaxed">{status.stt_setup_message}</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Cpu className="h-4 w-4 text-teal-600" />
                Clinical Extraction &amp; SOAP
              </span>
              {status.llm_config_valid ? (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Ready
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700">
                  <ShieldAlert className="h-3.5 w-3.5" /> Missing Key
                </span>
              )}
            </div>
            <p className="text-sm font-bold text-slate-900">
              {status.llm_active_provider}{' '}
              <span className="text-xs font-normal text-slate-500">
                (LLM_PROVIDER={status.llm_configured_provider})
              </span>
            </p>
            {status.llm_providers_available && (
              <div className="flex flex-wrap gap-1.5 pt-0.5">
                {(['gemini', 'openai', 'groq', 'local_nlp'] as const).map((prov) => {
                  const ok = Boolean(status.llm_providers_available[prov]);
                  return (
                    <span
                      key={prov}
                      className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        ok
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-slate-100 text-slate-400 border border-slate-200'
                      }`}
                    >
                      {prov}: {ok ? 'Key Set' : 'Unset'}
                    </span>
                  );
                })}
              </div>
            )}
            {status.llm_setup_message && (
              <p
                className={`text-xs leading-relaxed ${
                  status.llm_config_valid ? 'text-slate-600' : 'text-rose-700 font-medium'
                }`}
              >
                {status.llm_setup_message}
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Database className="h-4 w-4 text-teal-600" />
                Database &amp; Storage
              </span>
              {status.database_connected ? (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Connected
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700">
                  <XCircle className="h-3.5 w-3.5" /> Offline
                </span>
              )}
            </div>
            <p className="text-xs text-slate-600">
              Max audio upload: <strong>{status.max_audio_size_mb} MB</strong>
            </p>
            <p className="text-xs text-slate-600">
              Languages: <strong>{status.supported_languages.join(', ')}</strong>
            </p>
          </div>
        </div>
      )}

      {/* Reproducible Evaluation Benchmark */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-teal-700" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Live Pipeline Evaluation Framework (6 Synthetic OPD Scenarios)
              </h2>
              <p className="text-xs text-slate-500">
                Runs actual extraction, SOAP generation, independent evidence attribution, and unsupported/contradicted probes on demand.
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={runningEval}
            onClick={handleRunEval}
            className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {runningEval ? 'Running Benchmark...' : 'Run Evaluation Now'}
          </button>
        </div>

        {evalReport && (
          <div className="space-y-4 pt-2">
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {[
                { label: 'Entity Recall', val: `${(evalReport.metrics.clinical_entity_extraction_recall * 100).toFixed(1)}%` },
                { label: 'Evidence Attribution', val: `${(evalReport.metrics.evidence_attribution_accuracy * 100).toFixed(1)}%` },
                { label: 'Flag Precision', val: `${(evalReport.metrics.unsupported_detection_precision * 100).toFixed(1)}%` },
                { label: 'Flag Recall', val: `${(evalReport.metrics.unsupported_detection_recall * 100).toFixed(1)}%` },
                { label: 'Flag F1', val: `${(evalReport.metrics.unsupported_detection_f1 * 100).toFixed(1)}%` },
                { label: 'SOAP Completeness', val: `${(evalReport.metrics.soap_section_completeness * 100).toFixed(1)}%` },
              ].map((m) => (
                <div key={m.label} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-center">
                  <p className="text-[11px] font-medium text-slate-500">{m.label}</p>
                  <p className="mt-1 text-lg font-bold text-teal-800">{m.val}</p>
                </div>
              ))}
            </div>

            <p className="text-xs text-slate-500 italic">{evalReport.wer_note}</p>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border border-slate-200 rounded-lg overflow-hidden">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Scenario</th>
                    <th className="px-3 py-2">Test Statement</th>
                    <th className="px-3 py-2">Expected</th>
                    <th className="px-3 py-2">Predicted</th>
                    <th className="px-3 py-2">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {evalReport.verification_probes.map((p, idx) => (
                    <tr key={idx}>
                      <td className="px-3 py-2 font-mono text-[11px] text-slate-600">{p.scenario}</td>
                      <td className="px-3 py-2 text-slate-800">{p.statement}</td>
                      <td className="px-3 py-2">{p.expected_flagged ? 'Flagged' : 'Supported'}</td>
                      <td className="px-3 py-2 font-semibold">{p.predicted_status}</td>
                      <td className="px-3 py-2">
                        {p.correct ? (
                          <span className="text-emerald-700 font-semibold">PASS</span>
                        ) : (
                          <span className="text-rose-700 font-semibold">FAIL</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
