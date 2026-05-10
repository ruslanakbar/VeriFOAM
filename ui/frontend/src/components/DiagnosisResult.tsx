import React from "react";
import { AlertCircle, CheckCircle2, Info, ChevronRight, FileText, ExternalLink, Bug, Search, ShieldCheck, AlertTriangle } from "lucide-react";
import type { DiagnosisResult, EvidenceSnippet, StaticLintFinding } from "../lib/types";
import { Card, Badge, Accordion, cn } from "./UI";

const StaticLintCard: React.FC<{ findings: StaticLintFinding[] }> = ({ findings }) => {
  if (!findings || findings.length === 0) return null;
  const errorCount = findings.filter(f => f.level === "error").length;
  const warnCount = findings.filter(f => f.level === "warning").length;
  return (
    <Card className="p-6 border-amber-500/40 bg-amber-500/5">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-semibold flex items-center gap-2 text-amber-200">
          <AlertTriangle size={18} className="text-amber-400" />
          Static checks
        </h2>
        <div className="flex gap-2 text-xs">
          {errorCount > 0 && <Badge variant="error">{errorCount} error{errorCount === 1 ? "" : "s"}</Badge>}
          {warnCount > 0 && <Badge variant="warning">{warnCount} warning{warnCount === 1 ? "" : "s"}</Badge>}
        </div>
      </div>
      <p className="text-xs text-slate-400 mb-3">
        Deterministic checks (independent of the model) on dictionary completeness and patch consistency.
      </p>
      <ul className="space-y-2">
        {findings.map((f, i) => (
          <li
            key={i}
            className={cn(
              "p-3 rounded-md border text-sm flex gap-3",
              f.level === "error"
                ? "border-red-500/30 bg-red-500/5 text-red-100"
                : "border-amber-500/30 bg-amber-500/5 text-amber-100"
            )}
          >
            <AlertCircle size={16} className={cn("shrink-0 mt-0.5", f.level === "error" ? "text-red-400" : "text-amber-400")} />
            <div className="space-y-1 min-w-0">
              <div className="font-mono text-[11px] text-slate-400">{f.file_path}</div>
              <div>{f.message}</div>
              <div className="text-[11px] text-slate-500">category: <span className="font-mono">{f.category}</span></div>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
};

const PreflightCleanCard: React.FC = () => (
  <Card className="p-6 border-emerald-500/40 bg-emerald-500/5">
    <div className="flex items-start gap-4">
      <ShieldCheck size={28} className="shrink-0 text-emerald-400" />
      <div>
        <h2 className="text-xl font-semibold text-emerald-100">Pre-flight check — no issues detected</h2>
        <p className="text-sm text-slate-300 mt-2">
          No solver log was uploaded, so this is a static review of the case files. The
          deterministic dictionary checks passed (controlDict / fvSolution / fvSchemes / boundaryField),
          and the model also did not flag any specific failure mode. This does <em>not</em> guarantee
          the case will run — it means there is nothing obvious to point at without an actual run.
        </p>
        <p className="text-sm text-slate-400 mt-3">
          To get a stronger diagnosis, run the case and re-upload with the solver log.
        </p>
      </div>
    </div>
  </Card>
);

export const ConfidenceBadge: React.FC<{ confidence: string }> = ({ confidence }) => {
  const conf = confidence.toLowerCase();
  if (conf === "high") return <Badge variant="success">HIGH CONFIDENCE</Badge>;
  if (conf === "medium") return <Badge variant="warning">MEDIUM CONFIDENCE</Badge>;
  if (conf === "low") return <Badge variant="error">LOW CONFIDENCE</Badge>;
  if (conf === "abstain") return <Badge variant="neutral">ABSTAIN</Badge>;
  return <Badge variant="neutral">{confidence.toUpperCase()}</Badge>;
};

export const EvidenceList: React.FC<{ snippets: EvidenceSnippet[], citedFiles: string[] }> = ({ snippets, citedFiles }) => {
  return (
    <div className="space-y-4">
      {snippets.map((snip, i) => {
        const isLog = snip.file_path.startsWith("log.");
        const isInventory = snip.file_path === "file_inventory";
        
        return (
          <div 
            key={i} 
            className={cn(
              "border-l-4 p-3 bg-slate-900/50 rounded-r-lg",
              isLog ? "border-blue-500" : isInventory ? "border-amber-500" : "border-slate-700"
            )}
          >
            <div className="flex items-center gap-2 mb-2 text-sm">
              <FileText size={14} className={isLog ? "text-blue-400" : isInventory ? "text-amber-400" : "text-slate-400"} />
              <span className="font-mono text-slate-300">{snip.file_path}</span>
              <span className="text-slate-500">Lines {snip.line_start}-{snip.line_end}</span>
            </div>
            {snip.text && (
              <pre className="text-xs font-mono text-slate-400 overflow-x-auto whitespace-pre-wrap bg-slate-950 p-2 rounded border border-slate-800">
                {snip.text}
              </pre>
            )}
          </div>
        );
      })}
    </div>
  );
};

export const DiagnosisResultView: React.FC<{ data: DiagnosisResult }> = ({ data }) => {
  const lintFindings = data.static_lint_findings ?? [];
  const mode = data.mode_classification ?? "diagnosis";
  const isPreflightClean = mode === "preflight_clean";
  const isPreflightWithFindings = mode === "preflight_with_findings";

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Pre-flight clean: positive headline replacing the abstention error look */}
      {isPreflightClean && <PreflightCleanCard />}

      {/* Pre-flight with findings: lint findings ARE the primary diagnosis */}
      {isPreflightWithFindings && <StaticLintCard findings={lintFindings} />}

      {/* Headline Card — always present, but reframed for pre-flight modes */}
      <Card className="p-6">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold text-white capitalize">
                {isPreflightClean ? "Model assessment" : data.final_issue_category.replace(/_/g, " ")}
              </h1>
              <ConfidenceBadge confidence={data.derived_confidence} />
            </div>
            {data.raw_issue_category !== data.final_issue_category && (
              <p className="text-sm text-slate-400 italic">
                Raw model suggestion: {data.raw_issue_category.replace(/_/g, " ")}
              </p>
            )}
          </div>
          <div className="text-right text-xs text-slate-500 font-mono">
            <div>{data.case_id}</div>
            <div>{data.elapsed_s}s | {data.tok_per_s} tok/s</div>
          </div>
        </div>

        {/* Abstention banner — wording depends on mode */}
        {data.final_abstention_recommended && !isPreflightClean && (
          <div className="mt-4 p-3 bg-amber-500/10 border border-amber-500/20 rounded-lg flex gap-3 text-amber-200 text-sm">
            <AlertCircle size={20} className="shrink-0" />
            <div>
              <p className="font-bold">
                {mode === "crash_diagnosis_inconclusive"
                  ? "Inconclusive — log present but no clear category"
                  : "Insufficient evidence for a confident diagnosis"}
              </p>
              <p>
                {mode === "crash_diagnosis_inconclusive"
                  ? "The solver log was scanned but no category-specific error trigger fired. Verify manually or share a more complete log."
                  : "Static dictionary checks did not find a fault, the model did not surface clear evidence, and there is no solver log. Re-upload with a log if the case has crashed."}
              </p>
            </div>
          </div>
        )}

        <div className="mt-6 space-y-4">
          <h2 className="text-lg font-semibold flex items-center gap-2 text-slate-200">
            <Info size={18} className="text-blue-400" />
            {isPreflightClean ? "Reasoning trace" : "What's likely wrong"}
          </h2>
          <div className="space-y-2">
            {data.final_decision_reasons.map((reason, i) => (
              <p key={i} className="text-slate-300 leading-relaxed">{reason}</p>
            ))}
            {data.confidence_reasons.map((reason, i) => (
              <p key={i} className="text-slate-400 text-sm italic">— {reason}</p>
            ))}
          </div>
        </div>
      </Card>

      {/* If lint had findings but mode isn't "preflight_with_findings" (e.g. log present),
          still show the findings as a secondary section */}
      {!isPreflightWithFindings && lintFindings.length > 0 && (
        <StaticLintCard findings={lintFindings} />
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Suggested Next Checks */}
        <Card className="p-6">
          <h2 className="text-lg font-semibold flex items-center gap-2 text-slate-200 mb-4">
            <CheckCircle2 size={18} className="text-emerald-400" />
            Suggested next checks
          </h2>
          <ul className="space-y-3">
            {data.parsed.next_checks.map((check, i) => (
              <li key={i} className="flex gap-2 text-sm text-slate-300">
                <ChevronRight size={16} className="shrink-0 text-slate-500" />
                <span>{check}</span>
              </li>
            ))}
          </ul>
        </Card>

        {/* Evidence Card */}
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold flex items-center gap-2 text-slate-200">
              <Search size={18} className="text-blue-400" />
              Evidence
            </h2>
            {!data.citation_validity.all_cited_files_exist && (
              <Badge variant="error">INVALID CITATIONS</Badge>
            )}
          </div>
          <EvidenceList snippets={data.parsed.evidence_snippets} citedFiles={data.evidence_files_cited ?? []} />
          {!data.citation_validity.all_cited_files_exist && (
            <div className="mt-4 p-2 bg-red-900/20 border border-red-800 rounded text-xs text-red-300">
              Some cited files were not found in the original case.
              {data.citation_validity.invalid_citations.map((c, i) => <div key={i}>• {c}</div>)}
            </div>
          )}
        </Card>
      </div>

      {/* Similar Public Examples */}
      <Card>
        <div className="bg-slate-800/50 p-2 text-center text-[10px] font-bold tracking-widest text-slate-400 uppercase">
          Analogy only — not evidence for your case
        </div>
        <Accordion title={<span className="flex items-center gap-2"><ExternalLink size={16} /> Similar public examples</span>}>
          <div className="space-y-4">
            {(data.prompt_debug?.public_examples_picked?.length ?? 0) > 0 ? (
              data.prompt_debug!.public_examples_picked.map((ex, i) => (
                <div key={i} className="p-3 bg-slate-950 rounded-lg border border-slate-800">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-bold text-blue-400 uppercase">{ex.category.replace(/_/g, " ")}</span>
                    <span className="text-[10px] text-slate-500">Score: {ex.score.toFixed(3)}</span>
                  </div>
                  <p className="text-xs text-slate-400 font-mono line-clamp-3">{ex.excerpt}</p>
                </div>
              ))
            ) : (
              <p className="text-sm text-slate-500 italic">No similar public examples found.</p>
            )}
          </div>
        </Accordion>
      </Card>

      {/* Raw JSON */}
      <Card>
        <Accordion title={<span className="flex items-center gap-2"><Bug size={16} /> Raw model JSON</span>}>
          <pre className="text-[10px] font-mono text-slate-400 overflow-x-auto whitespace-pre bg-slate-950 p-4 rounded shadow-inner border border-slate-900">
            {JSON.stringify(data, null, 2)}
          </pre>
        </Accordion>
      </Card>

      {/* Prompt Debug — only when populated (live diagnosis runs); benchmark cases have prompt_debug=null */}
      {data.prompt_debug && (
        <Card>
          <Accordion title={<span className="flex items-center gap-2"><FileText size={16} /> Prompt debug</span>}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
              <div className="space-y-4">
                <div>
                  <h4 className="font-semibold text-slate-300 mb-1">Files present in prompt</h4>
                  <div className="flex flex-wrap gap-1">
                    {data.prompt_debug.files_present.map((f, i) => (
                      <span key={i} className="px-1.5 py-0.5 bg-slate-800 text-slate-400 rounded text-[10px] font-mono">{f}</span>
                    ))}
                  </div>
                </div>
                <div>
                  <h4 className="font-semibold text-slate-300 mb-1">Missing expected files</h4>
                  <div className="flex flex-wrap gap-1">
                    {data.prompt_debug.missing_expected_files.length > 0 ? (
                      data.prompt_debug.missing_expected_files.map((f, i) => (
                        <span key={i} className="px-1.5 py-0.5 bg-amber-900/30 text-amber-500 rounded text-[10px] font-mono border border-amber-900/50">{f}</span>
                      ))
                    ) : (
                      <span className="text-xs text-slate-500 italic">None</span>
                    )}
                  </div>
                </div>
              </div>
              <div className="space-y-4">
                <div>
                  <h4 className="font-semibold text-slate-300 mb-1">Retrieval metrics</h4>
                  <div className="space-y-1 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Top category:</span>
                      <span className="text-slate-300">{data.selector_signal.top_category}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Top score:</span>
                      <span className="text-slate-300">{data.selector_signal.top_score.toFixed(4)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Margin:</span>
                      <span className="text-slate-300">{data.selector_signal.margin.toFixed(4)}</span>
                    </div>
                  </div>
                </div>
                <div>
                  <h4 className="font-semibold text-slate-300 mb-1">Few-shot category</h4>
                  <div className="text-xs text-slate-300">{data.prompt_debug.selected_few_shot_category || "None"}</div>
                </div>
              </div>
              {data.prompt_debug.chunk_filter && (
                <div className="md:col-span-2 mt-2 pt-4 border-t border-slate-800 space-y-2 text-xs">
                  <h4 className="font-semibold text-slate-300">Chunk filter</h4>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px]">
                    <div>
                      <span className="text-slate-500">Input chunks: </span>
                      <span className="text-slate-300">{data.prompt_debug.chunk_filter.n_input_chunks}</span>
                    </div>
                    <div>
                      <span className="text-slate-500">Kept: </span>
                      <span className="text-slate-300">{data.prompt_debug.chunk_filter.n_kept_chunks}</span>
                    </div>
                    <div>
                      <span className="text-slate-500">Input ~tokens: </span>
                      <span className="text-slate-300">{data.prompt_debug.chunk_filter.estimated_input_tokens}</span>
                    </div>
                    <div>
                      <span className="text-slate-500">Kept ~tokens: </span>
                      <span className="text-slate-300">{data.prompt_debug.chunk_filter.estimated_kept_tokens}</span>
                    </div>
                  </div>
                  {data.prompt_debug.chunk_filter.excluded_files.length > 0 && (
                    <div>
                      <span className="text-slate-500">Mesh / output paths excluded: </span>
                      <span className="text-amber-300/80 font-mono">
                        {data.prompt_debug.chunk_filter.excluded_files.slice(0, 6).join(", ")}
                        {data.prompt_debug.chunk_filter.excluded_files.length > 6 && ` (+${data.prompt_debug.chunk_filter.excluded_files.length - 6} more)`}
                      </span>
                    </div>
                  )}
                  {data.prompt_debug.chunk_filter.oversize_dropped_files.length > 0 && (
                    <div>
                      <span className="text-slate-500">Oversize chunks dropped: </span>
                      <span className="text-amber-300/80 font-mono">{data.prompt_debug.chunk_filter.oversize_dropped_files.join(", ")}</span>
                    </div>
                  )}
                  {data.prompt_debug.chunk_filter.budget_dropped_files.length > 0 && (
                    <div>
                      <span className="text-slate-500">Trimmed for context budget: </span>
                      <span className="text-amber-300/80 font-mono">{data.prompt_debug.chunk_filter.budget_dropped_files.join(", ")}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          </Accordion>
        </Card>
      )}
    </div>
  );
};
