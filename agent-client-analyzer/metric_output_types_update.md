# Metric Output Types, Processing Config & Visualisation — Schema Update

## Core Design Change

The previous design assumed all metrics resolve to a single scalar. That assumption is dropped.

Every metric now has an **output type** that describes the shape of its resolved data:

| `output_type` | Shape of `resolved_payload` | Example |
|---|---|---|
| `scalar` | `{ "value": 94.7 }` | SLA compliance % |
| `categorical` | `{ "password_reset": 24, "onboarding": 12 }` | Ticket count by category |
| `timeseries` | `[{ "date": "2025-01", "value": 42 }, ...]` | Tickets closed per month |

- `scalar` metrics continue to populate `resolved_value` (existing column).
- `categorical` and `timeseries` metrics populate a new `resolved_payload` JSONB column instead.
- A `categorical` or `timeseries` metric can still be used in a derived metric expression by declaring an **aggregation** in the `derivation_config.variables` entry — e.g. sum all category values down to a scalar before substituting into the expression.

---

## Migration

```sql
-- ============================================================
-- METRIC OUTPUT TYPES, PROCESSING CONFIG & VISUALISATION
-- ============================================================


-- ------------------------------------------------------------
-- 1. metric_definitions
--    Replaces the previous scalar-only assumption with an
--    explicit output_type. Adds visualisation_config so the
--    report renderer knows how to plot this metric.
-- ------------------------------------------------------------
ALTER TABLE metric_definitions

    -- What shape of data this metric produces.
    -- scalar      → single number, populates resolved_value
    -- categorical → key/value pairs, populates resolved_payload
    -- timeseries  → ordered date+value pairs, populates resolved_payload
    ADD COLUMN output_type                  VARCHAR(20)     NOT NULL DEFAULT 'scalar'
                                            CHECK (output_type IN ('scalar', 'categorical', 'timeseries')),

    -- Default mode: tool or derived (unchanged from previous migration)
    ADD COLUMN default_metric_mode          VARCHAR(20)     NOT NULL DEFAULT 'tool'
                                            CHECK (default_metric_mode IN ('tool', 'derived')),

    -- How to transform raw tool output into the resolved shape.
    -- Shape depends on output_type — documented below.
    ADD COLUMN default_processing_config    JSONB           NOT NULL DEFAULT '{}',

    -- How to compute this metric from other resolved metrics.
    -- Only used when default_metric_mode = 'derived'.
    ADD COLUMN default_derivation_config    JSONB           NOT NULL DEFAULT '{}',

    -- How to render this metric in a report.
    -- Stored on the definition as a sensible default.
    -- Can be overridden at client_metrics level.
    ADD COLUMN default_visualisation_config JSONB           NOT NULL DEFAULT '{}';


-- ------------------------------------------------------------
-- 2. client_metrics
--    Per-client overrides. NULL = inherit from metric_definition.
-- ------------------------------------------------------------
ALTER TABLE client_metrics

    ADD COLUMN metric_mode              VARCHAR(20)
                                        CHECK (metric_mode IN ('tool', 'derived')),

    ADD COLUMN processing_config        JSONB,

    ADD COLUMN derivation_config        JSONB,

    -- Per-client visualisation override (e.g. different chart type)
    ADD COLUMN visualisation_config     JSONB;


-- ------------------------------------------------------------
-- 3. report_run_results
--    Adds resolved_payload for non-scalar output types.
--    resolved_value remains for scalar metrics.
--    Adds processing_log for debug tracing.
-- ------------------------------------------------------------
ALTER TABLE report_run_results

    -- Populated for scalar metrics after processing.
    ADD COLUMN resolved_value       NUMERIC(18, 6),

    -- Populated for categorical and timeseries metrics after processing.
    -- null for scalar metrics.
    ADD COLUMN resolved_payload     JSONB,

    -- Step-by-step log of processing applied.
    ADD COLUMN processing_log       JSONB           NOT NULL DEFAULT '[]';


-- ------------------------------------------------------------
-- 4. Effective config view
--    Resolves client-level overrides over definition defaults.
--    Used by the report snapshot query.
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_client_metric_effective_config AS
SELECT
    cm.id                                                                       AS client_metric_id,
    cm.client_id,
    cm.metric_definition_id,
    cm.is_enabled,
    cm.target_value,
    cm.warning_threshold,
    cm.critical_threshold,
    md.output_type,
    COALESCE(cm.metric_mode,                md.default_metric_mode)             AS effective_mode,
    COALESCE(cm.processing_config,          md.default_processing_config)       AS effective_processing_config,
    COALESCE(cm.derivation_config,          md.default_derivation_config)       AS effective_derivation_config,
    COALESCE(cm.visualisation_config,       md.default_visualisation_config)    AS effective_visualisation_config,
    md.name                                                                     AS metric_name,
    md.slug                                                                     AS metric_slug,
    md.unit                                                                     AS metric_unit
FROM client_metrics cm
JOIN metric_definitions md ON md.id = cm.metric_definition_id;
```

---

## Config Shapes

### `processing_config` — scalar output

```jsonc
{
  // Dot-notation path into the raw payload to extract target data.
  // null = use whole payload.
  "extract_field": "data.tickets",

  "aggregation": {
    // value | sum | avg | min | max | count | percentile | std | median
    "type": "percentile",
    // Field on each array item to aggregate over. null if already flat numbers.
    "field": "resolution_time_hours",
    "params": { "q": 95 }
  },

  // Optional formula applied to aggregation result. "x" = aggregation output.
  "formula": "x * 100"
}
```

---

### `processing_config` — categorical output

```jsonc
{
  // Path to the array of items in the raw payload.
  "extract_field": "data.tickets",

  "categorical": {
    // Field on each item to use as the category label (the key).
    "key_field": "category",
    // Field on each item to use as the numeric value.
    "value_field": "count",
    // Optional: aggregation to apply when multiple items share the same key.
    // sum | avg | count | max | min  — default: sum
    "aggregate_duplicates": "sum"
  }
}
```

**Example — raw tool output:**
```json
{
  "data": {
    "tickets": [
      { "category": "password_reset",  "count": 24 },
      { "category": "user_onboarding", "count": 12 },
      { "category": "lagging_issues",  "count": 42 }
    ]
  }
}
```

**Resolved payload after processing:**
```json
{
  "password_reset":  24,
  "user_onboarding": 12,
  "lagging_issues":  42
}
```

---

### `processing_config` — timeseries output

```jsonc
{
  // Path to the array of data points in the raw payload.
  "extract_field": "data.monthly",

  "timeseries": {
    // Field on each item to use as the date/label on the x-axis.
    "date_field": "month",
    // Field on each item to use as the numeric value on the y-axis.
    "value_field": "closed_count",
    // Optional: sort order for the output. "asc" | "desc" — default: "asc"
    "sort": "asc"
  }
}
```

**Resolved payload after processing:**
```json
[
  { "date": "2025-01", "value": 38 },
  { "date": "2025-02", "value": 45 },
  { "date": "2025-03", "value": 31 }
]
```

---

### `derivation_config`

For `scalar` derived metrics, variables reference other scalar metrics directly.

For `categorical` or `timeseries` derived metrics, each variable must declare how to reduce a non-scalar dependency to a scalar before substituting into the expression.

```jsonc
{
  "expression": "closed / (open + closed) * 100",

  "variables": {
    // Scalar dependency — use resolved_value directly
    "open": {
      "client_metric_id": "<uuid>",
      "reduce": null
    },

    // Scalar dependency
    "closed": {
      "client_metric_id": "<uuid>",
      "reduce": null
    },

    // Categorical dependency — reduce to scalar before use in expression
    "total_from_categories": {
      "client_metric_id": "<uuid of a categorical metric>",
      "reduce": {
        // How to reduce the categorical/timeseries resolved_payload to a scalar.
        // sum | avg | min | max | count
        "type": "sum"
        // Optional: only include specific keys when reducing a categorical metric.
        // "keys": ["password_reset", "lagging_issues"]
      }
    }
  },

  // "error" = mark metric as error if dependency missing
  // "skip"  = mark metric as no_data if dependency missing
  "on_missing_variable": "error"
}
```

---

### `visualisation_config`

Stored on `metric_definitions.default_visualisation_config` and overridable at `client_metrics.visualisation_config`. Read by the report renderer — not used by the runner.

```jsonc
{
  // bar | line | pie | donut | table | scalar_card
  "chart_type": "bar",

  // Title shown on the chart in the report. Defaults to metric name if null.
  "title": "Tickets by Category",

  // Axis labels (relevant for bar and line charts)
  "x_label": "Category",
  "y_label": "Ticket Count",

  // For categorical bar/pie/donut: sort slices/bars by value descending
  "sort_by_value": true,

  // For line charts: show data point markers
  "show_markers": true,

  // Colour palette — optional, renderer applies defaults if omitted
  "palette": ["#2E75B6", "#ED7D31", "#A9D18E", "#FF0000"],

  // For table output: define column order and labels
  "table_columns": [
    { "key": "category", "label": "Category" },
    { "key": "count",    "label": "Count" }
  ]
}
```

---

## Implementation Plan

### 1. Run Migration

Apply the SQL above. All new columns are nullable or have safe defaults — no existing data is affected.

---

### 2. Metric Definition Endpoints — Validation Updates

**`POST /metric-definitions/` and `PATCH /metric-definitions/{id}/`**

Add these validation rules:

- `output_type` must be `scalar`, `categorical`, or `timeseries`.
- If `default_metric_mode = 'tool'`:
  - `default_processing_config` must be provided and must match the shape for the declared `output_type`.
  - For `scalar` → validate `aggregation.type` is a known value.
  - For `categorical` → `categorical.key_field` and `categorical.value_field` are required.
  - For `timeseries` → `timeseries.date_field` and `timeseries.value_field` are required.
- If `default_metric_mode = 'derived'`:
  - `default_derivation_config` is required, must contain `expression` and `variables`.
  - For each variable with a non-scalar dependency (`reduce` is not null), `reduce.type` must be a known aggregation type.
- `default_visualisation_config.chart_type` must be one of `bar`, `line`, `pie`, `donut`, `table`, `scalar_card`.
- Cross-validate chart type against output type:
  - `scalar` → only `scalar_card` or `table`
  - `categorical` → `bar`, `pie`, `donut`, or `table`
  - `timeseries` → `line`, `bar`, or `table`
  - Return HTTP 422 if mismatched.

---

### 3. Client Metric Endpoints — Validation Updates

**`POST /clients/{client_id}/metrics/` and `PATCH /clients/{client_id}/metrics/{id}/`**

- All override fields are optional. `null` inherits from metric definition.
- If `processing_config` is provided, validate it against the metric's `output_type` (fetch from metric_definition).
- If `visualisation_config` is provided, apply the same chart-type vs output-type cross-validation.
- If `metric_mode` is switched from `tool` → `derived` and tool configs exist, return a warning in the response body but do not error.

---

### 4. Snapshot Query — Updates

The report snapshot query reads from `v_client_metric_effective_config` and must also include `output_type` in the snapshot per metric so the runner knows which processing branch to follow.

The snapshot shape per metric:

```jsonc
{
  "client_metric_id": "...",
  "metric_name": "Ticket Count by Category",
  "output_type": "categorical",           // scalar | categorical | timeseries
  "effective_mode": "tool",               // tool | derived
  "effective_processing_config": { ... },
  "effective_derivation_config": { ... },
  "effective_visualisation_config": { ... },
  "warning_threshold": null,
  "critical_threshold": null,
  "tool_configs": [ ... ]                 // only populated when effective_mode = 'tool'
}
```

---

### 5. Report Runner — Processing Branches

**Pass 1 — Tool metrics**, branching by `output_type`:

- **`scalar`** — extract field → aggregate → formula → store `resolved_value`. `resolved_payload = null`.
- **`categorical`** — extract field → group by `key_field`, aggregate `value_field` per key → store result as `resolved_payload`. `resolved_value = null`.
- **`timeseries`** — extract field → map each item to `{ date, value }` → sort → store as `resolved_payload`. `resolved_value = null`.

**Pass 2 — Derived metrics:**

Before substituting a variable into the expression:
- If the dependency is `scalar` → use `resolved_value` directly.
- If the dependency is `categorical` or `timeseries` and `reduce` is defined → apply the reduction (sum/avg/min/max/count) across the values in `resolved_payload` to produce a scalar, then substitute.
- If `reduce` is null but the dependency is not scalar → mark as error.

---

### 6. Report Results — `result_status` for Non-Scalar Metrics

`warning_threshold` and `critical_threshold` on `client_metrics` only apply to scalar metrics and to derived metrics that resolve to a scalar. For `categorical` and `timeseries` metrics:

- If data was returned → `result_status = 'ok'`
- If the tool returned an empty payload → `result_status = 'no_data'`
- If the tool call failed → `result_status = 'error'`

---

### 7. Test Endpoint — Response Updates

`POST .../tools/{id}/test/` should return the full resolved shape, not just a scalar:

```jsonc
{
  "success": true,
  "raw_payload": { ... },
  "output_type": "categorical",
  "resolved_value": null,
  "resolved_payload": {
    "password_reset":  24,
    "user_onboarding": 12,
    "lagging_issues":  42
  },
  "processing_log": [
    { "step": "extract_field", "field": "data.tickets", "result_type": "list", "item_count": 3 },
    { "step": "categorical", "key_field": "category", "value_field": "count", "keys_found": 3 }
  ],
  "error": null
}
```

---

## Summary of All Changes

| Area | Change |
|---|---|
| `metric_definitions` | + `output_type`, `default_metric_mode`, `default_processing_config`, `default_derivation_config`, `default_visualisation_config` |
| `client_metrics` | + `metric_mode`, `processing_config`, `derivation_config`, `visualisation_config` (all nullable) |
| `report_run_results` | + `resolved_value` (scalar), `resolved_payload` (categorical/timeseries), `processing_log` |
| `v_client_metric_effective_config` | Updated to include `output_type` and `visualisation_config` |
| Metric definition endpoints | Validate processing config shape per output type; validate chart type vs output type |
| Client metric endpoints | Same validations on overrides; warn on mode switch with existing tool configs |
| Snapshot query | Include `output_type` and `effective_visualisation_config` per metric |
| Report runner Pass 1 | Branch by `output_type` — scalar, categorical, or timeseries processing |
| Report runner Pass 2 | Reduce non-scalar dependencies to scalar before expression substitution |
| `result_status` logic | Threshold evaluation only for scalar metrics; categorical/timeseries use presence-based status |
| Test endpoint | Return `output_type`, `resolved_payload`, updated `processing_log` |
