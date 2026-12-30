"use client";

import { useState } from "react";
import { LineItem } from "../../components/records";
import { Shell } from "../../components/shell";
import { ActionButton, Badge, Dialog, Empty, ErrorText, FileButton, Form, Section, type Field } from "../../components/ui";
import { api, upload, useApi, type Row } from "../../lib/api";

const GARAGE: Field[] = [
  { name: "name", label: "Name" }, { name: "address", label: "Address", optional: true },
  { name: "services", label: "Services offered", type: "textarea", optional: true },
];
const RECALL: Field[] = [
  { name: "make", label: "Make" }, { name: "model", label: "Model" },
  { name: "year_from", label: "First year", type: "number", min: 1900, max: 2100 },
  { name: "year_to", label: "Last year", type: "number", min: 1900, max: 2100 },
  { name: "issue", label: "What is the problem?", type: "textarea" },
];

export default function Page() {
  return <Shell role="admin" title="Admin"><Admin /></Shell>;
}

function Admin() {
  const { data, error, reload } = useApi("/admin/overview");
  const [garage, setGarage] = useState<Row | null>(null);
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState("");
  if (!data) return <ErrorText>{error}</ErrorText>;
  function published(result: Row) {
    setMessage(`Recalls added: ${result.added}. Owners notified: ${result.notified}.`);
    reload();
  }
  return (
    <>
      <p className="mt-3 text-lg">Accounts: {data.users}. Cars: {data.vehicles}. Bookings: {data.bookings}.</p>
      <Section title="Garages">
        {!data.garages.length && <Empty>No garages have signed up yet.</Empty>}
        <ul>
          {data.garages.map((g: Row) => (
            <LineItem key={g.id} title={g.name} detail={[g.address, g.services].filter(Boolean).join(". ")}
              value={g.approved ? <Badge tone="go">Approved</Badge> : <Badge tone="warn">Waiting</Badge>}
              actions={<>
                <ActionButton style={g.approved ? "btn-plain" : "btn"}
                  run={async () => { await api(`/admin/garages/${g.id}/approval`, "PUT", { approved: !g.approved }); reload(); }}>
                  {g.approved ? "Remove approval" : "Approve"}
                </ActionButton>
                <button type="button" className="btn-link" onClick={() => setGarage(g)}>Edit</button>
                <ActionButton style="btn-link" confirm={`Delete ${g.name}? This can't be undone.`}
                  run={async () => { await api(`/admin/garages/${g.id}`, "DELETE"); reload(); }}>Delete</ActionButton>
              </>} />
          ))}
        </ul>
      </Section>
      <Section title="Safety recalls" action={
        <div className="flex flex-wrap items-center gap-3">
          <FileButton label="Upload CSV" accept=".csv" send={async (f) => published(await upload("/admin/recalls/upload", f))} />
          <button type="button" className="btn" onClick={() => setAdding(true)}>Add recall</button>
        </div>
      }>
        <p className="mb-3 text-quiet">CSV columns: make, model, year_from, year_to, issue. Owners of matching cars are told straight away.</p>
        <p role="status" className="font-semibold text-go">{message}</p>
        {!data.recalls.length && <Empty>No recalls published.</Empty>}
        <ul>
          {data.recalls.map((r: Row) => (
            <LineItem key={r.id} title={`${r.make} ${r.model}, ${r.year_from} to ${r.year_to}`} detail={r.issue}
              actions={<ActionButton style="btn-link" confirm="Delete this recall?"
                run={async () => { await api(`/admin/recalls/${r.id}`, "DELETE"); reload(); }}>Delete</ActionButton>} />
          ))}
        </ul>
      </Section>
      {garage && (
        <Dialog title="Edit garage" onClose={() => setGarage(null)}>
          <Form submit="Save changes" values={garage} fields={GARAGE}
            save={async (v) => { await api(`/admin/garages/${garage.id}`, "PUT", v); setGarage(null); reload(); }} />
        </Dialog>
      )}
      {adding && (
        <Dialog title="Add recall" onClose={() => setAdding(false)}>
          <Form submit="Add recall" fields={RECALL}
            save={async (v) => { const result = await api("/admin/recalls", "POST", v); setAdding(false); published(result); }} />
        </Dialog>
      )}
    </>
  );
}
