import React, { useRef, useState } from 'react';
import { CheckCircle2, FileAudio, UploadCloud, X } from 'lucide-react';

interface AudioUploaderProps {
  maxSizeMb?: number;
  selectedFile: File | null;
  onSelectFile: (file: File | null) => void;
  uploadProgress?: number | null;
}

const ACCEPTED_EXTS = ['.wav', '.mp3', '.m4a', '.webm', '.ogg', '.flac'];

export const AudioUploader: React.FC<AudioUploaderProps> = ({
  maxSizeMb = 50,
  selectedFile,
  onSelectFile,
  uploadProgress,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [durationSec, setDurationSec] = useState<number | null>(null);

  const handleFile = (file: File | undefined) => {
    setError(null);
    if (!file) return;
    const lower = file.name.toLowerCase();
    const validExt = ACCEPTED_EXTS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setError(`Unsupported file type. Allowed: ${ACCEPTED_EXTS.join(', ')}`);
      return;
    }
    if (file.size > maxSizeMb * 1024 * 1024) {
      setError(`File exceeds ${maxSizeMb} MB limit.`);
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    setDurationSec(null);
    onSelectFile(file);
  };

  const clearFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setDurationSec(null);
    setError(null);
    onSelectFile(null);
    if (inputRef.current) inputRef.current.value = '';
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="space-y-3">
      {!selectedFile ? (
        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            handleFile(e.dataTransfer.files?.[0]);
          }}
          className="cursor-pointer rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-8 text-center transition-colors hover:border-teal-500 hover:bg-teal-50/30"
        >
          <UploadCloud className="mx-auto h-9 w-9 text-teal-600" />
          <p className="mt-2.5 text-sm font-semibold text-slate-800">
            Click to select or drag &amp; drop consultation audio
          </p>
          <p className="mt-1 text-xs text-slate-500">
            WAV, MP3, M4A, WEBM, OGG, FLAC • Recommended 3–5 min OPD recordings (up to {maxSizeMb} MB)
          </p>
          <input
            ref={inputRef}
            type="file"
            accept=".wav,.mp3,.m4a,.webm,.ogg,.flac,audio/*"
            className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])}
          />
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                <FileAudio className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm font-semibold text-slate-900">{selectedFile.name}</p>
                <p className="text-xs text-slate-500">
                  {formatSize(selectedFile.size)}
                  {durationSec !== null ? ` • ${Math.floor(durationSec / 60)}m ${Math.round(durationSec % 60)}s` : ''}
                  {' • Ready to submit (not yet uploaded)'}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={clearFile}
              className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              title="Remove file"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {previewUrl && (
            <audio
              controls
              src={previewUrl}
              onLoadedMetadata={(e) => {
                const dur = e.currentTarget.duration;
                if (Number.isFinite(dur)) setDurationSec(dur);
              }}
              className="mt-3 w-full h-9"
            />
          )}

          {uploadProgress !== null && uploadProgress !== undefined && (
            <div className="mt-3">
              <div className="flex items-center justify-between text-xs text-slate-600 mb-1">
                <span className="inline-flex items-center gap-1">
                  {uploadProgress === 100 && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />}
                  {uploadProgress === 100 ? 'Uploaded' : 'Uploading audio...'}
                </span>
                <span className="font-mono">{uploadProgress}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full bg-teal-600 transition-all duration-200"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {error && (
        <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </p>
      )}
    </div>
  );
};
