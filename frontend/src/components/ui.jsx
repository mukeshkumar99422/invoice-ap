import { useState } from "react";
import { useToast } from "./Toast.jsx";

export function Spinner({ className = "" }) {
  return (
    <span
      className={`inline-block h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-blue-600 align-[-3px] ${className}`}
    />
  );
}

export function Loading({ message }) {
  return (
    <Card>
      <Spinner className="mr-2" />
      {message}
    </Card>
  );
}

export function Card({ children, className = "" }) {
  return <div className={`mb-4 rounded-xl border border-slate-200 bg-white p-5 ${className}`}>{children}</div>;
}

const VARIANTS = {
  primary: "bg-blue-700 text-white border-blue-700 hover:bg-blue-800",
  secondary: "bg-white text-blue-700 border-blue-700 hover:bg-blue-50",
  danger: "bg-white text-red-700 border-red-700 hover:bg-red-50",
};

export function Button({ variant = "primary", loading = false, className = "", children, disabled, ...rest }) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={`inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
    >
      {loading && <Spinner />}
      {children}
    </button>
  );
}

export function Field({ label, htmlFor, children }) {
  return (
    <div className="mt-3">
      <label htmlFor={htmlFor} className="mb-1 block text-xs font-semibold text-slate-500">
        {label}
      </label>
      {children}
    </div>
  );
}

export const inputClass =
  "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-1 focus:ring-blue-600";

export function Alert({ kind = "warn", children }) {
  const styles = {
    warn: "bg-amber-50 text-amber-900",
    bad: "bg-red-50 text-red-900",
    info: "bg-blue-50 text-blue-900",
  };
  return <div className={`mb-3 rounded-lg px-4 py-3 text-sm ${styles[kind]}`}>{children}</div>;
}

export const Th = ({ children, className = "" }) => (
  <th className={`border-b border-slate-200 px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500 ${className}`}>
    {children}
  </th>
);
export const Td = ({ children, className = "" }) => (
  <td className={`border-b border-slate-100 px-3 py-2 align-top text-sm ${className}`}>{children}</td>
);

/** Runs an async action with a loading flag; errors become toasts. */
export function useAction() {
  const toast = useToast();
  const [loading, setLoading] = useState(false);
  const run = async (fn) => {
    setLoading(true);
    try {
      await fn();
    } catch (e) {
      toast(e.message, true);
    } finally {
      setLoading(false);
    }
  };
  return [loading, run];
}
