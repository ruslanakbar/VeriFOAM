import React from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const Card: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({ className, ...props }) => (
  <div className={cn("bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-xl", className)} {...props} />
);

export const Button: React.FC<React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger' }> = ({ className, variant = 'primary', ...props }) => {
  const variants = {
    primary: "bg-blue-600 hover:bg-blue-500 text-white",
    secondary: "bg-slate-800 hover:bg-slate-700 text-slate-100",
    outline: "bg-transparent border border-slate-700 hover:border-slate-500 text-slate-300",
    ghost: "bg-transparent hover:bg-slate-800 text-slate-400 hover:text-slate-200",
    danger: "bg-red-900/50 hover:bg-red-800/50 text-red-200 border border-red-800",
  };
  return (
    <button 
      className={cn("px-4 py-2 rounded-lg font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2", variants[variant], className)} 
      {...props} 
    />
  );
};

export const Badge: React.FC<React.HTMLAttributes<HTMLSpanElement> & { variant?: 'success' | 'warning' | 'error' | 'info' | 'neutral' }> = ({ className, variant = 'neutral', ...props }) => {
  const variants = {
    success: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
    warning: "bg-amber-500/10 text-amber-400 border-amber-500/20",
    error: "bg-red-500/10 text-red-400 border-red-500/20",
    info: "bg-blue-500/10 text-blue-400 border-blue-500/20",
    neutral: "bg-slate-500/10 text-slate-400 border-slate-500/20",
  };
  return (
    <span className={cn("px-2 py-0.5 rounded-full text-xs font-semibold border", variants[variant], className)} {...props} />
  );
};

export const Accordion: React.FC<{ title: React.ReactNode, children: React.ReactNode, defaultOpen?: boolean }> = ({ title, children, defaultOpen = false }) => {
  const [isOpen, setIsOpen] = React.useState(defaultOpen);
  return (
    <div className="border-b border-slate-800 last:border-0">
      <button 
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between p-4 hover:bg-slate-800/30 transition-colors"
      >
        <div className="font-medium text-slate-200">{title}</div>
        <div className={cn("transition-transform duration-200", isOpen && "rotate-180")}>
          <svg width="15" height="15" viewBox="0 0 15 15" fill="none" xmlns="http://www.w3.org/2000/svg" className="h-4 w-4">
            <path d="M3.13523 6.15803C3.3241 5.95657 3.64057 5.94637 3.84203 6.13523L7.5 9.56464L11.158 6.13523C11.3594 5.94637 11.6759 5.95657 11.8648 6.15803C12.0536 6.35949 12.0434 6.67597 11.842 6.86484L7.84199 10.6148C7.64491 10.7996 7.35509 10.7996 7.15801 10.6148L3.15801 6.86484C2.95655 6.67597 2.94635 6.35949 3.13523 6.15803Z" fill="currentColor" fillRule="evenodd" clipRule="evenodd"></path>
          </svg>
        </div>
      </button>
      {isOpen && <div className="p-4 bg-slate-900/50">{children}</div>}
    </div>
  );
};

export const Progress: React.FC<{ value: number }> = ({ value }) => (
  <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
    <div 
      className="h-full bg-blue-600 transition-all duration-500 ease-out" 
      style={{ width: `${value}%` }} 
    />
  </div>
);
