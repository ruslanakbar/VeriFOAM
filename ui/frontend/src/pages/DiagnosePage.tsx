import React, { useState, useEffect } from "react";
import { Upload, FileText, Play, Loader2, AlertCircle } from "lucide-react";
import { postDiagnose, pollJob, fetchResult } from "../lib/api";
import type { Job, DiagnosisResult } from "../lib/types";
import { Button, Card, Progress } from "../components/UI";
import { DiagnosisResultView } from "../components/DiagnosisResult";

export const DiagnosePage: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [logFile, setLogFile] = useState<File | null>(null);
  const [pastedLog, setPastedLog] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [result, setResult] = useState<DiagnosisResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async () => {
    if (!file) return;
    setError(null);
    setResult(null);
    try {
      const { job_id } = await postDiagnose(file, logFile || undefined, pastedLog || undefined);
      const initialJob = await pollJob(job_id);
      setJob(initialJob);
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    let interval: number;
    if (job && (job.status === "queued" || job.status === "running")) {
      interval = window.setInterval(async () => {
        try {
          const updatedJob = await pollJob(job.job_id);
          setJob(updatedJob);
          if (updatedJob.status === "done") {
            const res = await fetchResult(job.job_id);
            setResult(res);
            window.clearInterval(interval);
          } else if (updatedJob.status === "error") {
            setError(updatedJob.error || "An unknown error occurred");
            window.clearInterval(interval);
          }
        } catch (err: any) {
          setError(err.message);
          window.clearInterval(interval);
        }
      }, 2000);
    }
    return () => window.clearInterval(interval);
  }, [job]);

  const progress = job ? (
    job.status === "done" ? 100 :
    job.stage === "extracting" ? 10 :
    job.stage === "parsing" ? 30 :
    job.stage === "inferring" ? 60 :
    job.stage === "finalizing" ? 90 : 5
  ) : 0;

  return (
    <div className="space-y-8">
      {!result && (
        <div className="max-w-2xl mx-auto space-y-6">
          <Card className="p-8 border-dashed border-2 border-slate-700 bg-slate-900/30 flex flex-col items-center justify-center text-center gap-4">
            <div className="w-16 h-16 bg-slate-800 rounded-full flex items-center justify-center text-blue-400">
              <Upload size={32} />
            </div>
            <div>
              <h3 className="text-xl font-bold">Upload OpenFOAM Case</h3>
              <p className="text-slate-400 text-sm mt-1">Select a .zip file containing the case directory (0, constant, system)</p>
            </div>
            <input 
              type="file" 
              accept=".zip" 
              className="hidden" 
              id="case-upload" 
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
            <label 
              htmlFor="case-upload"
              className="px-6 py-3 bg-slate-800 hover:bg-slate-700 rounded-lg cursor-pointer transition-colors font-medium border border-slate-700"
            >
              {file ? file.name : "Choose Zip File"}
            </label>
            {file && <span className="text-xs text-slate-500">{(file.size / 1024 / 1024).toFixed(2)} MB</span>}
          </Card>

          <Card className="p-6 space-y-4">
            <h3 className="font-bold flex items-center gap-2">
              <FileText size={18} className="text-slate-400" />
              Additional Logs (Optional)
            </h3>
            <textarea 
              placeholder="Paste solver log content here..."
              className="w-full h-32 bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm font-mono focus:ring-1 focus:ring-blue-500 outline-none transition-all"
              value={pastedLog}
              onChange={(e) => setPastedLog(e.target.value)}
            />
            <div className="flex items-center gap-3">
              <span className="text-xs text-slate-500">Or upload log file:</span>
              <input 
                type="file" 
                className="text-xs text-slate-400 file:mr-4 file:py-1 file:px-2 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-slate-800 file:text-slate-300 hover:file:bg-slate-700 cursor-pointer" 
                onChange={(e) => setLogFile(e.target.files?.[0] || null)}
              />
            </div>
          </Card>

          <Button 
            className="w-full h-12 text-lg" 
            disabled={!file || (job?.status === "running")}
            onClick={handleRun}
          >
            {job?.status === "running" ? (
              <Loader2 className="animate-spin" />
            ) : (
              <Play size={20} fill="currentColor" />
            )}
            Run Diagnosis
          </Button>

          {error && (
            <div className="p-4 bg-red-900/20 border border-red-800 rounded-lg flex gap-3 text-red-200">
              <AlertCircle size={20} className="shrink-0" />
              <div className="text-sm">
                <p className="font-bold">Error</p>
                <p>{error}</p>
              </div>
            </div>
          )}

          {job && job.status !== "done" && job.status !== "error" && (
            <div className="space-y-2 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div className="flex justify-between text-sm">
                <span className="text-slate-400 capitalize">{job.stage}...</span>
                <span className="text-blue-400 font-mono font-bold">{progress}%</span>
              </div>
              <Progress value={progress} />
            </div>
          )}
        </div>
      )}

      {result && (
        <div className="animate-in fade-in zoom-in-95 duration-700">
          <div className="flex justify-center mb-8">
            <Button variant="outline" onClick={() => { setResult(null); setJob(null); setFile(null); }}>
              Diagnose another case
            </Button>
          </div>
          <DiagnosisResultView data={result} />
        </div>
      )}
    </div>
  );
};
