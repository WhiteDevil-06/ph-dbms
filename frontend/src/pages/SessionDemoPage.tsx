import { useState } from "react";
import { Check, Circle, CircleAlert, LoaderCircle, Play, RotateCcw } from "lucide-react";
import { Alert, PageHeader } from "../components/Primitives";
import { useAuth } from "../context/useAuth";
import { steps, useSessionDemo } from "../hooks/useSessionDemo";
import "../styles/session-demo.css";

export function SessionDemoPage() {
  const { user, isAdmin } = useAuth();
  const demo = useSessionDemo(user?.user_id ?? "");
  const [seed, setSeed] = useState("42");
  const [confirmed, setConfirmed] = useState(false);
  const { before, after, results, busy, next, id } = demo;
  const record = after ?? before;
  const valid = /^\d+$/.test(seed) && Number(seed) <= 2147483647;
  const done = next === steps.length;
  const failed = results[next]?.error;
  const elapsed = results.reduce((total, row) => total + row.ms, 0);
  const missing = next > 0 && !id;
  const reset = () => {
    setConfirmed(false);
    demo.startOver();
  };

  return (
    <>
      <PageHeader
        title="CRUD simulation"
        eyebrow="SESSION RECORDS"
        description="Follow one simulated session from creation to deletion. Each step sends a request to the API."
      />
      {!isAdmin ? (
        <Alert title="Administrator access required" variant="info">
          Operators can inspect sessions. Only administrators can run this simulation.
        </Alert>
      ) : (
        <div className="crud-layout">
          <section className="surface-card crud-run">
            <div className="crud-heading">
              <h2>Execution log</h2>
              <span aria-live="polite">
                {done ? "Complete" : failed ? "Stopped" : busy ? "Running" : next ? "In progress" : "Ready"}
                {" · "}{next} / 6
              </span>
            </div>
            <progress max={6} value={next} aria-label="Completed steps" />
            <ol>
              {steps.map(([label, method, code, description], i) => {
                const row = results[i];
                const active = i === next;
                const Icon = active && busy ? LoaderCircle : row?.error ? CircleAlert : row ? Check : Circle;
                return (
                  <li key={label} className={row?.error ? "error" : row ? "passed" : active ? "current" : ""}>
                    <Icon size={17} aria-hidden="true" className={busy && active ? "spin" : ""} />
                    <div>
                      <strong>{i + 1}. {label}</strong>
                      <small>{description}</small>
                    </div>
                    <code>{method}</code>
                    <span>{row ? row.status ?? "Failed" : "Expect " + code}</span>
                    <small>{row ? row.ms + " ms" : "—"}</small>
                  </li>
                );
              })}
            </ol>
            <div className="crud-footer">
              <span>Final 404 confirms deletion.</span>
              <strong>{elapsed} ms total</strong>
            </div>
            {failed && <Alert title="Request stopped">{failed}</Alert>}
            {done && <Alert title="Deletion verified" variant="success">
              A separate read confirmed that this session no longer exists.
            </Alert>}
          </section>
          <div className="crud-aside">
            <section className="surface-card">
              <h2>Run controls</h2>
              {done || missing ? (
                <button className="button button--secondary" onClick={reset} type="button">
                  <RotateCcw size={15} /> New simulation
                </button>
              ) : (
                <>
                  <label className="crud-seed">Simulation seed
                    <input value={seed} inputMode="numeric" disabled={busy || next > 0}
                      onChange={(e) => setSeed(e.target.value)} aria-invalid={!valid} />
                  </label>
                  {!valid && <p role="alert">Enter an integer from 0 to 2147483647.</p>}
                  {next <= 4 && <label className="crud-consent">
                    <input type="checkbox" checked={confirmed} disabled={busy}
                      onChange={(e) => setConfirmed(e.target.checked)} />
                    <span>I confirm deletion of this demo session only.</span>
                  </label>}
                  <button type="button" className="button button--primary"
                    disabled={!valid || busy || (!confirmed && next <= 4)}
                    onClick={() => void demo.run(Number(seed), true)}>
                    <Play size={15} /> {next ? "Run remaining steps" : "Run CRUD simulation"}
                  </button>
                  <button type="button" className="button button--secondary"
                    disabled={!valid || busy || (next === 4 && !confirmed)}
                    onClick={() => void demo.run(Number(seed), false)}>
                    Next step · {steps[next]?.[0]}
                  </button>
                </>
              )}
            </section>
            <section className="surface-card">
              <h2>Session snapshot</h2>
              <dl>
                <dt>Session ID</dt><dd>{id || "Assigned on creation"}</dd>
                <dt>Environment</dt><dd>{record?.environment ?? "—"}</dd>
                <dt>Original notes</dt><dd>{before?.notes ?? "—"}</dd>
                <dt>Updated notes</dt><dd>{after?.notes ?? "—"}</dd>
              </dl>
            </section>
          </div>
        </div>
      )}
    </>
  );
}
