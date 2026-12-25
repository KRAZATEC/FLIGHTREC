export type Named = { id: string; name: string };
export type Revision = {
  name: string;
  id: string;
  resource_id: string;
  digest: string;
  summary: {
    model?: string;
    probes?: string[];
    repetitions?: number;
    adapter?: string;
  };
  created_at: string;
};
export type Run = {
  id: string;
  kind: string;
  state: string;
  call_cap: number;
  token_cap: number;
  progress: {
    done: number;
    total: number;
    eligible: number;
    reason: string;
    ended_at: string | null;
    charged: number;
    calls: number;
    unknown_attempts: number;
  };
};
export type Base = {
  id: string;
  state: string;
  run_id: string;
  eligible: number;
  expires_at: string;
};
export type Comparison = {
  id: string;
  outcome: string;
  candidate_id: string;
  baseline_id: string;
  created_at: string;
};
type Probe = {
  planned: number;
  eligible: number;
  exclusions: Record<string, number>;
  failures: Record<string, number>;
  values: Record<string, (boolean | number)[]>;
};
export type Report = {
  id: string;
  compatibility: { kind: string; reasons: string[]; differences: string[] };
  look: number;
  baseline: { probes: Record<string, Probe> };
  candidate: { probes: Record<string, Probe> };
  result: {
    decision: { outcome: string; reasons: string[] };
    issues: string[];
    family: {
      key: string;
      n: number;
      m: number;
      reason: string;
      rates: number[] | null;
      intervals: number[][] | null;
      effect: number | null;
      p: number | null;
      adjusted: number | null;
      threshold: number | null;
    }[];
  };
};
export type Case = {
  id: string;
  state: string;
  category: string;
  decision: string;
  comparison_id: string;
  created_at: string;
  impact: {
    paths: string[][];
    workflows: string[];
    unmapped: string[];
    incomplete: boolean;
  };
  timeline: { at: string; state: string; reason: string }[];
};
export type Metrics = {
  runs: Record<string, number>;
  incidents: Record<string, number>;
  role: string;
  profile: string;
  attempts: number;
  eligible: number;
  done: number;
  unknown: number;
  leases: number;
  active_baselines: number;
};
export type Schedule = {
  id: string;
  enabled: boolean;
  minutes: number;
  expires_at: string;
  last: { reason: string; slot: string }[];
};
export type Graph = {
  id: string;
  endpoint_id: string;
  suite_revision_id: string;
};
export type Audit = {
  id: string;
  action: string;
  created_at: string;
  resource_id: string;
};
export function client(token: string, project = "") {
  return async function request<T>(
    path: string,
    body?: unknown,
    method = body === undefined ? "GET" : "POST",
  ): Promise<T> {
    const response = await fetch(
      "/api/v1/projects" + (project ? "/" + project : "") + path,
      {
        method,
        redirect: "error",
        credentials: "omit",
        cache: "no-store",
        signal: AbortSignal.timeout(30000),
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/json",
        },
        body: body === undefined ? undefined : JSON.stringify(body),
      },
    );
    if (!response.ok)
      throw Error(
        (
          {
            401: "Session expired or invalid. Sign in again.",
            403: "Your role cannot perform this action.",
            404: "Resource unavailable.",
            409: "Conflict. Check coverage, approval and previous requests.",
            422: "Invalid input. Check revisions, limits and configuration.",
          } as Record<number, string>
        )[response.status] || "Request failed. Try again.",
      );
    if (response.status === 204) return undefined as T;
    if (response.headers.get("content-type") === "application/zip")
      return (await response.blob()) as T;
    if (!response.headers.get("content-type")?.includes("application/json"))
      throw Error("Unexpected response");
    return (await response.json()) as T;
  };
}
export const format = (v: number | null) =>
  v === null ? "—" : Number(v.toPrecision(4)).toString();
export const date = (s?: string | null) =>
  s ? new Date(s).toLocaleString() : "Not available";
export const short = (s: string) => s.slice(0, 8);
