import { useState } from "react";
import {
  Activity,
  ArrowUpRight,
  Boxes,
  ClipboardList,
  Database,
  Eye,
  RefreshCw,
  ShieldAlert,
  SlidersHorizontal,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import {
  Alert,
  EmptyState,
  LoadingState,
  MetricCard,
  PageHeader,
  StatusPill,
} from "../components/Primitives";
import { SimulationControls } from "../components/SimulationControls";
import { getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/useAuth";
import {
  useAnalyticsOverview,
  useOperationOutcomesAnalytics,
} from "../hooks/useOperational";
import { useHealth, useSimulationStatus } from "../hooks/useSystem";

const OUTCOME_COLORS: Record<string, string> = {
  Success: "#14877d",
  Failure: "#d77d55",
  Timeout: "#d7a940",
  "In Progress": "#4b83c3",
};

function formatTimestamp(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function OverviewPage() {
  const [controlsOpen, setControlsOpen] = useState(false);
  const { user, isAdmin } = useAuth();
  const status = useSimulationStatus();
  const health = useHealth();
  const overview = useAnalyticsOverview();
  const outcomes = useOperationOutcomesAnalytics();

  const ov = overview.data;
  const pieData = (outcomes.data?.by_status ?? []).filter((item) => item.count > 0);

  const metrics = [
    {
      label: "Total sessions",
      value: overview.isLoading ? "—" : (ov?.total_sessions ?? status.data?.counts.sessions ?? 0),
      footnote: ov ? `${ov.active_sessions} active · MySQL` : "MySQL session lifecycle",
      icon: <Activity size={18} />,
      tone: "teal" as const,
    },
    {
      label: "Tasks (active / total)",
      value: overview.isLoading ? "—" : ov ? `${ov.active_tasks} / ${ov.total_tasks}` : "—",
      footnote: ov ? `${ov.completed_tasks} completed · ${ov.failed_tasks} failed` : "MySQL task queue",
      icon: <ClipboardList size={18} />,
      tone: "blue" as const,
    },
    {
      label: "Completed operations",
      value: overview.isLoading ? "—" : (ov?.completed_operations ?? "—"),
      footnote:
        ov?.overall_success_rate != null
          ? `${ov.overall_success_rate}% success across ${ov.total_operations} ops`
          : "MySQL robotic actuation",
      icon: <Boxes size={18} />,
      tone: "violet" as const,
    },
    {
      label: "Open system events",
      value: overview.isLoading ? "—" : (ov?.open_system_events ?? "—"),
      footnote: ov ? `${ov.total_system_events} total diagnostic logs` : "MySQL fault & event log",
      icon: <ShieldAlert size={18} />,
      tone: "amber" as const,
    },
    {
      label: "Avg. detection confidence",
      value: overview.isLoading
        ? "—"
        : ov?.avg_detection_confidence != null
          ? `${(ov.avg_detection_confidence * 100).toFixed(1)}%`
          : "—",
      footnote: ov
        ? `${ov.total_detections.toLocaleString()} MongoDB observations`
        : "MongoDB vision detections",
      icon: <Eye size={18} />,
      tone: "blue" as const,
    },
  ];

  const isRefreshing =
    status.isFetching || health.isFetching || overview.isFetching || outcomes.isFetching;

  return (
    <>
      <PageHeader
        description={
          isAdmin
            ? `Signed in as ${user?.full_name} (ADMIN) — full simulation generation, purge controls, operational analytics, and security audit access enabled.`
            : `Signed in as ${user?.full_name} (OPERATOR) — monitoring, operational analytics, and non-destructive simulation generation enabled.`
        }
        title="Operations overview"
        actions={
          <>
            <button
              className="button button--secondary"
              disabled={isRefreshing}
              onClick={() => {
                void status.refetch();
                void health.refetch();
                void overview.refetch();
                void outcomes.refetch();
              }}
              type="button"
            >
              <RefreshCw size={16} className={isRefreshing ? "spin" : ""} />
              Refresh
            </button>
            <button
              className="button button--primary"
              onClick={() => setControlsOpen(true)}
              type="button"
            >
              <SlidersHorizontal size={16} />
              Simulation controls
            </button>
          </>
        }
      />

      {status.isError ? (
        <Alert title="Simulation status unavailable">
          {getApiErrorMessage(status.error)}
        </Alert>
      ) : null}

      <section aria-label="Simulation dataset metrics" className="metrics-grid">
        {metrics.map((metric) => (
          <MetricCard
            footnote={metric.footnote}
            icon={metric.icon}
            key={metric.label}
            label={metric.label}
            tone={metric.tone}
            value={metric.value}
          />
        ))}
      </section>

      <div className="overview-grid">
        <section className="surface-card dataset-card">
          <div className="section-heading">
            <div>
              <p className="eyebrow">CURRENT ENVIRONMENT</p>
              <h2>Simulation status</h2>
            </div>
            <span className="section-icon">
              <Database size={18} />
            </span>
          </div>
          {status.isLoading ? (
            <LoadingState label="Reading simulation status" />
          ) : status.isError ? (
            <EmptyState title="Status could not be loaded">
              Check the backend connection and refresh this view.
            </EmptyState>
          ) : status.data ? (
            <>
              <div className="status-summary">
                <div>
                  <span className="data-label">Simulation mode</span>
                  <StatusPill label={status.data.mode} status="healthy" />
                </div>
                <div>
                  <span className="data-label">Active seed</span>
                  <strong className="data-value">{status.data.active_seed}</strong>
                </div>
                <div>
                  <span className="data-label">Backend</span>
                  {health.isLoading ? (
                    <StatusPill label="Checking" status="unknown" />
                  ) : health.isError ? (
                    <StatusPill label="Unavailable" status="unhealthy" />
                  ) : (
                    <StatusPill
                      label={health.data?.status ?? "Unknown"}
                      status={health.data?.status ?? "unknown"}
                    />
                  )}
                </div>
              </div>
              <div className="record-breakdown">
                {Object.entries(status.data.counts).map(([label, value]) => (
                  <div className="record-breakdown__row" key={label}>
                    <span>{label.replace("_", " ")}</span>
                    <strong>{value.toLocaleString()}</strong>
                  </div>
                ))}
              </div>
              <p className="updated-note">
                Status refreshed{" "}
                {status.dataUpdatedAt
                  ? new Date(status.dataUpdatedAt).toLocaleTimeString()
                  : "—"}
              </p>
            </>
          ) : (
            <EmptyState title="No simulation status">
              The backend has not returned a status record.
            </EmptyState>
          )}
        </section>

        <section className="surface-card insight-card">
          <div className="section-heading">
            <div>
              <p className="eyebrow">OPERATIONAL REPORTING</p>
              <h2>Outcomes &amp; recent activity</h2>
            </div>
            <span className="section-icon section-icon--blue">
              <Activity size={18} />
            </span>
          </div>
          <div className="overview-lower-grid">
            <section className="overview-widget">
              <div className="overview-widget__heading">
                <div>
                  <h3>Operation outcomes</h3>
                  <p>Success, failure, and timeout distribution</p>
                </div>
                <Link className="text-link" to="/analytics">
                  Analytics <ArrowUpRight size={14} />
                </Link>
              </div>
              <div className="overview-chart">
                {pieData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={pieData}
                        dataKey="count"
                        nameKey="name"
                        innerRadius="42%"
                        outerRadius="72%"
                      >
                        {pieData.map((entry) => (
                          <Cell
                            fill={OUTCOME_COLORS[entry.name] ?? "#6e7c89"}
                            key={entry.name}
                          />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="overview-chart__empty">
                    {outcomes.isLoading
                      ? "Loading operation outcomes…"
                      : "Generate simulated data to view outcome ratios"}
                  </div>
                )}
              </div>
              <div className="chart-legend">
                <span><i className="legend-dot legend-dot--success" /> Success</span>
                <span><i className="legend-dot legend-dot--failure" /> Failure</span>
                <span><i className="legend-dot legend-dot--timeout" /> Timeout</span>
              </div>
            </section>
            <section className="overview-widget">
              <div className="overview-widget__heading">
                <div>
                  <h3>Recent activity</h3>
                  <p>Latest tasks and system events</p>
                </div>
                <span className="record-count">
                  {ov?.recent_activity.length ?? 0} items
                </span>
              </div>
              {overview.isLoading ? (
                <LoadingState label="Loading recent activity" />
              ) : ov && ov.recent_activity.length > 0 ? (
                <ul className="activity-feed">
                  {ov.recent_activity.slice(0, 5).map((item) => (
                    <li className="activity-feed__item" key={`${item.item_type}-${item.item_id}`}>
                      <div>
                        <strong>{item.title}</strong>
                        <span>{formatTimestamp(item.timestamp)}</span>
                      </div>
                      <StatusPill status={item.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="activity-empty">
                  <Activity size={19} />
                  <strong>No activity recorded yet</strong>
                  <span>Use Simulation controls to generate a dataset.</span>
                </div>
              )}
              <Link className="text-link" to="/events">
                Open system events <ArrowUpRight size={15} />
              </Link>
            </section>
          </div>
        </section>
      </div>
      <SimulationControls
        onClose={() => setControlsOpen(false)}
        open={controlsOpen}
      />
    </>
  );
}
