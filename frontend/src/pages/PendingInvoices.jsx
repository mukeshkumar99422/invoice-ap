import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { Alert, Button, Card, Loading, Td, Th, useAction } from "../components/ui.jsx";

export default function PendingInvoices() {
  const toast = useToast();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState(null);
  const [refetching, run] = useAction();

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

  if (error) return <Alert kind="bad">{error}</Alert>;
  if (!rows) return <Loading message="Loading pending invoices…" />;

  return (
    <Card>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold">Pending verification</h2>
          <p className="text-sm text-slate-500">{rows.length} invoice(s) from vendor emails</p>
        </div>
        <Button loading={refetching} onClick={refetch} className="cursor-pointer">
          Refetch emails
        </Button>
      </div>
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
                <Th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <Td>
                    {r.sender_name}
                    <span className="block text-xs text-slate-500">{r.sender_email}</span>
                  </Td>
                  <Td>{r.subject}</Td>
                  <Td>{new Date(r.received_at).toLocaleString()}</Td>
                  <Td>{r.filename}</Td>
                  <Td>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-600">{r.status}</span>
                  </Td>
                  <Td>
                    <Link
                      to={`/pending/${r.id}`}
                      className="inline-block rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
                    >
                      Validate
                    </Link>
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-slate-500">Nothing pending. Click “Refetch emails” to check the mailbox.</p>
      )}
    </Card>
  );
}
