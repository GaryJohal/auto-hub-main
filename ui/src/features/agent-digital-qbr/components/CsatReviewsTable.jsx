function formatSubmittedDate(isoDateTime) {
  const parsed = new Date(isoDateTime);
  if (Number.isNaN(parsed.getTime())) return isoDateTime || '-';
  return parsed.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function ratingPillClass(rating) {
  const normalized = String(rating || '').toLowerCase();
  if (normalized === 'positive') return 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30';
  if (normalized === 'negative') return 'bg-red-500/15 text-red-400 border border-red-500/30';
  if (normalized === 'neutral') return 'bg-amber-500/15 text-amber-400 border border-amber-500/30';
  return 'bg-background-tertiary text-text-muted border border-glass-border';
}

function firstTeamMember(review) {
  return Array.isArray(review?.team_members) && review.team_members.length ? review.team_members[0] : null;
}

export default function CsatReviewsTable({
  reviews,
  title = 'CSAT Comments',
  subtitle = 'TeamGPS review comments with review metadata.',
  emptyMessage = 'No CSAT reviews are available for this period.',
  maxVisibleRows = 10,
}) {
  const shouldScroll = reviews.length > maxVisibleRows;

  return (
    <section className="glass-panel p-5">
      <h3 className="text-lg font-semibold text-text-primary">{title}</h3>
      <p className="text-xs text-text-muted mb-4">{subtitle}</p>

      {!reviews.length ? (
        <div className="rounded-xl border border-dashed border-glass-border/70 px-4 py-10 text-center text-sm text-text-muted">
          {emptyMessage}
        </div>
      ) : (
        <div className={shouldScroll ? 'overflow-x-auto overflow-y-auto max-h-[34rem]' : 'overflow-x-auto'}>
          <table className="min-w-full text-sm">
            <thead className={shouldScroll ? 'sticky top-0 z-10 bg-background-secondary/95 backdrop-blur' : ''}>
              <tr className="border-b border-glass-border text-left text-xs uppercase tracking-wide text-text-muted">
                <th className="px-3 py-2">Submitted</th>
                <th className="px-3 py-2">Company</th>
                <th className="px-3 py-2">Rating</th>
                <th className="px-3 py-2">Team Member</th>
                <th className="px-3 py-2">Manager</th>
                <th className="px-3 py-2">Comment</th>
              </tr>
            </thead>
            <tbody>
              {reviews.map((review) => {
                const owner = firstTeamMember(review);
                return (
                  <tr key={review.id || `${review.submitted_date}-${review.company}-${review.comment}`} className="border-b border-glass-border/60">
                    <td className="px-3 py-2 text-text-secondary align-top">{formatSubmittedDate(review.submitted_date)}</td>
                    <td className="px-3 py-2 font-medium text-text-primary align-top">{review.company || 'Unknown Company'}</td>
                    <td className="px-3 py-2 align-top">
                      <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${ratingPillClass(review.rating)}`}>
                        {review.rating || 'Unknown'}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-text-secondary align-top">{owner?.full_name || owner?.identifier || 'Unassigned'}</td>
                    <td className="px-3 py-2 text-text-secondary align-top">{owner?.manager?.name || 'Unknown Manager'}</td>
                    <td className="px-3 py-2 text-text-secondary whitespace-pre-wrap min-w-[24rem]">{review.comment?.trim() || 'No comment'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
