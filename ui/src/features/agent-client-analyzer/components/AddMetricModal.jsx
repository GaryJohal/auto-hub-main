import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Loader2, Plus, X } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';

const analyzerClient = createAgentClient('agent-client-analyzer');

const EMPTY_FORM = {
  selectedDefinitionId: '',
  is_enabled: true,
  target_value: '',
  warning_threshold: '',
  critical_threshold: '',

  metric_mode: 'tool',
  output_type: 'scalar',
  unit: '',

  // tool wiring
  selectedSourceId: '',
  selectedToolId: '',
  tool_priority: 1,

  // processing config fields
  extract_field: '',
  aggregation_type: 'value',
  aggregation_field: '',
  formula: '',
  key_field: '',
  value_field: '',
  date_field: '',

  // derived config fields
  derivation_expression: '',
  derivation_metrics: '',

  // visualisation config fields
  chart_type: 'scalar_card',
  x_label: '',
  y_label: '',

  // generic tool params editor
  toolParamsEntries: [],
};

function toNullableNumber(value) {
  if (value === '' || value === null || value === undefined) return null;
  const num = Number(value);
  return Number.isNaN(num) ? null : num;
}

function slugify(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
}

function parseMetricsList(value) {
  return String(value || '')
    .split(',')
    .map((v) => v.trim())
    .filter(Boolean);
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

function getChartTypeForOutput(outputType) {
  if (outputType === 'categorical') return 'bar';
  if (outputType === 'timeseries') return 'line';
  return 'scalar_card';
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

function buildToolParams(form) {
  return keyValueRowsToObject(form.toolParamsEntries);
}

function hydrateFormFromDefinition(definition) {
  const outputType = definition?.output_type || 'scalar';
  const mode = definition?.default_metric_mode || 'tool';
  const processing = definition?.default_processing_config || {};
  const derivation = definition?.default_derivation_config || {};
  const visual = definition?.default_visualisation_config || {};

  return {
    ...EMPTY_FORM,
    selectedDefinitionId: definition?.id || '',
    metric_mode: mode,
    output_type: outputType,
    unit: definition?.unit || '',

    extract_field: processing?.extract_field || '',
    aggregation_type: processing?.aggregation_type || 'value',
    aggregation_field: processing?.aggregation_field || '',
    formula: processing?.formula || '',
    key_field: processing?.key_field || '',
    value_field: processing?.value_field || '',
    date_field: processing?.date_field || '',

    derivation_expression: derivation?.expression || '',
    derivation_metrics: Array.isArray(derivation?.metrics)
      ? derivation.metrics.join(', ')
      : '',

    chart_type: visual?.chart_type || getChartTypeForOutput(outputType),
    x_label: visual?.x_label || '',
    y_label: visual?.y_label || '',
    toolParamsEntries: [],
  };
}

export default function AddMetricModal({
  clientName,
  availableDefinitions,
  onClose,
  onSubmit,
  submitting = false,
}) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState('');
  const [sources, setSources] = useState([]);
  const [tools, setTools] = useState([]);
  const [loadingSources, setLoadingSources] = useState(false);
  const [loadingTools, setLoadingTools] = useState(false);

  const selectedDefinition = useMemo(
    () => availableDefinitions.find((d) => d.id === form.selectedDefinitionId) || null,
    [availableDefinitions, form.selectedDefinitionId]
  );

  const selectedTool = useMemo(
    () => tools.find((tool) => tool.id === form.selectedToolId) || null,
    [tools, form.selectedToolId]
  );

  useEffect(() => {
    const loadSources = async () => {
      try {
        setLoadingSources(true);
        const res = await analyzerClient.get('/integration-sources/');
        setSources(Array.isArray(res.data) ? res.data : []);
      } catch (err) {
        console.error('Failed to load integration sources', err);
        setSources([]);
      } finally {
        setLoadingSources(false);
      }
    };

    loadSources();
  }, []);

  useEffect(() => {
    const loadTools = async () => {
      if (!form.selectedSourceId) {
        setTools([]);
        setForm((prev) => ({
          ...prev,
          selectedToolId: '',
          toolParamsEntries: [],
        }));
        return;
      }

      try {
        setLoadingTools(true);
        const res = await analyzerClient.get(`/integration-sources/${form.selectedSourceId}/tools/`);
        setTools(Array.isArray(res.data) ? res.data : []);
      } catch (err) {
        console.error('Failed to load tools', err);
        setTools([]);
      } finally {
        setLoadingTools(false);
      }
    };

    loadTools();
  }, [form.selectedSourceId]);

  useEffect(() => {
    if (!selectedTool?.params_schema?.properties) {
      return;
    }

    const props = selectedTool.params_schema.properties;
    const rows = Object.entries(props).map(([key, schema]) => ({
      key,
      value:
        schema?.default !== undefined
          ? String(schema.default)
          : '',
    }));

    setForm((prev) => ({
      ...prev,
      toolParamsEntries: rows,
    }));
  }, [selectedTool]);

  const handleChange = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleDefinitionChange = (definitionId) => {
    const definition = availableDefinitions.find((d) => d.id === definitionId);
    setForm(hydrateFormFromDefinition(definition));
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

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    try {
      if (!form.selectedDefinitionId) {
        throw new Error('Please select a metric definition.');
      }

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
        metric_definition_id: form.selectedDefinitionId,
        is_enabled: !!form.is_enabled,
        target_value: toNullableNumber(form.target_value),
        warning_threshold: toNullableNumber(form.warning_threshold),
        critical_threshold: toNullableNumber(form.critical_threshold),
        metric_mode: form.metric_mode || null,
        processing_config: buildProcessingConfig(form),
        derivation_config: buildDerivationConfig(form),
        visualisation_config: buildVisualisationConfig(form),
      };

      if (form.selectedSourceId && form.selectedToolId) {
        payload.tool_config = {
          agent_integration_id: Number(form.selectedSourceId),
          integration_tool_id: form.selectedToolId,
          priority: Number(form.tool_priority || 1),
          tool_params: buildToolParams(form),
        };
      }

      await onSubmit(payload);
    } catch (err) {
      setError(err.message || 'Failed to add metric.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="glass-panel w-full max-w-6xl max-h-[92vh] overflow-hidden flex flex-col">
        <div className="flex items-center justify-between px-6 py-5 border-b border-glass-border">
          <div>
            <h2 className="text-xl font-semibold text-text-primary">Add Metric</h2>
            <p className="text-sm text-text-secondary mt-1">
              Assign a metric to <span className="font-medium">{clientName}</span> without making users type raw JSON like cave monks.
            </p>
          </div>

          <button onClick={onClose} className="btn btn-glass">
            <X size={16} />
            Close
          </button>
        </div>

        <form onSubmit={handleSubmit} className="overflow-y-auto p-8 flex flex-col gap-8">
          {error && (
            <div className="rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300 flex items-start gap-2">
              <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">1. Metric Selection</div>
            <div className="grid grid-cols-2 gap-6">
              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Metric Definition</label>
                <select
                  className="input-glass"
                  value={form.selectedDefinitionId}
                  onChange={(e) => handleDefinitionChange(e.target.value)}
                  required
                >
                  <option value="">Select a metric...</option>
                  {availableDefinitions.map((definition) => (
                    <option key={definition.id} value={definition.id}>
                      {definition.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Identifier</label>
                <input
                  className="input-glass bg-white/5 cursor-not-allowed text-text-muted font-mono"
                  value={selectedDefinition?.slug || ''}
                  disabled
                />
              </div>
            </div>

            <div className="flex flex-col gap-1">
              <label className="text-xs text-text-secondary">Description</label>
              <input
                className="input-glass bg-white/5 cursor-not-allowed"
                value={selectedDefinition?.description || ''}
                disabled
              />
            </div>
          </div>

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">2. Behavior & Thresholds</div>
            <div className="grid grid-cols-3 gap-6">
              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Output Type</label>
                <select
                  className="input-glass"
                  value={form.output_type}
                  onChange={(e) => handleOutputTypeChange(e.target.value)}
                >
                  <option value="scalar">Scalar</option>
                  <option value="categorical">Categorical</option>
                  <option value="timeseries">Timeseries</option>
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Computation Mode</label>
                <select
                  className="input-glass"
                  value={form.metric_mode}
                  onChange={(e) => handleChange('metric_mode', e.target.value)}
                >
                  <option value="tool">Tool-Driven</option>
                  <option value="derived">Derived</option>
                </select>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Unit</label>
                <input className="input-glass bg-white/5" value={selectedDefinition?.unit || ''} disabled />
              </div>
            </div>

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
                <input
                  className="input-glass"
                  type="number"
                  step="any"
                  value={form.target_value}
                  onChange={(e) => handleChange('target_value', e.target.value)}
                />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Warning Threshold</label>
                <input
                  className="input-glass"
                  type="number"
                  step="any"
                  value={form.warning_threshold}
                  onChange={(e) => handleChange('warning_threshold', e.target.value)}
                />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Critical Threshold</label>
                <input
                  className="input-glass"
                  type="number"
                  step="any"
                  value={form.critical_threshold}
                  onChange={(e) => handleChange('critical_threshold', e.target.value)}
                />
              </div>
            </div>
          </div>

          <div className="w-full h-px bg-glass-border" />

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">3. Data Processing</div>

            {form.metric_mode === 'tool' ? (
              <div className="flex flex-col gap-6">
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
                    placeholder="e.g. data.results or body.user_count"
                    value={form.extract_field}
                    onChange={(e) => handleChange('extract_field', e.target.value)}
                  />
                </div>

                {form.output_type === 'scalar' && (
                  <div className="grid grid-cols-3 gap-6">
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Aggregation Type</label>
                      <select
                        className="input-glass"
                        value={form.aggregation_type}
                        onChange={(e) => handleChange('aggregation_type', e.target.value)}
                      >
                        <option value="value">Direct Value</option>
                        <option value="sum">Sum</option>
                        <option value="avg">Average</option>
                        <option value="count">Count</option>
                      </select>
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Field to Aggregate</label>
                      <input
                        className="input-glass"
                        placeholder="e.g. latency"
                        value={form.aggregation_field}
                        onChange={(e) => handleChange('aggregation_field', e.target.value)}
                        disabled={form.aggregation_type === 'value'}
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Math Formula</label>
                      <input
                        className="input-glass font-mono"
                        placeholder="e.g. x / 1024"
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
                      <input
                        className="input-glass"
                        placeholder="e.g. status_code"
                        value={form.key_field}
                        onChange={(e) => handleChange('key_field', e.target.value)}
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Value Field</label>
                      <input
                        className="input-glass"
                        placeholder="e.g. frequency"
                        value={form.value_field}
                        onChange={(e) => handleChange('value_field', e.target.value)}
                      />
                    </div>
                  </div>
                )}

                {form.output_type === 'timeseries' && (
                  <div className="grid grid-cols-2 gap-6">
                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Timestamp Field</label>
                      <input
                        className="input-glass"
                        placeholder="e.g. created_at"
                        value={form.date_field}
                        onChange={(e) => handleChange('date_field', e.target.value)}
                      />
                    </div>

                    <div className="flex flex-col gap-1">
                      <label className="text-xs text-text-secondary">Value Field</label>
                      <input
                        className="input-glass"
                        placeholder="e.g. value"
                        value={form.value_field}
                        onChange={(e) => handleChange('value_field', e.target.value)}
                      />
                    </div>
                  </div>
                )}

                <div className="flex flex-col gap-3">
                  <div className="text-xs font-semibold text-text-secondary">Tool Parameters</div>

                  {form.toolParamsEntries.length === 0 && (
                    <div className="text-xs text-text-muted">
                      No schema-derived fields found for this tool. Add custom parameters if needed.
                    </div>
                  )}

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
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-6">
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-text-secondary">Derivation Expression</label>
                  <input
                    className="input-glass font-mono"
                    placeholder="e.g. metric_a / metric_b"
                    value={form.derivation_expression}
                    onChange={(e) => handleChange('derivation_expression', e.target.value)}
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label className="text-xs text-text-secondary">Dependent Metrics</label>
                  <input
                    className="input-glass"
                    placeholder="metric_a, metric_b"
                    value={form.derivation_metrics}
                    onChange={(e) => handleChange('derivation_metrics', e.target.value)}
                  />
                </div>
              </div>
            )}
          </div>

          <div className="w-full h-px bg-glass-border" />

          <div className="flex flex-col gap-4">
            <div className="text-xs font-bold text-brand uppercase tracking-wider">4. Visualization</div>

            <div className="grid grid-cols-3 gap-6">
              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Chart Type</label>
                <select
                  className="input-glass"
                  value={form.chart_type}
                  onChange={(e) => handleChange('chart_type', e.target.value)}
                >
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
                  placeholder="e.g. Time Period"
                  value={form.x_label}
                  onChange={(e) => handleChange('x_label', e.target.value)}
                  disabled={form.output_type === 'scalar'}
                />
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-text-secondary">Y Label</label>
                <input
                  className="input-glass"
                  placeholder="e.g. Counts"
                  value={form.y_label}
                  onChange={(e) => handleChange('y_label', e.target.value)}
                  disabled={form.output_type === 'scalar'}
                />
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-6 border-t border-glass-border">
            <button type="button" onClick={onClose} className="px-6 py-2.5 rounded-lg text-primary border border-glass-border hover:bg-white/5 transition-colors text-sm font-medium">
              Cancel
            </button>
            <button type="submit" className="px-10 py-2.5 rounded-lg btn-primary py-2 px-4 flex items-center gap-2 text-sm" disabled={submitting}>
              {submitting ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />}
              Add Metric
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}