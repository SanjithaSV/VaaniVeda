import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  FileAudio,
  FileText,
  FlaskConical,
  Loader2,
  Mic,
  Sparkles,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import { AudioRecorder } from '../components/AudioRecorder';
import { AudioUploader } from '../components/AudioUploader';
import type { DemoScenario, LanguageMode } from '../types/clinical';

interface NewConsultationPageProps {
  onBack: () => void;
  onCreated: (consultationId: string) => void;
}

export const NewConsultationPage: React.FC<NewConsultationPageProps> = ({
  onBack,
  onCreated,
}) => {
  const [title, setTitle] = useState('OPD General Consultation');
  const [languageMode, setLanguageMode] = useState<LanguageMode>('hinglish');
  const [patientName, setPatientName] = useState('');
  const [patientAge, setPatientAge] = useState('');
  const [patientGender, setPatientGender] = useState('');
  const [patientMrn, setPatientMrn] = useState('');
  const [doctorName, setDoctorName] = useState('Dr. Ananya Sharma');

  const [inputTab, setInputTab] = useState<'upload' | 'record' | 'manual'>('upload');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [recordedFilename, setRecordedFilename] = useState('');
  const [manualTranscript, setManualTranscript] = useState('');

  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [scenarios, setScenarios] = useState<DemoScenario[]>([]);
  const [includeAudit, setIncludeAudit] = useState(true);
  const [launchingDemo, setLaunchingDemo] = useState<string | null>(null);

  useEffect(() => {
    api.listDemoScenarios().then(setScenarios).catch(() => {});
  }, []);

  const parseManualLines = (raw: string) => {
    const lines = raw
      .split('\n')
      .map((l) => l.trim())
      .filter(Boolean);
    return lines.map((line, idx) => {
      const m = line.match(/^(Doctor|Patient|Dr\.?)\s*:\s*(.+)$/i);
      const speaker = m
        ? m[1].toLowerCase().startsWith('p')
          ? 'Patient'
          : 'Doctor'
        : idx % 2 === 0
        ? 'Doctor'
        : 'Patient';
      const text = m ? m[2].trim() : line;
      return {
        segment_index: idx,
        speaker,
        start_time: idx * 7,
        end_time: idx * 7 + 6.5,
        text,
      };
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!patientName.trim()) {
      setError('Please enter the patient name.');
      return;
    }

    if (inputTab === 'upload' && !selectedFile) {
      setError('Please select an audio file to upload.');
      return;
    }
    if (inputTab === 'record' && !recordedBlob) {
      setError('Please record and stop consultation audio before submitting.');
      return;
    }
    if (inputTab === 'manual' && !manualTranscript.trim()) {
      setError('Please enter at least one line of consultation transcript.');
      return;
    }

    setSubmitting(true);
    try {
      setStatusMessage('Creating consultation record...');
      const created = await api.createConsultation({
        title: title.trim() || 'OPD Consultation',
        language_mode: languageMode,
        patient: {
          name: patientName.trim(),
          mrn: patientMrn.trim() || undefined,
          age: patientAge ? Number(patientAge) : undefined,
          gender: patientGender || undefined,
          preferred_language: languageMode === 'tamil_english' ? 'tamil_english' : 'hindi',
        },
        doctor: {
          name: doctorName.trim() || 'Dr. Ananya Sharma',
        },
      });

      if (inputTab === 'upload' && selectedFile) {
        setStatusMessage('Uploading audio securely...');
        await api.uploadAudio(created.id, selectedFile, selectedFile.name, 'upload', setUploadProgress);
        setStatusMessage('Transcribing audio with faster-whisper (first run may download model weights)...');
        try {
          await api.transcribeConsultation(created.id);
          setStatusMessage('Extracting clinical entities & generating SOAP note...');
          await api.generateNote(created.id);
        } catch (err) {
          if (err instanceof ApiError && (err.status === 503 || err.status === 422)) {
            onCreated(created.id);
            return;
          }
          throw err;
        }
      } else if (inputTab === 'record' && recordedBlob) {
        setStatusMessage('Uploading recorded consultation...');
        await api.uploadAudio(
          created.id,
          recordedBlob,
          recordedFilename || 'recording.webm',
          'recording',
          setUploadProgress
        );
        setStatusMessage('Transcribing recording with faster-whisper (first run may download model weights)...');
        try {
          await api.transcribeConsultation(created.id);
          setStatusMessage('Extracting clinical entities & generating SOAP note...');
          await api.generateNote(created.id);
        } catch (err) {
          if (err instanceof ApiError && (err.status === 503 || err.status === 422)) {
            onCreated(created.id);
            return;
          }
          throw err;
        }
      } else if (inputTab === 'manual') {
        setStatusMessage('Saving transcript segments...');
        const segs = parseManualLines(manualTranscript);
        await api.updateTranscript(created.id, segs);
        setStatusMessage('Extracting clinical entities, generating SOAP note & linking evidence...');
        await api.generateNote(created.id);
      }

      onCreated(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process consultation.');
    } finally {
      setSubmitting(false);
      setStatusMessage(null);
    }
  };

  const handleLaunchDemo = async (key: string) => {
    setLaunchingDemo(key);
    setError(null);
    try {
      const created = await api.createDemoConsultation(key, includeAudit);
      onCreated(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create demo consultation.');
    } finally {
      setLaunchingDemo(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back
        </button>
        <div>
          <h1 className="text-xl font-bold text-slate-900">Start New OPD Consultation</h1>
          <p className="text-xs text-slate-500">
            Upload or record a 3–5 minute Hinglish / Tamil-English consultation, or enter transcript lines directly.
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={handleSubmit} className="lg:col-span-2 space-y-5">
          {/* Encounter Details */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs space-y-4">
            <h2 className="text-sm font-bold text-slate-900">1. Patient &amp; Encounter Details</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Patient Name <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={patientName}
                  onChange={(e) => setPatientName(e.target.value)}
                  placeholder="e.g. Amitabh Joshi"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Consultation Title
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Language Mode
                </label>
                <select
                  value={languageMode}
                  onChange={(e) => setLanguageMode(e.target.value as LanguageMode)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                >
                  <option value="hinglish">Hinglish (Hindi + English)</option>
                  <option value="tamil_english">Tamil-English (Tanglish)</option>
                  <option value="english">English</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Attending Doctor
                </label>
                <input
                  type="text"
                  value={doctorName}
                  onChange={(e) => setDoctorName(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-3 gap-2 sm:col-span-2">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Age (opt)</label>
                  <input
                    type="number"
                    min={0}
                    max={130}
                    value={patientAge}
                    onChange={(e) => setPatientAge(e.target.value)}
                    placeholder="34"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Gender (opt)</label>
                  <select
                    value={patientGender}
                    onChange={(e) => setPatientGender(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Not specified</option>
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                    <option value="other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">MRN (opt)</label>
                  <input
                    type="text"
                    value={patientMrn}
                    onChange={(e) => setPatientMrn(e.target.value)}
                    placeholder="OPD-2026-01"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Audio / Transcript Input */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900">2. Consultation Audio or Transcript</h2>
              <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setInputTab('upload')}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
                    inputTab === 'upload' ? 'bg-white text-teal-800 shadow-2xs' : 'text-slate-600'
                  }`}
                >
                  <FileAudio className="h-3.5 w-3.5" />
                  Upload Audio
                </button>
                <button
                  type="button"
                  onClick={() => setInputTab('record')}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
                    inputTab === 'record' ? 'bg-white text-teal-800 shadow-2xs' : 'text-slate-600'
                  }`}
                >
                  <Mic className="h-3.5 w-3.5" />
                  Record Live
                </button>
                <button
                  type="button"
                  onClick={() => setInputTab('manual')}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
                    inputTab === 'manual' ? 'bg-white text-teal-800 shadow-2xs' : 'text-slate-600'
                  }`}
                >
                  <FileText className="h-3.5 w-3.5" />
                  Paste Hinglish Script
                </button>
              </div>
            </div>

            {inputTab === 'upload' && (
              <AudioUploader
                selectedFile={selectedFile}
                onSelectFile={setSelectedFile}
                uploadProgress={uploadProgress}
              />
            )}

            {inputTab === 'record' && (
              <AudioRecorder
                onRecordingReady={(blob, fname) => {
                  setRecordedBlob(blob);
                  setRecordedFilename(fname);
                }}
              />
            )}

            {inputTab === 'manual' && (
              <div className="space-y-2">
                <p className="text-xs text-slate-500">
                  Enter one utterance per line (optionally prefixed with <code>Doctor:</code> or <code>Patient:</code>). Useful when testing clinical extraction without an STT model installed.
                </p>
                <textarea
                  rows={7}
                  value={manualTranscript}
                  onChange={(e) => setManualTranscript(e.target.value)}
                  placeholder={`Doctor: Namaste, kya takleef hai?\nPatient: Teen din se bukhar hai aur kal se khansi shuru hui hai. Koi allergy nahi hai.\nDoctor: Temperature 101.2 degree Fahrenheit hai. Viral fever lag raha hai. Dolo 650 mg subah shaam 3 days ke liye le lijiye.`}
                  className="w-full rounded-lg border border-slate-300 p-3 text-sm text-slate-900 focus:border-teal-500 focus:outline-none"
                />
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-3">
            {statusMessage && (
              <span className="inline-flex items-center gap-2 text-xs font-medium text-teal-700">
                <Loader2 className="h-4 w-4 animate-spin" />
                {statusMessage}
              </span>
            )}
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-teal-800 disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              {submitting ? 'Processing...' : 'Submit & Process Consultation'}
            </button>
          </div>
        </form>

        {/* Right Column: Clearly Labeled Demonstration Mode */}
        <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-indigo-700" />
            <div>
              <h2 className="text-sm font-bold text-indigo-950">Demonstration Mode (Synthetic)</h2>
              <p className="text-[11px] text-indigo-800">
                Visibly labeled as DEMO — never mixed with real patient records.
              </p>
            </div>
          </div>

          <label className="flex items-start gap-2 rounded-lg border border-indigo-200 bg-white/80 p-2.5 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={includeAudit}
              onChange={(e) => setIncludeAudit(e.target.checked)}
              className="mt-0.5 rounded border-slate-300 text-indigo-600"
            />
            <span>
              Include synthetic <strong>Unsupported / Contradicted</strong> audit statements to demonstrate verification flagging.
            </span>
          </label>

          <div className="space-y-2">
            {scenarios.map((sc) => (
              <button
                key={sc.key}
                type="button"
                disabled={launchingDemo !== null}
                onClick={() => handleLaunchDemo(sc.key)}
                className="flex w-full items-center justify-between rounded-lg border border-indigo-200 bg-white px-3 py-2.5 text-left text-xs hover:border-indigo-400 transition-colors disabled:opacity-50"
              >
                <div className="min-w-0 pr-2">
                  <p className="font-semibold text-slate-900">{sc.title}</p>
                  <p className="text-[11px] text-slate-500">
                    {sc.patient_name} • {sc.language_mode.replace('_', '-')}
                  </p>
                </div>
                <span className="shrink-0 font-semibold text-indigo-700">
                  {launchingDemo === sc.key ? '...' : 'Launch →'}
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
