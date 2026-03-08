import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Building2,
  Loader2,
  Plus,
  Settings2,
  AlertCircle,
  RefreshCcw,
} from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
import AddMetricModal from '@/features/agent-client-analyzer/components/AddMetricModal';
import MetricConfigCard from '@/features/agent-client-analyzer/components/MetricConfigCard';

const analyzerClient = createAgentClient('agent-client-analyzer');

export default function ClientDetailPage() {
  const { clientId } = useParams();
  const navigate = useNavigate();

  const [client, setClient] = useState(null);
  const [clientsLoading, setClientsLoading] = useState(true);

  const [definitions, setDefinitions] = useState([]);
  const [definitionsLoading, setDefinitionsLoading] = useState(true);

  const [clientMetrics, setClientMetrics] = useState([]);
  const [metricsLoading, setMetricsLoading] = useState(true);

  const [showAddModal, setShowAddModal] = useState(false);
  const [pageError, setPageError] = useState('');
  const [busyMetricId, setBusyMetricId] = useState(null);

  const assignedDefinitionIds = useMemo(
    () => new Set(clientMetrics.map((m) => m.metric_definition_id)),
    [clientMetrics]
  );

  const availableDefinitions = useMemo(() => {
    return definitions.filter((d) => !assignedDefinitionIds.has(d.id));
  }, [definitions, assignedDefinitionIds]);

  const fetchClient = async () => {
    try {
      setClientsLoading(true);
      setPageError('');

      const res = await analyzerClient.get('/clients');
      const clients = res.data?.data || [];
      const selected = clients.find((c) => String(c.id) === String(clientId));

      if (!selected) {
        setPageError('Client not found.');
        setClient(null);
        return;
      }

      setClient(selected);
    } catch (err) {
      console.error('Failed to fetch client list:', err);
      setPageError('Failed to load client details.');
    } finally {
      setClientsLoading(false);
    }
  };

  const fetchDefinitions = async () => {
    try {
      setDefinitionsLoading(true);
      const res = await analyzerClient.get('/metric-definitions/');
      setDefinitions(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error('Failed to fetch metric definitions:', err);
      setDefinitions([]);
    } finally {
      setDefinitionsLoading(false);
    }
  };

  const fetchClientMetrics = async () => {
    try {
      setMetricsLoading(true);
      const res = await analyzerClient.get(`/clients/${clientId}/metrics/`);
      setClientMetrics(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error('Failed to fetch client metrics:', err);
      setClientMetrics([]);
    } finally {
      setMetricsLoading(false);
    }
  };

  useEffect(() => {
    fetchClient();
    fetchDefinitions();
    fetchClientMetrics();
  }, [clientId]);

  const refreshAll = async () => {
    await Promise.all([fetchClient(), fetchDefinitions(), fetchClientMetrics()]);
  };

  const handleAddMetric = async (payload) => {
    try {
      setBusyMetricId('creating');
      await analyzerClient.post(`/clients/${clientId}/metrics/`, payload);
      setShowAddModal(false);
      await fetchClientMetrics();
    } catch (err) {
      console.error('Failed to create client metric:', err);
      const detail = err?.response?.data?.detail;
      throw new Error(detail || 'Failed to add metric.');
    } finally {
      setBusyMetricId(null);
    }
  };

  const handleUpdateMetric = async (metricId, payload) => {
    try {
      setBusyMetricId(metricId);
      const res = await analyzerClient.patch(`/clients/${clientId}/metrics/${metricId}/`, payload);

      setClientMetrics((prev) =>
        prev.map((metric) => (metric.id === metricId ? res.data : metric))
      );
    } catch (err) {
      console.error('Failed to update metric:', err);
      const detail = err?.response?.data?.detail;
      throw new Error(detail || 'Failed to update metric.');
    } finally {
      setBusyMetricId(null);
    }
  };

  const handleDeleteMetric = async (metricId) => {
    try {
      setBusyMetricId(metricId);
      await analyzerClient.delete(`/clients/${clientId}/metrics/${metricId}/`);
      setClientMetrics((prev) => prev.filter((metric) => metric.id !== metricId));
    } catch (err) {
      console.error('Failed to delete metric:', err);
      const detail = err?.response?.data?.detail;
      throw new Error(detail || 'Failed to delete metric.');
    } finally {
      setBusyMetricId(null);
    }
  };

  const loading = clientsLoading || definitionsLoading || metricsLoading;

  if (loading && !client) {
    return (
      <div className="p-8 pb-20">
        <div className="glass-panel p-8 flex items-center gap-3 text-text-secondary">
          <Loader2 size={18} className="animate-spin" />
          Loading client metric configuration...
        </div>
      </div>
    );
  }

  if (pageError || !client) {
    return (
      <div className="p-8 pb-20">
        <button
          onClick={() => navigate(-1)}
          className="btn btn-glass mb-6 flex items-center gap-2"
        >
          <ArrowLeft size={16} />
          Back
        </button>

        <div className="glass-panel p-8 border border-red-500/20">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-lg bg-red-500/10 text-red-400 flex items-center justify-center">
              <AlertCircle size={18} />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-text-primary">Unable to load client</h2>
              <p className="text-text-secondary mt-1">
                {pageError || 'This client could not be found.'}
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="p-8 pb-20 animate-in fade-in slide-in-from-bottom-2 duration-300">
      <div className="flex flex-col gap-6 mb-8">
        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={() => navigate(-1)}
            className="btn btn-glass flex items-center gap-2"
          >
            <ArrowLeft size={16} />
            Back
          </button>

          <button
            onClick={refreshAll}
            className="btn btn-glass flex items-center gap-2"
          >
            <RefreshCcw size={16} />
            Refresh
          </button>
        </div>

        <div className="glass-panel p-6">
          <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-6">
            <div className="flex items-start gap-4 min-w-0">
              <div className="w-14 h-14 rounded-xl bg-brand/10 text-brand flex items-center justify-center shrink-0">
                <Building2 size={24} />
              </div>

              <div className="min-w-0">
                <div className="flex items-center gap-3 flex-wrap">
                  <h1 className="text-2xl font-bold tracking-tight text-text-primary">
                    {client.name}
                  </h1>
                  <span className="text-[11px] font-mono tracking-wide uppercase px-2 py-1 rounded bg-background-tertiary border border-glass-border text-text-secondary">
                    {client.integration_name || 'Native'}
                  </span>
                </div>

                <p className="text-text-secondary mt-2">
                  Configure which metrics this client tracks, how they are processed,
                  and which tool wiring is used to resolve them.
                </p>

                <div className="flex flex-wrap gap-3 mt-4 text-sm text-text-muted">
                  <span className="px-2.5 py-1 rounded-md bg-background-tertiary border border-glass-border">
                    Client ID: {client.id}
                  </span>
                  <span className="px-2.5 py-1 rounded-md bg-background-tertiary border border-glass-border">
                    Source Client ID: {client.source_client_id}
                  </span>
                  <span className="px-2.5 py-1 rounded-md bg-background-tertiary border border-glass-border">
                    {clientMetrics.length} configured metric{clientMetrics.length === 1 ? '' : 's'}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => setShowAddModal(true)}
                className="btn btn-primary px-5 py-2.5 flex items-center gap-2"
                // disabled={availableDefinitions.length === 0}
                title={
                  availableDefinitions.length === 0
                    ? 'All available metric definitions are already assigned.'
                    : 'Assign a metric to this client'
                }
              >
                <Plus size={18} />
                Add Metric
              </button>
            </div>
          </div>
        </div>
      </div>

      {clientMetrics.length === 0 ? (
        <div className="glass-panel p-10 text-center">
          <div className="w-14 h-14 rounded-xl bg-brand/10 text-brand mx-auto flex items-center justify-center mb-4">
            <Settings2 size={24} />
          </div>
          <h2 className="text-lg font-semibold text-text-primary">No metrics configured</h2>
          <p className="text-text-secondary mt-2 max-w-2xl mx-auto">
            This client has no assigned metrics yet. Add one from the global metric
            definitions catalogue to start generating analysis and reports.
          </p>

          <button
            onClick={() => setShowAddModal(true)}
            className="btn btn-primary mt-6"
            disabled={availableDefinitions.length === 0}
          >
            <Plus size={16} />
            Add First Metric
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6">
          {clientMetrics.map((metric) => (
            <MetricConfigCard
              key={metric.id}
              metric={metric}
              metricDefinition={definitions.find((d) => d.id === metric.metric_definition_id) || null}
              saving={busyMetricId === metric.id}
              onSave={handleUpdateMetric}
              onDelete={handleDeleteMetric}
            />
          ))}
        </div>
      )}

      {showAddModal && (
        <AddMetricModal
          clientName={client.name}
          availableDefinitions={availableDefinitions}
          onClose={() => setShowAddModal(false)}
          onSubmit={handleAddMetric}
          submitting={busyMetricId === 'creating'}
        />
      )}
    </div>
  );
}