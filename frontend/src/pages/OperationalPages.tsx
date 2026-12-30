import { useMemo, useState, type ReactNode } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Boxes,
  CalendarDays,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Cpu,
  Download,
  Eye,
  Filter,
  GitBranch,
  Info,
  Lightbulb,
  LoaderCircle,
  Radio,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  Sprout,
  X,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getApiErrorMessage } from "../api/client";
import {
  Alert,
  EmptyState,
  LoadingState,
  PageHeader,
  StatusPill,
} from "../components/Primitives";
import { SimulationControls } from "../components/SimulationControls";
import {
  useAIModels,
  useAnalyticsOverview,
  useDecisions,
  useDetections,
  useDevices,
  useGenerateAnalyticsAISummary,
  useOperationOutcomesAnalytics,
  useOperations,
  useProduceClassesAnalytics,
  useSessionDetail,
  useSessions,
  useSystemEvents,
  useTaskDetail,
  useTasks,
  useUpdateSystemEventStatus,
} from "../hooks/useOperational";
import type {
  DecisionItem,
  DetectionItem,
  ResolutionStatus,
  TaskItem,
} from "../types/api";

type ModuleKey =
  | "sessions"
  | "tasks"
  | "detections"
  | "operations"
  | "decisions"
  | "events"
  | "analytics"
  | "registry";

interface PageMeta {
  title: string;
  description: string;
  icon: typeof Activity;
}

const pageMeta: Record<ModuleKey, PageMeta> = {
  sessions: {
    title: "Sessions explorer",
    description: "Inspect operational sessions, environments, and lifecycle status.",
    icon: Radio,
  },
  tasks: {
    title: "Task management",
    description: "Track task queues, priorities, and execution lifecycles.",
    icon: ClipboardList,
  },
  detections: {
    title: "Vision & detections",
    description: "Inspect spatial observations and their AI inference metadata.",
    icon: Eye,
  },
  operations: {
    title: "Operations & actuation",
    description: "Review operation execution, outcomes, and duration analysis.",
    icon: GitBranch,
  },
  decisions: {
    title: "Operational decisions",
    description: "Review action selection and the rationale behind each decision.",
    icon: Sprout,
  },
  events: {
    title: "System events & diagnostics",
    description: "Monitor event severity, device context, and resolution progress.",
    icon: ShieldAlert,
  },
  analytics: {
    title: "Analytics & reporting",
    description: "Explore simulated produce classifications and operation performance.",
    icon: BarChart3,
  },
  registry: {
    title: "Equipment & model registry",
    description: "Inspect registered handling devices and AI model versions.",
    icon: Cpu,
  },
};

const columns: Record<ModuleKey, string[]> = {
  sessions: [
    "Session ID",
    "Environment",
    "Start time",
    "End time",
    "Duration",
    "Status",
    "Notes",
  ],
  tasks: [
    "Task ID",
    "Type",
    "Target",
    "Priority",
    "Status",
    "Created",
    "Duration",
    "Session",
  ],
  detections: [
    "Detection ID",
    "Observed",
    "Class",
    "Confidence",
    "Bounding box",
    "Frame reference",
    "Model",
    "Device",
  ],
  operations: [
    "Operation ID",
    "Task",
    "Device",
    "Operation type",
    "Started",
    "Duration",
    "Outcome",
    "Result",
  ],
  decisions: [
    "Decision ID",
    "Decision time",
    "Type",
    "Selected action",
    "Rationale",
    "Session",
    "Task",
  ],
  events: [
    "Event ID",
    "Event time",
    "Severity",
    "Description",
    "Device",
    "Operation",
    "Resolution",
    "Actions",
  ],
  analytics: [],
  registry: [],
};

const OUTCOME_COLORS: Record<string, string> = {
  Success: "#14877d",
  Failure: "#d77d55",
  Timeout: "#d7a940",
  "In Progress": "#4b83c3",
};

function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return "—";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const mins = Math.floor(seconds / 60);
  const rem = Math.round(seconds % 60);
  return `${mins}m ${rem}s`;
}

function shortId(id: string | null | undefined): string {
  if (!id) return "—";
  return id.length > 18 ? `${id.slice(0, 16)}…` : id;
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
  hint,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: string[];
  hint?: string;
}) {
  return (
    <label className="data-filter">
      <span>{label}</span>
      <span className="data-filter__select">
        <select
          aria-label={label}
          onChange={(event) => onChange(event.target.value)}
          value={value}
        >
          <option value="">All {label.toLowerCase()}</option>
          {options.map((option) => (
            <option key={option} value={option}>
              {option.replace(/_/g, " ")}
            </option>
          ))}
        </select>
        <ChevronDown size={14} aria-hidden="true" />
      </span>
      {hint ? <small>{hint}</small> : null}
    </label>
  );
}

function FilterSearch({
  label = "Search records",
  placeholder = "Filter...",
  value,
  onChange,
}: {
  label?: string;
  placeholder?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="data-filter data-filter--search">
      <span>{label}</span>
      <span className="data-filter__search">
        <Search size={15} aria-hidden="true" />
        <input
          aria-label={label}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          type="search"
          value={value}
        />
      </span>
    </label>
  );
}

function FilterBar({
  children,
  countLabel,
  hasActiveFilters,
  onClear,
}: {
  children: ReactNode;
  countLabel: string;
  hasActiveFilters: boolean;
  onClear: () => void;
}) {
  return (
    <section className="filter-bar" aria-label="Page filters">
      <div className="filter-bar__fields">{children}</div>
      <div className="filter-bar__footer">
        <span>
          <Filter size={14} aria-hidden="true" />
          {countLabel}
        </span>
        <button
          className="button button--text"
          disabled={!hasActiveFilters}
          onClick={onClear}
          type="button"
        >
          Clear filters
        </button>
      </div>
    </section>
  );
}

function TableCard({
  module,
  columnLabels,
  title = "Records",
  description = "Operational records returned by the backend.",
  children,
  isLoading = false,
  isEmpty = false,
  total = 0,
  limit = 25,
  offset = 0,
  onLimitChange,
  onOffsetChange,
  onRefresh,
  refreshing = false,
  emptyTitle = "No records found",
  emptyMessage = "No matching records were returned. Use Simulation controls to generate data or adjust filters.",
  showPagination = true,
}: {
  module: ModuleKey;
  columnLabels?: string[];
  title?: string;
  description?: string;
  children?: ReactNode;
  isLoading?: boolean;
  isEmpty?: boolean;
  total?: number;
  limit?: number;
  offset?: number;
  onLimitChange?: (nextLimit: number) => void;
  onOffsetChange?: (nextOffset: number) => void;
  onRefresh?: () => void;
  refreshing?: boolean;
  emptyTitle?: string;
  emptyMessage?: string;
  showPagination?: boolean;
}) {
  const pageColumns = columnLabels ?? columns[module];
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total / limit));
  const startRow = total === 0 ? 0 : offset + 1;
  const endRow = Math.min(total, offset + limit);

  return (
    <section className="surface-card data-table-card">
      <div className="data-table-heading">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <div className="data-table-heading__actions">
          <span className="record-count">
            {isLoading ? "Loading…" : `${total.toLocaleString()} total`}
          </span>
          {onRefresh ? (
            <button
              aria-label="Refresh records"
              className="icon-button"
              disabled={refreshing}
              onClick={onRefresh}
              title="Refresh"
              type="button"
            >
              <RefreshCw className={refreshing ? "spin" : ""} size={16} />
            </button>
          ) : null}
        </div>
      </div>
      <div className="table-scroll">
        <table className="data-table data-table--live">
          <thead>
            <tr>
              {pageColumns.map((column) => (
                <th key={column} scope="col">{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>{children}</tbody>
        </table>
        {isLoading ? (
          <div className="table-empty">
            <LoadingState label="Loading records from backend" />
          </div>
        ) : isEmpty ? (
          <div className="table-empty">
            <EmptyState title={emptyTitle}>{emptyMessage}</EmptyState>
          </div>
        ) : null}
      </div>
      {showPagination ? (
        <div className="pagination">
          <span>
            {total === 0
              ? "0 records"
              : `Showing ${startRow}–${endRow} of ${total.toLocaleString()}`}
          </span>
          <div>
            <label>
              Rows per page
              <select
                aria-label="Rows per page"
                onChange={(event) => onLimitChange?.(Number(event.target.value))}
                value={String(limit)}
              >
                <option value="10">10</option>
                <option value="25">25</option>
                <option value="50">50</option>
              </select>
            </label>
            <button
              aria-label="Previous page"
              className="icon-button"
              disabled={offset <= 0 || isLoading}
              onClick={() => onOffsetChange?.(Math.max(0, offset - limit))}
              type="button"
            >
              <ChevronLeft size={16} />
            </button>
            <span className="pagination__page">
              {currentPage}/{totalPages}
            </span>
            <button
              aria-label="Next page"
              className="icon-button"
              disabled={offset + limit >= total || isLoading}
              onClick={() => onOffsetChange?.(offset + limit)}
              type="button"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function ChartPanel({
  title,
  subtitle,
  children,
  isLoading = false,
  isEmpty = false,
  className = "",
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  isLoading?: boolean;
  isEmpty?: boolean;
  className?: string;
}) {
  return (
    <section className={`surface-card chart-panel ${className}`}>
      <div className="chart-panel__heading">
        <div>
          <h2>{title}</h2>
          <p>{subtitle}</p>
        </div>
      </div>
      <div className="chart-panel__canvas">{children}</div>
      {isLoading || isEmpty ? (
        <div className="chart-empty">
          <BarChart3 size={18} aria-hidden="true" />
          <span>
            {isLoading
              ? "Loading analytics data…"
              : "No analytics records yet. Generate simulated data to populate."}
          </span>
        </div>
      ) : null}
    </section>
  );
}

function DetailSurface({
  title,
  subtitle,
  onClose,
  children,
  mode = "drawer",
}: {
  title: string;
  subtitle: string;
  onClose: () => void;
  children: ReactNode;
  mode?: "drawer" | "modal";
}) {
  return (
    <div className={`detail-overlay detail-overlay--${mode}`} onMouseDown={onClose}>
      <section
        aria-label={title}
        aria-modal="true"
        className={`detail-surface detail-surface--${mode}`}
        onMouseDown={(event) => event.stopPropagation()}
        role="dialog"
      >
        <header className="detail-surface__header">
          <div>
            <p className="eyebrow">RECORD INSPECTOR</p>
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </div>
          <button aria-label="Close details" className="icon-button" onClick={onClose} type="button">
            <X size={18} />
          </button>
        </header>
        <div className="detail-surface__body">{children}</div>
      </section>
    </div>
  );
}

function EmptyDetail({ message }: { message: string }) {
  return (
    <div className="detail-empty">
      <span><Info size={19} /></span>
      <strong>No record selected</strong>
      <p>{message}</p>
    </div>
  );
}

function ModuleHeader({
  module,
  actions,
}: {
  module: ModuleKey;
  actions?: ReactNode;
}) {
  const { title, description } = pageMeta[module];
  return <PageHeader description={description} title={title} actions={actions} />;
}

function SessionsPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [environment, setEnvironment] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const queryParams = useMemo(
    () => ({
      status: statusFilter || undefined,
      environment: environment.trim() || undefined,
      date_from: dateFrom ? `${dateFrom}T00:00:00` : undefined,
      date_to: dateTo ? `${dateTo}T23:59:59` : undefined,
      limit,
      offset,
    }),
    [statusFilter, environment, dateFrom, dateTo, limit, offset],
  );

  const sessions = useSessions(queryParams);
  const detail = useSessionDetail(selectedId);
  const items = sessions.data?.items ?? [];
  const total = sessions.data?.total ?? 0;

  const hasFilters = Boolean(statusFilter || environment || dateFrom || dateTo);
  const clearFilters = () => {
    setStatusFilter("");
    setEnvironment("");
    setDateFrom("");
    setDateTo("");
    setOffset(0);
  };

  return (
    <>
      <ModuleHeader
        actions={
          <button
            className="button button--secondary"
            disabled={sessions.isFetching}
            onClick={() => void sessions.refetch()}
            type="button"
          >
            <RefreshCw size={15} className={sessions.isFetching ? "spin" : ""} /> Refresh
          </button>
        }
        module="sessions"
      />
      {sessions.isError ? (
        <Alert title="Failed to load sessions">{getApiErrorMessage(sessions.error)}</Alert>
      ) : null}
      <FilterBar
        countLabel={`${total.toLocaleString()} matching sessions`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Status"
          onChange={(v) => {
            setStatusFilter(v);
            setOffset(0);
          }}
          options={["INITIALIZING", "ACTIVE", "PAUSED", "COMPLETED", "ABORTED"]}
          value={statusFilter}
        />
        <label className="data-filter">
          <span>Environment</span>
          <span className="data-filter__search">
            <Search size={15} />
            <input
              onChange={(e) => {
                setEnvironment(e.target.value);
                setOffset(0);
              }}
              placeholder="e.g. Sorting Bay"
              type="search"
              value={environment}
            />
          </span>
        </label>
        <label className="data-filter">
          <span>Date from</span>
          <span className="data-filter__search">
            <CalendarDays size={15} />
            <input
              aria-label="Date from"
              onChange={(e) => {
                setDateFrom(e.target.value);
                setOffset(0);
              }}
              type="date"
              value={dateFrom}
            />
          </span>
        </label>
        <label className="data-filter">
          <span>Date to</span>
          <span className="data-filter__search">
            <CalendarDays size={15} />
            <input
              aria-label="Date to"
              onChange={(e) => {
                setDateTo(e.target.value);
                setOffset(0);
              }}
              type="date"
              value={dateTo}
            />
          </span>
        </label>
      </FilterBar>
      <TableCard
        description="Click any session row to inspect linked tasks and autonomous decisions."
        isEmpty={!sessions.isLoading && items.length === 0}
        isLoading={sessions.isLoading}
        limit={limit}
        module="sessions"
        offset={offset}
        onLimitChange={(next) => {
          setLimit(next);
          setOffset(0);
        }}
        onOffsetChange={setOffset}
        onRefresh={() => void sessions.refetch()}
        refreshing={sessions.isFetching}
        title="All sessions"
        total={total}
      >
        {items.map((sess) => (
          <tr
            className="clickable-row"
            key={sess.session_id}
            onClick={() => setSelectedId(sess.session_id)}
          >
            <td><code>{shortId(sess.session_id)}</code></td>
            <td><strong>{sess.environment}</strong></td>
            <td>{formatDateTime(sess.start_time)}</td>
            <td>{formatDateTime(sess.end_time)}</td>
            <td>{formatDuration(sess.duration_seconds)}</td>
            <td><StatusPill status={sess.session_status} /></td>
            <td className="cell-truncate" title={sess.notes ?? undefined}>{sess.notes ?? "—"}</td>
          </tr>
        ))}
      </TableCard>
      {selectedId ? (
        <DetailSurface
          onClose={() => setSelectedId(null)}
          subtitle={`Session ID: ${selectedId}`}
          title="Session details"
        >
          {detail.isLoading ? (
            <LoadingState label="Loading session details" />
          ) : detail.isError ? (
            <Alert title="Failed to load session detail">{getApiErrorMessage(detail.error)}</Alert>
          ) : detail.data ? (
            <>
              <div className="detail-metric-grid detail-metric-grid--4">
                <div><span>Tasks</span><strong>{detail.data.task_count}</strong></div>
                <div><span>Operations</span><strong>{detail.data.operation_count}</strong></div>
                <div><span>Decisions</span><strong>{detail.data.decision_count}</strong></div>
                <div><span>Detections</span><strong>{detail.data.detection_count}</strong></div>
              </div>
              <div className="audit-block">
                <span>Environment &amp; Status</span>
                <p>
                  {detail.data.environment} · <StatusPill status={detail.data.session_status} /> ·{" "}
                  Duration {formatDuration(detail.data.duration_seconds)}
                </p>
                <span>Notes</span>
                <p>{detail.data.notes ?? "—"}</p>
              </div>
              <div className="audit-block">
                <span>Linked tasks ({detail.data.tasks.length})</span>
                {detail.data.tasks.length === 0 ? (
                  <p>No tasks recorded for this session.</p>
                ) : (
                  <ul className="detail-list">
                    {detail.data.tasks.slice(0, 12).map((t) => (
                      <li key={t.task_id}>
                        <code>{shortId(t.task_id)}</code>
                        <span>{t.task_type.replace(/_/g, " ")}</span>
                        <StatusPill status={t.task_status} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          ) : (
            <EmptyDetail message="Session not found." />
          )}
        </DetailSurface>
      ) : null}
    </>
  );
}

function priorityClass(priority: string): string {
  switch (priority) {
    case "LOW":
      return "priority-pill priority-pill--low";
    case "HIGH":
      return "priority-pill priority-pill--high";
    case "CRITICAL":
      return "priority-pill priority-pill--critical";
    default:
      return "priority-pill priority-pill--medium";
  }
}

const boardPageSize = 200;

function TasksPage() {
  const [view, setView] = useState<"list" | "board">("list");
  const [taskStatus, setTaskStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [taskType, setTaskType] = useState("");
  const [search, setSearch] = useState("");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);

  const queryParams = useMemo(
    () => ({
      task_status: taskStatus || undefined,
      priority: priority || undefined,
      task_type: taskType || undefined,
      search: search.trim() || undefined,
      limit: view === "board" ? boardPageSize : limit,
      offset,
    }),
    [taskStatus, priority, taskType, search, limit, offset, view],
  );

  const tasks = useTasks(queryParams);
  const taskDetail = useTaskDetail(selectedTaskId);
  const items = useMemo(() => tasks.data?.items ?? [], [tasks.data?.items]);
  const total = tasks.data?.total ?? 0;

  const groupedTasks = useMemo(() => {
    const lanes: Record<string, TaskItem[]> = {
      PENDING: [],
      IN_PROGRESS: [],
      COMPLETED: [],
      FAILED: [],
      CANCELLED: [],
    };
    for (const item of items) {
      if (lanes[item.task_status]) {
        lanes[item.task_status].push(item);
      }
    }
    return lanes;
  }, [items]);

  const hasFilters = Boolean(taskStatus || priority || taskType || search);
  const clearFilters = () => {
    setTaskStatus("");
    setPriority("");
    setTaskType("");
    setSearch("");
    setOffset(0);
  };

  const timelineItem = taskDetail.data ?? items[0] ?? null;

  return (
    <>
      <ModuleHeader
        actions={
          <>
            <button
              className="button button--secondary"
              disabled={tasks.isFetching}
              onClick={() => void tasks.refetch()}
              type="button"
            >
              <RefreshCw size={15} className={tasks.isFetching ? "spin" : ""} /> Refresh
            </button>
            <div className="segmented-control" aria-label="Task view">
              <button
                aria-pressed={view === "list"}
                className={view === "list" ? "selected" : ""}
                onClick={() => { setView("list"); setOffset(0); }}
                type="button"
              >
                <ClipboardList size={15} /> List
              </button>
              <button
                aria-pressed={view === "board"}
                className={view === "board" ? "selected" : ""}
                onClick={() => { setView("board"); setOffset(0); }}
                type="button"
              >
                <Boxes size={15} /> Board
              </button>
            </div>
          </>
        }
        module="tasks"
      />
      {tasks.isError ? (
        <Alert title="Failed to load tasks">{getApiErrorMessage(tasks.error)}</Alert>
      ) : null}
      <FilterBar
        countLabel={`${total.toLocaleString()} matching tasks`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Task status"
          onChange={(v) => {
            setTaskStatus(v);
            setOffset(0);
          }}
          options={["PENDING", "IN_PROGRESS", "COMPLETED", "FAILED", "CANCELLED"]}
          value={taskStatus}
        />
        <FilterSelect
          label="Priority"
          onChange={(v) => {
            setPriority(v);
            setOffset(0);
          }}
          options={["LOW", "MEDIUM", "HIGH", "CRITICAL"]}
          value={priority}
        />
        <FilterSelect
          label="Task type"
          onChange={(v) => {
            setTaskType(v);
            setOffset(0);
          }}
          options={[
            "CONVEYOR_INSPECTION",
            "QUALITY_GRADING",
            "BIN_PICK_AND_PLACE",
            "CRATE_TRANSPORT",
          ]}
          value={taskType}
        />
        <FilterSearch
          label="Search task or session"
          placeholder="Task ID, session ID, or tray..."
          value={search}
          onChange={(v) => {
            setSearch(v);
            setOffset(0);
          }}
        />
      </FilterBar>
      <div className="priority-scale" aria-label="Task priority indicator key">
        <strong>Priority</strong>
        <span className="priority-pill priority-pill--low">Low</span>
        <span className="priority-pill priority-pill--medium">Medium</span>
        <span className="priority-pill priority-pill--high">High</span>
        <span className="priority-pill priority-pill--critical">Critical</span>
      </div>
      {view === "list" ? (
        <TableCard
          description="Click any task to inspect linked operations and autonomous decision rationale."
          isEmpty={!tasks.isLoading && items.length === 0}
          isLoading={tasks.isLoading}
          limit={limit}
          module="tasks"
          offset={offset}
          onLimitChange={(next) => {
            setLimit(next);
            setOffset(0);
          }}
          onOffsetChange={setOffset}
          onRefresh={() => void tasks.refetch()}
          refreshing={tasks.isFetching}
          title="Task queue"
          total={total}
        >
          {items.map((task) => (
            <tr
              className="clickable-row"
              key={task.task_id}
              onClick={() => setSelectedTaskId(task.task_id)}
            >
              <td><code>{shortId(task.task_id)}</code></td>
              <td>{task.task_type.replace(/_/g, " ")}</td>
              <td className="cell-truncate" title={task.target_description ?? undefined}>
                {task.target_description ?? "—"}
              </td>
              <td><span className={priorityClass(task.priority)}>{task.priority}</span></td>
              <td><StatusPill status={task.task_status} /></td>
              <td>{formatDateTime(task.creation_time)}</td>
              <td>{formatDuration(task.duration_seconds)}</td>
              <td><code>{shortId(task.session_id)}</code></td>
            </tr>
          ))}
        </TableCard>
      ) : (
        <div>
          <nav className="pagination" aria-label="Task board pages">
            <span aria-live="polite">
              {tasks.isFetching ? "Loading tasks" : total === 0 ? "No matching tasks" :
                `Showing ${offset + 1} to ${offset + items.length} of ${total} tasks`}
            </span>
            <div>
              <button aria-label="Previous board page" className="icon-button"
                disabled={offset === 0 || tasks.isFetching}
                onClick={() => setOffset(Math.max(0, offset - boardPageSize))} type="button">
                <ChevronLeft size={16} />
              </button>
              <button aria-label="Next board page" className="icon-button"
                disabled={offset + boardPageSize >= total || tasks.isFetching}
                onClick={() => setOffset(offset + boardPageSize)} type="button">
                <ChevronRight size={16} />
              </button>
            </div>
          </nav>
          <section className="task-board" aria-label="Tasks by status">
            {Object.keys(groupedTasks).map((laneStatus) => {
              const laneItems = groupedTasks[laneStatus] ?? [];
              return (
                <div className="task-lane" key={laneStatus}>
                  <header>
                    <span>{laneStatus.replace(/_/g, " ")}</span>
                    <span className="lane-count">{laneItems.length}</span>
                  </header>
                  {tasks.isLoading ? (
                    <div className="task-lane__empty">
                      <LoadingState label="Loading" />
                    </div>
                  ) : laneItems.length === 0 ? (
                    <div className="task-lane__empty">
                      <ClipboardList size={18} />
                      <span>No {laneStatus.toLowerCase().replace(/_/g, " ")} tasks.</span>
                    </div>
                  ) : (
                    <div className="task-lane__cards">
                      {laneItems.map((task) => (
                        <button
                          className="task-card"
                          key={task.task_id}
                          onClick={() => setSelectedTaskId(task.task_id)}
                          type="button"
                        >
                          <div className="task-card__top">
                            <code>{shortId(task.task_id)}</code>
                            <span className={priorityClass(task.priority)}>{task.priority}</span>
                          </div>
                          <strong>{task.task_type.replace(/_/g, " ")}</strong>
                          <span>{task.target_description ?? "—"}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </section>
        </div>
      )}
      <section className="surface-card timeline-card">
        <div className="data-table-heading">
          <div>
            <h2>Task timeline</h2>
            <p>Creation, start, and completion checkpoints for {timelineItem ? timelineItem.task_id : "latest task"}.</p>
          </div>
          <StatusPill
            label={timelineItem ? timelineItem.task_status.replace(/_/g, " ") : "No tasks"}
            status={timelineItem ? timelineItem.task_status : "unknown"}
          />
        </div>
        {timelineItem ? (
          <div className="timeline-live">
            <div><span>Created</span><strong>{formatDateTime(timelineItem.creation_time)}</strong></div>
            <div><span>Started</span><strong>{formatDateTime(timelineItem.start_time)}</strong></div>
            <div><span>Completed</span><strong>{formatDateTime(timelineItem.end_time)}</strong></div>
            <div><span>Duration</span><strong>{formatDuration(timelineItem.duration_seconds)}</strong></div>
          </div>
        ) : (
          <div className="timeline-empty">
            <span className="timeline-track" aria-hidden="true"><i /><i /><i /></span>
            <span>Generate simulated data to inspect task lifecycle checkpoints.</span>
          </div>
        )}
      </section>
      {selectedTaskId ? (
        <DetailSurface
          onClose={() => setSelectedTaskId(null)}
          subtitle={`Task ID: ${selectedTaskId}`}
          title="Task details"
        >
          {taskDetail.isLoading ? (
            <LoadingState label="Loading task detail" />
          ) : taskDetail.isError ? (
            <Alert title="Failed to load task detail">{getApiErrorMessage(taskDetail.error)}</Alert>
          ) : taskDetail.data ? (
            <>
              <div className="audit-block">
                <span>Task target &amp; status</span>
                <p>
                  <strong>{taskDetail.data.task_type.replace(/_/g, " ")}</strong> ·{" "}
                  <StatusPill status={taskDetail.data.task_status} /> ·{" "}
                  <span className={priorityClass(taskDetail.data.priority)}>
                    {taskDetail.data.priority}
                  </span>
                </p>
                <p>{taskDetail.data.target_description ?? "—"}</p>
                <span>Lifecycle timestamps</span>
                <p>
                  Created: {formatDateTime(taskDetail.data.creation_time)} | Started:{" "}
                  {formatDateTime(taskDetail.data.start_time)} | Ended:{" "}
                  {formatDateTime(taskDetail.data.end_time)}
                </p>
              </div>
              <div className="audit-block">
                <span>Autonomous decision</span>
                {taskDetail.data.decision ? (
                  <p>
                    <strong>{taskDetail.data.decision.decision_type}</strong> →{" "}
                    <code>{taskDetail.data.decision.selected_action}</code>
                    <br />
                    {taskDetail.data.decision.rationale}
                  </p>
                ) : (
                  <p>No linked decision recorded.</p>
                )}
              </div>
              <div className="audit-block">
                <span>Linked operations ({taskDetail.data.operations.length})</span>
                {taskDetail.data.operations.length === 0 ? (
                  <p>No operations recorded.</p>
                ) : (
                  <ul className="detail-list">
                    {taskDetail.data.operations.map((op) => (
                      <li key={op.operation_id}>
                        <code>{op.operation_type}</code>
                        <span>{op.device_id}</span>
                        <StatusPill status={op.operation_status} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          ) : (
            <EmptyDetail message="Task not found." />
          )}
        </DetailSurface>
      ) : null}
    </>
  );
}

function SpatialBoundingBoxSvg({ detection }: { detection: DetectionItem }) {
  const { ymin, xmin, ymax, xmax } = detection.bounding_box;
  const x = Math.max(0, Math.min(1, xmin)) * 100;
  const y = Math.max(0, Math.min(1, ymin)) * 100;
  const width = Math.max(2, Math.min(100 - x, (xmax - xmin) * 100));
  const height = Math.max(2, Math.min(100 - y, (ymax - ymin) * 100));
  const stroke =
    detection.confidence_score >= 0.8
      ? "#0e827a"
      : detection.confidence_score >= 0.6
        ? "#c98b18"
        : "#c94c41";

  return (
    <svg
      aria-label={`Bounding box for ${detection.class_label}`}
      className="spatial-svg"
      viewBox="0 0 100 100"
    >
      <rect
        fill="rgba(14, 130, 122, 0.14)"
        height={height}
        rx="1.5"
        stroke={stroke}
        strokeWidth="1.4"
        width={width}
        x={x}
        y={y}
      />
      <text fill={stroke} fontSize="4.2" fontWeight="700" x={Math.min(x, 60)} y={Math.max(5, y - 1.5)}>
        {detection.class_label} ({(detection.confidence_score * 100).toFixed(0)}%)
      </text>
    </svg>
  );
}

function DetectionsPage() {
  const [classLabel, setClassLabel] = useState("");
  const [minConfidence, setMinConfidence] = useState(0);
  const [sessionId, setSessionId] = useState("");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);
  const [selectedDetection, setSelectedDetection] = useState<DetectionItem | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);

  const queryParams = useMemo(
    () => ({
      class_label: classLabel || undefined,
      min_confidence: minConfidence > 0 ? minConfidence : undefined,
      session_id: sessionId.trim() || undefined,
      limit,
      offset,
    }),
    [classLabel, minConfidence, sessionId, limit, offset],
  );

  const detections = useDetections(queryParams);
  const items = detections.data?.items ?? [];
  const total = detections.data?.total ?? 0;
  const activeDetection = selectedDetection ?? items[0] ?? null;

  const hasFilters = Boolean(classLabel || minConfidence > 0 || sessionId);
  const clearFilters = () => {
    setClassLabel("");
    setMinConfidence(0);
    setSessionId("");
    setOffset(0);
  };

  return (
    <>
      <ModuleHeader
        actions={
          <button
            className="button button--secondary"
            disabled={!activeDetection}
            onClick={() => setPreviewOpen(true)}
            type="button"
          >
            <Eye size={16} /> Spatial preview
          </button>
        }
        module="detections"
      />
      <div className="tracking-notice">
        <Info size={16} aria-hidden="true" />
        Detections represent individual spatial observations. Inter-frame object tracking is not supported.
      </div>
      {detections.isError ? (
        <Alert title="Failed to load detections">{getApiErrorMessage(detections.error)}</Alert>
      ) : null}
      <FilterBar
        countLabel={`${total.toLocaleString()} matching detections in MongoDB`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Class label"
          onChange={(v) => {
            setClassLabel(v);
            setOffset(0);
          }}
          options={[
            "GRADE_A_APPLE",
            "GRADE_B_APPLE",
            "BLEMISHED_APPLE",
            "REJECT_APPLE",
            "GRADE_A_CITRUS",
            "GRADE_B_CITRUS",
          ]}
          value={classLabel}
        />
        <label className="data-filter confidence-filter">
          <span>
            Minimum confidence <strong>{minConfidence.toFixed(2)}</strong>
          </span>
          <input
            aria-label="Minimum confidence"
            max="1"
            min="0"
            onChange={(e) => {
              setMinConfidence(Number(e.target.value));
              setOffset(0);
            }}
            step="0.05"
            type="range"
            value={minConfidence}
          />
          <span className="range-hints"><span>0.00</span><span>1.00</span></span>
        </label>
        <FilterSearch
          label="Session ID"
          placeholder="Filter by session ID..."
          value={sessionId}
          onChange={(v) => {
            setSessionId(v);
            setOffset(0);
          }}
        />
      </FilterBar>
      <div className="detection-layout">
        <TableCard
          description="Click any observation row to inspect its normalized bounding box and AI metadata."
          isEmpty={!detections.isLoading && items.length === 0}
          isLoading={detections.isLoading}
          limit={limit}
          module="detections"
          offset={offset}
          onLimitChange={(next) => {
            setLimit(next);
            setOffset(0);
          }}
          onOffsetChange={setOffset}
          onRefresh={() => void detections.refetch()}
          refreshing={detections.isFetching}
          title="Detection observations"
          total={total}
        >
          {items.map((det) => (
            <tr
              className={`clickable-row ${activeDetection?.detection_id === det.detection_id ? "selected-row" : ""}`}
              key={det.detection_id}
              onClick={() => setSelectedDetection(det)}
            >
              <td><code>{shortId(det.detection_id)}</code></td>
              <td>{formatDateTime(det.detection_time)}</td>
              <td><strong>{det.class_label.replace(/_/g, " ")}</strong></td>
              <td>{(det.confidence_score * 100).toFixed(1)}%</td>
              <td>
                <code>
                  [{det.bounding_box.ymin.toFixed(2)}, {det.bounding_box.xmin.toFixed(2)},{" "}
                  {det.bounding_box.ymax.toFixed(2)}, {det.bounding_box.xmax.toFixed(2)}]
                </code>
              </td>
              <td><code>{det.frame_reference}</code></td>
              <td><code>{det.model_id}</code></td>
              <td><code>{det.device_id}</code></td>
            </tr>
          ))}
        </TableCard>
        <section className="surface-card spatial-card">
          <div className="data-table-heading">
            <div>
              <h2>Spatial preview</h2>
              <p>{activeDetection ? activeDetection.frame_reference : "Normalized box coordinates"}</p>
            </div>
            <span className="section-icon"><Eye size={17} /></span>
          </div>
          <div className="spatial-stage" aria-label="Bounding box preview">
            <div className="spatial-grid" />
            {activeDetection ? (
              <SpatialBoundingBoxSvg detection={activeDetection} />
            ) : (
              <div className="spatial-empty">
                <Eye size={20} />
                <strong>No observation selected</strong>
                <span>Generate simulated data or select a detection row.</span>
              </div>
            )}
            <span className="spatial-axis spatial-axis--x">x 0—1</span>
            <span className="spatial-axis spatial-axis--y">y 0—1</span>
          </div>
          <div className="confidence-legend">
            <span><i className="legend-dot legend-dot--high" /> High ≥ 0.80</span>
            <span><i className="legend-dot legend-dot--medium" /> Medium 0.60–0.79</span>
            <span><i className="legend-dot legend-dot--low" /> Low &lt; 0.60</span>
          </div>
          <div className="confidence-meter">
            <span>Selected observation confidence</span>
            <strong>
              {activeDetection ? `${(activeDetection.confidence_score * 100).toFixed(1)}%` : "—"}
            </strong>
            <div>
              <i
                style={{
                  width: activeDetection ? `${Math.round(activeDetection.confidence_score * 100)}%` : "0%",
                }}
              />
            </div>
            <small>
              {activeDetection
                ? `Model: ${activeDetection.model_id} · Class: ${activeDetection.class_label}`
                : "Select a detection to inspect confidence and AI model metadata."}
            </small>
          </div>
        </section>
      </div>
      {previewOpen && activeDetection ? (
        <DetailSurface
          mode="modal"
          onClose={() => setPreviewOpen(false)}
          subtitle={`Observation ${activeDetection.detection_id} · ${activeDetection.model_id}`}
          title="Detection spatial preview"
        >
          <div className="spatial-stage spatial-stage--modal">
            <div className="spatial-grid" />
            <SpatialBoundingBoxSvg detection={activeDetection} />
          </div>
          <div className="audit-block">
            <span>Extra inference metadata</span>
            <pre className="json-preview">
              {JSON.stringify(activeDetection.extra_metadata ?? {}, null, 2)}
            </pre>
          </div>
        </DetailSurface>
      ) : null}
    </>
  );
}

function OperationsPage() {
  const [operationType, setOperationType] = useState("");
  const [operationStatus, setOperationStatus] = useState("");
  const [deviceId, setDeviceId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);

  const queryParams = useMemo(
    () => ({
      operation_type: operationType || undefined,
      operation_status: operationStatus || undefined,
      device_id: deviceId.trim() || undefined,
      task_id: taskId.trim() || undefined,
      limit,
      offset,
    }),
    [operationType, operationStatus, deviceId, taskId, limit, offset],
  );

  const operations = useOperations(queryParams);
  const outcomes = useOperationOutcomesAnalytics();
  const items = operations.data?.items ?? [];
  const total = operations.data?.total ?? 0;
  const durationData = (outcomes.data?.by_type ?? []).map((row) => ({
    category: row.operation_type.replace(/_/g, " "),
    avg_seconds: row.avg_duration_seconds ?? 0,
  }));

  const hasFilters = Boolean(operationType || operationStatus || deviceId || taskId);
  const clearFilters = () => {
    setOperationType("");
    setOperationStatus("");
    setDeviceId("");
    setTaskId("");
    setOffset(0);
  };

  return (
    <>
      <ModuleHeader
        actions={
          <button
            className="button button--secondary"
            disabled={operations.isFetching}
            onClick={() => void operations.refetch()}
            type="button"
          >
            <RefreshCw size={15} className={operations.isFetching ? "spin" : ""} /> Refresh
          </button>
        }
        module="operations"
      />
      {operations.isError ? (
        <Alert title="Failed to load operations">{getApiErrorMessage(operations.error)}</Alert>
      ) : null}
      <FilterBar
        countLabel={`${total.toLocaleString()} matching operations`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Operation type"
          onChange={(v) => {
            setOperationType(v);
            setOffset(0);
          }}
          options={["VISION_CAPTURE", "GRASP", "LIFT", "TRANSPORT", "RELEASE", "CRATE_TRANSFER"]}
          value={operationType}
        />
        <FilterSelect
          label="Outcome"
          onChange={(v) => {
            setOperationStatus(v);
            setOffset(0);
          }}
          options={["IN_PROGRESS", "SUCCESS", "FAILURE", "TIMEOUT"]}
          value={operationStatus}
        />
        <FilterSearch
          label="Execution device"
          placeholder="e.g. dev-arm-robotic-01"
          value={deviceId}
          onChange={(v) => {
            setDeviceId(v);
            setOffset(0);
          }}
        />
        <FilterSearch
          label="Task ID"
          placeholder="Filter by task ID..."
          value={taskId}
          onChange={(v) => {
            setTaskId(v);
            setOffset(0);
          }}
        />
      </FilterBar>
      <ChartPanel
        className="operation-chart"
        isEmpty={durationData.length === 0}
        isLoading={outcomes.isLoading}
        subtitle="Average elapsed seconds per operation type."
        title="Operation duration distribution"
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={durationData}>
            <CartesianGrid stroke="#edf1f3" strokeDasharray="3 3" />
            <XAxis dataKey="category" tick={{ fontSize: 10 }} />
            <YAxis tick={{ fontSize: 10 }} />
            <Tooltip />
            <Legend />
            <Bar dataKey="avg_seconds" name="Avg duration (s)" fill="#168c83" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartPanel>
      <TableCard
        description="Execution steps, device associations, elapsed time, and result."
        isEmpty={!operations.isLoading && items.length === 0}
        isLoading={operations.isLoading}
        limit={limit}
        module="operations"
        offset={offset}
        onLimitChange={(next) => {
          setLimit(next);
          setOffset(0);
        }}
        onOffsetChange={setOffset}
        onRefresh={() => void operations.refetch()}
        refreshing={operations.isFetching}
        title="Operation records"
        total={total}
      >
        {items.map((op) => (
          <tr key={op.operation_id}>
            <td><code>{shortId(op.operation_id)}</code></td>
            <td><code>{shortId(op.task_id)}</code></td>
            <td><code>{op.device_id}</code></td>
            <td><strong>{op.operation_type.replace(/_/g, " ")}</strong></td>
            <td>{formatDateTime(op.start_time)}</td>
            <td>{formatDuration(op.duration_seconds)}</td>
            <td><StatusPill status={op.operation_status} /></td>
            <td className="cell-truncate" title={op.result ?? undefined}>{op.result ?? "—"}</td>
          </tr>
        ))}
      </TableCard>
    </>
  );
}

function DecisionsPage() {
  const [decisionType, setDecisionType] = useState("");
  const [search, setSearch] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);
  const [selectedDecision, setSelectedDecision] = useState<DecisionItem | null>(null);

  const queryParams = useMemo(
    () => ({
      decision_type: decisionType || undefined,
      search: search.trim() || undefined,
      session_id: sessionId.trim() || undefined,
      limit,
      offset,
    }),
    [decisionType, search, sessionId, limit, offset],
  );

  const decisions = useDecisions(queryParams);
  const items = decisions.data?.items ?? [];
  const total = decisions.data?.total ?? 0;

  const hasFilters = Boolean(decisionType || search || sessionId);
  const clearFilters = () => {
    setDecisionType("");
    setSearch("");
    setSessionId("");
    setOffset(0);
  };

  return (
    <>
      <ModuleHeader
        actions={
          <button
            className="button button--secondary"
            disabled={decisions.isFetching}
            onClick={() => void decisions.refetch()}
            type="button"
          >
            <RefreshCw size={15} className={decisions.isFetching ? "spin" : ""} /> Refresh
          </button>
        }
        module="decisions"
      />
      {decisions.isError ? (
        <Alert title="Failed to load decisions">{getApiErrorMessage(decisions.error)}</Alert>
      ) : null}
      <FilterBar
        countLabel={`${total.toLocaleString()} matching decisions`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Decision type"
          onChange={(v) => {
            setDecisionType(v);
            setOffset(0);
          }}
          options={["GRADING", "DISCARD", "REINSPECTION"]}
          value={decisionType}
        />
        <FilterSearch
          label="Search action or rationale"
          placeholder="e.g. ROUTE_TO_GRADE_A_BIN"
          value={search}
          onChange={(v) => {
            setSearch(v);
            setOffset(0);
          }}
        />
        <FilterSearch
          label="Session ID"
          placeholder="Filter by session ID..."
          value={sessionId}
          onChange={(v) => {
            setSessionId(v);
            setOffset(0);
          }}
        />
      </FilterBar>
      <TableCard
        description="Click any decision row to inspect full rationale and AI detection input reference."
        isEmpty={!decisions.isLoading && items.length === 0}
        isLoading={decisions.isLoading}
        limit={limit}
        module="decisions"
        offset={offset}
        onLimitChange={(next) => {
          setLimit(next);
          setOffset(0);
        }}
        onOffsetChange={setOffset}
        onRefresh={() => void decisions.refetch()}
        refreshing={decisions.isFetching}
        title="Decision audit log"
        total={total}
      >
        {items.map((dec) => (
          <tr
            className="clickable-row"
            key={dec.decision_id}
            onClick={() => setSelectedDecision(dec)}
          >
            <td><code>{shortId(dec.decision_id)}</code></td>
            <td>{formatDateTime(dec.decision_time)}</td>
            <td><strong>{dec.decision_type}</strong></td>
            <td><code>{dec.selected_action}</code></td>
            <td className="cell-truncate" title={dec.rationale}>{dec.rationale}</td>
            <td><code>{shortId(dec.session_id)}</code></td>
            <td><code>{shortId(dec.task_id)}</code></td>
          </tr>
        ))}
      </TableCard>
      {selectedDecision ? (
        <DetailSurface
          mode="modal"
          onClose={() => setSelectedDecision(null)}
          subtitle={`Decision ${selectedDecision.decision_id} · ${selectedDecision.decision_type}`}
          title="Decision audit detail"
        >
          <div className="audit-block">
            <span>Selected action</span>
            <p><code>{selectedDecision.selected_action}</code></p>
            <span>Rationale</span>
            <p>{selectedDecision.rationale}</p>
            <span>Input reference</span>
            <pre className="json-preview">
              {JSON.stringify(selectedDecision.input_reference ?? {}, null, 2)}
            </pre>
          </div>
        </DetailSurface>
      ) : null}
    </>
  );
}

function EventsPage() {
  const [eventType, setEventType] = useState("");
  const [resolutionStatus, setResolutionStatus] = useState("");
  const [deviceId, setDeviceId] = useState("");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);

  const queryParams = useMemo(
    () => ({
      event_type: eventType || undefined,
      resolution_status: resolutionStatus || undefined,
      device_id: deviceId.trim() || undefined,
      limit,
      offset,
    }),
    [eventType, resolutionStatus, deviceId, limit, offset],
  );

  const events = useSystemEvents(queryParams);
  const updateStatus = useUpdateSystemEventStatus();
  const items = events.data?.items ?? [];
  const total = events.data?.total ?? 0;

  const hasFilters = Boolean(eventType || resolutionStatus || deviceId);
  const clearFilters = () => {
    setEventType("");
    setResolutionStatus("");
    setDeviceId("");
    setOffset(0);
  };

  const handleStatusChange = (eventId: string, nextStatus: ResolutionStatus) => {
    updateStatus.mutate({ eventId, resolution_status: nextStatus });
  };

  return (
    <>
      <ModuleHeader
        actions={
          <button
            className="button button--secondary"
            disabled={events.isFetching}
            onClick={() => void events.refetch()}
            type="button"
          >
            <RefreshCw size={15} className={events.isFetching ? "spin" : ""} /> Refresh
          </button>
        }
        module="events"
      />
      {events.isError ? (
        <Alert title="Failed to load system events">{getApiErrorMessage(events.error)}</Alert>
      ) : null}
      {updateStatus.isError ? (
        <Alert title="Failed to update event status">
          {getApiErrorMessage(updateStatus.error)}
        </Alert>
      ) : null}
      <div className="severity-legend">
        <strong>Severity key</strong>
        <span className="severity-pill severity-pill--info"><i /> Info</span>
        <StatusPill label="Warning" status="degraded" />
        <span className="severity-pill severity-pill--error"><i /> Error</span>
        <span className="severity-pill severity-pill--critical"><i /> Critical fault</span>
      </div>
      <FilterBar
        countLabel={`${total.toLocaleString()} matching system events`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Event type"
          onChange={(v) => {
            setEventType(v);
            setOffset(0);
          }}
          options={["INFO", "WARNING", "ERROR", "CRITICAL_FAULT"]}
          value={eventType}
        />
        <FilterSelect
          label="Resolution"
          onChange={(v) => {
            setResolutionStatus(v);
            setOffset(0);
          }}
          options={["OPEN", "ACKNOWLEDGED", "RESOLVED", "IGNORED"]}
          value={resolutionStatus}
        />
        <FilterSearch
          label="Device ID"
          placeholder="e.g. dev-arm-robotic-01"
          value={deviceId}
          onChange={(v) => {
            setDeviceId(v);
            setOffset(0);
          }}
        />
      </FilterBar>
      <TableCard
        description="Structured event history with live acknowledgement and resolution actions."
        isEmpty={!events.isLoading && items.length === 0}
        isLoading={events.isLoading}
        limit={limit}
        module="events"
        offset={offset}
        onLimitChange={(next) => {
          setLimit(next);
          setOffset(0);
        }}
        onOffsetChange={setOffset}
        onRefresh={() => void events.refetch()}
        refreshing={events.isFetching}
        title="Event log"
        total={total}
      >
        {items.map((ev) => (
          <tr key={ev.event_id}>
            <td><code>{shortId(ev.event_id)}</code></td>
            <td>{formatDateTime(ev.event_time)}</td>
            <td><StatusPill status={ev.event_type} /></td>
            <td className="cell-truncate" title={ev.description}>{ev.description}</td>
            <td><code>{ev.device_id}</code></td>
            <td><code>{shortId(ev.operation_id)}</code></td>
            <td><StatusPill status={ev.resolution_status} /></td>
            <td>
              <div className="row-actions">
                {ev.resolution_status === "OPEN" ? (
                  <button
                    className="button button--secondary button--xs"
                    disabled={updateStatus.isPending}
                    onClick={() => handleStatusChange(ev.event_id, "ACKNOWLEDGED")}
                    type="button"
                  >
                    Acknowledge
                  </button>
                ) : null}
                {ev.resolution_status !== "RESOLVED" ? (
                  <button
                    className="button button--primary button--xs"
                    disabled={updateStatus.isPending}
                    onClick={() => handleStatusChange(ev.event_id, "RESOLVED")}
                    type="button"
                  >
                    <Check size={12} /> Resolve
                  </button>
                ) : (
                  <span className="muted-tag">Closed</span>
                )}
              </div>
            </td>
          </tr>
        ))}
      </TableCard>
    </>
  );
}

function AnalyticsPage() {
  const overview = useAnalyticsOverview();
  const produceClasses = useProduceClassesAnalytics();
  const outcomes = useOperationOutcomesAnalytics();
  const aiSummary = useGenerateAnalyticsAISummary();
  const [summaryOpen, setSummaryOpen] = useState(false);

  const classBars = (produceClasses.data?.items ?? []).map((item) => ({
    category: item.class_label.replace(/_/g, " "),
    count: item.count,
  }));
  const donutData = (outcomes.data?.by_status ?? []).filter((d) => d.count > 0);
  const trendData = outcomes.data?.batch_trends ?? [];
  const cycleData = (outcomes.data?.by_type ?? []).map((row) => ({
    category: row.operation_type.replace(/_/g, " "),
    avg_seconds: row.avg_duration_seconds ?? 0,
  }));

  const exportCsv = () => {
    const lines = [
      "section,label,value",
      ...(produceClasses.data?.items ?? []).map(
        (item) => `produce_class,${item.class_label},${item.count}`,
      ),
      ...(outcomes.data?.by_status ?? []).map(
        (item) => `operation_outcome,${item.name},${item.count}`,
      ),
      ...(outcomes.data?.by_type ?? []).map(
        (item) => `avg_duration_sec,${item.operation_type},${item.avg_duration_seconds ?? ""}`,
      ),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "ph_dbms_simulated_analytics.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  const hasAnyData =
    classBars.length > 0 || donutData.length > 0 || trendData.length > 0 || cycleData.length > 0;

  const canSummarize =
    hasAnyData && overview.isSuccess && produceClasses.isSuccess && outcomes.isSuccess;
  const handleOpenAISummary = () => {
    setSummaryOpen(true);
    aiSummary.mutate();
  };

  return (
    <>
      <ModuleHeader
        actions={
          <>
            <button
              className="button button--primary"
              disabled={!canSummarize || aiSummary.isPending}
              title="Send simulated aggregate metrics to Google Gemini for a summary"
              onClick={handleOpenAISummary}
              type="button"
            >
              {aiSummary.isPending ? (
                <LoaderCircle size={16} className="spin" />
              ) : (
                <Sparkles size={16} />
              )}{" "}
              {aiSummary.isPending ? "Summarizing…" : "AI Summary"}
            </button>
            <button
              className="button button--secondary"
              disabled={!hasAnyData}
              onClick={exportCsv}
              type="button"
            >
              <Download size={16} /> Export CSV (Simulated)
            </button>
          </>
        }
        module="analytics"
      />
      {overview.isError || produceClasses.isError || outcomes.isError ? (
        <Alert title="Some analytics queries failed">
          {getApiErrorMessage(overview.error ?? produceClasses.error ?? outcomes.error)}
        </Alert>
      ) : null}
      {summaryOpen ? (
        <section
          aria-label="AI Operational Summary"
          className="surface-card ai-summary-card"
        >
          <header className="ai-summary-card__header">
            <div className="ai-summary-card__title">
              <span className="ai-summary-card__badge" aria-hidden="true">
                <Sparkles size={16} />
              </span>
              <div>
                <div className="ai-summary-card__heading-row">
                  <h2>AI Operational Summary</h2>
                  {aiSummary.data ? (
                    <span className="ai-summary-card__meta-pill">
                      {aiSummary.data.provider} · {aiSummary.data.model_name}
                    </span>
                  ) : null}
                  <span className="ai-summary-card__provenance">SIMULATED DATA</span>
                </div>
                <p>
                  {aiSummary.data
                    ? `Generated ${formatDateTime(aiSummary.data.generated_at)}`
                    : "Balanced AI review of operational strengths, bottlenecks, and quality risks."}
                </p>
              </div>
            </div>
            <div className="ai-summary-card__actions">
              <button
                className="button button--secondary button--xs"
                disabled={!canSummarize || aiSummary.isPending}
                onClick={() => aiSummary.mutate()}
                type="button"
              >
                <RefreshCw size={13} className={aiSummary.isPending ? "spin" : ""} /> Regenerate
              </button>
              <button
                aria-label="Close AI summary"
                className="icon-button"
                onClick={() => setSummaryOpen(false)}
                type="button"
              >
                <X size={16} />
              </button>
            </div>
          </header>

          {aiSummary.isPending ? (
            <div className="ai-summary-card__loading" role="status" aria-live="polite">
              <LoaderCircle size={18} className="spin" aria-hidden="true" />
              <span>Analyzing operational metrics, produce quality, and open events with Gemini…</span>
            </div>
          ) : aiSummary.isError ? (
            <div className="ai-summary-card__error">
              <Alert title="Could not generate AI summary">
                {getApiErrorMessage(aiSummary.error)}
              </Alert>
            </div>
          ) : aiSummary.data ? (
            <div className="ai-summary-card__body">
              <div className="ai-summary-card__overview">
                <strong>{aiSummary.data.headline}</strong>
                <p>{aiSummary.data.overview}</p>
              </div>
              <div className="ai-summary-card__columns">
                <div className="ai-summary-column ai-summary-column--good">
                  <h3>
                    <CheckCircle2 size={15} aria-hidden="true" /> What&apos;s going well
                  </h3>
                  <ul>
                    {aiSummary.data.positives.map((point, index) => (
                      <li key={`pos-${index}`}>{point}</li>
                    ))}
                  </ul>
                </div>
                <div className="ai-summary-column ai-summary-column--bad">
                  <h3>
                    <AlertTriangle size={15} aria-hidden="true" /> Issues &amp; areas of concern
                  </h3>
                  <ul>
                    {aiSummary.data.concerns.map((point, index) => (
                      <li key={`con-${index}`}>{point}</li>
                    ))}
                  </ul>
                </div>
              </div>
              {aiSummary.data.recommendations.length > 0 ? (
                <div className="ai-summary-card__recommendations">
                  <h3>
                    <Lightbulb size={15} aria-hidden="true" /> Recommended next actions
                  </h3>
                  <ul>
                    {aiSummary.data.recommendations.map((item, index) => (
                      <li key={`rec-${index}`}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              <footer className="ai-summary-card__footer">
                <span>
                  Grounded in {aiSummary.data.data_snapshot.sessions.toLocaleString()} sessions ·{" "}
                  {aiSummary.data.data_snapshot.operations.toLocaleString()} operations ·{" "}
                  {aiSummary.data.data_snapshot.detections.toLocaleString()} detections ·{" "}
                  {aiSummary.data.data_snapshot.open_events.toLocaleString()} unresolved events (open or acknowledged)
                </span>
              </footer>
            </div>
          ) : null}
        </section>
      ) : null}
      <div className="analytics-summary">
        <div>
          <span>Produce classes</span>
          <strong>{produceClasses.data?.items.length ?? "—"}</strong>
          <small>
            {produceClasses.isError
              ? "Detection data unavailable"
              : produceClasses.data
                ? `${produceClasses.data.total_detections.toLocaleString()} total detections`
                : "Loading detections"}
          </small>
        </div>
        <div>
          <span>Operation success rate</span>
          <strong>
            {overview.data?.overall_success_rate != null
              ? `${overview.data.overall_success_rate}%`
              : "—"}
          </strong>
          <small>
            {overview.data
              ? `${overview.data.completed_operations} of ${overview.data.total_operations} operations`
              : "Operation totals unavailable"}
          </small>
        </div>
        <div>
          <span>Average cycle time</span>
          <strong>
            {overview.data?.avg_operation_duration_seconds != null
              ? `${overview.data.avg_operation_duration_seconds}s`
              : "—"}
          </strong>
          <small>Mean actuation duration across operations</small>
        </div>
      </div>
      <div className="analytics-grid">
        <ChartPanel
          isEmpty={classBars.length === 0}
          isLoading={produceClasses.isLoading}
          subtitle="Counts by returned produce class."
          title="Produce quality distribution"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={classBars} layout="vertical">
              <CartesianGrid stroke="#edf1f3" strokeDasharray="3 3" />
              <XAxis type="number" tick={{ fontSize: 10 }} />
              <YAxis type="category" dataKey="category" interval={0} width={110} tick={{ fontSize: 9 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="count" name="Detections" fill="#168c83" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartPanel>
        <ChartPanel
          isEmpty={donutData.length === 0}
          isLoading={outcomes.isLoading}
          subtitle="Outcome ratios across all operations."
          title="Operation outcome mix"
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={donutData}
                dataKey="count"
                innerRadius="45%"
                nameKey="name"
                outerRadius="75%"
              >
                {donutData.map((entry) => (
                  <Cell fill={OUTCOME_COLORS[entry.name] ?? "#6e7c89"} key={entry.name} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </ChartPanel>
        <ChartPanel
          className="analytics-grid__wide"
          isEmpty={trendData.length === 0}
          isLoading={outcomes.isLoading}
          subtitle="Success ratio (%) by simulation session batch."
          title="Operation success rate"
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trendData}>
              <CartesianGrid stroke="#edf1f3" strokeDasharray="3 3" />
              <XAxis interval={trendData.length <= 10 ? 0 : "preserveStartEnd"} dataKey="batch" tick={{ fontSize: 10 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
              <Tooltip />
              <Legend />
              <Line
                dataKey="success_rate"
                name="Success rate (%)"
                stroke="#0f8b83"
                strokeWidth={2}
              />
            </LineChart>
          </ResponsiveContainer>
        </ChartPanel>
        <ChartPanel
          className="analytics-grid__wide"
          isEmpty={cycleData.length === 0}
          isLoading={outcomes.isLoading}
          subtitle="Elapsed operation time (seconds) by category."
          title="Cycle time analysis"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={cycleData}>
              <CartesianGrid stroke="#edf1f3" strokeDasharray="3 3" />
              <XAxis dataKey="category" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="avg_seconds" name="Avg cycle time (s)" fill="#3572b7" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartPanel>
      </div>
    </>
  );
}

function RegistryPage() {
  const [deviceType, setDeviceType] = useState("");
  const [deviceStatus, setDeviceStatus] = useState("");
  const [search, setSearch] = useState("");

  const devices = useDevices({
    device_type: deviceType || undefined,
    device_status: deviceStatus || undefined,
    search: search.trim() || undefined,
  });
  const models = useAIModels({
    search: search.trim() || undefined,
  });

  const deviceItems = devices.data ?? [];
  const modelItems = models.data ?? [];

  const hasFilters = Boolean(deviceType || deviceStatus || search);
  const clearFilters = () => {
    setDeviceType("");
    setDeviceStatus("");
    setSearch("");
  };

  return (
    <>
      <ModuleHeader
        actions={
          <button
            className="button button--secondary"
            disabled={devices.isFetching || models.isFetching}
            onClick={() => {
              void devices.refetch();
              void models.refetch();
            }}
            type="button"
          >
            <RefreshCw
              size={15}
              className={devices.isFetching || models.isFetching ? "spin" : ""}
            />{" "}
            Refresh
          </button>
        }
        module="registry"
      />
      {devices.isError || models.isError ? (
        <Alert title="Failed to load registry">
          {getApiErrorMessage(devices.error ?? models.error)}
        </Alert>
      ) : null}
      <FilterBar
        countLabel={`${deviceItems.length} devices · ${modelItems.length} AI models`}
        hasActiveFilters={hasFilters}
        onClear={clearFilters}
      >
        <FilterSelect
          label="Device type"
          onChange={setDeviceType}
          options={["RGB_CAMERA", "DEPTH_SENSOR", "ROBOTIC_ARM", "AGV_CHASSIS"]}
          value={deviceType}
        />
        <FilterSelect
          label="Device status"
          onChange={setDeviceStatus}
          options={["ONLINE", "OFFLINE", "CALIBRATING", "FAULT"]}
          value={deviceStatus}
        />
        <FilterSearch
          label="Search devices or models"
          placeholder="Search name, ID, or version..."
          value={search}
          onChange={setSearch}
        />
      </FilterBar>
      <div className="registry-grid">
        <TableCard
          columnLabels={["Device ID", "Name", "Type", "Status", "Description"]}
          description="Registered handling devices and cameras from MySQL."
          isEmpty={!devices.isLoading && deviceItems.length === 0}
          isLoading={devices.isLoading}
          module="registry"
          showPagination={false}
          title="Device inventory"
          total={deviceItems.length}
        >
          {deviceItems.map((dev) => (
            <tr key={dev.device_id}>
              <td><code>{dev.device_id}</code></td>
              <td><strong>{dev.device_name}</strong></td>
              <td>{dev.device_type.replace(/_/g, " ")}</td>
              <td><StatusPill status={dev.device_status} /></td>
              <td>{dev.description ?? "—"}</td>
            </tr>
          ))}
        </TableCard>
        <TableCard
          columnLabels={["Model ID", "Name", "Version", "Configuration", "Created"]}
          description="Registered AI detection & defect classification models from MySQL."
          isEmpty={!models.isLoading && modelItems.length === 0}
          isLoading={models.isLoading}
          module="registry"
          showPagination={false}
          title="AI model catalog"
          total={modelItems.length}
        >
          {modelItems.map((model) => (
            <tr key={model.model_id}>
              <td><code>{model.model_id}</code></td>
              <td><strong>{model.model_name}</strong></td>
              <td><code>{model.model_version}</code></td>
              <td className="cell-truncate" title={JSON.stringify(model.configuration ?? {})}>
                <code>{JSON.stringify(model.configuration ?? {})}</code>
              </td>
              <td>{formatDateTime(model.created_at)}</td>
            </tr>
          ))}
        </TableCard>
      </div>
    </>
  );
}

export function OperationalPage({ module }: { module: ModuleKey }) {
  const [controlsOpen, setControlsOpen] = useState(false);
  let page: ReactNode = null;

  switch (module) {
    case "sessions":
      page = <SessionsPage />;
      break;
    case "tasks":
      page = <TasksPage />;
      break;
    case "detections":
      page = <DetectionsPage />;
      break;
    case "operations":
      page = <OperationsPage />;
      break;
    case "decisions":
      page = <DecisionsPage />;
      break;
    case "events":
      page = <EventsPage />;
      break;
    case "analytics":
      page = <AnalyticsPage />;
      break;
    case "registry":
      page = <RegistryPage />;
      break;
  }

  return (
    <div className="operational-page">
      <div className="page-controls">
        {page}
        <button
          aria-label="Open simulation controls"
          className="simulation-shortcut"
          onClick={() => setControlsOpen(true)}
          title="Simulation controls"
          type="button"
        >
          <Activity size={17} />
        </button>
      </div>
      <SimulationControls onClose={() => setControlsOpen(false)} open={controlsOpen} />
    </div>
  );
}
