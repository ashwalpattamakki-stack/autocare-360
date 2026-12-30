"use client";

import { useState } from "react";
import { LineItem, useCar } from "../../components/records";
import { Shell } from "../../components/shell";
import { ActionButton, Badge, BOOKING_TONE, Dialog, Empty, ErrorText, Form, Section } from "../../components/ui";
import { api, day, download, euro, today, useApi, type Row } from "../../lib/api";

export default function Page() {
  return <Shell role="owner" title="Book a garage"><Booking /></Shell>;
}

function Booking() {
  const garages = useApi<Row[]>("/garages");
  const bookings = useApi<Row[]>("/bookings");
  const { car, cars } = useCar();
  const [garage, setGarage] = useState<Row | null>(null);
  const [reviewing, setReviewing] = useState<Row | null>(null);
  const act = (b: Row, action: string) => async () => { await api(`/bookings/${b.id}/action`, "POST", { action }); bookings.reload(); };
  const refresh = () => { bookings.reload(); garages.reload(); };

  return (
    <>
      <Section title="Garages">
        <ErrorText>{garages.error}</ErrorText>
        {garages.data?.length === 0 && <Empty>No garages have joined yet.</Empty>}
        <ul>
          {garages.data?.map((g) => (
            <LineItem key={g.id} title={g.name}
              detail={<>
                {[g.address, g.services].filter(Boolean).join(". ")}
                {g.reviews.length > 0 && (
                  <details className="mt-1">
                    <summary className="cursor-pointer font-semibold text-ink">{g.rating} out of 5, {g.reviews.length} {g.reviews.length === 1 ? "review" : "reviews"}</summary>
                    {g.reviews.map((r: Row) => <p key={r.id} className="mt-2">{r.rating}/5 from {r.author}. {r.comment}</p>)}
                  </details>
                )}
              </>}
              actions={<button type="button" className="btn" disabled={!cars?.length} onClick={() => setGarage(g)}>Request booking</button>} />
          ))}
        </ul>
        {cars?.length === 0 && <p>Add a car before booking a garage.</p>}
      </Section>

      <Section title="Your bookings">
        <ErrorText>{bookings.error}</ErrorText>
        {bookings.data?.length === 0 && <Empty>Bookings you request appear here.</Empty>}
        <ul>
          {bookings.data?.map((b) => (
            <LineItem key={b.id} title={`${b.type} at ${b.garage_name}`}
              detail={`${b.vehicle_label}, ${day(b.on)} at ${b.time}`}
              value={<Badge tone={BOOKING_TONE[b.status]}>
                {b.status === "Accepted" && b.job_status ? (b.job_status === "Ready" ? "Ready to collect" : b.job_status) : b.status === "Proposed" ? "New time offered" : b.status}
              </Badge>}
              actions={<>
                {b.invoice && <ActionButton style="btn-link" run={() => download(`/jobs/${b.id}/invoice`, b.invoice.number)}>
                  Invoice {euro(b.invoice.total)}, {b.invoice.paid ? "paid" : "unpaid"}
                </ActionButton>}
                {b.status === "Proposed" && <ActionButton style="btn" run={act(b, "accept")}>Accept new time</ActionButton>}
                {(["Requested", "Proposed"].includes(b.status) || b.job_status === "Booked") &&
                  <ActionButton style="btn-link" confirm="Cancel this booking?" run={act(b, "cancel")}>Cancel booking</ActionButton>}
                {b.status === "Completed" && <button type="button" className="btn-plain" onClick={() => setReviewing(b)}>{b.review ? "Edit review" : "Write a review"}</button>}
                {b.review && <ActionButton style="btn-link" confirm="Delete your review?" run={async () => { await api(`/bookings/${b.id}/review`, "DELETE"); refresh(); }}>Delete review</ActionButton>}
              </>} />
          ))}
        </ul>
      </Section>

      {garage && (
        <Dialog title={`Request a booking at ${garage.name}`} onClose={() => setGarage(null)}>
          <Form submit="Request booking" values={{ vehicle_id: car?.id }}
            fields={[
              { name: "vehicle_id", label: "Car", type: "select", options: cars!.map((c) => [c.id, `${c.reg}, ${c.make} ${c.model}`]) },
              { name: "type", label: "What do you need?", initial: "Full service" },
              { name: "on", label: "Date", type: "date" },
              { name: "time", label: "Time", type: "time", initial: "09:00" },
              { name: "notes", label: "Notes for the garage", type: "textarea", optional: true },
            ]}
            save={async (v) => {
              if (v.on < today()) throw new Error("Choose a date that isn't in the past");
              await api("/bookings", "POST", { ...v, garage_id: garage.id });
              setGarage(null);
              bookings.reload();
            }} />
        </Dialog>
      )}
      {reviewing && (
        <Dialog title={`Review ${reviewing.garage_name}`} onClose={() => setReviewing(null)}>
          <Form submit="Save review" values={reviewing.review ?? {}}
            fields={[
              { name: "rating", label: "Rating, 1 to 5", type: "number", min: 1, max: 5 },
              { name: "comment", label: "Comment", type: "textarea", optional: true },
            ]}
            save={async (v) => { await api(`/bookings/${reviewing.id}/review`, "PUT", v); setReviewing(null); refresh(); }} />
        </Dialog>
      )}
    </>
  );
}
