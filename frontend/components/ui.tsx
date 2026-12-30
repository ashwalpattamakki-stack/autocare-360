"use client";

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { today, type Row } from "../lib/api";

/** A car's registration, drawn as its number plate. */
export function Plate({ reg, large }: { reg: string; large?: boolean }) {
  return (
    <span className={`inline-flex overflow-hidden rounded border-2 border-ink bg-white font-extrabold whitespace-nowrap ${large ? "text-2xl" : "text-base"}`}>
      <span className="w-3 bg-sign" aria-hidden />
      <span className="px-2 pt-1 tracking-wide">{reg}</span>
    </span>
  );
}

const TONES = {
  go: ["✓", "bg-go text-white"], warn: ["!", "bg-warn text-ink"],
  stop: ["!", "bg-stop text-white"], plain: ["", "bg-mist text-ink"],
} as const;
export type Tone = keyof typeof TONES;

export const BOOKING_TONE: Record<string, Tone> = {
  Requested: "plain", Proposed: "warn", Accepted: "go", Completed: "go", Rejected: "stop", Cancelled: "plain",
};

export function Badge({ tone = "plain", children }: { tone?: Tone; children: ReactNode }) {
  const [icon, style] = TONES[tone];
  return (
    <span className={`inline-flex gap-1.5 rounded px-2 pt-1 pb-0.5 text-sm font-semibold ${style}`}>
      {icon && <span aria-hidden>{icon}</span>}{children}
    </span>
  );
}

export function ErrorText({ children }: { children?: ReactNode }) {
  return children ? <p role="alert" className="font-semibold text-stop">{children}</p> : null;
}

export function Section({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="mt-10">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2>{title}</h2>{action}
      </div>
      {children}
    </section>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="border-t border-line py-4 text-quiet">{children}</p>;
}

/** Runs an action, blocking double clicks and showing any error beside the button. */
export function ActionButton({ run, confirm, style = "btn-plain", children }: {
  run: () => Promise<unknown>; confirm?: string; style?: string; children: ReactNode;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function click() {
    if (confirm && !window.confirm(confirm)) return;
    setBusy(true);
    setError("");
    try { await run(); } catch (e) { setError((e as Error).message); }
    setBusy(false);
  }
  return (
    <>
      <button type="button" className={style} disabled={busy} onClick={click}>{children}</button>
      <ErrorText>{error}</ErrorText>
    </>
  );
}

export function FileButton({ label, accept = ".pdf,.png,.jpg,.jpeg", send }: {
  label: string; accept?: string; send: (file: File) => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return (
    <>
      <label className={`btn-plain cursor-pointer has-focus-visible:outline-3 has-focus-visible:outline-sign ${busy ? "opacity-50" : ""}`}>
        {busy ? "Uploading…" : label}
        <input
          type="file" className="sr-only" accept={accept} disabled={busy}
          onChange={async (e) => {
            const input = e.target, file = input.files?.[0];
            if (!file) return;
            setBusy(true);
            setError("");
            try { await send(file); } catch (err) { setError((err as Error).message); }
            setBusy(false);
            input.value = "";
          }}
        />
      </label>
      <ErrorText>{error}</ErrorText>
    </>
  );
}

export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title}
      className="m-auto max-h-[92dvh] w-[min(36rem,94vw)] overflow-y-auto rounded-lg p-6 text-ink backdrop:bg-ink/50">
      <div className="mb-5 flex items-start justify-between gap-4">
        <h2>{title}</h2>
        <button type="button" className="btn-link -mt-2" onClick={onClose}>Close</button>
      </div>
      {children}
    </dialog>
  );
}

export type Field = {
  name: string;
  label: string;
  type?: "text" | "email" | "password" | "date" | "time" | "number" | "select" | "textarea" | "checks";
  options?: (string | [value: string, label: string])[];
  optional?: boolean;
  help?: string;
  min?: number;
  max?: number | string;
  step?: string;
  initial?: string | number;
};

/** Builds a form from a list of fields and sends their values as JSON. */
export function Form({ fields, values = {}, submit, save }: {
  fields: Field[]; values?: Row; submit: string; save: (values: Row) => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body: Row = {};
    for (const f of fields) {
      const value = data.get(f.name);
      if (f.type === "checks") body[f.name] = data.getAll(f.name);
      else if (f.type !== "number") body[f.name] = value;
      else if (value !== "") body[f.name] = Number(value);
    }
    setBusy(true);
    setError("");
    try { await save(body); } catch (e) { setError((e as Error).message); }
    setBusy(false);
  }
  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      {fields.map((f) => <FormField key={f.name} field={f} value={values[f.name]} />)}
      <div className="grid justify-items-start gap-3 sm:col-span-2">
        <ErrorText>{error}</ErrorText>
        <button className="btn" disabled={busy}>{submit}</button>
      </div>
    </form>
  );
}

function FormField({ field: f, value }: { field: Field; value: any }) {
  const initial = value ?? f.initial ?? (f.type === "date" && !f.optional ? today() : "");
  const common = {
    name: f.name, required: !f.optional, defaultValue: initial, className: "field",
    "aria-describedby": f.help ? `${f.name}-help` : undefined,
  };
  const wide = f.type === "textarea" || f.type === "checks" ? "sm:col-span-2" : "";
  if (f.type === "checks") {
    return (
      <fieldset className={wide}>
        <legend className="mb-1 font-semibold">{f.label}</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {(f.options as string[]).map((o) => (
            <label key={o} className="flex min-h-8 items-center gap-2">
              <input type="checkbox" name={f.name} value={o} defaultChecked={value?.includes(o)} className="size-5 accent-sign" />
              <span className="pt-1">{o}</span>
            </label>
          ))}
        </div>
      </fieldset>
    );
  }
  return (
    <label className={`block ${wide}`}>
      <span className="mb-1 block font-semibold">
        {f.label}{f.optional && <span className="font-normal text-quiet"> (optional)</span>}
      </span>
      {f.type === "select" ? (
        <select {...common}>
          {f.options!.map((o) => {
            const [v, text] = Array.isArray(o) ? o : [o, o];
            return <option key={v} value={v}>{text}</option>;
          })}
        </select>
      ) : f.type === "textarea" ? (
        <textarea {...common} rows={3} className="field py-2" />
      ) : (
        <input {...common} type={f.type ?? "text"} min={f.min} max={f.max} step={f.step}
          autoComplete={f.type === "email" ? "email" : f.type === "password" ? "current-password" : undefined} />
      )}
      {f.help && <span id={`${f.name}-help`} className="mt-1 block text-sm text-quiet">{f.help}</span>}
    </label>
  );
}
