import { useMemo } from 'react';
import { Loader2 } from 'lucide-react';
import CsatItbdChart from './CsatItbdChart';
import CsatItbdTable from './CsatItbdTable';
import {
  buildCsatEngineerChartData,
  buildCsatEngineerReport,
} from '../lib/teamGpsData';

export default function CsatItbdSlide({
  reviews,
  loading = false,
  error = '',
  subtitle = 'Stacked Team GPS CSAT survey counts by engineer.',
}) {
  const report = useMemo(() => buildCsatEngineerReport(reviews), [reviews]);
  const chartData = useMemo(() => buildCsatEngineerChartData(report.rows), [report.rows]);

  if (loading) {
    return (
      <div className="glass-panel p-10 text-center text-text-secondary">
        <div className="inline-flex items-center gap-3">
          <Loader2 size={18} className="animate-spin text-brand" />
          <span>Loading CSAT - ITBD slide data...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return <div className="glass-panel p-4 border border-red-500/40 bg-red-500/10 text-red-300 text-sm">{error}</div>;
  }

  return (
    <section className="space-y-6">
      <CsatItbdChart data={chartData} title="CSAT - ITBD" subtitle={subtitle} />

      {(report.meta.skippedRatingCount > 0 || report.meta.unassignedReviewCount > 0 || report.meta.duplicateAssignmentsRemoved > 0) && (
        <div className="glass-panel p-4 text-sm text-text-secondary">
          {report.meta.skippedRatingCount > 0 && (
            <p>{report.meta.skippedRatingCount} review(s) were ignored because the rating was missing or not recognized.</p>
          )}
          {report.meta.unassignedReviewCount > 0 && (
            <p>{report.meta.unassignedReviewCount} review(s) were skipped because no engineer assignment was present.</p>
          )}
          {report.meta.duplicateAssignmentsRemoved > 0 && (
            <p>{report.meta.duplicateAssignmentsRemoved} duplicate engineer assignment(s) were removed before aggregation.</p>
          )}
        </div>
      )}

      <CsatItbdTable rows={report.rows} />
    </section>
  );
}
