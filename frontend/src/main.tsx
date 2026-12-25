import { useEffect, useState, useCallback, useMemo } from "react";
import type { FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { client, short, date } from "./api";
import type {
  Named,
  Case,
  Revision,
  Metrics,
  Report,
  Base,
  Run,
  Schedule,
  Comparison,
  Graph,
  Audit,
} from "./api";
import { Badge, Analysis } from "./Analysis";
import "./style.css";

const pages = [
  "Overview",
  "Endpoints",
  "Probe lab",
  "Runs",
  "Baselines",
  "Comparisons",
  "Incidents",
  "Schedules",
  "Settings",
];
const logo = (
  <div className="brand">
    <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden>
      <rect width="34" height="34" rx="9" fill="#fc7842" />
      <path
        d="M4 18h6l4-10 5 18 4-12 3 4h4"
        stroke="white"
        strokeWidth="2.5"
        fill="none"
      />
    </svg>
    FLIGHTREC
  </div>
);
type Submit = (d: FormData) => Promise<void>;
function Form({
  children,
  submit,
  error,
}: {
  children: React.ReactNode;
  submit: Submit;
  error: (s: string) => void;
}) {
  const [pending, set] = useState(false);
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    set(true);
    error("");
    try {
      await submit(new FormData(e.currentTarget));
    } catch (e) {
      error(String(e));
    } finally {
      set(false);
    }
  }
  return (
    <form onSubmit={send}>
      <fieldset disabled={pending}>{children}</fieldset>
    </form>
  );
}
function App() {
  const [token, setToken] = useState(""),
    [projects, setProjects] = useState<Named[]>([]),
    [project, setProject] = useState(""),
    [error, setError] = useState("");
  const signout = () => {
    setToken("");
    setProject("");
    setProjects([]);
  };
  if (!token)
    return (
      <div className="login">
        {logo}
        <section>
          <small>ENGINEERING CONSOLE</small>
          <h1>Open your workspace</h1>
          <p>
            Connect to your local FLIGHTREC service. Your access token stays in
            this tab’s memory.
          </p>
          <Form
            error={setError}
            submit={async (d) => {
              const key = String(d.get("key")).trim();
              const list = await client(key)<Named[]>("");
              setProjects(list);
              setProject(list[0]?.id || "");
              setToken(key);
            }}
          >
            <label>
              Access token
              <input type="password" name="key" required autoComplete="off" />
            </label>
            <button>Connect →</button>
          </Form>
          {error && <p role="alert">{error}</p>}
        </section>
      </div>
    );
  return (
    <div className="shell">
      <aside>
        {logo}
        <label>
          Workspace
          <select value={project} onChange={(e) => setProject(e.target.value)}>
            {projects.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
            <option value="">+ New project</option>
          </select>
        </label>
        {project && (
          <nav>
            {pages.map((name, i) => (
              <a
                key={name}
                href={"#" + i}
                onClick={() => {
                  if (location.hash === "#" + i)
                    window.dispatchEvent(new Event("hashchange"));
                }}
              >
                <span>{["◫", "◎", "◇", "▷", "▤", "⇄", "△", "◷", "⚙"][i]}</span>
                {name}
              </a>
            ))}
          </nav>
        )}
        <button className="quiet" onClick={signout}>
          Sign out
        </button>
      </aside>
      {project ? (
        <Workspace key={project} token={token} id={project} signout={signout} />
      ) : (
        <main>
          <h1>Create project</h1>
          <Form
            error={setError}
            submit={async (d) => {
              const p = await client(token)<Named>("", { name: d.get("name") });
              setProjects([...projects, p]);
              setProject(p.id);
            }}
          >
            <label>
              Project name
              <input required name="name" />
            </label>
            <button>Create</button>
          </Form>
          {error}
        </main>
      )}
    </div>
  );
}

function Workspace({
  token,
  id,
  signout,
}: {
  token: string;
  id: string;
  signout: () => void;
}) {
  const api = useMemo(() => client(token, id), [token, id]);
  const [page, go] = useState(
    pages[Number(location.hash.slice(1))] || pages[0],
  );
  const [error, fail] = useState(""),
    [metrics, setMetrics] = useState<Metrics>();
  const [runs, setRuns] = useState<Run[]>([]),
    [bases, setBases] = useState<Base[]>([]),
    [cases, setCases] = useState<Case[]>([]),
    [reports, setReports] = useState<Comparison[]>([]);
  const [endpoints, setE] = useState<Revision[]>([]),
    [suites, setS] = useState<Revision[]>([]),
    [graphs, setG] = useState<Graph[]>([]);
  const [report, show] = useState<Report>(),
    [incident, inspect] = useState<Case>(),
    [schedules, setSchedules] = useState<Schedule[]>([]),
    [audit, setAudit] = useState<Audit[]>([]);
  const [suite, choose] = useState(""),
    [estimate, quote] = useState<{ slots: number; initial_tokens: number }>();
  const [samples, view] = useState<
    {
      id: string;
      status: string;
      sample_index: number;
      failed_contracts: number[];
      payload_state: string;
    }[]
  >([]);
  const [refresh, setRefresh] = useState(0);
  const reload = () => setRefresh((n) => n + 1);
  const action = async (f: () => Promise<void>) => {
    fail("");
    try {
      await f();
      reload();
    } catch (e) {
      fail(String(e));
    }
  };
  const navigate = useCallback((name: string) => {
    go(name);
    fail("");
    show(undefined);
    inspect(undefined);
    view([]);
    window.scrollTo(0, 0);
  }, []);
  useEffect(() => {
    const listener = () =>
      navigate(pages[Number(location.hash.slice(1))] || pages[0]);
    window.addEventListener("hashchange", listener);
    return () => window.removeEventListener("hashchange", listener);
  }, [navigate]);
  useEffect(() => {
    document
      .querySelectorAll("nav a")
      .forEach((el, i) => el.classList.toggle("active", pages[i] === page));
  }, [page]);
  useEffect(() => {
    let alive = true;
    let timer: number;
    let delay = 2000;
    async function update() {
      try {
        const [m, rs, bs, cs, ps] = await Promise.all([
          api<Metrics>("/metrics"),
          api<Run[]>("/runs?limit=50"),
          api<Base[]>("/baselines"),
          api<Case[]>("/incidents"),
          api<Comparison[]>("/comparisons"),
        ]);
        if (!alive) return;
        setMetrics(m);
        setRuns(rs);
        setBases(bs);
        setCases(cs);
        setReports(ps);
        delay = rs.some((r) => ["queued", "running"].includes(r.state))
          ? 2500
          : 15000;
      } catch (e) {
        if (alive) {
          fail(String(e));
          delay = Math.min(delay * 2, 60000);
          if (String(e).includes("Session expired")) signout();
        }
      }
      if (alive) timer = window.setTimeout(update, delay);
    }
    void update();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [api, refresh, signout]);
  useEffect(() => {
    let alive = true;
    async function revisions(kind: string) {
      const list = await api<Named[]>("/" + kind);
      return (
        await Promise.all(
          list.map(async (item) =>
            (
              await api<Revision[]>("/" + kind + "/" + item.id + "/revisions")
            ).map((r) => ({ ...r, name: item.name })),
          ),
        )
      ).flat();
    }
    Promise.all([
      revisions("endpoints"),
      revisions("suites"),
      api<Graph[]>("/graphs"),
      api<Schedule[]>("/schedules"),
    ])
      .then(([es, ss, g, s]) => {
        if (alive) {
          setE(es);
          setS(ss);
          setG(g);
          setSchedules(s);
          choose((old) => old || ss[0]?.id || "");
        }
      })
      .catch((e) => fail(String(e)));
    if (page === "Settings" && metrics?.role === "admin")
      api<Audit[]>("/audit")
        .then(setAudit)
        .catch((e) => fail(String(e)));
    return () => {
      alive = false;
    };
  }, [api, refresh, page, metrics?.role]);
  useEffect(() => {
    const s = suites.find((x) => x.id === suite);
    if (s)
      api<{ slots: number; initial_tokens: number }>(
        "/suites/" + s.resource_id + "/revisions/" + s.id + "/estimate",
      )
        .then(quote)
        .catch((e) => fail(String(e)));
  }, [suite, suites, api]);
  const admin = metrics?.role === "admin",
    write = admin || metrics?.role === "editor";
  const pickBase = (
    <label>
      Approved baseline
      <select required name="baseline_id">
        <option value="">Choose snapshot</option>
        {bases
          .filter(
            (b) =>
              b.state === "approved" && Date.parse(b.expires_at) > Date.now(),
          )
          .map((b) => (
            <option key={b.id} value={b.id}>
              {short(b.id)} · {b.eligible} eligible
            </option>
          ))}
      </select>
    </label>
  );
  const caps = (
    <>
      <label>
        Call cap
        <input
          type="number"
          name="call_cap"
          required
          defaultValue="200"
          min="1"
          max="5400"
        />
      </label>
      <label>
        Token cap
        <input
          type="number"
          name="token_cap"
          required
          defaultValue="250000"
          min="1"
        />
      </label>
    </>
  );
  const rows = (list: Run[]) => (
    <section>
      <h2>Run history</h2>
      {!list.length ? (
        <p>No runs recorded.</p>
      ) : (
        <table>
          <thead>
            <tr>
              {[
                "Run",
                "Kind",
                "State",
                "Samples",
                "Calls",
                "Tokens charged",
                "Finished",
                "",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.map((r) => (
              <tr key={r.id}>
                <td>
                  <button
                    className="link"
                    title={r.id}
                    onClick={() =>
                      action(async () =>
                        view(await api("/runs/" + r.id + "/samples")),
                      )
                    }
                  >
                    {short(r.id)}
                  </button>
                </td>
                <td>{r.kind}</td>
                <td>
                  <Badge value={r.state} />
                </td>
                <td>
                  {r.progress.done} / {r.progress.total}
                </td>
                <td>
                  {r.progress.calls} / {r.call_cap}
                </td>
                <td>
                  {r.progress.charged} · {r.progress.unknown_attempts} unknown
                </td>
                <td>{date(r.progress.ended_at)}</td>
                <td>
                  {write && ["running", "queued"].includes(r.state) && (
                    <button
                      onClick={() =>
                        action(async () => {
                          await api("/runs/" + r.id + "/cancel", {});
                        })
                      }
                    >
                      Cancel
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
  const open = async (item: string) => {
    const c = await api<Case>("/incidents/" + item);
    inspect(c);
    show(await api<Report>("/comparisons/" + c.comparison_id));
  };
  const caseList = (
    <section>
      <h2>Investigations</h2>
      {cases.length === 0 && <p>No cases recorded.</p>}
      {cases.map((c) => (
        <button
          className="entry"
          key={c.id}
          onClick={() =>
            action(async () => {
              go("Incidents");
              await open(c.id);
            })
          }
        >
          <Badge value={c.decision} />
          <b>{c.category}</b>
          <span>{c.impact.workflows.join(", ") || "Scope unassigned"}</span>
          <Badge value={c.state} />
          <span>{short(c.id)} →</span>
        </button>
      ))}
    </section>
  );
  const list = page === "Endpoints" ? endpoints : suites;
  const baseForm = (
    <Form
      error={fail}
      submit={async (d) => {
        await api("/baselines", { run_id: d.get("run_id") });
        reload();
      }}
    >
      <label>
        Completed baseline run
        <select required name="run_id">
          {runs
            .filter((r) => r.kind === "baseline" && r.state === "completed")
            .map((r) => (
              <option key={r.id} value={r.id}>
                {short(r.id)} · {r.progress.eligible} eligible
              </option>
            ))}
        </select>
      </label>
      <button>Create draft</button>
    </Form>
  );
  return (
    <main>
      <header>
        <div>
          <small>
            ASSURANCE / {metrics?.profile.toUpperCase() || "CONNECTING"}
          </small>
          <h1>{page}</h1>
        </div>
        <div>
          <Badge value={metrics?.role || "loading"} />{" "}
          <button className="secondary" onClick={reload}>
            Refresh
          </button>
        </div>
      </header>
      {error && <p role="alert">{error}</p>}
      {!metrics ? (
        <p>Loading live project records…</p>
      ) : (
        <>
          {page === "Overview" && (
            <>
              <div className="cards">
                {[
                  [
                    "Eligible samples",
                    metrics.eligible,
                    "of " + metrics.done + " recorded",
                  ],
                  [
                    "Reserved calls",
                    metrics.attempts,
                    metrics.unknown + " unknown usage",
                  ],
                  [
                    "Active baselines",
                    metrics.active_baselines,
                    metrics.leases + " worker leases",
                  ],
                ].map(([k, n, v]) => (
                  <section key={k}>
                    <h3>{k}</h3>
                    <strong>{n}</strong>
                    <p>{v}</p>
                  </section>
                ))}
              </div>
              <section className="activity">
                <h2>Recent evaluations</h2>
                <p>Latest {reports.length} comparisons · newest first</p>
                <div className="strip">
                  {reports.map((x) => (
                    <button
                      key={x.id}
                      className={x.outcome}
                      onClick={() =>
                        action(async () => {
                          go("Comparisons");
                          show(await api("/comparisons/" + x.id));
                        })
                      }
                    >
                      {x.outcome}
                      <br />
                      {short(x.id)}
                    </button>
                  ))}
                </div>
                {!reports.length && (
                  <p>
                    Register an endpoint, import a probe suite and run a
                    baseline to begin.
                  </p>
                )}
              </section>
              {caseList}
              {rows(runs.slice(0, 6))}
            </>
          )}
          {["Endpoints", "Probe lab"].includes(page) && (
            <>
              {write && (page !== "Endpoints" || admin) && (
                <section>
                  <h2>
                    {page === "Endpoints"
                      ? "Register simulator"
                      : "Import JSON suite"}
                  </h2>
                  <Form
                    error={fail}
                    submit={async (d) => {
                      await api(
                        page === "Endpoints" ? "/endpoints" : "/suites",
                        {
                          name: d.get("name"),
                          definition:
                            page === "Endpoints"
                              ? { model: "synthetic", max_tokens: 512 }
                              : JSON.parse(String(d.get("definition"))),
                        },
                      );
                      reload();
                    }}
                  >
                    <label>
                      Name
                      <input required name="name" />
                    </label>
                    {page === "Probe lab" && (
                      <label>
                        Suite definition
                        <textarea
                          required
                          name="definition"
                          rows={8}
                          cols={50}
                        />
                      </label>
                    )}
                    <button>Save revision</button>
                  </Form>
                </section>
              )}
              <section>
                <h2>Immutable revisions</h2>
                {!list.length && <p>No revisions yet.</p>}
                {list.map((r) => (
                  <article key={r.id}>
                    <b>
                      {r.name} · {short(r.id)}
                    </b>
                    <p>
                      {r.summary.adapter || r.summary.probes?.join(" / ")} ·{" "}
                      {r.summary.model ||
                        r.summary.repetitions + " repetitions"}
                    </p>
                    <code>{r.digest}</code>
                  </article>
                ))}
              </section>
            </>
          )}
          {page === "Runs" && (
            <>
              {write && (
                <section>
                  <h2>Queue simulator run</h2>
                  <Form
                    error={fail}
                    submit={async (d) => {
                      const body = {
                        ...Object.fromEntries(d),
                        idempotency_key: crypto.randomUUID(),
                        call_cap: Number(d.get("call_cap")),
                        token_cap: Number(d.get("token_cap")),
                      };
                      await api("/runs", body);
                      reload();
                    }}
                  >
                    <label>
                      Endpoint
                      <select required name="endpoint_revision_id">
                        {endpoints.map((e) => (
                          <option key={e.id} value={e.id}>
                            {e.name} · {short(e.id)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Suite
                      <select
                        required
                        name="suite_revision_id"
                        value={suite}
                        onChange={(e) => choose(e.target.value)}
                      >
                        {suites.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name} · {short(s.id)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Kind
                      <select name="kind">
                        {["baseline", "release", "candidate", "confirm"].map(
                          (k) => (
                            <option key={k}>{k}</option>
                          ),
                        )}
                      </select>
                    </label>
                    <label>
                      Scenario
                      <select name="scenario">
                        {[
                          "unchanged",
                          "paraphrase",
                          "missing",
                          "malformed",
                          "wrong_value",
                          "wrong_tool",
                          "wrong_label",
                          "bad_args",
                          "refusal",
                          "mixed",
                          "latency",
                          "usage",
                          "timeout",
                          "rate_limit",
                        ].map((k) => (
                          <option key={k}>{k}</option>
                        ))}
                      </select>
                    </label>
                    {caps}
                    <button>Queue run</button>
                  </Form>
                  {estimate && (
                    <p>
                      {suites.find((s) => s.id === suite)?.summary.repetitions === 600 &&
                      "Sensitivity v2 · Simulator only · 3 percentage point contract threshold · "}
                    {estimate.slots} planned slots · {estimate.initial_tokens}{" "}
                      tokens reserved at most for first pass · cost unknown
                    </p>
                  )}
                </section>
              )}
              {rows(runs)}
            </>
          )}
          {samples.length > 0 && (
            <section>
              <h2>Latest samples · payload omitted</h2>
              {samples.map((s) => (
                <code key={s.id}>
                  {short(s.id)} · {s.status} · failed indexes{" "}
                  {s.failed_contracts.join(", ") || "none"}
                </code>
              ))}
            </section>
          )}
          {page === "Baselines" && (
            <section>
              <h2>Snapshot review</h2>
              {admin && baseForm}
              {bases.map((b) => (
                <article key={b.id}>
                  <div className="row">
                    <b>
                      {short(b.id)} · Run {short(b.run_id)}
                    </b>
                    <Badge value={b.state} />
                  </div>
                  <p>
                    {b.eligible} eligible · Expires {date(b.expires_at)}
                  </p>
                  {admin && ["draft", "approved"].includes(b.state) && (
                    <div>
                      {(b.state === "draft"
                        ? ["approve", "revoke"]
                        : ["revoke"]
                      ).map((a) => (
                        <button
                          key={a}
                          onClick={() => {
                            if (confirm(a + " snapshot " + b.id + "?"))
                              void action(async () => {
                                await api("/baselines/" + b.id + "/" + a, {});
                              });
                          }}
                        >
                          {a}
                        </button>
                      ))}
                    </div>
                  )}
                </article>
              ))}
            </section>
          )}
          {page === "Comparisons" && (
            <>
              <section>
                <h2>Compare pinned windows</h2>
                {write && (
                  <Form
                    error={fail}
                    submit={async (d) => {
                      show(
                        await api(
                          "/comparisons",
                          Object.fromEntries([...d].filter(([, v]) => v)),
                        ),
                      );
                      reload();
                    }}
                  >
                    {pickBase}
                    <label>
                      Candidate
                      <select required name="candidate_id">
                        {runs
                          .filter((x) => x.kind !== "baseline")
                          .map((x) => (
                            <option key={x.id} value={x.id}>
                              {short(x.id)} · {x.kind} · {x.state}
                            </option>
                          ))}
                      </select>
                    </label>
                    <label>
                      Graph
                      <select name="graph_id">
                        <option value="">Unmapped</option>
                        {graphs.map((x) => (
                          <option key={x.id} value={x.id}>
                            {short(x.id)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Discovery for confirm
                      <select name="discovery_id">
                        <option value="">None</option>
                        {reports.map((x) => (
                          <option key={x.id} value={x.id}>
                            {short(x.id)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button>Compare</button>
                  </Form>
                )}
                {reports.map((x) => (
                  <button
                    className="entry"
                    key={x.id}
                    onClick={() =>
                      action(async () =>
                        show(await api("/comparisons/" + x.id)),
                      )
                    }
                  >
                    <Badge value={x.outcome} /> {short(x.id)}{" "}
                    <span>
                      {short(x.baseline_id)} vs {short(x.candidate_id)}
                    </span>
                    {date(x.created_at)}
                  </button>
                ))}
              </section>
            </>
          )}
          {page === "Incidents" && (
            <>
              {caseList}
              {incident && (
                <section>
                  <div className="row">
                    <h2>Potential impact · {short(incident.id)}</h2>
                    {write && (
                      <button
                        onClick={() =>
                          action(async () => {
                            const blob = await api<Blob>(
                              "/incidents/" + incident.id + "/export",
                              {},
                            );
                            const a = document.createElement("a");
                            a.href = URL.createObjectURL(blob);
                            a.download = incident.id + ".zip";
                            a.click();
                            setTimeout(
                              () => URL.revokeObjectURL(a.href),
                              10000,
                            );
                          })
                        }
                      >
                        Export evidence
                      </button>
                    )}
                  </div>
                  <p>
                    Declared paths only · {incident.impact.unmapped.length}{" "}
                    unmapped contracts
                  </p>
                  {incident.impact.paths.map((path) => (
                    <div className="path" key={path.join("/")}>
                      {path.map((n, i) => (
                        <span key={i}>{i ? n : short(n)}</span>
                      ))}
                    </div>
                  ))}
                  <details>
                    <summary>Dependency table and unknown scope</summary>
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Endpoint",
                            "Probe",
                            "Contract",
                            "Component",
                            "Workflow",
                          ].map((x) => (
                            <th key={x}>{x}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {incident.impact.paths.map((p) => (
                          <tr key={p.join("/")}>
                            {p.map((x, i) => (
                              <td key={i}>{x}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {incident.impact.unmapped.map((x) => (
                      <code key={x}>{x}</code>
                    ))}
                  </details>
                  <h3>Timeline</h3>
                  {incident.timeline.map((x, i) => (
                    <p key={i}>
                      {date(x.at)} · {x.state} · {x.reason}
                    </p>
                  ))}
                  {write &&
                    !["dismissed", "resolved"].includes(incident.state) && (
                      <Form
                        error={fail}
                        submit={async (d) => {
                          await api(
                            "/incidents/" + incident.id + "/events",
                            Object.fromEntries(d),
                          );
                          await open(incident.id);
                          reload();
                        }}
                      >
                        <label>
                          Action
                          <select name="action">
                            <option>acknowledge</option>
                            <option>resolve</option>
                            <option>dismiss</option>
                          </select>
                        </label>
                        <label>
                          Reason
                          <input required name="reason" minLength={3} />
                        </label>
                        <button>Save action</button>
                      </Form>
                    )}
                </section>
              )}
            </>
          )}
          {report && ["Comparisons", "Incidents"].includes(page) && (
            <Analysis r={report} />
          )}
          {page === "Schedules" && (
            <section>
              <h2>Simulator schedules</h2>
              {admin && (
                <Form
                  error={fail}
                  submit={async (d) => {
                    await api("/schedules", {
                      ...Object.fromEntries(d),
                      minutes: Number(d.get("minutes")),
                      expires_at: new Date(
                        String(d.get("expires_at")),
                      ).toISOString(),
                      call_cap: Number(d.get("call_cap")),
                      token_cap: Number(d.get("token_cap")),
                    });
                    reload();
                  }}
                >
                  {pickBase}
                  <label>
                    Interval in minutes
                    <input
                      type="number"
                      name="minutes"
                      min={5}
                      defaultValue="60"
                    />
                  </label>
                  <label>
                    Expires locally
                    <input name="expires_at" type="datetime-local" required />
                  </label>
                  {caps}
                  <button>Schedule</button>
                </Form>
              )}
              {schedules.map((s) => (
                <article key={s.id}>
                  {short(s.id)} · Every {s.minutes} min ·{" "}
                  {s.enabled ? "Enabled" : "Disabled"}
                  <p>
                    Expires {date(s.expires_at)} ·{" "}
                    {s.last[0]?.reason || "No slot recorded"}
                  </p>
                  {admin && s.enabled && (
                    <button
                      onClick={() =>
                        action(async () => {
                          await api("/schedules/" + s.id, undefined, "DELETE");
                        })
                      }
                    >
                      Disable
                    </button>
                  )}
                </article>
              ))}
            </section>
          )}
          {page === "Settings" && (
            <section>
              <h2>Policy · strict v1</h2>
              <p>
                Minimum 30 eligible per probe · 80% coverage · Holm α 0.05 · 4
                monitoring looks. Explicit critical failures block
                independently. Live providers disabled.
              </p>
              {write && (
                <Form
                  error={fail}
                  submit={async (d) => {
                    await api("/graphs/demo", Object.fromEntries(d));
                    reload();
                  }}
                >
                  <label>
                    Endpoint
                    <select name="endpoint_id">
                      {endpoints.map((x) => (
                        <option key={x.id} value={x.resource_id}>
                          {x.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Suite
                    <select name="suite_revision_id">
                      {suites.map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button>Map demo workflows</button>
                </Form>
              )}
              {admin && (
                <>
                  <h2>Project audit</h2>
                  {audit.map((a) => (
                    <code key={a.id}>
                      {date(a.created_at)} · {a.action} · {short(a.resource_id)}
                    </code>
                  ))}
                </>
              )}
            </section>
          )}
        </>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
