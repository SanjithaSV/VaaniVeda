export type VerificationStatus =
  | 'SUPPORTED'
  | 'PARTIALLY_SUPPORTED'
  | 'UNSUPPORTED'
  | 'CONTRADICTED';

export type SOAPSection = 'S' | 'O' | 'A' | 'P';
export type LanguageMode = 'hinglish' | 'tamil_english' | 'english';

export interface Patient {
  id: string;
  name: string;
  mrn?: string | null;
  age?: number | null;
  gender?: string | null;
  preferred_language: string;
}

export interface Doctor {
  id: string;
  name: string;
  specialty?: string | null;
  registration_number?: string | null;
  hospital_name?: string | null;
}

export interface AudioMetadata {
  id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  duration_seconds?: number | null;
  source_type: string;
  uploaded_at: string;
  stream_url: string;
}

export interface TranscriptSegment {
  id: string;
  segment_index: number;
  speaker: string;
  start_time: number;
  end_time: number;
  text: string;
  confidence?: number | null;
}

export interface Transcript {
  id: string;
  full_text: string;
  language_detected?: string | null;
  provider: string;
  average_confidence?: number | null;
  is_edited: boolean;
  segments: TranscriptSegment[];
}

export interface ExtractedEntity {
  id: string;
  category: string;
  extracted_value: string;
  original_text?: string | null;
  segment_id?: string | null;
  start_time?: number | null;
  end_time?: number | null;
  speaker?: string | null;
  evidence_status: string;
  confidence?: number | null;
}

export interface EvidenceMapping {
  id: string;
  segment_id: string;
  matched_quote: string;
  start_time: number;
  end_time: number;
  speaker?: string | null;
  match_score: number;
  match_method: string;
}

export interface VerificationResult {
  status: VerificationStatus;
  confidence: number;
  rationale: string;
  conflicting_quote?: string | null;
}

export interface SOAPStatement {
  id: string;
  section: SOAPSection;
  subsection: string;
  text: string;
  is_missing_placeholder: boolean;
  doctor_verified: boolean;
  needs_doctor_verification: boolean;
  is_removed: boolean;
  order_index: number;
  evidence_mappings: EvidenceMapping[];
  verification?: VerificationResult | null;
}

export interface SOAPNote {
  id: string;
  version: number;
  generation_provider: string;
  missing_sections: string[];
  is_approved: boolean;
  approved_at?: string | null;
  approved_by?: string | null;
  statements: SOAPStatement[];
}

export interface Prescription {
  id: string;
  medication_name: string;
  dosage?: string | null;
  route?: string | null;
  frequency?: string | null;
  duration?: string | null;
  instructions?: string | null;
  segment_id?: string | null;
  verification_status: string;
}

export interface ConsultationSummary {
  id: string;
  title: string;
  language_mode: string;
  status: string;
  approval_status: string;
  is_demo: boolean;
  demo_scenario_key?: string | null;
  patient_name: string;
  doctor_name: string;
  encounter_date: string;
  created_at: string;
  supported_count: number;
  flagged_count: number;
  total_statements: number;
}

export interface ConsultationDetail {
  id: string;
  title: string;
  language_mode: string;
  status: string;
  approval_status: string;
  is_demo: boolean;
  demo_scenario_key?: string | null;
  stt_provider_used?: string | null;
  llm_provider_used?: string | null;
  approved_at?: string | null;
  approved_by?: string | null;
  encounter_date: string;
  created_at: string;
  updated_at: string;
  patient?: Patient | null;
  doctor?: Doctor | null;
  audio?: AudioMetadata | null;
  transcript?: Transcript | null;
  entities: ExtractedEntity[];
  soap_note?: SOAPNote | null;
  prescriptions: Prescription[];
}

export interface DashboardStats {
  total_consultations: number;
  real_consultations: number;
  demo_consultations: number;
  processed_consultations: number;
  pending_reviews: number;
  approved_consultations: number;
  verification_breakdown: Record<VerificationStatus, number>;
  recent_consultations: ConsultationSummary[];
}

export interface SystemStatus {
  app_name: string;
  stt_configured_provider: string;
  stt_active_provider: string;
  stt_available: boolean;
  stt_setup_message?: string | null;
  llm_configured_provider: string;
  llm_active_provider: string;
  llm_config_valid: boolean;
  llm_external_configured: boolean;
  llm_providers_available: Record<string, boolean>;
  llm_setup_message?: string | null;
  database_connected: boolean;
  supported_audio_formats: string[];
  max_audio_size_mb: number;
  supported_languages: string[];
  safety_disclaimer: string;
}

export interface DemoScenario {
  key: string;
  title: string;
  language_mode: string;
  patient_name: string;
  segment_count: number;
  has_audit_challenges: boolean;
}

export interface PatientSummary {
  consultation_id: string;
  language: string;
  is_approved_note: boolean;
  disclaimer: string;
  title: string;
  what_doctor_recorded: string[];
  medicines_prescribed: Array<{ name: string; dosage: string; schedule: string }>;
  tests_recommended: string[];
  follow_up_instructions: string[];
  advice: string[];
  plain_text: string;
}

export interface EvaluationReport {
  dataset_size: number;
  wer_note: string;
  metrics: {
    clinical_entity_extraction_recall: number;
    evidence_attribution_accuracy: number;
    unsupported_detection_precision: number;
    unsupported_detection_recall: number;
    unsupported_detection_f1: number;
    soap_section_completeness: number;
  };
  scenarios: Array<{
    scenario: string;
    language_mode: string;
    entities_extracted: number;
    prescriptions_extracted: number;
    expected_entity_recall: number;
    evidence_attribution_rate: number;
    soap_sections_covered: string[];
  }>;
  verification_probes: Array<{
    scenario: string;
    statement: string;
    expected_flagged: boolean;
    predicted_status: string;
    correct: boolean;
  }>;
}
