export type Confidence = "high" | "medium" | "low" | "abstain" | "unknown";

export interface EvidenceSnippet {
  file_path: string;
  line_start: number;
  line_end: number;
  text?: string; // Optional if not populated in snippets
}

export interface CitationValidity {
  all_cited_files_exist: boolean;
  all_line_ranges_exist: boolean;
  invalid_citations: string[];
}

export interface SelectorSignal {
  top_category: string;
  top_score: number;
  margin: number;
}

export interface PublicExamplePicked {
  score: number;
  case_id: string;
  category: string;
  url?: string;
  excerpt?: string;
}

export interface ChunkFilterReport {
  n_input_chunks: number;
  n_kept_chunks: number;
  estimated_input_tokens: number;
  estimated_kept_tokens: number;
  char_budget: number;
  per_chunk_char_cap: number;
  excluded_files: string[];
  oversize_dropped_files: string[];
  budget_dropped_files: string[];
}

export interface PromptDebug {
  n_chunks: number;
  files_present: string[];
  missing_expected_files: string[];
  selected_few_shot_category: string | null;
  public_examples_picked: PublicExamplePicked[];
  chunk_filter?: ChunkFilterReport;
}

export interface DiagnosisResult {
  case_id: string;
  raw_response: string;
  parsed: {
    issue_category: string;
    alternate_categories: string[];
    evidence_snippets: EvidenceSnippet[];
    confidence: string;
    next_checks: string[];
  };
  elapsed_s: number;
  tok_per_s?: number;
  prompt_tokens: number;
  completion_tokens: number;
  schema_errors: string[];
  model_confidence: string;
  derived_confidence: Confidence;
  confidence_reasons: string[];
  abstention_recommended: boolean;
  selector_signal: SelectorSignal;
  citation_validity: CitationValidity;
  raw_issue_category: string;
  final_issue_category: string;
  final_abstention_recommended: boolean;
  final_decision_reasons: string[];
  evidence_files_cited: string[] | null;
  case_type: string;
  true_category: string | null;
  prompt_debug: PromptDebug | null;
  static_lint_findings?: StaticLintFinding[];
  mode_classification?:
    | "preflight_clean"
    | "preflight_with_findings"
    | "crash_diagnosis"
    | "crash_diagnosis_inconclusive"
    | "diagnosis";
}

export interface StaticLintFinding {
  level: "error" | "warning";
  category: string;
  file_path: string;
  message: string;
  line_hint: number | null;
}

export interface Job {
  job_id: string;
  status: "queued" | "running" | "done" | "error";
  stage: string;
  started_at: string;
  finished_at: string | null;
  error: string | null;
}

export interface BenchmarkSummary {
  benchmark: string;
  date: string;
  model: string;
  metrics_by_bucket: Record<string, any>;
  errors?: any;
  per_case?: any[];
}

export interface CaseSummary {
  case_id: string;
  case_type: string;
  true_category: string | null;
  raw_issue_category: string;
  final_issue_category: string;
  final_abstention_recommended: boolean;
  derived_confidence: Confidence;
  elapsed_s: number;
  evidence_files_cited: string[];
}
