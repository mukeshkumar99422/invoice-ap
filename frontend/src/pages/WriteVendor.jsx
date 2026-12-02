import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { Alert, Button, Card, Field, Loading, inputClass, useAction } from "../components/ui.jsx";

export default function WriteVendor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState(null);
  const [sending, runSend] = useAction();
  const started = useRef(null);

  useEffect(() => {
    if (started.current === id) return;
    started.current = id;
    api(`/invoices/${id}/draft`, { method: "POST" }).then(setDraft).catch((e) => setError(e.message));
  }, [id]);

  if (error)
    return (
      <Card>
        <Alert kind="bad">{error}</Alert>
        <Link to="/pending" className="text-blue-700 hover:underline">← Back</Link>
      </Card>
    );
  if (!draft) return <Loading message="Drafting email to vendor…" />;

  const set = (k) => (e) => setDraft({ ...draft, [k]: e.target.value });

  const send = () => {
    if (!confirm("Send this email to the vendor?")) return;
    runSend(async () => {
      await api(`/invoices/${id}/send-vendor`, { method: "POST", body: draft });
      toast("Email sent. Invoice removed from the pending list.");
      navigate("/pending");
    });
  };

  return (
    <>
      <div className="mb-3">
        <Link to={`/pending/${id}/match`} className="text-blue-700 hover:underline">← Back to summary</Link>
      </div>
      <Card>
        <h2 className="text-lg font-semibold">Write to vendor</h2>
        <p className="text-sm text-slate-500">AI-generated draft — edit freely before sending.</p>
        <Field label="To" htmlFor="to">
          <input id="to" className={inputClass} value={draft.to ?? ""} onChange={set("to")} />
        </Field>
        <Field label="Subject" htmlFor="subject">
          <input id="subject" className={inputClass} value={draft.subject} onChange={set("subject")} />
        </Field>
        <Field label="Message" htmlFor="body">
          <textarea id="body" rows={14} className={`${inputClass} leading-relaxed`} value={draft.body} onChange={set("body")} />
        </Field>
        <div className="mt-4">
          <Button loading={sending} onClick={send} className="cursor-pointer">Send email</Button>
        </div>
      </Card>
    </>
  );
}
