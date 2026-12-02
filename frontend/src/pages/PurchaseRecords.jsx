import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { Alert, Button, Card, Field, Loading, Td, Th, inputClass, useAction } from "../components/ui.jsx";
import { fmt } from "../utils.js";

const EMPTY = { order_id: "", order_date: "", vendor_name: "", product: "", total_amount: "", tax: "" };

export default function PurchaseRecords() {
  const toast = useToast();
  const fileRef = useRef();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [uploadErrors, setUploadErrors] = useState([]);
  const [uploading, runUpload] = useAction();
  const [saving, runSave] = useAction();

  const load = () => api("/purchases").then(setRows).catch((e) => setError(e.message));
  useEffect(() => {
    load();
  }, []);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const upload = () => {
    const f = fileRef.current.files[0];
    if (!f) return toast("Choose a file first", true);
    runUpload(async () => {
      const fd = new FormData();
      fd.append("file", f);
      const r = await api("/purchases/upload", { method: "POST", body: fd });
      toast(`${r.inserted} added, ${r.updated} updated${r.errors.length ? `, ${r.errors.length} row error(s)` : ""}`);
      setUploadErrors(r.errors);
      fileRef.current.value = "";
      await load();
    });
  };

  const add = () =>
    runSave(async () => {
      await api("/purchases", { method: "POST", body: { ...form, tax: form.tax || null } });
      toast("Record added");
      setForm(EMPTY);
      await load();
    });

  const remove = async (orderId) => {
    if (!confirm(`Delete ${orderId}?`)) return;
    try {
      await api("/purchases/" + encodeURIComponent(orderId), { method: "DELETE" });
      await load();
    } catch (e) {
      toast(e.message, true);
    }
  };

  if (error) return <Alert kind="bad">{error}</Alert>;
  if (!rows) return <Loading message="Loading purchase records…" />;

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h3 className="mb-2 font-semibold">Upload CSV / Excel</h3>
          <p className="mb-3 text-sm text-slate-500">
            Columns: order_id, vendor_name, order_date, product, total_amount, tax (optional). Existing order_ids are updated.
          </p>
          <input
            ref={fileRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            className="block w-full rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-700
                      file:mr-3 file:cursor-pointer file:rounded-md file:border file:border-slate-400
                      file:bg-slate-100 file:px-3 file:py-1 file:text-sm file:text-slate-800
                      hover:file:bg-slate-200"
          />
          <div className="mt-3">
            <Button loading={uploading} onClick={upload} className="cursor-pointer">
              Upload
            </Button>
          </div>
          {uploadErrors.length > 0 && (
            <div className="mt-3">
              <Alert kind="bad">
                {uploadErrors.map((e, i) => (
                  <div key={i}>{e}</div>
                ))}
              </Alert>
            </div>
          )}
        </Card>

        <Card>
          <h3 className="mb-1 font-semibold">Add manually</h3>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Order ID" htmlFor="order_id">
              <input id="order_id" className={inputClass} value={form.order_id} onChange={set("order_id")} />
            </Field>
            <Field label="Order date" htmlFor="order_date">
              <input id="order_date" type="date" className={inputClass} value={form.order_date} onChange={set("order_date")} />
            </Field>
          </div>
          <Field label="Vendor name" htmlFor="vendor_name">
            <input id="vendor_name" className={inputClass} value={form.vendor_name} onChange={set("vendor_name")} />
          </Field>
          <Field label="Product" htmlFor="product">
            <input id="product" className={inputClass} value={form.product} onChange={set("product")} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Total amount (incl. tax)" htmlFor="total_amount">
              <input id="total_amount" type="number" step="0.01" className={inputClass} value={form.total_amount} onChange={set("total_amount")} />
            </Field>
            <Field label="Tax" htmlFor="tax">
              <input id="tax" type="number" step="0.01" className={inputClass} value={form.tax} onChange={set("tax")} />
            </Field>
          </div>
          <div className="mt-4">
            <Button loading={saving} onClick={add} className="cursor-pointer">
              Add record
            </Button>
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-lg font-semibold">
          Records ({rows.length}
          {rows.length === 300 ? "+ latest 300" : ""})
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <Th>Order ID</Th>
                <Th>Vendor</Th>
                <Th>Date</Th>
                <Th>Product</Th>
                <Th className="text-right">Total</Th>
                <Th className="text-right">Tax</Th>
                <Th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.order_id}>
                  <Td>{r.order_id}</Td>
                  <Td>{r.vendor_name}</Td>
                  <Td>{r.order_date}</Td>
                  <Td>{r.product}</Td>
                  <Td className="text-right tabular-nums">{fmt(r.total_amount)}</Td>
                  <Td className="text-right tabular-nums">{fmt(r.tax)}</Td>
                  <Td>
                    <Button variant="danger" className="px-3! py-1! cursor-pointer" onClick={() => remove(r.order_id)}>
                      Delete
                    </Button>
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
