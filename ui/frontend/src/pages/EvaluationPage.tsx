import React, { useState, useEffect } from "react";
import { fetchBenchmarkSummary, fetchBenchmarkCases, fetchBenchmarkCase } from "../lib/api";
import type { BenchmarkSummary, CaseSummary, DiagnosisResult } from "../lib/types";
import { Card, Badge, Button, cn } from "../components/UI";
import { DiagnosisResultView, ConfidenceBadge } from "../components/DiagnosisResult";
import { X, ExternalLink, Filter } from "lucide-react";

export const EvaluationPage: React.FC = () => {
  const [summary, setSummary] = useState<BenchmarkSummary | null>(null);
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [selectedCase, setSelectedCase] = useState<DiagnosisResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>("all");

  useEffect(() => {
    async function loadData() {
      try {
        const [s, c] = await Promise.all([fetchBenchmarkSummary(), fetchBenchmarkCases()]);
        setSummary(s);
        setCases(c);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const handleCaseClick = async (caseId: string) => {
    try {
      const detail = await fetchBenchmarkCase(caseId);
      setSelectedCase(detail);
    } catch (err) {
      console.error(err);
    }
  };

  const buckets = summary?.metrics_by_bucket || {};
  const allMetric = buckets.all_combined || {};

  const filteredCases = filter === "all" ? cases : cases.filter(c => c.case_type === filter);

  if (loading) return <div className="text-center py-20 text-slate-500">Loading benchmark data...</div>;

  return (
    <div className="space-y-8">
      {/* Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card className="p-4 bg-blue-900/10 border-blue-800/50">
          <div className="text-xs text-blue-400 font-bold uppercase tracking-wider mb-1">Top-1 Accuracy</div>
          <div className="text-3xl font-bold">{allMetric.category_top1 || "0%"}</div>
        </Card>
        <Card className="p-4 bg-emerald-900/10 border-emerald-800/50">
          <div className="text-xs text-emerald-400 font-bold uppercase tracking-wider mb-1">Citation Validity</div>
          <div className="text-3xl font-bold">{allMetric.citation_validity_clean || "0%"}</div>
        </Card>
        <Card className="p-4 bg-amber-900/10 border-amber-800/50">
          <div className="text-xs text-amber-400 font-bold uppercase tracking-wider mb-1">Abstention Rate</div>
          <div className="text-3xl font-bold">{allMetric.abstention_recommended || "0%"}</div>
        </Card>
        <Card className="p-4 bg-slate-800/50 border-slate-700">
          <div className="text-xs text-slate-400 font-bold uppercase tracking-wider mb-1">Total Cases</div>
          <div className="text-3xl font-bold">{allMetric.n || 0}</div>
        </Card>
      </div>

      {/* Bucket Table */}
      <Card className="overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-800/50 text-slate-400 font-medium">
            <tr>
              <th className="px-6 py-3">Bucket</th>
              <th className="px-6 py-3">N</th>
              <th className="px-6 py-3">Top-1</th>
              <th className="px-6 py-3">Top-3</th>
              <th className="px-6 py-3">Evidence</th>
              <th className="px-6 py-3">CV Clean</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {Object.entries(buckets).map(([name, m]: [string, any]) => (
              <tr key={name} className="hover:bg-slate-800/30 transition-colors">
                <td className="px-6 py-4 font-medium text-slate-200">{name.replace(/_/g, " ")}</td>
                <td className="px-6 py-4">{m.n}</td>
                <td className="px-6 py-4">{m.category_top1}</td>
                <td className="px-6 py-4">{m.category_top3}</td>
                <td className="px-6 py-4">{m.evidence_source_match}</td>
                <td className="px-6 py-4">{m.citation_validity_clean}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {/* Case Table */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold">Benchmark Cases</h2>
          <div className="flex items-center gap-2">
            <Filter size={16} className="text-slate-500" />
            <select 
              className="bg-slate-900 border border-slate-800 rounded px-2 py-1 text-xs text-slate-300 outline-none"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="all">All Buckets</option>
              {Object.keys(buckets).filter(b => b !== 'all_combined').map(b => (
                <option key={b} value={b}>{b.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
        </div>

        <Card className="overflow-hidden">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-800/50 text-slate-400 font-medium uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Case ID</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">True Category</th>
                <th className="px-4 py-3">Model Pick</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {filteredCases.map((c) => (
                <tr key={c.case_id} className="hover:bg-slate-800/30 transition-colors group">
                  <td className="px-4 py-3 font-mono text-slate-300">{c.case_id}</td>
                  <td className="px-4 py-3 text-slate-500">{c.case_type}</td>
                  <td className="px-4 py-3 font-medium text-slate-400">{c.true_category?.replace(/_/g, " ") || "—"}</td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <span className={cn(c.final_issue_category === c.true_category ? "text-emerald-400" : "text-red-400")}>
                        {c.final_issue_category.replace(/_/g, " ")}
                      </span>
                      {c.final_abstention_recommended && <Badge variant="warning">ABSTAIN</Badge>}
                    </div>
                  </td>
                  <td className="px-4 py-3"><ConfidenceBadge confidence={c.derived_confidence} /></td>
                  <td className="px-4 py-3 text-slate-500">{c.elapsed_s?.toFixed(1)}s</td>
                  <td className="px-4 py-3 text-right">
                    <Button variant="ghost" className="h-8 px-2 text-[10px]" onClick={() => handleCaseClick(c.case_id)}>
                      <ExternalLink size={12} />
                      View
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>

      {/* Side Sheet for Case Detail */}
      {selectedCase && (
        <div className="fixed inset-0 z-[100] flex justify-end">
          <div className="absolute inset-0 bg-slate-950/80 backdrop-blur-sm" onClick={() => setSelectedCase(null)} />
          <div className="relative w-full max-w-4xl h-full bg-slate-950 border-l border-slate-800 shadow-2xl overflow-y-auto animate-in slide-in-from-right duration-300">
            <div className="sticky top-0 bg-slate-950/90 backdrop-blur-md p-4 border-b border-slate-800 flex items-center justify-between z-10">
              <h3 className="font-bold text-lg">Case Detail: {selectedCase.case_id}</h3>
              <button onClick={() => setSelectedCase(null)} className="p-2 hover:bg-slate-800 rounded-full transition-colors">
                <X size={20} />
              </button>
            </div>
            <div className="p-8">
              <DiagnosisResultView data={selectedCase} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
