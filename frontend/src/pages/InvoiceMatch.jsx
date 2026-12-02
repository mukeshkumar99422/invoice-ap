import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { Alert, Button, Card, Loading, Td, Th, useAction } from "../components/ui.jsx";
import { LEVEL_STYLES, fmt, val } from "../utils.js";

const CELL = { match: "bg-green-50", minor: "bg-amber-50", major: "bg-red-50" };

export default function InvoiceMatch() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [inv, setInv] = useState(null);
  const [message, setMessage] = useState("Loading…");
  const [error, setError] = useState(null);
  const [approving, runApprove] = useAction();
  const started = useRef(null);

  useEffect(() => {
    if (started.current === id) return;
    started.current = id;
    (async () => {
      try {
        let data = await api(`/invoices/${id}`);
        if (!data.match_result) {
          setMessage("Matching against purchase records…");
          data = await api(`/invoices/${id}/analyze`, { method: "POST" });
        }
        setInv(data);
      } catch (e) {
        setError(e.message);
      }
    })();
  }, [id]);

  if (error)
    return (
      <Card>
        <Alert kind="bad">{error}</Alert>
        <Link to="/pending" className="text-blue-700 hover:underline">← Back</Link>
      </Card>
    );
  if (!inv) return <Loading message={message} />;

  const r = inv.match_result;
  const own = r.own_record;
  const ven = r.vendor_record;
  const c = r.checks || {};
  const cellCls = (f) => (c[f] ? CELL[c[f].status] || "" : "");
  const note = (f) =>
    c[f] && c[f].status !== "match" && c[f].status !== "skip" ? (
      <span className="mt-0.5 block text-xs text-slate-500">{c[f].detail}</span>
    ) : null;
  const row = (label, f, a, b, money) => (
    <tr>
      <Td className="w-40 font-semibold text-slate-500">{label}</Td>
      <Td className={cellCls(f)}>{money ? fmt(a) : val(a)}</Td>
      <Td className={cellCls(f)}>
        {money ? fmt(b) : val(b)}
        {note(f)}
      </Td>
    </tr>
  );

  const approve = () => {
    if (r.level === 3 && !confirm("This invoice has significant differences. Approve anyway?")) return;
    runApprove(async () => {
      await api(`/invoices/${id}/approve`, { method: "POST" });
      toast("Invoice approved and saved");
      navigate("/verified");
    });
  };

  return (
    <>
      <div className="mb-3 flex items-center justify-between">
        <Link to={`/pending/${id}`} className="text-blue-700 hover:underline">← Back to extracted data</Link>
        <span className="text-sm text-slate-500">
          {inv.sender_name} · {inv.subject}
        </span>
      </div>
      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Matching summary</h2>
          <span className={`rounded-full px-3 py-0.5 text-sm font-bold ${LEVEL_STYLES[r.level]}`}>
            Level {r.level}: {r.level_label}
          </span>
        </div>
        {r.duplicate && (
          <Alert kind="bad">⚠ Possible duplicate: this invoice number from this vendor was already approved.</Alert>
        )}
        <div className="overflow-x-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <Th />
                <Th>Our record (purchase order)</Th>
                <Th>Vendor invoice</Th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <Td className="w-40 font-semibold text-slate-500">Order ID / Invoice no.</Td>
                <Td>{own ? val(own.order_id) : <i>No matching order</i>}</Td>
                <Td>{val(ven.invoice_number)}</Td>
              </tr>
              {row("Vendor", "vendor_name", own?.vendor_name, ven.vendor_name)}
              {row("Date", "date", own?.date, ven.date)}
              {row("Product", "product", own?.product, ven.product)}
              {row("Total amount", "total_amount", own?.total_amount, ven.total_amount, true)}
              {row("Tax", "tax", own?.tax, ven.tax, true)}
            </tbody>
          </table>
        </div>
        {own && own.already_invoiced > 0 && (
          <p className="mt-2 text-sm text-slate-500">Already invoiced against this order: {fmt(own.already_invoiced)}</p>
        )}
        {r.issues.length > 0 && (
          <>
            <h3 className="mt-4 font-semibold">Issues found</h3>
            <ul className="ml-5 mt-1 list-disc text-sm">
              {r.issues.map((i, k) => (
                <li key={k}>{i}</li>
              ))}
            </ul>
          </>
        )}
        <h3 className="mt-4 font-semibold">Why</h3>
        <p className="text-sm">
          {r.reasoning}{" "}
          <span className="text-slate-500">
            (AI confidence {Math.round((r.confidence || 0) * 100)}% · {r.candidates_considered} recent order(s) compared)
          </span>
        </p>
        <div className="mt-5 flex items-center gap-3">
          <Button loading={approving} disabled={!r.order_id} title={r.order_id ? "" : "No matching order to attach"} onClick={approve}>
            ✓ Approve
          </Button>
          {r.level > 1 && (
            <Link
              to={`/pending/${id}/write`}
              className="rounded-lg border border-blue-700 bg-white px-4 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50"
            >
              ✉ Write to vendor
            </Link>
          )}
        </div>
      </Card>
    </>
  );
}
