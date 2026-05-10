import React from "react";
import { Link, useLocation } from "react-router-dom";
import { Activity, LayoutDashboard } from "lucide-react";

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const location = useLocation();

  return (
    <div className="min-h-screen bg-slate-950 text-slate-50">
      <nav className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded flex items-center justify-center font-bold text-lg">V</div>
            <span className="font-bold text-xl tracking-tight">VeriFoam</span>
          </div>
          <div className="flex gap-6">
            <Link 
              to="/" 
              className={`flex items-center gap-2 px-3 py-2 rounded-md transition-colors ${location.pathname === '/' ? 'bg-slate-800 text-blue-400' : 'hover:bg-slate-800/50 text-slate-400 hover:text-slate-200'}`}
            >
              <Activity size={18} />
              <span>Diagnose</span>
            </Link>
            <Link 
              to="/evaluation" 
              className={`flex items-center gap-2 px-3 py-2 rounded-md transition-colors ${location.pathname === '/evaluation' ? 'bg-slate-800 text-blue-400' : 'hover:bg-slate-800/50 text-slate-400 hover:text-slate-200'}`}
            >
              <LayoutDashboard size={18} />
              <span>Evaluation</span>
            </Link>
          </div>
        </div>
      </nav>
      <main className="max-w-7xl mx-auto px-4 py-8">
        {children}
      </main>
    </div>
  );
};
