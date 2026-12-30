"use client";

import { useEffect, useState } from "react";
import { Form, Plate, type Field } from "../components/ui";
import { api, getSession, HOME, setSession, type Row } from "../lib/api";

const LOGIN: Field[] = [
  { name: "email", label: "Email", type: "email" },
  { name: "password", label: "Password", type: "password" },
];
const SIGNUP: Field[] = [
  { name: "role", label: "I am a", type: "select", options: [["owner", "Car owner"], ["garage", "Garage"]] },
  { name: "name", label: "Your name or garage name" },
  LOGIN[0],
  { ...LOGIN[1], help: "At least 8 characters" },
];

export default function Welcome() {
  const [joining, setJoining] = useState(false);
  useEffect(() => {
    const session = getSession();
    if (session) window.location.replace(HOME[session.user.role]);
  }, []);
  async function enter(values: Row) {
    const session = await api<any>(joining ? "/auth/signup" : "/auth/login", "POST", values);
    setSession(session);
    window.location.href = HOME[session.user.role as keyof typeof HOME];
  }
  return (
    <main className="grid min-h-dvh lg:grid-cols-2">
      <div className="flex flex-col justify-between gap-12 bg-sign p-8 text-white lg:p-14">
        <p className="text-lg font-extrabold">AutoCare 360</p>
        <div>
          <span className="text-ink"><Plate reg="191-D-12345" large /></span>
          <h1 className="mt-6 max-w-md text-4xl lg:text-5xl">Know what your car needs next</h1>
          <p className="mt-4 max-w-md text-lg">
            Keep services, documents and costs together, get reminders before dates pass, and book a garage.
          </p>
        </div>
        <p>Garages can manage bookings, job cards and invoices.</p>
      </div>
      <div className="flex flex-col justify-center p-8 lg:p-14">
        <div className="w-full max-w-lg">
          <h2 className="mb-5 text-2xl">{joining ? "Create an account" : "Log in"}</h2>
          <Form key={String(joining)} fields={joining ? SIGNUP : LOGIN} submit={joining ? "Create account" : "Log in"} save={enter} />
          <button type="button" className="btn-link mt-6" onClick={() => setJoining(!joining)}>
            {joining ? "I already have an account" : "Create an account"}
          </button>
        </div>
      </div>
    </main>
  );
}
