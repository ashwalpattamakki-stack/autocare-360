"use client";

import { useEffect } from "react";
import { Records, useCar } from "../../components/records";
import { Shell } from "../../components/shell";
import { ActionButton, Badge, FileButton, type Field } from "../../components/ui";
import { day, download, euro, upload, useApi, type Row } from "../../lib/api";

const EXPENSE: Field[] = [
  { name: "on", label: "Date", type: "date" },
  { name: "category", label: "Category", type: "select", options: ["Insurance", "Tax", "Repairs", "Tyres", "Parking", "Tolls", "Other"] },
  { name: "amount", label: "Amount (€)", type: "number", min: 0, step: "0.01" },
  { name: "notes", label: "Notes", type: "textarea", optional: true },
];

export default function Page() {
  return <Shell role="owner" title="Expenses"><Expenses /></Shell>;
}

function Expenses() {
  const { car, picker } = useCar();
  return <>{picker}{car && <CarExpenses key={car.id} base={`/vehicles/${car.id}`} />}</>;
}

function CarExpenses({ base }: { base: string }) {
  const path = `${base}/expenses`;
  const { data, error, reload } = useApi<Row[]>(path);
  // Receipts are read in the background, so check again until they are done.
  useEffect(() => {
    if (!data?.some((e) => e.status === "processing")) return;
    const timer = setTimeout(reload, 2000);
    return () => clearTimeout(timer);
  }, [data, reload]);
  return (
    <>
      <p className="mt-5 max-w-prose">Fuel and service costs are already counted from their own page, so don't add them again here.</p>
      <Records title="Expenses" noun="expense" path={path} items={data} error={error} fields={EXPENSE} changed={reload}
        empty="Add an expense, or scan a receipt and let the app read the total."
        extra={<FileButton label="Scan a receipt" send={async (f) => { await upload(`${base}/receipts`, f); reload(); }} />}
        line={(e) => ({
          title: e.category,
          detail: [day(e.on), e.notes].filter(Boolean).join(". "),
          value: e.status === "processing" ? <Badge>Reading receipt…</Badge>
            : e.status === "failed" ? <Badge tone="warn">Couldn't read it. Edit to add the amount.</Badge>
            : <>{e.status === "check" && <Badge tone="warn">Check and save</Badge>} {euro(e.amount)}</>,
          actions: e.file_key && <ActionButton style="btn-link" run={() => download(`${path}/${e.id}/file`, "receipt")}>Receipt</ActionButton>,
        })} />
    </>
  );
}
