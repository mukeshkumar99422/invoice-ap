import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { Alert, Button, Card, Loading, Spinner, Td, Th, useAction } from "../components/ui.jsx";
import { LEVEL_STYLES } from "../utils.js";
import { LINKED_EMAIL } from "../config.js";

const RESULT_STYLES = {
  approved: "text-green-700",
  needs_review: "text-amber-700",
  error: "text-red-700",
};

export default function PendingInvoices() {
  const toast = useToast();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState(null);
  const [refetching, run] = useAction();

  // bulk "process all" state
  const [batch, setBatch] = useState(null); // { total, done, currentId } while running
  const [live, setLive] = useState({}); // invoice id -> { outcome, level, message }
  const [summary, setSummary] = useState(null);
  const stopRef = useRef(false);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      stopRef.current = true; // leaving the page stops the queue after the current invoice
    };
  }, []);

  const load = () => api("/emails").then(setRows).catch((e) => setError(e.message));
  useEffect(() => {
    load();
  }, []);

  const refetch = () =>
    run(async () => {
      const r = await api("/emails/refetch", { method: "POST" });
      toast(`${r.added} new invoice(s) fetched`);
      await load();
    });

  const processAll = async () => {
    if (!rows?.length || batch) return;
    if (
      !confirm(
        `Run the full pipeline on ${rows.length} pending invoice(s)?\n\n` +
          "Invoices that match perfectly (Level 1) are approved automatically. " +
          "All others stay in the list for manual review."
      )
    )
      return;

    stopRef.current = false;
    setLive({});
    setSummary(null);
    const queue = [...rows];
    const stats = { approved: 0, review: 0, failed: 0 };
    setBatch({ total: queue.length, done: 0, currentId: null });

    let processed = 0;
    for (const r of queue) {
      if (stopRef.current) break;
      setBatch((b) => ({ ...b, currentId: r.id }));
      let res;
      try {
        res = await api(`/invoices/${r.id}/auto-process`, { method: "POST" });
      } catch (e) {
        res = { outcome: "error", level: null, message: e.message };
      }
      if (!mounted.current) return;

      processed += 1;
      if (res.outcome === "approved") {
        stats.approved += 1;
        setRows((prev) => prev.filter((x) => x.id !== r.id)); // leaves the pending list immediately
      } else if (res.outcome === "needs_review") {
        stats.review += 1;
      } else {
        stats.failed += 1;
      }
      setLive((prev) => ({ ...prev, [r.id]: res }));
      setBatch((b) => ({ ...b, done: processed }));
    }

    setSummary({ ...stats, stopped: processed < queue.length, processed });
    setBatch(null);
    await load(); // refresh status + level of the invoices that remain
    toast(`${stats.approved} approved, ${stats.review} need review${stats.failed ? `, ${stats.failed} failed` : ""}`);
  };

  if (error) return <Alert kind="bad">{error}</Alert>;
  if (!rows) return <Loading message="Loading pending invoices…" />;

  const showResult = Object.keys(live).length > 0;
  const pct = batch ? Math.round((batch.done / batch.total) * 100) : 0;

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold">Pending verification</h2>
            {LINKED_EMAIL && (
              <span
                title="Invoices are fetched from this mailbox"
                className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-3 py-0.5 text-xs font-medium text-blue-800"
              >
                ✉ Linked mailbox: {LINKED_EMAIL}
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500">{rows.length} invoice(s) from vendor emails</p>
        </div>
        <div className="flex gap-3">
          <Button variant="secondary" loading={refetching} disabled={!!batch} onClick={refetch} className = "cursor-pointer">
            Refetch emails
          </Button>
          <Button loading={!!batch} disabled={!rows.length} onClick={processAll} className = "cursor-pointer">
            ⚡ Process all valid invoices
          </Button>
        </div>
      </div>

      {batch && (
        <div className="mb-4 rounded-lg bg-blue-50 p-4">
          <div className="mb-2 flex items-center justify-between text-sm text-blue-900">
            <span>
              Processing {Math.min(batch.done + 1, batch.total)} of {batch.total}: extract → analyse → approve if Level 1
            </span>
            <Button variant="secondary" className="px-3! py-1!" onClick={() => (stopRef.current = true)}>
              Stop
            </Button>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-blue-100">
            <div className="h-full bg-blue-700 transition-all" style={{ width: `${pct}%` }} />
          </div>
        </div>
      )}

      {summary && !batch && (
        <Alert kind={summary.failed ? "warn" : "info"}>
          {summary.stopped ? `Stopped after ${summary.processed}. ` : ""}
          <b>{summary.approved}</b> approved and moved to Verified Invoices · <b>{summary.review}</b> need manual review
          {summary.failed > 0 && (
            <>
              {" "}
              · <b>{summary.failed}</b> failed
            </>
          )}
          . Use <b>Validate</b> on the remaining invoices.
        </Alert>
      )}

      {rows.length ? (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <Th>Vendor / sender</Th>
                <Th>Subject</Th>
                <Th>Received</Th>
                <Th>File</Th>
                <Th>Status</Th>
                {showResult && <Th>Result</Th>}
                <Th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const res = live[r.id];
                return (
                  <tr key={r.id}>
                    <Td>
                      {r.sender_name}
                      <span className="block text-xs text-slate-500">{r.sender_email}</span>
                    </Td>
                    <Td>{r.subject}</Td>
                    <Td>{new Date(r.received_at).toLocaleString()}</Td>
                    <Td>{r.filename}</Td>
                    <Td>
                      {batch?.currentId === r.id ? (
                        <span className="inline-flex items-center text-sm text-blue-700">
                          <Spinner className="mr-2" />
                          Processing…
                        </span>
                      ) : (
                        <span className="flex flex-wrap gap-1">
                          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-600">{r.status}</span>
                          {r.level && (
                            <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${LEVEL_STYLES[r.level]}`}>
                              Level {r.level}
                            </span>
                          )}
                        </span>
                      )}
                    </Td>
                    {showResult && (
                      <Td className={`max-w-xs text-xs ${res ? RESULT_STYLES[res.outcome] : ""}`}>
                        {res ? res.message : ""}
                      </Td>
                    )}
                    <Td>
                      <Link
                        to={`/pending/${r.id}`}
                        className="inline-block rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
                      >
                        Validate
                      </Link>
                    </Td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-slate-500">Nothing pending. Click “Refetch emails” to check the mailbox.</p>
      )}
    </Card>
  );
}