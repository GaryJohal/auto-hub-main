import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createAgentClient } from '@/lib/apiClient';

const qaClient = createAgentClient('agent-digital-qa');

const AUDIT_PARAMETERS_FALLBACK = {
  resolution_quality:     { name: 'Resolution Quality',    max_score: 25, description: 'Was the ticket resolved correctly and completely?' },
  response_time:          { name: 'Response Time',          max_score: 20, description: 'Was the response within acceptable SLA timeframes?' },
  communication_quality:  { name: 'Communication Quality', max_score: 20, description: 'Were communications clear, professional and empathetic?' },
  documentation:          { name: 'Documentation',          max_score: 20, description: 'Was the ticket documented with sufficient detail?' },
  customer_satisfaction:  { name: 'Customer Satisfaction', max_score: 15, description: 'Did the customer express satisfaction with the resolution?' },
};

const RATING_LABELS = { 1: 'Very Unsatisfied', 2: 'Unsatisfied', 3: 'Neutral', 4: 'Satisfied', 5: 'Very Satisfied' };

export default function TicketAuditPage() {
  const navigate = useNavigate();
  const [parameters, setParameters] = useState(AUDIT_PARAMETERS_FALLBACK);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({
    ticket_id: '',
    title: '',
    description: '',
    resolution: '',
    response_time_minutes: '',
    technician: '',
    customer_rating: '',
    notes: '',
  });

  useEffect(() => {
    qaClient.get('/audits/parameters')
      .then(res => setParameters(res.data))
      .catch(() => {/* use fallback */});
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm(prev => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        response_time_minutes: form.response_time_minutes ? parseInt(form.response_time_minutes) : null,
        customer_rating: form.customer_rating ? parseInt(form.customer_rating) : null,
      };
      const res = await qaClient.post('/audits/ticket', payload);
      navigate(`/agents/agent-digital-qa/audits/${res.data.audit_id}`);
    } catch (err) {
      console.error('Audit submission failed:', err);
      alert('Failed to submit audit. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="p-8 pb-20 max-w-4xl mx-auto">

      {/* Header */}
      <div className="flex items-center gap-3 mb-2">
        <button
          onClick={() => navigate('/agents/agent-digital-qa')}
          className="text-text-secondary hover:text-text-primary transition-colors text-sm"
        >
          ← Dashboard
        </button>
      </div>
      <h1 className="text-3xl font-black text-text-primary mb-1">Ticket Audit</h1>
      <p className="text-text-secondary mb-8">Fill in the ticket details below. The system will score it against pre-defined QA parameters.</p>

      {/* Audit Parameters Info */}
      <div className="glass-panel p-5 mb-8">
        <h2 className="text-sm font-bold text-text-secondary uppercase tracking-wider mb-3">Audit Parameters</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {Object.entries(parameters).map(([key, param]) => (
            <div key={key} className="flex items-start gap-2">
              <div className="w-8 h-8 rounded-full bg-brand/20 flex items-center justify-center text-brand text-xs font-bold shrink-0 mt-0.5">
                {param.max_score}
              </div>
              <div>
                <p className="text-text-primary text-sm font-semibold">{param.name}</p>
                <p className="text-text-secondary text-xs">{param.description}</p>
              </div>
            </div>
          ))}
        </div>
        <p className="text-text-secondary text-xs mt-3 border-t border-white/10 pt-3">
          Total possible score: {Object.values(parameters).reduce((s, p) => s + p.max_score, 0)} pts
        </p>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <div>
            <label className="block text-sm font-semibold text-text-secondary mb-1">Ticket ID <span className="text-red-400">*</span></label>
            <input
              name="ticket_id"
              value={form.ticket_id}
              onChange={handleChange}
              required
              placeholder="e.g. TKT-00123"
              className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors"
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-text-secondary mb-1">Technician</label>
            <input
              name="technician"
              value={form.technician}
              onChange={handleChange}
              placeholder="e.g. John Smith"
              className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-text-secondary mb-1">Ticket Title <span className="text-red-400">*</span></label>
          <input
            name="title"
            value={form.title}
            onChange={handleChange}
            required
            placeholder="Brief summary of the issue"
            className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors"
          />
        </div>

        <div>
          <label className="block text-sm font-semibold text-text-secondary mb-1">Description <span className="text-red-400">*</span></label>
          <textarea
            name="description"
            value={form.description}
            onChange={handleChange}
            required
            rows={4}
            placeholder="Detailed description of the reported issue..."
            className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors resize-none"
          />
        </div>

        <div>
          <label className="block text-sm font-semibold text-text-secondary mb-1">Resolution</label>
          <textarea
            name="resolution"
            value={form.resolution}
            onChange={handleChange}
            rows={4}
            placeholder="How was the ticket resolved? What steps were taken?..."
            className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors resize-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <div>
            <label className="block text-sm font-semibold text-text-secondary mb-1">Response Time (minutes)</label>
            <input
              name="response_time_minutes"
              value={form.response_time_minutes}
              onChange={handleChange}
              type="number"
              min="0"
              placeholder="e.g. 45"
              className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors"
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-text-secondary mb-1">Customer Rating (1–5)</label>
            <select
              name="customer_rating"
              value={form.customer_rating}
              onChange={handleChange}
              className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary focus:outline-none focus:border-brand/50 transition-colors"
            >
              <option value="">Not provided</option>
              {[1, 2, 3, 4, 5].map(r => (
                <option key={r} value={r}>{r} — {RATING_LABELS[r]}</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-text-secondary mb-1">Additional Notes</label>
          <textarea
            name="notes"
            value={form.notes}
            onChange={handleChange}
            rows={3}
            placeholder="Any other relevant notes or communication snippets..."
            className="w-full px-4 py-2.5 rounded-lg bg-white/5 border border-white/10 text-text-primary placeholder-text-secondary focus:outline-none focus:border-brand/50 transition-colors resize-none"
          />
        </div>

        <div className="flex gap-3 pt-2">
          <button
            type="button"
            onClick={() => navigate('/agents/agent-digital-qa')}
            className="px-6 py-2.5 rounded-lg glass-panel text-sm font-semibold text-text-secondary hover:text-text-primary transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="px-8 py-2.5 rounded-lg bg-brand text-primary-foreground text-sm font-semibold hover:opacity-90 transition-opacity disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {submitting ? 'Running Audit...' : 'Run Audit'}
          </button>
        </div>
      </form>
    </div>
  );
}
