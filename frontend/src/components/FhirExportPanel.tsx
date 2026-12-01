import React, { useEffect, useState } from 'react';
import { Check, Code2, Copy, Download } from 'lucide-react';
import { api } from '../api/client';

interface FhirExportPanelProps {
  consultationId: string;
}

export const FhirExportPanel: React.FC<FhirExportPanelProps> = ({ consultationId }) => {
  const [bundle, setBundle] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getFhirJson(consultationId)
      .then((res) => {
        if (active) setBundle(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [consultationId]);

  const jsonStr = bundle ? JSON.stringify(bundle, null, 2) : '';

  const resourceCounts: Record<string, number> = {};
  if (bundle && Array.isArray(bundle.entry)) {
    for (const item of bundle.entry as Array<{ resource?: { resourceType?: string } }>) {
      const rt = item?.resource?.resourceType;
      if (rt) resourceCounts[rt] = (resourceCounts[rt] || 0) + 1;
    }
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-2xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Code2 className="h-4 w-4 text-teal-700" />
          <div>
            <h3 className="text-sm font-bold text-slate-900">HL7 FHIR R4 Bundle Export</h3>
            <p className="text-xs text-slate-500">
              Only documented, verified/supported resources are included — zero fabricated fields.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={!bundle}
            onClick={() => {
              navigator.clipboard.writeText(jsonStr);
              setCopied(true);
              setTimeout(() => setCopied(false), 1800);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy JSON'}
          </button>
          <a
            href={`/api/consultations/${consultationId}/fhir?download=true`}
            download
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800"
          >
            <Download className="h-3.5 w-3.5" />
            Download FHIR JSON
          </a>
        </div>
      </div>

      {Object.keys(resourceCounts).length > 0 && (
        <div className="flex flex-wrap gap-2">
          {Object.entries(resourceCounts).map(([rt, count]) => (
            <span
              key={rt}
              className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
            >
              {rt}: <strong className="text-teal-700">{count}</strong>
            </span>
          ))}
        </div>
      )}

      {loading ? (
        <p className="py-8 text-center text-xs text-slate-500">Building FHIR R4 bundle...</p>
      ) : (
        <pre className="max-h-[460px] overflow-auto rounded-lg bg-slate-900 p-4 font-mono text-[11px] leading-relaxed text-slate-100">
          {jsonStr}
        </pre>
      )}
    </div>
  );
};
