import React from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  HelpCircle,
  ShieldCheck,
} from 'lucide-react';
import type { VerificationStatus } from '../types/clinical';

export const VerificationBadge: React.FC<{
  status?: VerificationStatus | null;
  doctorVerified?: boolean;
}> = ({ status, doctorVerified }) => {
  if (doctorVerified) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-xs font-medium text-teal-800">
        <ShieldCheck className="h-3.5 w-3.5" />
        Doctor Verified
      </span>
    );
  }
  switch (status) {
    case 'SUPPORTED':
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Supported
        </span>
      );
    case 'PARTIALLY_SUPPORTED':
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
          <AlertTriangle className="h-3.5 w-3.5" />
          Partially Supported
        </span>
      );
    case 'UNSUPPORTED':
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700">
          <HelpCircle className="h-3.5 w-3.5" />
          Unsupported
        </span>
      );
    case 'CONTRADICTED':
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-red-300 bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-800">
          <AlertOctagon className="h-3.5 w-3.5" />
          Contradicted
        </span>
      );
    default:
      return null;
  }
};

export const RecordOriginBadge: React.FC<{ isDemo: boolean }> = ({ isDemo }) =>
  isDemo ? (
    <span className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-indigo-700">
      <FlaskConical className="h-3 w-3" />
      Demo
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded-md border border-teal-200 bg-teal-50 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-teal-700">
      Clinical
    </span>
  );

export const ApprovalBadge: React.FC<{ status: string }> = ({ status }) => {
  if (status === 'approved') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
        <ShieldCheck className="h-3.5 w-3.5" />
        Approved
      </span>
    );
  }
  if (status === 'draft') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
        Pending Review
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
      In Progress
    </span>
  );
};
