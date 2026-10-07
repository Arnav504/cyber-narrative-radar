import { useEffect, useState, type ReactNode } from "react";
import {
  formatCollectedAt,
  useDashboardRefresh,
} from "../context/DashboardRefreshContext";
import FreshnessStamp from "./FreshnessStamp";

type EmptyCollectionProps = {
  title: string;
  children: ReactNode;
};

/** Empty state for the public dashboard: collected date plus the shared Refresh action. */
export default function EmptyCollection({ title, children }: EmptyCollectionProps) {
  const { dataCollectedAt, refresh } = useDashboardRefresh();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setNow(new Date());
    }, 5_000);
    return () => window.clearInterval(intervalId);
  }, []);

  return (
    <section className="card empty-state">
      <strong>{title}</strong>
      <p>{children}</p>
      <p className="empty-state-collected">
        Data collected: {formatCollectedAt(dataCollectedAt, now)}
      </p>
      <div className="empty-state-actions">
        <button type="button" className="dashboard-refresh-btn" onClick={refresh}>
          Refresh
        </button>
      </div>
      <FreshnessStamp variant="card" className="empty-state-view" />
    </section>
  );
}
