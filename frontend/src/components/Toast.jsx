import { createContext, useCallback, useContext, useRef, useState } from "react";

const ToastContext = createContext(() => {});

export function ToastProvider({ children }) {
  const [t, setT] = useState(null);
  const timer = useRef();
  const toast = useCallback((msg, isErr = false) => {
    setT({ msg, isErr });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setT(null), 5000);
  }, []);
  return (
    <ToastContext.Provider value={toast}>
      {children}
      {t && (
        <div
          role="status"
          className={`fixed bottom-5 right-5 z-50 max-w-md rounded-lg px-4 py-3 text-sm text-white shadow-lg ${
            t.isErr ? "bg-red-700" : "bg-slate-800"
          }`}
        >
          {t.msg}
        </div>
      )}
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
