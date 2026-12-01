import type {
  AudioMetadata,
  ConsultationDetail,
  ConsultationSummary,
  DashboardStats,
  DemoScenario,
  EvaluationReport,
  LanguageMode,
  PatientSummary,
  SOAPSection,
  SOAPStatement,
  SystemStatus,
} from '../types/clinical';

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail: unknown = undefined;
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail ?? data;
      if (typeof data.detail === 'string') {
        message = data.detail;
      } else if (data.detail && typeof data.detail === 'object' && 'message' in data.detail) {
        message = String((data.detail as { message: string }).message);
      }
    } catch {
      // ignore
    }
    throw new ApiError(message, res.status, detail);
  }
  if (res.status === 204) {
    return undefined as unknown as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getSystemStatus: () => request<SystemStatus>('/api/system/status'),
  runEvaluation: () => request<EvaluationReport>('/api/system/evaluate'),
  getDashboard: () => request<DashboardStats>('/api/dashboard'),

  listDemoScenarios: () => request<DemoScenario[]>('/api/demo/scenarios'),
  createDemoConsultation: (scenarioKey: string, includeAuditChallenges = true) =>
    request<ConsultationDetail>(
      `/api/demo/scenarios/${encodeURIComponent(scenarioKey)}/create?include_audit_challenges=${includeAuditChallenges}`,
      { method: 'POST' }
    ),

  listConsultations: (params?: { q?: string; status?: string; is_demo?: boolean }) => {
    const sp = new URLSearchParams();
    if (params?.q) sp.set('q', params.q);
    if (params?.status) sp.set('status', params.status);
    if (params?.is_demo !== undefined) sp.set('is_demo', String(params.is_demo));
    const qs = sp.toString();
    return request<ConsultationSummary[]>(`/api/consultations${qs ? `?${qs}` : ''}`);
  },

  createConsultation: (payload: {
    title: string;
    language_mode: LanguageMode;
    patient: {
      name: string;
      mrn?: string;
      age?: number;
      gender?: string;
      preferred_language: string;
    };
    doctor?: {
      name: string;
      specialty?: string;
      registration_number?: string;
      hospital_name?: string;
    };
  }) =>
    request<ConsultationDetail>('/api/consultations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getConsultation: (id: string) => request<ConsultationDetail>(`/api/consultations/${id}`),

  deleteConsultation: (id: string) =>
    request<void>(`/api/consultations/${id}`, { method: 'DELETE' }),

  uploadAudio: (
    consultationId: string,
    file: File | Blob,
    filename: string,
    sourceType: 'upload' | 'recording',
    onProgress?: (percent: number) => void
  ): Promise<AudioMetadata> =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const form = new FormData();
      form.append('file', file, filename);
      form.append('source_type', sourceType);

      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onProgress) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as AudioMetadata);
          } catch {
            reject(new ApiError('Invalid JSON response from audio upload.', xhr.status));
          }
        } else {
          let msg = `Audio upload failed (${xhr.status})`;
          try {
            const d = JSON.parse(xhr.responseText);
            if (typeof d.detail === 'string') msg = d.detail;
          } catch {
            // ignore
          }
          reject(new ApiError(msg, xhr.status));
        }
      };
      xhr.onerror = () => reject(new ApiError('Network error while uploading audio.', 0));
      xhr.open('POST', `/api/consultations/${consultationId}/audio`);
      xhr.send(form);
    }),

  transcribeConsultation: (id: string) =>
    request<ConsultationDetail>(`/api/consultations/${id}/transcribe`, { method: 'POST' }),

  updateTranscript: (
    id: string,
    segments: Array<{
      segment_index: number;
      speaker: string;
      start_time: number;
      end_time: number;
      text: string;
      confidence?: number | null;
    }>
  ) =>
    request<ConsultationDetail>(`/api/consultations/${id}/transcript`, {
      method: 'PUT',
      body: JSON.stringify({ segments }),
    }),

  generateNote: (id: string) =>
    request<ConsultationDetail>(`/api/consultations/${id}/generate`, { method: 'POST' }),

  updateStatement: (
    consultationId: string,
    statementId: string,
    payload: {
      text?: string;
      doctor_verified?: boolean;
      needs_doctor_verification?: boolean;
      is_removed?: boolean;
    }
  ) =>
    request<SOAPStatement>(`/api/consultations/${consultationId}/statements/${statementId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  addStatement: (
    consultationId: string,
    payload: { section: SOAPSection; subsection: string; text: string }
  ) =>
    request<SOAPStatement>(`/api/consultations/${consultationId}/statements`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  approveConsultation: (id: string, doctorName: string, acknowledgeFlagged = false) =>
    request<ConsultationDetail>(`/api/consultations/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ doctor_name: doctorName, acknowledge_flagged: acknowledgeFlagged }),
    }),

  getPatientSummary: (id: string, language: 'hindi' | 'english' | 'tamil_english') =>
    request<PatientSummary>(`/api/consultations/${id}/patient-summary`, {
      method: 'POST',
      body: JSON.stringify({ language }),
    }),

  getFhirJson: (id: string) => request<Record<string, unknown>>(`/api/consultations/${id}/fhir`),
};
