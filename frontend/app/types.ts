export type Member = { id: string; name: string; role: string };
export type User = {
  mode: "fixture" | "testnet";
  user: Member | null;
  members: Member[];
  overpay: {
    authenticated: boolean;
    model: string;
    checked: number;
    tested: number | null;
    inference: "untested" | "unavailable" | "delivered" | "attention";
  } | null;
};
export type Vote = {
  id: string;
  sub: string | null;
  turnout: number;
  can_vote: boolean;
  voted: boolean;
  eligible: boolean;
  outcome: string;
  result: { yes: number; no: number; missing: number };
  closed: number;
  deadline: number;
};
export type Row = {
  author: string;
  id: string;
  title: string;
  repo: string;
  state: string;
  created: number;
  target: number;
  funded: number;
  icon: number;
  deadline: number;
  round: Vote | null;
  applied: boolean;
  developer: string;
  mine: boolean;
};
export type Invoice = {
  id: string;
  purpose: string;
  amount: number;
  seen: number;
  confirmed: number;
  expires: number;
  address: string;
  uri: string;
  flag: string;
  state: string;
};
export type Submission = {
  id: string;
  pr: string;
  head: string;
  base: string;
  stale: number | null;
  preview: {
    criteria: Record<string, string>;
    files: Record<string, string>;
    excluded: string[];
  } | null;
  review: {
    failure: string | null;
    price: number;
    enabled: boolean;
    invoice: string | null;
    status: string;
    order: string | null;
    result: {
      model: string;
      cost: string | null;
      findings: {
        criterion_id: string;
        status: string;
        reason: string;
        path: string | null;
        excerpt: string | null;
        manual_check: string | null;
      }[];
    } | null;
  };
};
export type Task = Row & {
  issue: string;
  description: string;
  criteria: Record<string, string>;
  council: string[];
  work_by: number;
  fund_by: number;
  window: number;
  events: { at: number; message: string; feedback: string | null }[];
  rounds: Vote[];
  submissions: Submission[];
  applicants: string[];
  payout: {
    id: string;
    state: string;
    recipient?: string;
    txid?: string;
  } | null;
  invoices: Invoice[];
  pending: number;
  wallet_ready: boolean;
};
export const state: Record<string, string> = {
  voting: "Voting",
  funding: "Funding",
  open: "Open",
  review: "In review",
  declined: "Declined",
  in_progress: "In progress",
  changes: "Changes requested",
  stale: "Revision needed",
  paid: "Paid",
  authorized: "Authorized",
  pending: "Verifying",
  reconcile: "Needs reconciliation",
  expired: "Expired",
  settlement: "Settlement",
  review_expired: "Review expired",
};
export const amount = (n: number) =>
  Number((n / 1e8).toFixed(8))
    .toString()
    .includes("e-")
    ? (n / 1e8).toFixed(8).replace(/0+$/, "")
    : Number((n / 1e8).toFixed(8)).toString();
export const date = (n: number) =>
  new Date(n * 1000).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  });
export async function api<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
  key?: string,
): Promise<T> {
  const r = await fetch("/api" + path, {
    method,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      "X-ZB": "1",
      "Idempotency-Key": key || crypto.randomUUID(),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r
    .json()
    .catch(() => ({ detail: "Cannot reach the server." }));
  if (!r.ok) throw Error(data.detail || "Request failed. Please try again.");
  return data as T;
}
