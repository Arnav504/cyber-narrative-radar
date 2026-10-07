import { useEffect, useState } from "react";
import {
  DashboardRefreshProvider,
  formatCollectedAt,
  formatLastUpdated,
  useDashboardRefresh,
} from "./context/DashboardRefreshContext";
import { OrganizationProvider } from "./context/OrganizationContext";
import AlertsPage from "./pages/AlertsPage";
import CategoryChartPage from "./pages/CategoryChartPage";
import NarrativeExplorerPage from "./pages/NarrativeExplorerPage";
import OrganizationDetailPage from "./pages/OrganizationDetailPage";
import OrganizationsPage from "./pages/OrganizationsPage";
import OrganizationTrendPage from "./pages/OrganizationTrendPage";
import OverviewPage from "./pages/OverviewPage";
import VolumeChartPage from "./pages/VolumeChartPage";

type PageId =
  | "overview"
  | "alerts"
  | "organizations"
  | "org-detail"
  | "org-trend"
  | "narratives"
  | "categories"
  | "volume";

type NavItem = {
  id: PageId;
  label: string;
};

type NavGroup = {
  label: string;
  items: NavItem[];
};

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Monitor",
    items: [
      { id: "overview", label: "Overview" },
      { id: "alerts", label: "Alerts" },
      { id: "narratives", label: "Narratives" },
    ],
  },
  {
    label: "Watchlist",
    items: [
      { id: "organizations", label: "Organizations" },
      { id: "org-detail", label: "Org Detail" },
      { id: "org-trend", label: "Org Trend" },
    ],
  },
  {
    label: "Analytics",
    items: [
      { id: "categories", label: "Categories" },
      { id: "volume", label: "Volume" },
    ],
  },
];

function shortIngestError(message: string): string {
  const trimmed = message.replace(/\s+/g, " ").trim();
  if (trimmed.length <= 160) {
    return trimmed;
  }
  return `${trimmed.slice(0, 157)}…`;
}

function DashboardToolbar() {
  const { refresh, lastUpdated, dataCollectedAt, ingestRunning, ingestError } =
    useDashboardRefresh();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setNow(new Date());
    }, 5_000);
    return () => window.clearInterval(intervalId);
  }, []);

  return (
    <header className="dashboard-toolbar" aria-label="Dashboard status">
      <div className="dashboard-toolbar-status">
        <p className="freshness-stamp freshness-stamp-header">
          View refreshed: {formatLastUpdated(lastUpdated, now)}
        </p>
        <p className="freshness-stamp freshness-stamp-header">
          Data collected: {formatCollectedAt(dataCollectedAt, now)}
        </p>
        {ingestRunning ? (
          <p className="dashboard-toolbar-hint">Collecting public feeds…</p>
        ) : null}
        {!ingestRunning && ingestError ? (
          <p className="dashboard-toolbar-alert">
            Last collection failed: {shortIngestError(ingestError)}
          </p>
        ) : null}
      </div>
      <button
        type="button"
        className="dashboard-refresh-btn"
        onClick={refresh}
        aria-label="Refresh dashboard data"
        title="Refetch current page data without clearing filters or selection"
      >
        Refresh
      </button>
    </header>
  );
}

function AppShell() {
  const [page, setPage] = useState<PageId>("overview");

  return (
    <div className="app-shell">
      <aside className="dashboard-sidebar" aria-label="Dashboard navigation">
        <div className="dashboard-brand">
          <h1>Cyber Narrative Radar</h1>
          <p>Cybersecurity narrative intelligence MVP</p>
        </div>

        <nav className="dashboard-nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.label} className="nav-group">
              <p className="nav-group-label">{group.label}</p>
              <div className="nav-group-items">
                {group.items.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className={page === item.id ? "nav-btn active" : "nav-btn"}
                    onClick={() => setPage(item.id)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </nav>
      </aside>

      <div className="dashboard-main">
        <DashboardToolbar />
        <main className="dashboard-content">
          {page === "overview" && <OverviewPage />}
          {page === "alerts" && <AlertsPage />}
          {page === "organizations" && <OrganizationsPage />}
          {page === "org-detail" && <OrganizationDetailPage />}
          {page === "org-trend" && <OrganizationTrendPage />}
          {page === "narratives" && <NarrativeExplorerPage />}
          {page === "categories" && <CategoryChartPage />}
          {page === "volume" && <VolumeChartPage />}
        </main>
      </div>
    </div>
  );
}

function App() {
  return (
    <DashboardRefreshProvider>
      <OrganizationProvider>
        <AppShell />
      </OrganizationProvider>
    </DashboardRefreshProvider>
  );
}

export default App;
