"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { api, useApi, type Row } from "../lib/api";
import { ActionButton, Dialog, Empty, ErrorText, Form, Section, type Field } from "./ui";

/** Remembers which car is selected as the owner moves between screens. */
export function useCar() {
  const { data: cars, error } = useApi<Row[]>("/vehicles");
  const [chosen, setChosen] = useState(() => localStorage.getItem("car"));
  const car = cars?.find((c) => c.id === chosen) ?? cars?.[0];
  function choose(id: string) {
    localStorage.setItem("car", id);
    setChosen(id);
  }
  const picker = error ? <ErrorText>{error}</ErrorText> : !cars ? null : !car ? (
    <Empty>Add a car first, on the <Link href="/vehicles/" className="btn-link">Cars and documents</Link> page.</Empty>
  ) : (
    <label className="mt-5 block max-w-sm">
      <span className="mb-1 block font-semibold">Car</span>
      <select className="field" value={car.id} onChange={(e) => choose(e.target.value)}>
        {cars.map((c) => <option key={c.id} value={c.id}>{c.reg}, {c.make} {c.model}</option>)}
      </select>
    </label>
  );
  return { car, cars, picker };
}

export type Line = { title: ReactNode; detail?: ReactNode; value?: ReactNode; actions?: ReactNode };

export function LineItem({ title, detail, value, actions }: Line) {
  return (
    <li className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-line py-3">
      <div className="min-w-48 flex-1">
        <h3>{title}</h3>
        {detail && <div className="text-quiet">{detail}</div>}
      </div>
      {value && <div className="font-bold tabular-nums">{value}</div>}
      {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
    </li>
  );
}

/** A list with add, edit and delete. Every kind of vehicle record uses it. */
export function Records({ title, noun, path, items, error, fields, line, empty, extra, changed }: {
  title: string; noun: string; path: string; items?: Row[]; error?: string; fields: Field[];
  line: (item: Row) => Line; empty: string; extra?: ReactNode; changed: () => void;
}) {
  const [editing, setEditing] = useState<Row | null>(null);
  async function save(values: Row) {
    if (editing!.id) await api(`${path}/${editing!.id}`, "PUT", values);
    else await api(path, "POST", values);
    setEditing(null);
    changed();
  }
  const add = <button type="button" className="btn" onClick={() => setEditing({})}>Add {noun}</button>;
  return (
    <Section title={title} action={<div className="flex flex-wrap items-center gap-3">{extra}{add}</div>}>
      <ErrorText>{error}</ErrorText>
      {items?.length === 0 && <Empty>{empty}</Empty>}
      <ul>
        {items?.map((item) => {
          const { actions, ...rest } = line(item);
          return (
            <LineItem key={item.id} {...rest} actions={<>
              {actions}
              <button type="button" className="btn-link" onClick={() => setEditing(item)}>Edit</button>
              <ActionButton style="btn-link" confirm={`Delete this ${noun}? This can't be undone.`}
                run={async () => { await api(`${path}/${item.id}`, "DELETE"); changed(); }}>
                Delete
              </ActionButton>
            </>} />
          );
        })}
      </ul>
      {editing && (
        <Dialog title={`${editing.id ? "Edit" : "Add"} ${noun}`} onClose={() => setEditing(null)}>
          <Form fields={fields} values={editing} submit={editing.id ? "Save changes" : `Add ${noun}`} save={save} />
        </Dialog>
      )}
    </Section>
  );
}
