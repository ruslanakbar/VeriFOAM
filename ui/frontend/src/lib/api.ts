import type { DiagnosisResult, Job, BenchmarkSummary, CaseSummary } from "./types";

const API_BASE = "http://localhost:8000/api";

export async function postDiagnose(
  caseZip: File,
  solverLog?: File,
  pastedLog?: string
): Promise<{ job_id: string; status: string }> {
  const formData = new FormData();
  formData.append("case_zip", caseZip);
  if (solverLog) {
    formData.append("solver_log", solverLog);
  }
  if (pastedLog) {
    formData.append("pasted_log", pastedLog);
  }

  const response = await fetch(`${API_BASE}/diagnose`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const err = await response.json();
    throw new Error(err.detail || "Failed to start diagnosis");
  }

  return response.json();
}

export async function pollJob(jobId: string): Promise<Job> {
  const response = await fetch(`${API_BASE}/diagnose/${jobId}`);
  if (!response.ok) {
    throw new Error("Failed to fetch job status");
  }
  return response.json();
}

export async function fetchResult(jobId: string): Promise<DiagnosisResult> {
  const response = await fetch(`${API_BASE}/diagnose/${jobId}/result`);
  if (!response.ok) {
    throw new Error("Failed to fetch diagnosis result");
  }
  return response.json();
}

export async function fetchBenchmarkSummary(): Promise<BenchmarkSummary> {
  const response = await fetch(`${API_BASE}/benchmark/summary`);
  if (!response.ok) {
    throw new Error("Failed to fetch benchmark summary");
  }
  return response.json();
}

export async function fetchBenchmarkCases(): Promise<CaseSummary[]> {
  const response = await fetch(`${API_BASE}/benchmark/cases`);
  if (!response.ok) {
    throw new Error("Failed to fetch benchmark cases");
  }
  return response.json();
}

export async function fetchBenchmarkCase(caseId: string): Promise<DiagnosisResult> {
  const response = await fetch(`${API_BASE}/benchmark/cases/${caseId}`);
  if (!response.ok) {
    throw new Error("Failed to fetch benchmark case detail");
  }
  return response.json();
}
