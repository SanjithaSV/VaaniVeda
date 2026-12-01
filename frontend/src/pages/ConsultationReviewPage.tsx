import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  Code2,
  FileCheck2,
  Languages,
  ListChecks,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type { ConsultationDetail, SOAPSection, SOAPStatement } from '../types/clinical';
import { ApprovalBadge, RecordOriginBadge } from '../components/StatusBadge';
import { TranscriptPanel } from '../components/TranscriptPanel';
import { SoapNotePanel } from '../components/SoapNotePanel';
import { PatientSummaryPanel } from '../components/PatientSummaryPanel';
import { FhirExportPanel } from '../components/FhirExportPanel';

interface ConsultationReviewPageProps {
  consultationId: string;
  onBack: () => void;
  onDeleted: () => void;
}

export const ConsultationReviewPage: React.FC<ConsultationReviewPageProps> = ({
  consultationId,
  onBack,
  onDeleted,
}) => {
  const [data, setData] = useState<ConsultationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'soap' | 'entities' | 'summary' | 'fhir'>('soap');
  const [highlightedSegmentIds, setHighlightedSegmentIds] = useState<string[]>([]);
  const [activeStatementId, setActiveStatementId] = useState<string | null>(null);
  const [seekRequest, setSeekRequest] = useState<{ time: number; nonce: number } | null>(null);

  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [sttError, setSttError] = useState<string | null>(null);
  const [bannerMsg, setBannerMsg] = useState<{ type: 'error' | 'success'; text: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const detail = await api.getConsultation(consultationId);
      setData(detail);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consultationId]);

  const handleSelectStatement = (stmt: SOAPStatement) => {
    setActiveStatementId(stmt.id);
    const segIds = stmt.evidence_mappings.map((e) => e.segment_id);
    setHighlightedSegmentIds(segIds);
    if (stmt.evidence_mappings.length > 0) {
      setSeekRequest({ time: stmt.evidence_mappings[0].start_time, nonce: Date.now() });
    }
  };

  const handleRunTranscribe = async () => {
    setBusyAction('transcribe');
    setSttError(null);
    setBannerMsg(null);
    try {
      const updated = await api.transcribeConsultation(consultationId);
      setData(updated);
      setBannerMsg({
        type: 'success',
        text: `Audio transcribed successfully (${updated.stt_provider_used || 'faster-whisper'}).`,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Transcription failed.';
      if (err instanceof ApiError && (err.status === 503 || err.status === 422 || err.status === 500)) {
        setSttError(msg);
      } else {
        setBannerMsg({ type: 'error', text: msg });
      }
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveTranscript = async (
    segments: Array<{
      segment_index: number;
      speaker: string;
      start_time: number;
      end_time: number;
      text: string;
      confidence?: number | null;
    }>,
    regenerateAfter: boolean
  ) => {
    setBusyAction('transcript');
    setBannerMsg(null);
    try {
      let updated = await api.updateTranscript(consultationId, segments);
      if (regenerateAfter) {
        updated = await api.generateNote(consultationId);
        setBannerMsg({
          type: 'success',
          text: 'Transcript saved and SOAP note regenerated with updated evidence links.',
        });
      } else {
        setBannerMsg({ type: 'success', text: 'Transcript saved.' });
      }
      setData(updated);
    } finally {
      setBusyAction(null);
    }
  };

  const handleRegenerateNote = async () => {
    setBusyAction('generate');
    setBannerMsg(null);
    try {
      const updated = await api.generateNote(consultationId);
      setData(updated);
      setBannerMsg({
        type: 'success',
        text: 'Clinical entities, SOAP note, evidence mappings, and verification audit regenerated.',
      });
    } catch (err) {
      setBannerMsg({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to generate note.',
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleUpdateStatement = async (
    stmtId: string,
    payload: {
      text?: string;
      doctor_verified?: boolean;
      needs_doctor_verification?: boolean;
      is_removed?: boolean;
    }
  ) => {
    await api.updateStatement(consultationId, stmtId, payload);
    const updated = await api.getConsultation(consultationId);
    setData(updated);
  };

  const handleAddStatement = async (payload: {
    section: SOAPSection;
    subsection: string;
    text: string;
  }) => {
    await api.addStatement(consultationId, payload);
    const updated = await api.getConsultation(consultationId);
    setData(updated);
  };

  const handleApprove = async () => {
    if (!data) return;
    setBusyAction('approve');
    setBannerMsg(null);
    const docName = data.doctor?.name || 'Attending Physician';
    try {
      const updated = await api.approveConsultation(consultationId, docName, false);
      setData(updated);
      setBannerMsg({
        type: 'success',
        text: `Clinical note formally approved by ${docName}.`,
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        const proceed = window.confirm(
          `${err.message}\n\nDo you still want to override and approve as ${docName}? (Recommended: Cancel and resolve or remove flagged statements first.)`
        );
        if (proceed) {
          const updated = await api.approveConsultation(consultationId, docName, true);
          setData(updated);
          setBannerMsg({
            type: 'success',
            text: `Clinical note approved by ${docName} (flagged items acknowledged).`,
          });
        }
      } else {
        setBannerMsg({
          type: 'error',
          text: err instanceof Error ? err.message : 'Approval failed.',
        });
      }
    } finally {
      setBusyAction(null);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm('Permanently delete this consultation, transcript, SOAP note, and audio file?')) return;
    await api.deleteConsultation(consultationId);
    onDeleted();
  };

  if (loading || !data) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading consultation workspace...</div>;
  }

  return (
    <div className="space-y-4">
      {/* Top Consultation Header Bar */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <button
            type="button"
            onClick={onBack}
            className="mt-0.5 rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
            title="Back to Dashboard"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base font-bold text-slate-900">{data.patient?.name || 'Patient'}</h1>
              <RecordOriginBadge isDemo={data.is_demo} />
              <ApprovalBadge status={data.approval_status} />
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              {data.title} • {data.patient?.age ? `${data.patient.age}y ` : ''}
              {data.patient?.gender ? `${data.patient.gender} • ` : ''}
              Doctor: {data.doctor?.name || 'Unassigned'} • Mode: {data.language_mode.replace('_', '-')}
              {data.llm_provider_used ? ` • Extractor: ${data.llm_provider_used}` : ''}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {data.transcript && (
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleRegenerateNote}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busyAction === 'generate' ? 'animate-spin' : ''}`} />
              {data.soap_note ? 'Regenerate SOAP' : 'Generate SOAP'}
            </button>
          )}

          {data.soap_note && !data.soap_note.is_approved && (
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handleApprove}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Approve Final Note
            </button>
          )}

          <button
            type="button"
            onClick={handleDelete}
            className="rounded-lg border border-slate-200 p-1.5 text-slate-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
            title="Delete consultation"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {bannerMsg && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium flex items-center gap-2 ${
            bannerMsg.type === 'error'
              ? 'border-rose-200 bg-rose-50 text-rose-800'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {bannerMsg.type === 'error' ? (
            <AlertTriangle className="h-4 w-4 shrink-0" />
          ) : (
            <ShieldCheck className="h-4 w-4 shrink-0" />
          )}
          {bannerMsg.text}
        </div>
      )}

      {/* Split-Screen Doctor Review Workspace */}
      <div className="grid gap-5 lg:grid-cols-12 items-start">
        {/* Left Panel: Audio + Transcript */}
        <div className="lg:col-span-5 lg:sticky lg:top-28 lg:h-[calc(100vh-140px)]">
          <TranscriptPanel
            audio={data.audio}
            transcript={data.transcript}
            highlightedSegmentIds={highlightedSegmentIds}
            seekRequest={seekRequest}
            onSaveTranscript={handleSaveTranscript}
            onRunTranscribe={handleRunTranscribe}
            transcribing={busyAction === 'transcribe'}
            sttError={sttError}
          />
        </div>

        {/* Right Panel: SOAP Note + Entities + Patient Summary + FHIR */}
        <div className="lg:col-span-7 space-y-4">
          {/* Tabs */}
          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-slate-200 bg-white p-1.5 shadow-2xs">
            {[
              { id: 'soap', label: 'SOAP Note & Audit', icon: <FileCheck2 className="h-3.5 w-3.5" /> },
              {
                id: 'entities',
                label: `Extracted Entities (${data.entities.length})`,
                icon: <ListChecks className="h-3.5 w-3.5" />,
              },
              { id: 'summary', label: 'Patient Summary', icon: <Languages className="h-3.5 w-3.5" /> },
              { id: 'fhir', label: 'FHIR R4 Export', icon: <Code2 className="h-3.5 w-3.5" /> },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id as typeof activeTab)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  activeTab === tab.id
                    ? 'bg-teal-700 text-white shadow-2xs'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                {tab.icon}
                {tab.label}
              </button>
            ))}
          </div>

          {activeTab === 'soap' && (
            <>
              {data.soap_note ? (
                <SoapNotePanel
                  soapNote={data.soap_note}
                  activeStatementId={activeStatementId}
                  onSelectStatement={handleSelectStatement}
                  onUpdateStatement={handleUpdateStatement}
                  onAddStatement={handleAddStatement}
                />
              ) : (
                <div className="rounded-xl border border-slate-200 bg-white p-10 text-center space-y-3">
                  <Sparkles className="mx-auto h-8 w-8 text-teal-600" />
                  <p className="text-sm font-semibold text-slate-900">Ready to Generate Clinical SOAP Note</p>
                  <p className="text-xs text-slate-500 max-w-md mx-auto">
                    {data.transcript
                      ? 'Click Generate SOAP above to extract clinical entities, build an evidence-grounded SOAP note, and run independent verification.'
                      : 'Complete transcription or enter transcript segments on the left panel first.'}
                  </p>
                </div>
              )}
            </>
          )}

          {activeTab === 'entities' && (
            <div className="rounded-xl border border-slate-200 bg-white shadow-2xs overflow-hidden">
              <div className="border-b border-slate-200 bg-slate-50/70 px-4 py-3">
                <h3 className="text-sm font-bold text-slate-900">Structured Clinical Extraction</h3>
                <p className="text-xs text-slate-500">
                  12-category clinical entities linked to verbatim Hinglish/regional transcript segments
                </p>
              </div>
              {data.entities.length === 0 ? (
                <p className="p-8 text-center text-xs text-slate-500">No entities extracted yet.</p>
              ) : (
                <div className="divide-y divide-slate-100">
                  {data.entities.map((ent) => (
                    <div
                      key={ent.id}
                      onClick={() => {
                        if (ent.segment_id) setHighlightedSegmentIds([ent.segment_id]);
                        if (ent.start_time !== null && ent.start_time !== undefined) {
                          setSeekRequest({ time: ent.start_time, nonce: Date.now() });
                        }
                      }}
                      className="cursor-pointer px-4 py-3 hover:bg-slate-50 transition-colors"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-700">
                          {ent.category.replace(/_/g, ' ')}
                        </span>
                        <span className="text-[11px] text-slate-500">
                          {ent.evidence_status.replace(/_/g, ' ')}
                          {ent.speaker ? ` • ${ent.speaker}` : ''}
                        </span>
                      </div>
                      <p className="mt-1 text-sm font-medium text-slate-900">{ent.extracted_value}</p>
                      {ent.original_text && (
                        <p className="mt-0.5 text-xs italic text-slate-500">&ldquo;{ent.original_text}&rdquo;</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'summary' &&
            (data.soap_note ? (
              <PatientSummaryPanel consultationId={consultationId} />
            ) : (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
                Generate a SOAP note first to create a patient-friendly summary.
              </div>
            ))}

          {activeTab === 'fhir' && <FhirExportPanel consultationId={consultationId} />}
        </div>
      </div>
    </div>
  );
};
