import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useAuth } from "./AuthContext.jsx";
import { useToast } from "./ToastContext.jsx";
import { analyzeFiles, clearResults, deleteResult, listResults } from "../services/cvService.js";
import { MAX_FILE_MB, SUPPORTED_EXT, extOf } from "../utils/format.js";

const ResultsContext = createContext(null);

export function ResultsProvider({ children }) {
  const { user } = useAuth();
  const showToast = useToast();
  const userKey = user ? user.email || user.name : null;

  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(false);
  const [processing, setProcessing] = useState(0);

  useEffect(() => {
    setRecords([]);
    if (!userKey) return;
    let cancelled = false;
    setLoading(true);
    listResults()
      .then((list) => {
        if (!cancelled) setRecords(list);
      })
      .catch((err) => {
        if (!cancelled) showToast(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [userKey, showToast]);

  const analyze = useCallback(
    async (fileList, method = "rules") => {
      const valid = Array.from(fileList).filter((f) => SUPPORTED_EXT.includes(extOf(f.name)));
      if (!valid.length) {
        showToast("Pilih dokumen dengan format PDF, TXT, DOCX, PNG, atau JPG.");
        return [];
      }
      const tooLarge = valid.find((f) => f.size > MAX_FILE_MB * 1024 * 1024);
      if (tooLarge) {
        showToast(`${tooLarge.name} melebihi batas ${MAX_FILE_MB} MB.`);
        return [];
      }

      setProcessing(valid.length);
      try {
        const added = await analyzeFiles(valid, method);
        setRecords((prev) => [...added, ...prev]);

        const failed = added.filter((r) => r.label === "ERROR").length;
        showToast(
          failed
            ? `${added.length - failed} CV berhasil dianalisis, ${failed} gagal dibaca.`
            : `${added.length} CV berhasil dianalisis.`
        );
        return added;
      } catch (err) {
        showToast(err.message);
        return [];
      } finally {
        setProcessing(0);
      }
    },
    [showToast]
  );

  const remove = useCallback(
    async (id) => {
      try {
        await deleteResult(id);
        setRecords((prev) => prev.filter((r) => r.id !== id));
      } catch (err) {
        showToast(err.message);
      }
    },
    [showToast]
  );

  const clear = useCallback(async () => {
    try {
      await clearResults();
      setRecords([]);
    } catch (err) {
      showToast(err.message);
    }
  }, [showToast]);

  return (
    <ResultsContext.Provider value={{ records, loading, processing, analyze, remove, clear }}>
      {children}
    </ResultsContext.Provider>
  );
}

export const useResults = () => useContext(ResultsContext);
