import React, { useEffect, useState } from 'react';
import { Check, Copy, Languages, Pill, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';
import type { PatientSummary } from '../types/clinical';

interface PatientSummaryPanelProps {
  consultationId: string;
}

export const PatientSummaryPanel: React.FC<PatientSummaryPanelProps> = ({ consultationId }) => {
  const [lang, setLang] = useState<'hindi' | 'english' | 'tamil_english'>('hindi');
  const [summary, setSummary] = useState<PatientSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getPatientSummary(consultationId, lang)
      .then((res) => {
        if (active) setSummary(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [consultationId, lang]);

  const copyText = () => {
    if (!summary) return;
    navigator.clipboard.writeText(summary.plain_text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-2xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Languages className="h-4 w-4 text-teal-700" />
          <h3 className="text-sm font-bold text-slate-900">Patient-Friendly Summary</h3>
        </div>
        <div className="flex items-center gap-2">
          {(['hindi', 'english', 'tamil_english'] as const).map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => setLang(code)}
              className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                lang === code
                  ? 'bg-teal-700 text-white'
                  : 'border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              {code === 'hindi' ? 'हिन्दी (Hindi)' : code === 'english' ? 'English' : 'Tamil-English'}
            </button>
          ))}
          <button
            type="button"
            onClick={copyText}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
        </div>
      </div>

      {loading || !summary ? (
        <p className="text-xs text-slate-500 py-6 text-center">Generating patient summary...</p>
      ) : (
        <div className="space-y-4">
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 flex items-start gap-2">
            <ShieldAlert className="h-4 w-4 shrink-0 text-amber-700 mt-0.5" />
            <span>{summary.disclaimer}</span>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
              What the Doctor Recorded
            </h4>
            {summary.what_doctor_recorded.length > 0 ? (
              <ul className="list-disc pl-5 space-y-1 text-sm text-slate-800">
                {summary.what_doctor_recorded.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-400">No verified clinical findings recorded yet.</p>
            )}
          </div>

          {summary.medicines_prescribed.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2 flex items-center gap-1.5">
                <Pill className="h-3.5 w-3.5 text-teal-600" />
                Prescribed Medicines (Patient Guide)
              </h4>
              <div className="grid gap-2 sm:grid-cols-2">
                {summary.medicines_prescribed.map((med, idx) => (
                  <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                    <p className="text-sm font-semibold text-slate-900">
                      {med.name}{' '}
                      <span className="font-normal text-teal-700">({med.dosage})</span>
                    </p>
                    <p className="mt-0.5 text-xs text-slate-600">{med.schedule}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {summary.tests_recommended.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                Recommended Tests
              </h4>
              <ul className="list-disc pl-5 space-y-1 text-sm text-slate-800">
                {summary.tests_recommended.map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            </div>
          )}

          {(summary.advice.length > 0 || summary.follow_up_instructions.length > 0) && (
            <div className="grid gap-4 sm:grid-cols-2">
              {summary.advice.length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                    Advice
                  </h4>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-slate-800">
                    {summary.advice.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}
              {summary.follow_up_instructions.length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                    Follow-Up
                  </h4>
                  <ul className="list-disc pl-5 space-y-1 text-sm text-slate-800">
                    {summary.follow_up_instructions.map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
