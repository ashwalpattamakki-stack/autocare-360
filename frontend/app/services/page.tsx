"use client";

import { Records, useCar } from "../../components/records";
import { Shell } from "../../components/shell";
import { Badge, type Field } from "../../components/ui";
import { day, euro, km, today, useApi, type Row } from "../../lib/api";

const ON: Field = { name: "on", label: "Date", type: "date", max: today() };
const KM: Field = { name: "km", label: "Mileage (km)", type: "number", min: 0 };
const COST: Field = { name: "cost", label: "Cost (€)", type: "number", min: 0, step: "0.01" };

const SERVICE: Field[] = [
  ON, KM, { name: "type", label: "Type of service", initial: "Full service" }, COST,
  { name: "garage", label: "Garage", optional: true },
  { name: "checklist", label: "Work done", type: "checks", options: ["Oil", "Filters", "Brakes", "Tyres", "Battery", "Lights"] },
  { name: "notes", label: "Notes", type: "textarea", optional: true },
];
const FUEL: Field[] = [
  ON, KM, { name: "litres", label: "Litres", type: "number", min: 0.01, step: "0.01", help: "Fill the tank fully each time for a correct km per litre" }, COST,
];

export default function Page() {
  return <Shell role="owner" title="Services and fuel"><Logs /></Shell>;
}

function Logs() {
  const { car, picker } = useCar();
  return <>{picker}{car && <CarLogs key={car.id} base={`/vehicles/${car.id}`} electric={car.fuel === "electric"} />}</>;
}

function CarLogs({ base, electric }: { base: string; electric: boolean }) {
  const summary = useApi(base);
  const services = useApi<Row[]>(`${base}/services`);
  const mileage = useApi<Row[]>(`${base}/mileage`);
  const fuel = useApi<Row[]>(`${base}/fuel`);
  const after = (list: { reload: () => void }) => () => { list.reload(); summary.reload(); };
  const next = summary.data?.next_service;
  const economy = summary.data?.economy;
  return (
    <>
      {summary.data && (
        <dl className="mt-6 grid gap-6 rounded-lg bg-mist p-5 sm:grid-cols-3">
          <div>
            <dt className="text-quiet">Next service</dt>
            <dd className="text-lg font-bold">{next ? `${day(next.date)} or ${km(next.km)}` : "Record a service first"}</dd>
            {next?.overdue && <dd><Badge tone="stop">Overdue</Badge></dd>}
            {next && !next.overdue && next.reason === "mileage" && <dd className="text-sm text-quiet">Date predicted from your driving</dd>}
          </div>
          <div>
            <dt className="text-quiet">Fuel economy</dt>
            <dd className="text-lg font-bold">
              {!economy ? "Not used for electric cars" : economy.km_per_litre ? `${economy.km_per_litre} km per litre` : "Needs two fill-ups"}
            </dd>
            {economy?.km_per_litre && <dd className="text-sm text-quiet">About {economy.co2_kg} kg of CO₂ so far</dd>}
          </div>
          <div>
            <dt className="text-quiet">Running cost</dt>
            <dd className="text-lg font-bold">{summary.data.cost_per_km === null ? "Needs two mileage readings" : `${euro(summary.data.cost_per_km)} per km`}</dd>
          </div>
        </dl>
      )}
      <Records title="Services" noun="service" path={`${base}/services`} items={services.data} error={services.error}
        fields={SERVICE} empty="Record the last service to see when the next one is due." changed={after(services)}
        line={(s) => ({
          title: s.type, value: euro(s.cost),
          detail: [`${day(s.on)} at ${km(s.km)}`, s.garage, s.checklist.join(", "), s.notes].filter(Boolean).join(". "),
        })} />
      {!electric && (
        <Records title="Fuel" noun="fill-up" path={`${base}/fuel`} items={fuel.data} error={fuel.error} fields={FUEL}
          empty="Add two full fill-ups to see your fuel economy." changed={after(fuel)}
          line={(f) => ({ title: `${f.litres} litres`, detail: `${day(f.on)} at ${km(f.km)}`, value: euro(f.cost) })} />
      )}
      <Records title="Mileage readings" noun="reading" path={`${base}/mileage`} items={mileage.data} error={mileage.error}
        fields={[ON, KM]} empty="Extra readings make the next service date more accurate." changed={after(mileage)}
        line={(m) => ({ title: km(m.km), detail: day(m.on) })} />
    </>
  );
}
