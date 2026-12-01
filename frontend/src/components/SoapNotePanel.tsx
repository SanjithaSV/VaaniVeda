import React, { useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Edit2,
  Flag,
  Link2,
  Plus,
  RotateCcw,
  Trash2,
  X,
} from 'lucide-react';
import type { SOAPNote, SOAPSection, SOAPStatement } from '../types/clinical';
import { VerificationBadge } from './StatusBadge';

interface SoapNotePanelProps {
  soapNote: SOAPNote;
  activeStatementId: string | null;
  onSelectStatement: (stmt: SOAPStatement) => void;
  onUpdateStatement: (
    stmtId: string,
    payload: {
      text?: string;
      doctor_verified?: boolean;
      needs_doctor_verification?: boolean;
      is_removed?: boolean;
    }
  ) => Promise<void>;
  onAddStatement: (payload: {
    section: SOAPSection;
    subsection: string;
    text: string;
  }) => Promise<void>;
}

const SECTION_META: Record<SOAPSection, { title: string; subtitle: string; accent: string }> = {
  S: {
    title: 'S — Subjective',
    subtitle: 'Chief complaints, HPI, past medical, medication, allergy & family history',
    accent: 'border-l-sky-600',
  },
  O: {
    title: 'O — Objective',
    subtitle: 'Explicitly recorded vital signs and physical examination findings',
    accent: 'border-l-teal-600',
  },
  A: {
    title: 'A — Assessment',
    subtitle: 'Doctor-stated clinical assessment or diagnosis (unconfirmed marked explicitly)',
    accent: 'border-l-indigo-600',
  },
  P: {
    title: 'P — Plan',
    subtitle: 'Prescriptions, investigations, dietary/lifestyle advice, and follow-up',
    accent: 'border-l-emerald-600',
  },
};

const fmtTs = (sec: number) => {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
};

export const SoapNotePanel: React.FC<SoapNotePanelProps> = ({
  soapNote,
  activeStatementId,
  onSelectStatement,
  onUpdateStatement,
  onAddStatement,
}) => {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState('');
  const [showRemoved, setShowRemoved] = useState(false);
  const [addingSection, setAddingSection] = useState<SOAPSection | null>(null);
  const [newSub, setNewSub] = useState('Clinical Note');
  const [newText, setNewText] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const activeStatements = soapNote.statements.filter((s) => (showRemoved ? true : !s.is_removed));
  const flaggedCount = soapNote.statements.filter(
    (s) =>
      !s.is_removed &&
      !s.is_missing_placeholder &&
      !s.doctor_verified &&
      s.verification &&
      (s.verification.status === 'UNSUPPORTED' || s.verification.status === 'CONTRADICTED')
  ).length;

  const handleSaveEdit = async (stmtId: string) => {
    if (!editText.trim()) return;
    setBusyId(stmtId);
    try {
      await onUpdateStatement(stmtId, { text: editText.trim() });
      setEditingId(null);
    } finally {
      setBusyId(null);
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addingSection || !newText.trim()) return;
    setBusyId('adding');
    try {
      await onAddStatement({
        section: addingSection,
        subsection: newSub.trim() || 'Clinical Note',
        text: newText.trim(),
      });
      setNewText('');
      setAddingSection(null);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      {/* Verification Alert Banner */}
      {flaggedCount > 0 && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
          <div>
            <p className="font-semibold">
              {flaggedCount} Unsupported or Contradicted Statement{flaggedCount > 1 ? 's' : ''} Flagged for Review
            </p>
            <p className="mt-0.5 text-rose-800">
              Review highlighted items below. Edit, remove, or explicitly verify each flagged statement before approving the final clinical note.
            </p>
          </div>
        </div>
      )}

      {/* Missing Information Notice */}
      {soapNote.missing_sections.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-slate-100/80 px-4 py-2.5 text-xs text-slate-700 flex flex-wrap items-center gap-2">
          <span className="font-semibold text-slate-800">Not mentioned in transcript (not inferred):</span>
          {soapNote.missing_sections.map((sec) => (
            <span
              key={sec}
              className="rounded-md border border-slate-300 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600"
            >
              {sec}
            </span>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between text-xs text-slate-500">
        <span>
          SOAP Note v{soapNote.version} • Click any statement or evidence chip to jump to its transcript segment.
        </span>
        <label className="inline-flex items-center gap-1.5 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={showRemoved}
            onChange={(e) => setShowRemoved(e.target.checked)}
            className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
          />
          Show removed
        </label>
      </div>

      {/* S / O / A / P Sections */}
      {(['S', 'O', 'A', 'P'] as SOAPSection[]).map((sec) => {
        const meta = SECTION_META[sec];
        const items = activeStatements.filter((s) => s.section === sec);

        return (
          <section
            key={sec}
            className={`rounded-xl border border-slate-200 border-l-4 ${meta.accent} bg-white shadow-2xs overflow-hidden`}
          >
            <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/70 px-4 py-2.5">
              <div>
                <h3 className="text-sm font-bold text-slate-900">{meta.title}</h3>
                <p className="text-[11px] text-slate-500">{meta.subtitle}</p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setAddingSection(addingSection === sec ? null : sec);
                  setNewSub(sec === 'O' ? 'Vital Signs' : sec === 'A' ? 'Diagnosis' : sec === 'P' ? 'Plan' : 'History');
                  setNewText('');
                }}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-3 w-3" />
                Add
              </button>
            </div>

            {addingSection === sec && (
              <form onSubmit={handleAdd} className="border-b border-slate-100 bg-teal-50/40 p-3 space-y-2">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newSub}
                    onChange={(e) => setNewSub(e.target.value)}
                    placeholder="Subsection"
                    className="w-40 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                  <input
                    type="text"
                    value={newText}
                    onChange={(e) => setNewText(e.target.value)}
                    placeholder="Enter clinical statement (will be independently verified against transcript)..."
                    className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setAddingSection(null)}
                    className="rounded-lg px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-100"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={busyId === 'adding'}
                    className="rounded-lg bg-teal-700 px-3 py-1 text-xs font-medium text-white hover:bg-teal-800"
                  >
                    Add &amp; Verify
                  </button>
                </div>
              </form>
            )}

            <div className="divide-y divide-slate-100">
              {items.length === 0 ? (
                <p className="px-4 py-3 text-xs italic text-slate-400">No active statements in this section.</p>
              ) : (
                items.map((stmt) => {
                  const isActive = activeStatementId === stmt.id;
                  const verStatus = stmt.verification?.status;
                  const isFlagged =
                    !stmt.is_missing_placeholder &&
                    !stmt.doctor_verified &&
                    (verStatus === 'UNSUPPORTED' || verStatus === 'CONTRADICTED');

                  return (
                    <div
                      key={stmt.id}
                      onClick={() => onSelectStatement(stmt)}
                      className={`px-4 py-3 transition-colors cursor-pointer ${
                        stmt.is_removed
                          ? 'bg-slate-50 opacity-55 line-through'
                          : isFlagged
                          ? 'bg-rose-50/40 hover:bg-rose-50/70'
                          : isActive
                          ? 'bg-teal-50/60'
                          : 'hover:bg-slate-50/70'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex-1 min-w-0">
                          <div className="mb-1 flex flex-wrap items-center gap-2">
                            <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                              {stmt.subsection}
                            </span>
                            {stmt.is_missing_placeholder ? (
                              <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                                Not Recorded
                              </span>
                            ) : (
                              <VerificationBadge
                                status={verStatus}
                                doctorVerified={stmt.doctor_verified}
                              />
                            )}
                            {stmt.needs_doctor_verification && !stmt.doctor_verified && !stmt.is_removed && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                                <Flag className="h-2.5 w-2.5" />
                                Needs Verification
                              </span>
                            )}
                          </div>

                          {editingId === stmt.id ? (
                            <div
                              className="mt-1.5 flex items-center gap-2"
                              onClick={(e) => e.stopPropagation()}
                            >
                              <input
                                type="text"
                                value={editText}
                                onChange={(e) => setEditText(e.target.value)}
                                className="flex-1 rounded-lg border border-teal-400 bg-white px-2.5 py-1.5 text-sm text-slate-900 focus:outline-none"
                                autoFocus
                              />
                              <button
                                type="button"
                                disabled={busyId === stmt.id}
                                onClick={() => handleSaveEdit(stmt.id)}
                                className="inline-flex items-center gap-1 rounded-lg bg-teal-700 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-teal-800"
                              >
                                <Check className="h-3.5 w-3.5" />
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={() => setEditingId(null)}
                                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
                              >
                                <X className="h-4 w-4" />
                              </button>
                            </div>
                          ) : (
                            <p
                              className={`text-sm leading-snug ${
                                stmt.is_missing_placeholder
                                  ? 'italic text-slate-500'
                                  : 'font-medium text-slate-900'
                              }`}
                            >
                              {stmt.text}
                            </p>
                          )}

                          {/* Verification rationale for flagged/partial items */}
                          {!stmt.is_missing_placeholder &&
                            stmt.verification &&
                            stmt.verification.status !== 'SUPPORTED' && (
                              <div className="mt-1.5 rounded-lg border border-rose-200/80 bg-white/90 px-2.5 py-1.5 text-xs text-slate-700">
                                <span className="font-semibold text-rose-700">Audit: </span>
                                {stmt.verification.rationale}
                                {stmt.verification.conflicting_quote && (
                                  <p className="mt-1 font-mono text-[11px] text-rose-800">
                                    Transcript says: &ldquo;{stmt.verification.conflicting_quote}&rdquo;
                                  </p>
                                )}
                              </div>
                            )}

                          {/* Clickable Evidence Chips */}
                          {stmt.evidence_mappings.length > 0 && (
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {stmt.evidence_mappings.map((ev) => (
                                <button
                                  key={ev.id}
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    onSelectStatement(stmt);
                                  }}
                                  className="inline-flex items-center gap-1 rounded-md border border-teal-200 bg-teal-50/70 px-2 py-0.5 text-[11px] font-medium text-teal-800 hover:bg-teal-100 transition-colors"
                                  title={ev.matched_quote}
                                >
                                  <Link2 className="h-3 w-3 shrink-0" />
                                  <span className="font-mono">
                                    {fmtTs(ev.start_time)}–{fmtTs(ev.end_time)}
                                  </span>
                                  <span>• {ev.speaker || 'Transcript'}</span>
                                </button>
                              ))}
                            </div>
                          )}
                        </div>

                        {/* Statement Actions */}
                        {!stmt.is_missing_placeholder && (
                          <div
                            className="flex items-center gap-1 shrink-0"
                            onClick={(e) => e.stopPropagation()}
                          >
                            {!stmt.is_removed && (
                              <>
                                <button
                                  type="button"
                                  title="Verify statement"
                                  disabled={busyId === stmt.id}
                                  onClick={async () => {
                                    setBusyId(stmt.id);
                                    try {
                                      await onUpdateStatement(stmt.id, {
                                        doctor_verified: !stmt.doctor_verified,
                                      });
                                    } finally {
                                      setBusyId(null);
                                    }
                                  }}
                                  className={`rounded-md p-1.5 transition-colors ${
                                    stmt.doctor_verified
                                      ? 'bg-teal-100 text-teal-800'
                                      : 'text-slate-400 hover:bg-emerald-50 hover:text-emerald-700'
                                  }`}
                                >
                                  <CheckCircle2 className="h-4 w-4" />
                                </button>
                                <button
                                  type="button"
                                  title="Edit statement"
                                  onClick={() => {
                                    setEditingId(stmt.id);
                                    setEditText(stmt.text);
                                  }}
                                  className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                                >
                                  <Edit2 className="h-3.5 w-3.5" />
                                </button>
                              </>
                            )}
                            <button
                              type="button"
                              title={stmt.is_removed ? 'Restore statement' : 'Remove statement'}
                              disabled={busyId === stmt.id}
                              onClick={async () => {
                                setBusyId(stmt.id);
                                try {
                                  await onUpdateStatement(stmt.id, {
                                    is_removed: !stmt.is_removed,
                                  });
                                } finally {
                                  setBusyId(null);
                                }
                              }}
                              className="rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            >
                              {stmt.is_removed ? (
                                <RotateCcw className="h-3.5 w-3.5" />
                              ) : (
                                <Trash2 className="h-3.5 w-3.5" />
                              )}
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </section>
        );
      })}
    </div>
  );
};
