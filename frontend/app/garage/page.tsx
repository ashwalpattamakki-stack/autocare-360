"use client";

import { useState, type FormEvent } from "react";
import { LineItem } from "../../components/records";
import { Shell } from "../../components/shell";
import { ActionButton, Badge, BOOKING_TONE, Dialog, Empty, ErrorText, Form, Section, type Tone } from "../../components/ui";
import { api, day, download, euro, useApi, type Row } from "../../lib/api";

const NEXT: Record<string, [status: string, label: string]> = {
  Booked: ["In Progress", "Start work"],
  "In Progress": ["Ready", "Mark as ready"],
  Ready: ["Collected", "Mark as collected"],
};
const JOB_TONE: Record<string, Tone> = { "In Progress": "warn", Ready: "go", Collected: "go" };

export default function Page() {
  return <Shell role="garage" title="Workshop"><Workshop /></Shell>;
}

function Workshop() {
  const garage = useApi("/garage");
  const bookings = useApi<Row[]>("/bookings");
  const jobs = useApi<Row[]>("/jobs");
  const [dialog, setDialog] = useState<{ kind: "profile" | "propose" | "job"; item: Row } | null>(null);
  const close = () => setDialog(null);
  const refresh = () => { bookings.reload(); jobs.reload(); };
  const act = (b: Row, action: string) => async () => { await api(`/bookings/${b.id}/action`, "POST", { action }); refresh(); };
  const waiting = bookings.data?.filter((b) => ["Requested", "Proposed"].includes(b.status));
  const item = dialog?.item;

  if (garage.error) return <ErrorText>{garage.error}</ErrorText>;
  return (
    <>
      {garage.data && (
        <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-lg bg-mist p-5">
          <div>
            <h2>{garage.data.name}</h2>
            <p className="text-quiet">{[garage.data.address, garage.data.services].filter(Boolean).join(". ") || "Add your address and services so owners can find you."}</p>
            {!garage.data.approved && <Badge tone="warn">Waiting for approval. Owners can't see you yet.</Badge>}
          </div>
          <button type="button" className="btn-plain" onClick={() => setDialog({ kind: "profile", item: garage.data! })}>Edit details</button>
        </div>
      )}

      <Section title="Booking requests">
        <ErrorText>{bookings.error}</ErrorText>
        {waiting?.length === 0 && <Empty>No requests waiting.</Empty>}
        <ul>
          {waiting?.map((b) => (
            <LineItem key={b.id} title={`${b.type}, ${b.vehicle_label}`}
              detail={`${b.owner_name}, ${day(b.on)} at ${b.time}. ${b.notes}`}
              value={b.status === "Proposed" && <Badge tone={BOOKING_TONE.Proposed}>Waiting for owner</Badge>}
              actions={b.status === "Requested" && <>
                <ActionButton style="btn" run={act(b, "accept")}>Accept</ActionButton>
                <button type="button" className="btn-plain" onClick={() => setDialog({ kind: "propose", item: b })}>Offer another time</button>
                <ActionButton style="btn-link" confirm="Reject this booking?" run={act(b, "reject")}>Reject</ActionButton>
              </>} />
          ))}
        </ul>
      </Section>

      <Section title="Job cards">
        <ErrorText>{jobs.error}</ErrorText>
        {jobs.data?.length === 0 && <Empty>Accept a booking to open its job card.</Empty>}
        <ul>
          {jobs.data?.map((j) => (
            <LineItem key={j.id} title={`${j.type}, ${j.vehicle_label}`}
              detail={`${j.owner_name}, ${day(j.on)}. ${j.work}`}
              value={<Badge tone={JOB_TONE[j.status]}>{j.status}</Badge>}
              actions={<>
                {!j.invoice && <button type="button" className="btn-plain" onClick={() => setDialog({ kind: "job", item: j })}>Edit job card</button>}
                {j.status === "Ready" && !j.invoice && (
                  <ActionButton style="btn" confirm="Issue the invoice? The job card can't be changed afterwards."
                    run={async () => { await api(`/jobs/${j.id}/invoice`, "POST"); refresh(); }}>Issue invoice</ActionButton>
                )}
                {j.invoice && <>
                  <ActionButton style="btn-link" run={() => download(`/jobs/${j.id}/invoice`, j.invoice.number)}>Invoice {euro(j.invoice.total)}</ActionButton>
                  <ActionButton run={async () => { await api(`/jobs/${j.id}/paid`, "PUT", { paid: !j.invoice.paid }); refresh(); }}>
                    {j.invoice.paid ? "Paid. Mark as unpaid" : "Unpaid. Mark as paid"}
                  </ActionButton>
                </>}
                {NEXT[j.status] && (j.status !== "Ready" || j.invoice) && (
                  <ActionButton style="btn" run={async () => { await api(`/jobs/${j.id}/status`, "POST", { status: NEXT[j.status][0] }); refresh(); }}>
                    {NEXT[j.status][1]}
                  </ActionButton>
                )}
              </>} />
          ))}
        </ul>
      </Section>

      {dialog?.kind === "profile" && (
        <Dialog title="Garage details" onClose={close}>
          <Form submit="Save changes" values={item} fields={GARAGE_FIELDS}
            save={async (v) => { await api("/garage", "PUT", v); close(); garage.reload(); }} />
        </Dialog>
      )}
      {dialog?.kind === "propose" && (
        <Dialog title="Offer another time" onClose={close}>
          <Form submit="Send to owner" values={item}
            fields={[{ name: "on", label: "Date", type: "date" }, { name: "time", label: "Time", type: "time" }]}
            save={async (v) => { await api(`/bookings/${item!.id}/action`, "POST", { action: "propose", ...v }); close(); refresh(); }} />
        </Dialog>
      )}
      {dialog?.kind === "job" && (
        <Dialog title={`Job card, ${item!.vehicle_label}`} onClose={close}>
          <JobForm job={item!} saved={() => { close(); refresh(); }} />
        </Dialog>
      )}
    </>
  );
}

const GARAGE_FIELDS = [
  { name: "name", label: "Name" }, { name: "address", label: "Address", optional: true },
  { name: "services", label: "Services offered", type: "textarea" as const, optional: true },
];

type JobLine = { key: number; description: string; quantity: string; unit_price: string; vat_rate: string };
const LINE_FIELDS = [["quantity", "Quantity"], ["unit_price", "Price each (€)"], ["vat_rate", "VAT %"]] as const;

function JobForm({ job, saved }: { job: Row; saved: () => void }) {
  const [km, setKm] = useState(String(job.km ?? ""));
  const [work, setWork] = useState<string>(job.work);
  const [lines, setLines] = useState<JobLine[]>(job.lines.map((l: Row, key: number) => ({ ...l, key })));
  const [error, setError] = useState("");
  const change = (key: number, field: string, value: string) =>
    setLines(lines.map((l) => (l.key === key ? { ...l, [field]: value } : l)));
  async function save(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api(`/jobs/${job.id}`, "PUT", {
        km: km === "" ? null : Number(km), work,
        lines: lines.map((l) => ({
          description: l.description, quantity: Number(l.quantity),
          unit_price: Number(l.unit_price), vat_rate: Number(l.vat_rate),
        })),
      });
      saved();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <form onSubmit={save} className="grid gap-4">
      <label><span className="mb-1 block font-semibold">Mileage (km)</span>
        <input className="field" type="number" min={0} value={km} onChange={(e) => setKm(e.target.value)} /></label>
      <label><span className="mb-1 block font-semibold">Work done</span>
        <textarea className="field py-2" rows={3} value={work} onChange={(e) => setWork(e.target.value)} /></label>
      <h3>Parts and labour</h3>
      {lines.map((l) => (
        <fieldset key={l.key} className="grid grid-cols-3 gap-3 border-t border-line pt-3">
          <label className="col-span-3"><span className="mb-1 block text-sm font-semibold">Description</span>
            <input className="field" required value={l.description} onChange={(e) => change(l.key, "description", e.target.value)} /></label>
          {LINE_FIELDS.map(([name, label]) => (
            <label key={name}><span className="mb-1 block text-sm font-semibold">{label}</span>
              <input className="field" required type="number" step="0.01" min={name === "quantity" ? 0.01 : 0} max={name === "vat_rate" ? 100 : undefined}
                value={l[name]} onChange={(e) => change(l.key, name, e.target.value)} /></label>
          ))}
          <button type="button" className="btn-link justify-self-start" onClick={() => setLines(lines.filter((x) => x.key !== l.key))}>Remove</button>
        </fieldset>
      ))}
      <button type="button" className="btn-plain justify-self-start"
        onClick={() => setLines([...lines, { key: Date.now(), description: "", quantity: "1", unit_price: "", vat_rate: "" }])}>
        Add a line
      </button>
      <ErrorText>{error}</ErrorText>
      <button className="btn justify-self-start">Save job card</button>
    </form>
  );
}
