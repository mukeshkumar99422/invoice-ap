import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import { Alert, Card, Loading, Td, Th, inputClass } from "../components/ui.jsx";
import { LEVEL_LABELS, LEVEL_STYLES, fmt, val } from "../utils.js";

export default function VerifiedInvoices() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState(null);
  const [q, setQ] = useState("");

  useEffect(() => {
    api("/verified").then(setRows).catch((e) => setError(e.message));
  }, []);

  const filtered = useMemo(() => {
    if (!rows) return [];
    const s = q.trim().toLowerCase();
    if (!s) return rows;
    return rows.filter((r) =>
      [r.invoice_number, r.vendor_name, r.order_id, r.product, r.source_filename].some((v) =>
        String(v ?? "").toLowerCase().includes(s)
      )
    );
  }, [rows, q]);

  if (error) return <Alert kind="bad">{error}</Alert>;
  if (!rows) return <Loading message="Loading verified invoices…" />;

  const total = filtered.reduce((sum, r) => sum + (r.total_amount || 0), 0);

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Verified invoices</h2>
          <p className="text-sm text-slate-500">
            {filtered.length} invoice(s) · total {fmt(total)}
          </p>
        </div>
        <input
          className={`${inputClass} w-72!`}
          placeholder="Search invoice no., vendor, order ID, product…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      {filtered.length ? (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <Th>Invoice no.</Th>
                <Th>Order ID</Th>
                <Th>Vendor</Th>
                <Th>Invoice date</Th>
                <Th>Product</Th>
                <Th className="text-right">Total</Th>
                <Th className="text-right">Tax</Th>
                <Th>Match level</Th>
                <Th>Approved at</Th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.id}>
                  <Td>{val(r.invoice_number)}</Td>
                  <Td>{r.order_id}</Td>
                  <Td>{r.vendor_name}</Td>
                  <Td>{val(r.invoice_date)}</Td>
                  <Td>{val(r.product)}</Td>
                  <Td className="text-right tabular-nums">{fmt(r.total_amount)}</Td>
                  <Td className="text-right tabular-nums">{fmt(r.tax)}</Td>
                  <Td>
                    <span className={`whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold ${LEVEL_STYLES[r.match_level]}`}>
                      L{r.match_level} · {LEVEL_LABELS[r.match_level]}
                    </span>
                  </Td>
                  <Td className="whitespace-nowrap">{new Date(r.approved_at).toLocaleString()}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-slate-500">{rows.length ? "No invoices match your search." : "No verified invoices yet."}</p>
      )}
    </Card>
  );
}
