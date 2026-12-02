import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Alert, Button, Card, Field, Loading, inputClass, useAction } from "../components/ui.jsx";
import { val } from "../utils.js";

const FIELDS = [
  ["invoice_number", "Invoice number", "text"],
  ["vendor_name", "Vendor name", "text"],
  ["invoice_date", "Invoice date", "date"],
  ["product", "Product / description", "text"],
  ["total_amount", "Total amount (incl. tax)", "number"],
  ["tax", "Tax amount", "number"],
];

const toForm = (d) => Object.fromEntries(FIELDS.map(([k]) => [k, d?.[k] ?? ""]));

export default function InvoiceExtract() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [inv, setInv] = useState(null);
  const [form, setForm] = useState({});
  const [message, setMessage] = useState("Opening invoice…");
  const [error, setError] = useState(null);
  const [analysing, runAnalyse] = useAction();
  const [reextracting, runReextract] = useAction();
  const started = useRef(null); // guards against duplicate (paid) LLM calls

  useEffect(() => {
    if (started.current === id) return;
    started.current = id;
    (async () => {
      try {
        let data = await api(`/invoices/${id}`);
        if (!data.extracted) {
          setMessage("Extracting invoice data with AI — this can take 10–30 seconds…");
          data = await api(`/invoices/${id}/extract`, { method: "POST" });
        }
        setInv(data);
        setForm(toForm(data.extracted));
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

  const d = inv.extracted;
  const missing = d.missing_fields || [];
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const analyse = () =>
    runAnalyse(async () => {
      const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === "" ? null : v]));
      await api(`/invoices/${id}/extracted`, { method: "PUT", body });
      await api(`/invoices/${id}/analyze`, { method: "POST" });
      navigate(`/pending/${id}/match`);
    });

  const reextract = () => {
    if (!confirm("Discard current values and re-run AI extraction?")) return;
    runReextract(async () => {
      const data = await api(`/invoices/${id}/extract`, { method: "POST" });
      setInv(data);
      setForm(toForm(data.extracted));
    });
  };

  return (
    <>
      <div className="mb-3 flex items-center justify-between">
        <Link to="/pending" className="text-blue-700 hover:underline">← Back</Link>
        <span className="text-sm text-slate-500">
          {inv.sender_name} · {inv.subject}
        </span>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h3 className="mb-3 font-semibold">Invoice ({inv.filename})</h3>
          {inv.image_urls.map((u, i) => (
            <img key={i} src={u} alt={`invoice page ${i + 1}`} className="mb-3 w-full rounded-md border border-slate-200" />
          ))}
          <a href={inv.pdf_url} target="_blank" rel="noopener noreferrer" className="text-blue-700 hover:underline">
            Open original PDF
          </a>
        </Card>

        <Card>
          <h3 className="mb-2 font-semibold">Extracted data — review and correct</h3>
          {missing.length > 0 && (
            <Alert kind="bad">
              Could not find: <b>{missing.join(", ")}</b>. Please fill in from the invoice.
            </Alert>
          )}
          {d.notes && <Alert kind="info">{d.notes}</Alert>}
          {FIELDS.map(([k, label, type]) => (
            <Field key={k} label={label} htmlFor={`f_${k}`}>
              <input
                id={`f_${k}`}
                type={type}
                step={type === "number" ? "0.01" : undefined}
                value={form[k] ?? ""}
                onChange={set(k)}
                className={`${inputClass} ${missing.includes(k) && !form[k] ? "border-red-500! bg-red-50" : ""}`}
              />
            </Field>
          ))}
          <p className="mt-3 text-sm text-slate-500">
            PO reference on invoice: {val(d.po_reference)} · Currency: {val(d.currency)}
          </p>
          <div className="mt-5 flex gap-3">
            <Button loading={analysing} onClick={analyse} className="cursor-pointer">
              Analyse →
            </Button>
            <Button variant="secondary" loading={reextracting} onClick={reextract} className="cursor-pointer">
              Re-extract
            </Button>
          </div>
        </Card>
      </div>
    </>
  );
}
