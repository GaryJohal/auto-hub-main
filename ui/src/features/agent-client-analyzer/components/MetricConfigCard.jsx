import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Loader2,
  Save,
  Trash2,
} from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
const analyzerClient = createAgentClient('agent-client-analyzer');

function toNullableNumber(value) {
  if (value === '' || value === null || value === undefined) return null;
  const num = Number(value);
  return Number.isNaN(num) ? null : num;
}

function parseMetricsList(value) {
  return String(value || '')
    .split(',')
    .map((v) => v.trim())
    .filter(Boolean);
}

function getChartTypeForOutput(outputType) {
  if (outputType === 'categorical') return 'bar';
  if (outputType === 'timeseries') return 'line';
  return 'scalar_card';
}

function objectToKeyValueRows(obj) {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return [];
  return Object.entries(obj).map(([key, value]) => ({
    key,
    value: typeof value === 'string' ? value : JSON.stringify(value),
  }));
}

function keyValueRowsToObject(rows) {
  const out = {};
  rows.forEach((row) => {
    const key = String(row.key || '').trim();
    if (!key) return;

    const raw = String(row.value ?? '').trim();
    if (raw === '') {
      out[key] = '';
      return;
    }

    if (raw === 'true') {
      out[key] = true;
      return;
    }
    if (raw === 'false') {
      out[key] = false;
      return;
    }
    if (raw === 'null') {
      out[key] = null;
      return;
    }
    if (!Number.isNaN(Number(raw)) && raw !== '') {
      out[key] = Number(raw);
      return;
    }

    try {
      out[key] = JSON.parse(raw);
    } catch {
      out[key] = raw;
    }
  });
  return out;
}

function deriveUiState(metric, metricDefinition) {
  const outputType = metricDefinition?.output_type || 'scalar';
  const processing = metric.processing_config || metricDefinition?.default_processing_config || {};
  const derivation = metric.derivation_config || metricDefinition?.default_derivation_config || {};
  const visual = metric.visualisation_config || metricDefinition?.default_visualisation_config || {};
  const primaryTool = Array.isArray(metric.tool_configs) && metric.tool_configs.length > 0
    ? metric.tool_configs[0]
    : null;

  return {
    is_enabled: metric.is_enabled ?? true,
    target_value: metric.target_value ?? '',
    warning_threshold: metric.warning_threshold ?? '',
    critical_threshold: metric.critical_threshold ?? '',
    metric_mode: metric.metric_mode || metricDefinition?.default_metric_mode || 'tool',
    output_type: outputType,

    selectedSourceId: primaryTool?.agent_integration_id ? String(primaryTool.agent_integration_id) : '',
    selectedToolId: primaryTool?.integration_tool_id || '',
    tool_priority: primaryTool?.priority || 1,

    extract_field: processing?.extract_field || '',
    aggregation_type: processing?.aggregation_type || 'value',
    aggregation_field: processing?.aggregation_field || '',
    formula: processing?.formula || '',
    key_field: processing?.key_field || '',
    value_field: processing?.value_field || '',
    date_field: processing?.date_field || '',

    derivation_expression: derivation?.expression || '',
    derivation_metrics: Array.isArray(derivation?.metrics) ? derivation.metrics.join(', ') : '',

    chart_type: visual?.chart_type || getChartTypeForOutput(outputType),
    x_label: visual?.x_label || '',
    y_label: visual?.y_label || '',

    toolParamsEntries: objectToKeyValueRows(primaryTool?.tool_params || {}),
  };
}

function buildProcessingConfig(form) {
  if (form.metric_mode !== 'tool') return {};

  const base = {
    extract_field: form.extract_field || '',
    output_type: form.output_type,
  };

  if (form.output_type === 'scalar') {
    return {
      ...base,
      aggregation_type: form.aggregation_type || 'value',
      aggregation_field:
        form.aggregation_type !== 'value' ? form.aggregation_field || '' : '',
      formula: form.formula || '',
    };
  }

  if (form.output_type === 'categorical') {
    return {
      ...base,
      key_field: form.key_field || '',
      value_field: form.value_field || '',
    };
  }

  return {
    ...base,
    date_field: form.date_field || '',
    value_field: form.value_field || '',
  };
}

function buildDerivationConfig(form) {
  if (form.metric_mode !== 'derived') return {};
  return {
    expression: form.derivation_expression || '',
    metrics: parseMetricsList(form.derivation_metrics),
  };
}

function buildVisualisationConfig(form) {
  return {
    chart_type: form.chart_type || getChartTypeForOutput(form.output_type),
    x_label: form.output_type === 'scalar' ? '' : form.x_label || '',
    y_label: form.output_type === 'scalar' ? '' : form.y_label || '',
  };
}

export default function MetricConfigCard({
  metric,
  metricDefinition,
  saving = false,
  onSave,
  onDelete,
}) {
  const [expanded, setExpanded] = useState(false);
  const [error, setError] = useState('');
  const [successFlash, setSuccessFlash] = useState('');
  const [sortOrder, setSortOrder] = useState(metric.sort_order || 0);
  const [sources, setSources] = useState([]);
  const [tools, setTools] = useState([]);
  const [loadingSources, setLoadingSources] = useState(false);
  const [loadingTools, setLoadingTools] = useState(false);

  const [form, setForm] = useState(() => deriveUiState(metric, metricDefinition));

  const selectedTool = useMemo(
    () => tools.find((tool) => tool.id === form.selectedToolId) || null,
    [tools, form.selectedToolId]
  );

  useEffect(() => {
    setForm(deriveUiState(metric, metricDefinition));
  }, [metric, metricDefinition]);

  useEffect(() => {
    const timer = successFlash ? setTimeout(() => setSuccessFlash(''), 1800) : null;
    return () => timer && clearTimeout(timer);
  }, [successFlash]);

  useEffect(() => {
    const loadSources = async () => {
      try {
        setLoadingSources(true);
        const res = await analyzerClient.get('/integration-sources/');
        setSources(Array.isArray(res.data) ? res.data : []);
      } catch (err) {
        console.error('Failed to load integration sources', err);
      } finally {
        setLoadingSources(false);
      }
    };

    if (expanded) {
      loadSources();
    }
  }, [expanded]);

  useEffect(() => {
    const loadTools = async () => {
      if (!form.selectedSourceId) {
        setTools([]);
        return;
      }

      try {
        setLoadingTools(true);
        const res = await analyzerClient.get(`/integration-sources/${form.selectedSourceId}/tools/`);
        setTools(Array.isArray(res.data) ? res.data : []);
      } catch (err) {
        console.error('Failed to load tools', err);
      } finally {
        setLoadingTools(false);
      }
    };

    if (expanded) {
      loadTools();
    }
  }, [expanded, form.selectedSourceId]);
  console.log(form)
  useEffect(() => {
    if (!selectedTool?.params_schema?.properties) return;

    if (form.toolParamsEntries.length > 0) return;

    const rows = Object.entries(selectedTool.params_schema.properties).map(([key, schema]) => ({
      key,
      value: schema?.default !== undefined ? String(schema.default) : '',
    }));

    setForm((prev) => ({ ...prev, toolParamsEntries: rows }));
  }, [selectedTool, form.toolParamsEntries.length]);

  const handleChange = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleOutputTypeChange = (outputType) => {
    setForm((prev) => ({
      ...prev,
      output_type: outputType,
      chart_type: getChartTypeForOutput(outputType),
      key_field: outputType === 'categorical' ? prev.key_field : '',
      date_field: outputType === 'timeseries' ? prev.date_field : '',
      x_label: outputType === 'scalar' ? '' : prev.x_label,
      y_label: outputType === 'scalar' ? '' : prev.y_label,
    }));
  };

  const updateToolParamRow = (index, patch) => {
    setForm((prev) => {
      const next = [...prev.toolParamsEntries];
      next[index] = { ...next[index], ...patch };
      return { ...prev, toolParamsEntries: next };
    });
  };

  const addToolParamRow = () => {
    setForm((prev) => ({
      ...prev,
      toolParamsEntries: [...prev.toolParamsEntries, { key: '', value: '' }],
    }));
  };

  const removeToolParamRow = (index) => {
    setForm((prev) => ({
      ...prev,
      toolParamsEntries: prev.toolParamsEntries.filter((_, i) => i !== index),
    }));
  };

  const handleSave = async () => {
    setError('');

    try {
      if (form.metric_mode === 'tool') {
        if (form.output_type === 'categorical' && (!form.key_field || !form.value_field)) {
          throw new Error('Categorical metrics require key field and value field.');
        }
        if (form.output_type === 'timeseries' && (!form.date_field || !form.value_field)) {
          throw new Error('Timeseries metrics require date field and value field.');
        }
      }

      if (form.metric_mode === 'derived' && !form.derivation_expression.trim()) {
        throw new Error('Derived metrics require an expression.');
      }

      const payload = {
        is_enabled: !!form.is_enabled,
        target_value: toNullableNumber(form.target_value),
        warning_threshold: toNullableNumber(form.warning_threshold),
        critical_threshold: toNullableNumber(form.critical_threshold),
        metric_mode: form.metric_mode || null,
        sort_order: Number(form.sort_order || 1),
        processing_config: buildProcessingConfig(form),
        derivation_config: buildDerivationConfig(form),
        visualisation_config: buildVisualisationConfig(form),
      };

      if (form.selectedSourceId && form.selectedToolId) {
        payload.tool_config = {
          agent_integration_id: form.selectedSourceId,
          integration_tool_id: form.selectedToolId,
          priority: Number(form.tool_priority || 1),
          tool_params: keyValueRowsToObject(form.toolParamsEntries),
        };
      }

      await onSave(metric.id, payload);
      setSuccessFlash('Saved');
    } catch (err) {
      setError(err.message || 'Failed to save metric.');
    }
  };

  const handleDelete = async () => {
    setError('');
    const confirmed = window.confirm(`Remove "${metric.metric_name}" from this client?`);
    if (!confirmed) return;

    try {
      await onDelete(metric.id);
    } catch (err) {
      setError(err.message || 'Failed to delete metric.');
    }
  };

  return (
    <div className="glass-panel p-6">
      <div className="flex flex-col xl:flex-row xl:items-start xl:justify-between gap-5">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <h3 className="text-lg font-semibold text-text-primary">
              {metric.metric_name}
            </h3>

            <span className={`text-[11px] font-medium px-2 py-1 rounded-full border ${
              form.is_enabled
                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                : 'bg-background-tertiary text-text-muted border-glass-border'
            }`}>
              {form.is_enabled ? 'Enabled' : 'Disabled'}
            </span>

            <span className="text-[11px] px-2 py-1 rounded-full bg-background-tertiary border border-glass-border text-text-secondary">
              {metricDefinition?.output_type || 'scalar'}
            </span>

            {(metric.metric_unit || metricDefinition?.unit) && (
              <span className="text-[11px] px-2 py-1 rounded-full bg-background-tertiary border border-glass-border text-text-secondary">
                Unit: {metric.metric_unit || metricDefinition?.unit}
              </span>
            )}
          </div>

          <p className="text-sm text-text-secondary mt-2 max-w-4xl">
            {metricDefinition?.description || 'Client-level metric override'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={() => setExpanded((prev) => !prev)} className="btn btn-glass">
            {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            {expanded ? 'Collapse' : 'Configure'}
          </button>

          <button onClick={handleSave} disabled={saving} className="btn btn-primary">
            {saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
            Save
          </button>

          <button
            onClick={handleDelete}
            disabled={saving}
            className="btn btn-glass text-red-400 hover:text-red-300 hover:bg-red-500/10 hover:border-red-500/30"
          >
            <Trash2 size={16} />
            Remove
          </button>
        </div>
      </div>

      {expanded && (
        <div className="mt-6 pt-6 border-t border-glass-border space-y-6">
          {error && (
            <div className="rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300 flex items-start gap-2">
              <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {successFlash && (
            <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/10 p-3 text-sm text-emerald-300">
              {successFlash}
            </div>
          )}

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">1. Core Settings</div>
            <div className="grid grid-cols-4 gap-6">
              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Enabled</label>
                <select
                  className="input-glass"
                  value={String(form.is_enabled)}
                  onChange={(e) => handleChange('is_enabled', e.target.value === 'true')}
                >
                  <option value="true">True</option>
                  <option value="false">False</option>
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Target</label>
                <input className="input-glass" type="number" step="any" value={form.target_value} onChange={(e) => handleChange('target_value', e.target.value)} />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Warning Threshold</label>
                <input className="input-glass" type="number" step="any" value={form.warning_threshold} onChange={(e) => handleChange('warning_threshold', e.target.value)} />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Critical Threshold</label>
                <input className="input-glass" type="number" step="any" value={form.critical_threshold} onChange={(e) => handleChange('critical_threshold', e.target.value)} />
              </div>
            </div>

            <div className="grid grid-cols-4 gap-6">
              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Mode</label>
                <select className="input-glass" value={form.metric_mode} onChange={(e) => handleChange('metric_mode', e.target.value)}>
                  <option value="tool">Tool-Driven</option>
                  <option value="derived">Derived</option>
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Output Type</label>
                <select className="input-glass" value={form.output_type} onChange={(e) => handleOutputTypeChange(e.target.value)}>
                  <option value="scalar">Scalar</option>
                  <option value="categorical">Categorical</option>
                  <option value="timeseries">Timeseries</option>
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Unit</label>
                <input className="input-glass bg-white/5" value={metric.metric_unit || metricDefinition?.unit || ''} disabled />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Sort Order</label>
                <input className="input-glass" type="number" value={form.sort_order} onChange={(e) => handleChange('sort_order', e.target.value)} />
              </div>
            </div>
          </div>

          <div className="w-full h-px bg-glass-border" />

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">2. Data Processing</div>

            {form.metric_mode === 'tool' ? (
              <>
                <div className="grid grid-cols-2 gap-6">
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-text-secondary">Integration Source</label>
                    <select
                      className="input-glass"
                      value={form.selectedSourceId}
                      onChange={(e) => handleChange('selectedSourceId', e.target.value)}
                    >
                      <option value="">
                        {loadingSources ? 'Loading sources...' : 'Select a source'}
                      </option>
                      {sources.map((source) => (
                        <option key={source.id} value={source.id}>
                          {source.display_name || source.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-text-secondary">Integration Tool</label>
                    <select
                      className="input-glass"
                      value={form.selectedToolId}
                      onChange={(e) => handleChange('selectedToolId', e.target.value)}
                      disabled={!form.selectedSourceId}
                    >
                      <option value="">
                        {loadingTools ? 'Loading tools...' : 'Select a tool'}
                      </option>
                      {tools.map((tool) => (
                        <option key={tool.id} value={tool.id}>
                          {tool.display_name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="flex flex-col gap-1">
                  <label className="text-xs text-text-secondary">Extract Path</label>
                  <input
                    className="input-glass font-mono text-sm"
                    placeholder="e.g. data.results"
                    value={form.extract_field}
                    onChange={(e) => handleChange('extract_field', e.target.value)}
                  />
                </div>

                {form.output_type === 'scalar' && (
                  <div className="grid grid-cols-3 gap-6">
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Aggregation Type</label>
                      <select className="input-glass" value={form.aggregation_type} onChange={(e) => handleChange('aggregation_type', e.target.value)}>
                        <option value="value">Direct Value</option>
                        <option value="sum">Sum</option>
                        <option value="avg">Average</option>
                        <option value="count">Count</option>
                      </select>
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Aggregation Field</label>
                      <input
                        className="input-glass"
                        value={form.aggregation_field}
                        onChange={(e) => handleChange('aggregation_field', e.target.value)}
                        disabled={form.aggregation_type === 'value'}
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Formula</label>
                      <input
                        className="input-glass font-mono"
                        value={form.formula}
                        onChange={(e) => handleChange('formula', e.target.value)}
                      />
                    </div>
                  </div>
                )}

                {form.output_type === 'categorical' && (
                  <div className="grid grid-cols-2 gap-6">
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Key Field</label>
                      <input className="input-glass" value={form.key_field} onChange={(e) => handleChange('key_field', e.target.value)} />
                    </div>
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Value Field</label>
                      <input className="input-glass" value={form.value_field} onChange={(e) => handleChange('value_field', e.target.value)} />
                    </div>
                  </div>
                )}

                {form.output_type === 'timeseries' && (
                  <div className="grid grid-cols-2 gap-6">
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Timestamp Field</label>
                      <input className="input-glass" value={form.date_field} onChange={(e) => handleChange('date_field', e.target.value)} />
                    </div>
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Value Field</label>
                      <input className="input-glass" value={form.value_field} onChange={(e) => handleChange('value_field', e.target.value)} />
                    </div>
                  </div>
                )}

                <div className="flex flex-col gap-3">
                  <div className="text-xs font-semibold text-text-secondary">Tool Parameters</div>

                  {form.toolParamsEntries.map((row, index) => (
                    <div key={`${row.key}-${index}`} className="grid grid-cols-[1fr_1fr_auto] gap-3">
                      <input
                        className="input-glass"
                        placeholder="key"
                        value={row.key}
                        onChange={(e) => updateToolParamRow(index, { key: e.target.value })}
                      />
                      <input
                        className="input-glass"
                        placeholder="value"
                        value={row.value}
                        onChange={(e) => updateToolParamRow(index, { value: e.target.value })}
                      />
                      <button
                        type="button"
                        className="px-3 rounded-lg border border-glass-border hover:bg-white/5"
                        onClick={() => removeToolParamRow(index)}
                      >
                        Remove
                      </button>
                    </div>
                  ))}

                  <div>
                    <button type="button" className="btn btn-glass" onClick={addToolParamRow}>
                      Add Param
                    </button>
                  </div>
                </div>
              </>
            ) : (
              <div className="grid grid-cols-2 gap-6">
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-text-secondary">Derivation Expression</label>
                  <input
                    className="input-glass font-mono"
                    value={form.derivation_expression}
                    onChange={(e) => handleChange('derivation_expression', e.target.value)}
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label className="text-xs text-text-secondary">Dependent Metrics</label>
                  <input
                    className="input-glass"
                    value={form.derivation_metrics}
                    onChange={(e) => handleChange('derivation_metrics', e.target.value)}
                  />
                </div>
              </div>
            )}
          </div>

          <div className="w-full h-px bg-glass-border" />

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">3. Visualization</div>

            <div className="grid grid-cols-3 gap-6">
              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Chart Type</label>
                <select className="input-glass" value={form.chart_type} onChange={(e) => handleChange('chart_type', e.target.value)}>
                  {form.output_type === 'scalar' && (
                    <>
                      <option value="scalar_card">Big Number Card</option>
                      <option value="table">Table Row</option>
                    </>
                  )}
                  {form.output_type === 'categorical' && (
                    <>
                      <option value="bar">Bar</option>
                      <option value="pie">Pie</option>
                      <option value="donut">Donut</option>
                    </>
                  )}
                  {form.output_type === 'timeseries' && (
                    <>
                      <option value="line">Line</option>
                      <option value="bar">Bar</option>
                    </>
                  )}
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">X Label</label>
                <input
                  className="input-glass"
                  value={form.x_label}
                  onChange={(e) => handleChange('x_label', e.target.value)}
                  disabled={form.output_type === 'scalar'}
                />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Y Label</label>
                <input
                  className="input-glass"
                  value={form.y_label}
                  onChange={(e) => handleChange('y_label', e.target.value)}
                  disabled={form.output_type === 'scalar'}
                />
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}