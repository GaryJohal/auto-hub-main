import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function QBRIMSGenerateQBRPage() {
  const [searchParams] = useSearchParams();
  const client = searchParams.get('client') || '';

  const [startDate, setStartDate] = useState('2026-01-01');
  const [endDate, setEndDate] = useState('2026-03-31');
  const [notes, setNotes] = useState('');
  const [submitted, setSubmitted] = useState(null);

  const isDateRangeValid = useMemo(
    () => Boolean(startDate && endDate) && startDate <= endDate,
    [startDate, endDate]
  );

  if (!client) {
    return (
      <div className="p-8 pb-20 max-w-7xl mx-auto">
        <div className="glass-panel p-8 text-center">
          <h1 className="text-2xl font-semibold text-text-primary">Client Not Selected</h1>
          <p className="text-text-secondary mt-2">Please select a client from the IMS tab first.</p>
          <Link to="/agents/agent-digital-qbr" className="btn btn-glass mt-6">
            Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!isDateRangeValid) {
      return;
    }

    setSubmitted({
      client,
      startDate,
      endDate,
      notes: notes.trim(),
      submittedAt: todayIso(),
    });
  };

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-text-muted">IMS Workflow</p>
          <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-text-primary">Generate QBR</h1>
          <p className="mt-1 text-sm text-text-secondary">Fill this placeholder form to stage QBR generation.</p>
        </div>
        <Link to="/agents/agent-digital-qbr" className="btn btn-glass px-4 py-2">
          Back to Main Dashboard
        </Link>
      </header>

      <form className="glass-panel p-6" onSubmit={handleSubmit}>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="flex flex-col gap-2">
            <label htmlFor="ims-client" className="text-xs uppercase tracking-wide text-text-muted">
              Client Name
            </label>
            <input id="ims-client" type="text" value={client} readOnly />
          </div>

          <div className="flex flex-col gap-2">
            <label htmlFor="ims-submitted-date" className="text-xs uppercase tracking-wide text-text-muted">
              Request Date
            </label>
            <input id="ims-submitted-date" type="date" value={todayIso()} readOnly />
          </div>

          <div className="flex flex-col gap-2">
            <label htmlFor="ims-start-date" className="text-xs uppercase tracking-wide text-text-muted">
              Start Date
            </label>
            <input
              id="ims-start-date"
              type="date"
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
            />
          </div>

          <div className="flex flex-col gap-2">
            <label htmlFor="ims-end-date" className="text-xs uppercase tracking-wide text-text-muted">
              End Date
            </label>
            <input
              id="ims-end-date"
              type="date"
              value={endDate}
              onChange={(event) => setEndDate(event.target.value)}
            />
          </div>
        </div>

        <div className="mt-5 flex flex-col gap-2">
          <label htmlFor="ims-qbr-notes" className="text-xs uppercase tracking-wide text-text-muted">
            Notes (Optional)
          </label>
          <textarea
            id="ims-qbr-notes"
            rows={4}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="Add context for this QBR request..."
          />
        </div>

        {!isDateRangeValid && (
          <p className="mt-4 text-sm text-red-400">End date must be on or after start date.</p>
        )}

        <div className="mt-6">
          <button type="submit" className="btn btn-primary px-5 py-2" disabled={!isDateRangeValid}>
            Submit QBR Request
          </button>
        </div>
      </form>

      {submitted && (
        <section className="glass-panel mt-6 p-5 border border-emerald-500/30 bg-emerald-500/10">
          <h2 className="text-lg font-semibold text-emerald-300">QBR Request Submitted</h2>
          <p className="text-sm text-text-secondary mt-2">This is a placeholder success state until backend wiring is added.</p>
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-glass-border p-3">
              <p className="text-text-muted">Client</p>
              <p className="text-text-primary font-medium mt-1">{submitted.client}</p>
            </div>
            <div className="rounded-lg border border-glass-border p-3">
              <p className="text-text-muted">Submitted At</p>
              <p className="text-text-primary font-medium mt-1">{submitted.submittedAt}</p>
            </div>
            <div className="rounded-lg border border-glass-border p-3">
              <p className="text-text-muted">Start Date</p>
              <p className="text-text-primary font-medium mt-1">{submitted.startDate}</p>
            </div>
            <div className="rounded-lg border border-glass-border p-3">
              <p className="text-text-muted">End Date</p>
              <p className="text-text-primary font-medium mt-1">{submitted.endDate}</p>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
