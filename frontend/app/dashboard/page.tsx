"use client";

import Link from "next/link";
import { CategorySpend, MonthlySpend } from "../../components/charts";
import { Shell } from "../../components/shell";
import { ActionButton, Badge, Empty, ErrorText, Plate, Section } from "../../components/ui";
import { api, day, euro, km, useApi, type Row } from "../../lib/api";

export default function Page() {
  return <Shell role="owner" title="Overview"><Overview /></Shell>;
}

function Overview() {
  const { data, error, reload } = useApi("/dashboard");
  if (!data) return <ErrorText>{error}</ErrorText>;
  if (!data.vehicles.length) {
    return <Empty>No cars yet. <Link className="btn-link" href="/vehicles/">Add your first car</Link></Empty>;
  }
  return (
    <>
      <div className="mt-6 grid gap-8">
        {data.vehicles.map((car: Row) => <Car key={car.id} car={car} changed={reload} />)}
      </div>
      <div className="grid gap-x-12 md:grid-cols-2">
        <Section title="Spending by month"><MonthlySpend data={data.by_month} /></Section>
        <Section title={`All spending: ${euro(data.total)}`}>
          {data.total ? <CategorySpend data={data.by_category} /> : <Empty>Costs you record appear here.</Empty>}
        </Section>
      </div>
    </>
  );
}

function Car({ car, changed }: { car: Row; changed: () => void }) {
  const { score, reasons } = car.health;
  const service = car.next_service;
  const clear = !car.recalls.length && !car.expired.length && !car.expiring.length && !service?.overdue;
  return (
    <article className="grid gap-5 rounded-lg bg-mist p-5 sm:grid-cols-[1fr_auto]">
      <div>
        <Plate reg={car.reg} large />
        <h2 className="mt-2">{car.make} {car.model}</h2>
        <p className="text-quiet">
          {car.km === null ? "No mileage recorded yet" : km(car.km)}
          {service && `. Next service by ${day(service.date)} or ${km(service.km)}`}
        </p>
      </div>
      <div className="sm:text-right">
        <p className="text-4xl leading-none font-extrabold">{score}<span className="text-lg font-semibold text-quiet"> / 100</span></p>
        <p className="font-semibold">Health score</p>
        <p className="text-sm text-quiet">{reasons.length ? reasons.join(", ") : "Nothing to fix"}</p>
      </div>
      <ul className="grid gap-2 sm:col-span-2">
        {car.recalls.map((r: Row) => (
          <li key={r.id} className="flex flex-wrap items-center gap-3">
            <Badge tone="stop">Safety recall</Badge><span>{r.issue}</span>
            <ActionButton style="btn-link" run={async () => { await api(`/vehicles/${car.id}/recalls/${r.id}/fixed`, "POST"); changed(); }}>
              Mark as fixed
            </ActionButton>
          </li>
        ))}
        {service?.overdue && <li><Badge tone="stop">Service overdue</Badge></li>}
        {car.expired.map((n: string, i: number) => <li key={i}><Badge tone="stop">{n} expired</Badge></li>)}
        {car.expiring.map((d: Row, i: number) => (
          <li key={i}><Badge tone="warn">{d.name} expires {d.days === 0 ? "today" : d.days === 1 ? "tomorrow" : `in ${d.days} days`}</Badge></li>
        ))}
        {clear && <li><Badge tone="go">{service ? "Nothing due" : "No alerts. Record a service to see the next one."}</Badge></li>}
      </ul>
    </article>
  );
}
