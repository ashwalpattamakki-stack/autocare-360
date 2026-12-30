"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, getSession, HOME, setSession, useApi, type Role, type Row, type User } from "../lib/api";
import { Dialog, Empty } from "./ui";

const LINKS: Record<Role, [string, string][]> = {
  owner: [
    ["/dashboard/", "Overview"], ["/vehicles/", "Cars and documents"], ["/services/", "Services and fuel"],
    ["/expenses/", "Expenses"], ["/garages/", "Book a garage"],
  ],
  garage: [["/garage/", "Workshop"]],
  admin: [["/admin/", "Admin"]],
};

/** Page frame. Only shows its contents to a signed-in user with the right role. */
export function Shell({ role, title, children }: { role: Role; title: string; children: ReactNode }) {
  const [user, setUser] = useState<User>();
  const path = usePathname();
  useEffect(() => {
    const session = getSession();
    if (session?.user.role === role) setUser(session.user);
    else window.location.replace(session ? HOME[session.user.role] : "/");
  }, [role]);
  if (!user) return null;
  return (
    <>
      <header className="bg-sign text-white [&_:focus-visible]:outline-warn">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 pt-3">
          <span className="pt-1 text-lg font-extrabold">AutoCare 360</span>
          <div className="flex items-center gap-4">
            <Notifications />
            <button type="button" className="min-h-10 pt-1 font-semibold underline-offset-4 hover:underline"
              onClick={() => { setSession(null); window.location.href = "/"; }}>
              Log out
            </button>
          </div>
        </div>
        <nav aria-label="Main" className="mx-auto flex max-w-5xl gap-6 overflow-x-auto px-4">
          {LINKS[role].map(([href, label]) => {
            const active = path.replace(/\/?$/, "/") === href;
            return (
              <Link key={href} href={href} aria-current={active ? "page" : undefined}
                className={`border-b-4 pt-3 pb-1.5 font-semibold whitespace-nowrap ${active ? "border-warn" : "border-transparent hover:border-white/50"}`}>
                {label}
              </Link>
            );
          })}
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-4 pt-8 pb-20">
        <h1>{title}</h1>
        {children}
      </main>
    </>
  );
}

function Notifications() {
  const { data, reload } = useApi<Row[]>("/notifications");
  const [open, setOpen] = useState(false);
  const unread = data?.filter((n) => !n.read).length ?? 0;
  async function close() {
    setOpen(false);
    if (unread) await api("/notifications/read", "POST").then(reload, () => {});
  }
  return (
    <>
      <button type="button" className="min-h-10 pt-1 font-semibold underline-offset-4 hover:underline" onClick={() => setOpen(true)}>
        Notifications
        {unread > 0 && <span className="ml-2 rounded bg-warn px-1.5 pt-0.5 text-ink">{unread}<span className="sr-only"> unread</span></span>}
      </button>
      {open && (
        <Dialog title="Notifications" onClose={close}>
          {data?.length ? (
            <ul>
              {data.map((n) => (
                <li key={n.id} className="border-t border-line py-3">
                  <h3>{n.title}{!n.read && <span className="ml-2 rounded bg-warn px-1.5 pt-0.5 text-sm">New</span>}</h3>
                  <p>{n.body}</p>
                  <time className="text-sm text-quiet">{new Date(n.created_at).toLocaleString("en-IE", { dateStyle: "medium", timeStyle: "short" })}</time>
                </li>
              ))}
            </ul>
          ) : <Empty>Nothing yet. Reminders and booking updates appear here.</Empty>}
        </Dialog>
      )}
    </>
  );
}
