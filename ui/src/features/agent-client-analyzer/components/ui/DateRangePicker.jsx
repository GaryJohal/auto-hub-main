import React from "react";

export default function DateRangePicker({ from, to, onChange, className = "" }) {
  return (
    <div className={`flex items-end gap-3 ${className}`}>
      
      <div className="flex flex items-center gap-2">
        <label className="text-xs text-text-secondary mb-1">From</label>
        <input
          type="date"
          value={from || ""}
          onChange={(e) =>
            onChange({ from: e.target.value, to })
          }
          className="bg-background-secondary text-text-primary p-2"
        />
      </div>

      <div className="flex flex items-center gap-2">
        <label className="text-xs text-text-secondary mb-1">To</label>
        <input
          type="date"
          value={to || ""}
          onChange={(e) =>
            onChange({ from, to: e.target.value })
          }
          className="bg-background-secondary text-text-primary p-2"
        />
      </div>

    </div>
  );
}