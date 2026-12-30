"use client";

import { Records } from "../../components/records";
import { Shell } from "../../components/shell";
import { ActionButton, Badge, FileButton, Plate, type Field } from "../../components/ui";
import { day, download, today, upload, useApi, type Row } from "../../lib/api";

const CAR: Field[] = [
  { name: "reg", label: "Registration" },
  { name: "make", label: "Make" },
  { name: "model", label: "Model" },
  { name: "year", label: "Year", type: "number", min: 1900, max: 2100 },
  { name: "fuel", label: "Fuel", type: "select", options: [["petrol", "Petrol"], ["diesel", "Diesel"], ["hybrid", "Hybrid"], ["electric", "Electric"]] },
  { name: "vin", label: "VIN", optional: true, help: "17 characters, on the logbook" },
  { name: "service_km", label: "Service every (km)", type: "number", min: 1000, max: 100000, initial: 15000 },
  { name: "service_months", label: "Or every (months)", type: "number", min: 1, max: 60, initial: 12 },
];
const DOCUMENT: Field[] = [
  { name: "name", label: "Document", help: "For example NCT, insurance or motor tax" },
  { name: "expires", label: "Expiry date", type: "date" },
];

export default function Page() {
  return <Shell role="owner" title="Cars and documents"><Cars /></Shell>;
}

function Cars() {
  const cars = useApi<Row[]>("/vehicles");
  return (
    <>
      <Records title="Your cars" noun="car" path="/vehicles" items={cars.data} error={cars.error} fields={CAR}
        empty="Add your first car to start tracking it." changed={cars.reload}
        line={(c) => ({
          title: <Plate reg={c.reg} />, detail: `${c.make} ${c.model}, ${c.year}, ${c.fuel}`,
          actions: <ActionButton style="btn-link" run={() => download(`/vehicles/${c.id}/report`, `${c.reg}-history`)}>Service history PDF</ActionButton>,
        })} />
      {cars.data?.map((c) => <Documents key={c.id} car={c} />)}
    </>
  );
}

function Documents({ car }: { car: Row }) {
  const path = `/vehicles/${car.id}/documents`;
  const { data, error, reload } = useApi<Row[]>(path);
  return (
    <Records title={`Documents for ${car.reg}`} noun="document" path={path} items={data} error={error} fields={DOCUMENT}
      empty="Add the NCT, insurance or motor tax to get a reminder before it expires." changed={reload}
      line={(d) => ({
        title: d.name,
        detail: `Expires ${day(d.expires)}`,
        value: d.expires < today() && <Badge tone="stop">Expired</Badge>,
        actions: <>
          {d.file_key && <ActionButton style="btn-link" run={() => download(`${path}/${d.id}/file`, `${car.reg}-${d.name}`)}>Download</ActionButton>}
          <FileButton label={d.file_key ? "Replace file" : "Add file"} send={async (f) => { await upload(`${path}/${d.id}/file`, f); reload(); }} />
        </>,
      })} />
  );
}
