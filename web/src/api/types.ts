export type Role = "student" | "admin";
export type Lang = "ru" | "ky";
export type Verdict = "correct" | "uncertain" | "error";
export type GrammarMode = "rules" | "neural" | "hybrid";

export interface User {
  id: number;
  email: string;
  role: Role;
  native_language: string;
  ui_language: Lang;
  consent_voice: boolean;
  consent_research: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface PhraseSet {
  id: number;
  title: string;
  type: "speaking" | "writing";
  level: string;
  description: string | null;
  phrase_count: number;
  done_count: number;
}

export interface Phrase {
  id: number;
  set_id: number;
  text_ky: string;
  translation_ru: string | null;
  target_sounds: string[];
  target_grammar: string[];
  prompt: string | null;
  reference_audio_url: string | null;
  kind: "speaking" | "writing" | null;
}

export interface LetterResult {
  char: string;
  index: number;
  score: number;
  verdict: Verdict;
  likely_said?: string;
  hint?: string;
  start_s?: number;
  end_s?: number;
}

export interface PronunciationResult {
  phrase: string;
  overall_score: number;
  status: "ok" | "wrong_phrase";
  letters: LetterResult[];
  recognized: string;
  model_version: string;
  latency_ms: number;
  message?: string;
  attempt_id?: number;
}

export interface GrammarErrorItem {
  start: number;
  end: number;
  original: string;
  suggestion: string;
  type: string;
  source: "rules" | "neural";
  explanation: string;
  explanation_ky?: string;
}

export interface GrammarResult {
  text: string;
  corrected: string;
  errors: GrammarErrorItem[];
  mode: GrammarMode;
  model_version: string;
  latency_ms: number;
  notes?: string[];
  reference_answer?: string;
  matches_reference?: boolean;
  attempt_id?: number;
}

export interface Attempt {
  id: number;
  phrase_id: number | null;
  kind: "speaking" | "writing";
  input_text: string | null;
  overall_score: number | null;
  model_version: string;
  latency_ms: number;
  created_at: string;
  has_audio: boolean;
  phrase_text: string | null;
  error_count: number;
  result_json: PronunciationResult | GrammarResult | null;
}

export interface AttemptPage {
  items: Attempt[];
  total: number;
}

export interface ErrorProfile {
  total_attempts: number;
  speaking_attempts: number;
  writing_attempts: number;
  avg_speaking_score: number | null;
  items: { category: "sound" | "grammar"; code: string; count: number; last_seen: string; label: string }[];
}

export interface AdminStats {
  users: number;
  attempts: { speaking: number; writing: number };
  avg_score: Record<string, number | null>;
  top_errors: { category: string; code: string; label: string; count: number }[];
  latency_ms: Record<string, { p50: number; p95: number }>;
  hardest_phrases: { id: number; text: string; avg_score: number; attempts: number }[];
  phrase_sets: number;
  phrases: number;
}

export interface ApiKey {
  id: number;
  owner: string;
  key_prefix: string;
  rate_limit: number;
  active: boolean;
  created_at: string;
  key?: string | null;
}
