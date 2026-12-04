import type { ScanResult } from "../types";

type Shared = Pick<ScanResult, "score" | "level" | "explanation" | "recommendations" | "indicators"> & { t?: string };

const toB64 = (s: string) => btoa(unescape(encodeURIComponent(s))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
const fromB64 = (s: string) => decodeURIComponent(escape(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4))));

export function encodeSharedReport(r: ScanResult, scanType: string): string {
  const payload: Shared = { score: r.score, level: r.level, explanation: r.explanation, recommendations: (r.recommendations || []).slice(0, 3), indicators: (r.indicators || []).slice(0, 5), t: scanType };
  return toB64(JSON.stringify(payload));
}

export function decodeSharedReport(raw: string | null): { result: ScanResult; scanType: string } | null {
  if (!raw) return null;
  try {
    const p = JSON.parse(fromB64(raw)) as Shared;
    if (typeof p.score !== "number" || typeof p.level !== "string") return null;
    return { scanType: p.t || "url", result: { score: p.score, level: p.level as ScanResult["level"], explanation: p.explanation || "", recommendations: p.recommendations || [], indicators: p.indicators || [] } };
  } catch { return null; }
}

export function buildShareUrl(r: ScanResult, scanType: string): string {
  const url = new URL(window.location.origin + window.location.pathname);
  url.searchParams.set("r", encodeSharedReport(r, scanType));
  return url.toString();
}