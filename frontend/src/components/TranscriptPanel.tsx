import React, { useEffect, useRef, useState } from 'react';
import {
  Check,
  Clock,
  Edit3,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  User,
  Volume2,
  X,
} from 'lucide-react';
import type { AudioMetadata, Transcript, TranscriptSegment } from '../types/clinical';

interface TranscriptPanelProps {
  audio?: AudioMetadata | null;
  transcript?: Transcript | null;
  highlightedSegmentIds: string[];
  seekRequest: { time: number; nonce: number } | null;
  onSaveTranscript: (
    segments: Array<{
      segment_index: number;
      speaker: string;
      start_time: number;
      end_time: number;
      text: string;
      confidence?: number | null;
    }>,
    regenerateAfter: boolean
  ) => Promise<void>;
  onRunTranscribe?: () => Promise<void>;
  transcribing?: boolean;
  sttError?: string | null;
}

const fmtTs = (sec: number) => {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
};

export const TranscriptPanel: React.FC<TranscriptPanelProps> = ({
  audio,
  transcript,
  highlightedSegmentIds,
  seekRequest,
  onSaveTranscript,
  onRunTranscribe,
  transcribing,
  sttError,
}) => {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const segRefs = useRef<Record<string, HTMLDivElement | null>>({});

  const [search, setSearch] = useState('');
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [draftSegments, setDraftSegments] = useState<
    Array<{
      speaker: string;
      start_time: number;
      end_time: number;
      text: string;
      confidence?: number | null;
    }>
  >([]);

  useEffect(() => {
    if (highlightedSegmentIds.length > 0) {
      const firstId = highlightedSegmentIds[0];
      const el = segRefs.current[firstId];
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  }, [highlightedSegmentIds]);

  useEffect(() => {
    if (seekRequest && audioRef.current) {
      const target = Math.max(0, seekRequest.time);
      if (Number.isFinite(audioRef.current.duration) && target < audioRef.current.duration) {
        audioRef.current.currentTime = target;
      } else {
        audioRef.current.currentTime = 0;
      }
    }
  }, [seekRequest]);

  const startEditing = () => {
    const base =
      transcript?.segments?.length
        ? transcript.segments.map((s) => ({
            speaker: s.speaker,
            start_time: s.start_time,
            end_time: s.end_time,
            text: s.text,
            confidence: s.confidence,
          }))
        : [
            { speaker: 'Doctor', start_time: 0, end_time: 5, text: '' },
            { speaker: 'Patient', start_time: 5, end_time: 12, text: '' },
          ];
    setDraftSegments(base);
    setEditing(true);
  };

  const handleSave = async (regenerateAfter: boolean) => {
    const cleaned = draftSegments
      .filter((s) => s.text.trim().length > 0)
      .map((s, idx) => ({ ...s, segment_index: idx }));
    if (cleaned.length === 0) return;
    setSaving(true);
    try {
      await onSaveTranscript(cleaned, regenerateAfter);
      setEditing(false);
    } finally {
      setSaving(false);
    }
  };

  const segments: TranscriptSegment[] = transcript?.segments || [];
  const filtered = search.trim()
    ? segments.filter(
        (s) =>
          s.text.toLowerCase().includes(search.toLowerCase()) ||
          s.speaker.toLowerCase().includes(search.toLowerCase())
      )
    : segments;

  return (
    <div className="flex h-full flex-col rounded-xl border border-slate-200 bg-white shadow-2xs overflow-hidden">
      {/* Header */}
      <div className="border-b border-slate-200 bg-slate-50/70 px-4 py-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Consultation Audio &amp; Transcript</h2>
            <p className="text-xs text-slate-500">
              {transcript
                ? `${segments.length} segments • Provider: ${transcript.provider}${
                    transcript.average_confidence
                      ? ` • Avg conf ${(transcript.average_confidence * 100).toFixed(0)}%`
                      : ''
                  }${transcript.is_edited ? ' • Edited' : ''}`
                : 'No transcript yet'}
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {!editing ? (
              <button
                type="button"
                onClick={startEditing}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Edit3 className="h-3.5 w-3.5" />
                {segments.length > 0 ? 'Edit Transcript' : 'Enter Transcript'}
              </button>
            ) : (
              <>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => handleSave(false)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Check className="h-3.5 w-3.5" />
                  Save
                </button>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => handleSave(true)}
                  className="inline-flex items-center gap-1 rounded-lg bg-teal-700 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-teal-800"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${saving ? 'animate-spin' : ''}`} />
                  Save &amp; Regenerate SOAP
                </button>
                <button
                  type="button"
                  onClick={() => setEditing(false)}
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
                >
                  <X className="h-4 w-4" />
                </button>
              </>
            )}
          </div>
        </div>

        {/* Audio Player */}
        {audio && (
          <div className="mt-3 rounded-lg border border-slate-200 bg-white p-2.5">
            <div className="mb-1.5 flex items-center justify-between text-xs text-slate-600">
              <span className="inline-flex items-center gap-1.5 font-medium truncate">
                <Volume2 className="h-3.5 w-3.5 text-teal-600 shrink-0" />
                {audio.original_filename}
              </span>
              <span className="font-mono text-[11px] text-slate-500">
                {audio.duration_seconds ? fmtTs(audio.duration_seconds) : 'Audio ready'}
              </span>
            </div>
            <audio ref={audioRef} controls src={audio.stream_url} className="w-full h-8" />
          </div>
        )}

        {/* Search box */}
        {!editing && segments.length > 0 && (
          <div className="relative mt-2.5">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search Hinglish or medical terms in transcript..."
              className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-teal-500 focus:outline-none"
            />
          </div>
        )}
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-2.5">
        {sttError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
            <p className="font-semibold">Transcription Error</p>
            <p className="mt-1">{sttError}</p>
            <p className="mt-1.5 text-rose-800">
              You can retry transcription, upload a clearer audio recording, or click <strong>Enter Transcript</strong> above to enter/correct segments manually.
            </p>
          </div>
        )}

        {!editing && segments.length === 0 && (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <p className="text-sm font-medium text-slate-700">No transcript available yet</p>
            <p className="mt-1 max-w-xs text-xs text-slate-500">
              {audio
                ? 'Run speech-to-text transcription on the uploaded audio or enter transcript segments manually.'
                : 'Upload audio or manually enter a consultation transcript to begin.'}
            </p>
            {audio && onRunTranscribe && (
              <button
                type="button"
                disabled={transcribing}
                onClick={onRunTranscribe}
                className="mt-4 inline-flex items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${transcribing ? 'animate-spin' : ''}`} />
                {transcribing ? 'Transcribing...' : 'Run Speech-to-Text'}
              </button>
            )}
          </div>
        )}

        {editing ? (
          <div className="space-y-2.5">
            {draftSegments.map((seg, idx) => (
              <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 space-y-2">
                <div className="flex items-center gap-2">
                  <select
                    value={seg.speaker}
                    onChange={(e) => {
                      const next = [...draftSegments];
                      next[idx] = { ...next[idx], speaker: e.target.value };
                      setDraftSegments(next);
                    }}
                    className="rounded border border-slate-300 bg-white px-2 py-1 text-xs font-medium"
                  >
                    <option value="Doctor">Doctor</option>
                    <option value="Patient">Patient</option>
                    <option value="Unknown">Unknown</option>
                  </select>
                  <input
                    type="number"
                    step="0.5"
                    value={seg.start_time}
                    onChange={(e) => {
                      const next = [...draftSegments];
                      next[idx] = { ...next[idx], start_time: Number(e.target.value) || 0 };
                      setDraftSegments(next);
                    }}
                    className="w-16 rounded border border-slate-300 bg-white px-2 py-1 font-mono text-xs"
                    title="Start (s)"
                  />
                  <span className="text-xs text-slate-400">to</span>
                  <input
                    type="number"
                    step="0.5"
                    value={seg.end_time}
                    onChange={(e) => {
                      const next = [...draftSegments];
                      next[idx] = { ...next[idx], end_time: Number(e.target.value) || 0 };
                      setDraftSegments(next);
                    }}
                    className="w-16 rounded border border-slate-300 bg-white px-2 py-1 font-mono text-xs"
                    title="End (s)"
                  />
                  <button
                    type="button"
                    onClick={() => setDraftSegments(draftSegments.filter((_, i) => i !== idx))}
                    className="ml-auto rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
                <textarea
                  rows={2}
                  value={seg.text}
                  onChange={(e) => {
                    const next = [...draftSegments];
                    next[idx] = { ...next[idx], text: e.target.value };
                    setDraftSegments(next);
                  }}
                  placeholder="Enter Hinglish / Tamil-English / English utterance..."
                  className="w-full rounded border border-slate-300 bg-white p-2 text-xs text-slate-900 focus:border-teal-500 focus:outline-none"
                />
              </div>
            ))}
            <button
              type="button"
              onClick={() => {
                const lastEnd = draftSegments[draftSegments.length - 1]?.end_time ?? 0;
                const nextSpeaker =
                  draftSegments[draftSegments.length - 1]?.speaker === 'Doctor'
                    ? 'Patient'
                    : 'Doctor';
                setDraftSegments([
                  ...draftSegments,
                  { speaker: nextSpeaker, start_time: lastEnd + 0.5, end_time: lastEnd + 7, text: '' },
                ]);
              }}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-dashed border-slate-300 py-2 text-xs font-medium text-slate-600 hover:border-teal-500 hover:text-teal-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Transcript Segment
            </button>
          </div>
        ) : (
          filtered.map((seg) => {
            const isHighlighted = highlightedSegmentIds.includes(seg.id);
            const isDoctor = seg.speaker.toLowerCase() === 'doctor';
            return (
              <div
                key={seg.id}
                ref={(el) => {
                  segRefs.current[seg.id] = el;
                }}
                onClick={() => {
                  if (audioRef.current && Number.isFinite(audioRef.current.duration)) {
                    audioRef.current.currentTime = Math.min(
                      seg.start_time,
                      Math.max(0, audioRef.current.duration - 0.5)
                    );
                  }
                }}
                className={`cursor-pointer rounded-xl border p-3 transition-all ${
                  isHighlighted
                    ? 'border-teal-500 bg-teal-50/90 ring-2 ring-teal-500/30 shadow-xs'
                    : 'border-slate-200/80 bg-white hover:border-slate-300 hover:bg-slate-50/60'
                }`}
              >
                <div className="mb-1.5 flex items-center justify-between gap-2">
                  <span
                    className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-semibold ${
                      isDoctor
                        ? 'bg-sky-50 text-sky-800 border border-sky-200'
                        : 'bg-slate-100 text-slate-700 border border-slate-200'
                    }`}
                  >
                    <User className="h-3 w-3" />
                    {seg.speaker}
                  </span>
                  <div className="flex items-center gap-2 text-[11px] text-slate-500 font-mono">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {fmtTs(seg.start_time)}–{fmtTs(seg.end_time)}
                    </span>
                    {seg.confidence !== null && seg.confidence !== undefined && (
                      <span>{(seg.confidence * 100).toFixed(0)}%</span>
                    )}
                  </div>
                </div>
                <p className="text-[13px] leading-relaxed text-slate-800">{seg.text}</p>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
