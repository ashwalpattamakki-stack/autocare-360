"use client";

import { useCallback, useEffect, useState } from "react";

// In production the site and the API share one address.
const BASE =
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

export type Row = Record<string, any>;
export type Role = "owner" | "garage" | "admin";
export type User = { id: string; name: string; email: string; role: Role };

export const HOME: Record<Role, string> = {
  owner: "/dashboard/", garage: "/garage/", admin: "/admin/",
};

export function getSession(): { token: string; user: User } | null {
  try {
    return JSON.parse(localStorage.getItem("session") ?? "null");
  } catch {
    return null;
  }
}

export function setSession(session: object | null) {
  if (session) localStorage.setItem("session", JSON.stringify(session));
  else localStorage.removeItem("session");
}

async function request(path: string, method: string, body?: object): Promise<Response> {
  const headers: Record<string, string> = {};
  const session = getSession();
  if (session) headers.Authorization = `Bearer ${session.token}`;
  const isFile = body instanceof FormData;
  if (body && !isFile) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(`${BASE}/api${path}`, {
      method, headers, body: isFile ? body : body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the server. Check that it is running, then try again.");
  }
  if (response.status === 401 && session) {
    setSession(null);
    window.location.href = "/";
  }
  if (!response.ok) throw new Error(errorMessage(await response.json().catch(() => null)));
  return response;
}

function errorMessage(body: Row | null): string {
  if (Array.isArray(body?.detail)) {
    return body.detail
      .map((e: Row) => {
        const name = e.loc.length > 1 ? String(e.loc.at(-1)).replaceAll("_", " ") + ": " : "";
        return name + e.msg.replace("Value error, ", "");
      })
      .join(". ");
  }
  return body?.detail ?? "Something went wrong on the server. Try again.";
}

export async function api<T = Row>(path: string, method = "GET", body?: object): Promise<T> {
  const response = await request(path, method, body);
  return response.status === 204 ? (undefined as T) : response.json();
}

export function upload<T = Row>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return api<T>(path, "POST", form);
}

/** Files need the login token, so a plain link can't fetch them. */
export async function download(path: string, name: string) {
  const blob = await (await request(path, "GET")).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${name}.${blob.type.split("/")[1].replace("jpeg", "jpg")}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

/** Load data for a screen. Pass null to wait. */
export function useApi<T = Row>(path: string | null) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string }>();
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!path) return;
    let current = true;
    api<T>(path)
      .then((data) => current && setResult({ path, data }))
      .catch((e: Error) => current && setResult({ path, error: e.message }));
    return () => { current = false; };
  }, [path, version]);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  // Ignore a result that belongs to a previous path.
  const own = result?.path === path ? result : undefined;
  return { data: own?.data, error: own?.error, reload };
}

export const euro = (n: number) =>
  new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR" }).format(n);
export const km = (n: number) => `${n.toLocaleString("en-IE")} km`;
export const day = (iso: string) =>
  new Date(`${iso}T00:00`).toLocaleDateString("en-IE", { day: "numeric", month: "short", year: "numeric" });
export const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD
