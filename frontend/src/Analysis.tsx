import { format, short } from "./api";
import type { Report } from "./api";
export function Badge({ value }: { value: string }) {
  return <span className={"badge " + value}>{value.replaceAll("_", " ")}</span>;
}
export function Analysis({ r }: { r: Report }) {
  const decision = r.result.decision;
  return (
    <>
      <section>
        <div className="row">
          <h2>Decision · {short(r.id)}</h2>
          <Badge value={decision.outcome} />
        </div>
        <p>
          {r.compatibility.kind.replaceAll("_", " ")} ·{" "}
          {r.look ? "Monitoring look " + r.look + " / 4" : "Release evaluation"}{" "}
          {r.compatibility.differences.join(", ")}
        </p>
        {decision.reasons.map((x) => (
          <code key={x}>{x}</code>
        ))}
        <p>Strict v1 · Holm α 0.05 · A pass does not establish equivalence.</p>
      </section>
      <div className="cards">
        {Object.entries(r.candidate.probes).map(([name, p]) => (
          <section key={name}>
            <h3>{name}</h3>
            <strong>
              {p.eligible} / {p.planned}
            </strong>
            <p>
              Eligible · baseline {r.baseline.probes[name]?.eligible ?? "—"}
            </p>
            {Object.entries(p.exclusions).map(([k, n]) => (
              <code key={k}>
                {k} · {n}
              </code>
            ))}
            {Object.entries(p.failures).map(([k, n]) => (
              <code key={k}>
                {k} · {n} failed
              </code>
            ))}
          </section>
        ))}
      </div>
      <section>
        <h2>Contract pass rates</h2>
        <p>Baseline in slate · candidate in teal · 95% Wilson intervals</p>
        {r.result.family
          .filter((x) => x.key.includes("/contract/"))
          .map((x) => (
            <article key={x.key}>
              <b>{x.key}</b>
              {x.rates ? (
                x.rates.map((n, i) => (
                  <div className="bar" key={i}>
                    <span>
                      {i ? "Candidate" : "Baseline"} · {i ? x.m : x.n}
                    </span>
                    <meter min="0" max="1" value={n} aria-label={x.key} />
                    <span>
                      {format(n * 100)}% [
                      {x.intervals?.[i].map((v) => format(100 * v)).join(", ")}]
                    </span>
                  </div>
                ))
              ) : (
                <p>{x.reason}</p>
              )}
            </article>
          ))}
      </section>
      <section>
        <h2>Observed distributions</h2>
        {Object.entries(r.candidate.probes).map(([name, p]) => (
          <article key={name}>
            <b>{name}</b>
            {["latency", "length"].map((k) => {
              const a = r.baseline.probes[name]?.values[k] ?? [],
                b = p.values[k] ?? [];
              const bins = Array.from(new Set([...a, ...b].map(Number))).sort(
                (x, y) => x - y,
              );
              return (
                <details key={k}>
                  <summary>
                    {k === "length" ? "Length (characters)" : "Latency (ms)"} ·
                    n = {a.length} / {b.length}
                  </summary>
                  {bins.length ? (
                    bins.map((n) => (
                      <div key={n}>
                        <b>{n}</b>
                        {[a, b].map((values, i) => {
                          const count = values.filter((x) => x === n).length;
                          return (
                            <div className="bar" key={i}>
                              <span>{i ? "Candidate" : "Baseline"}</span>
                              <meter
                                aria-label={k}
                                value={count}
                                max={values.length || 1}
                              />
                              {count} of {values.length}
                            </div>
                          );
                        })}
                      </div>
                    ))
                  ) : (
                    <p>No retained measurements</p>
                  )}
                </details>
              );
            })}
          </article>
        ))}
      </section>
      <section>
        <h2>Signals and uncertainty</h2>
        <p>
          Candidate minus baseline. Rates in fractions, latency in ms, length in
          characters. Dashes indicate unavailable values.
        </p>
        <table>
          <thead>
            <tr>
              {[
                "Signal",
                "n / m",
                "Effect",
                "95% difference",
                "Floor",
                "Raw p",
                "Holm p",
                "Note",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {r.result.family.map((x) => (
              <tr key={x.key}>
                <td>{x.key}</td>
                <td>
                  {x.n} / {x.m}
                </td>
                <td>{format(x.effect)}</td>
                <td>{x.intervals?.[2].map(format).join(" … ") ?? "—"}</td>
                <td>{format(x.threshold)}</td>
                <td>{format(x.p)}</td>
                <td>{format(x.adjusted)}</td>
                <td>{x.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
