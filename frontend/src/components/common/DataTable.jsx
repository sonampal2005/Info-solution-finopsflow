import React from "react";

export default function DataTable({
  title,
  subtitle,
  columns,
  rows,
  rowKey = (row, idx) => idx,
  highlightRow,
}) {
  return (
    <div className="card">
      {(title || subtitle) && (
        <div className="chart-header">
          <div>
            {title && <h2 className="chart-title">{title}</h2>}
            {subtitle && <p className="chart-subtitle">{subtitle}</p>}
          </div>
        </div>
      )}

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={col.align === "right" ? "align-right" : ""}
                >
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} style={{ textAlign: "center", color: "#64748b", padding: "24px" }}>
                  No matching records for the selected filters.
                </td>
              </tr>
            ) : (
              rows.map((row, idx) => {
                const isHighlighted = highlightRow ? highlightRow(row) : false;
                return (
                  <tr
                    key={rowKey(row, idx)}
                    className={isHighlighted ? "row-highlight" : ""}
                  >
                    {columns.map((col) => (
                      <td
                        key={col.key}
                        className={`${col.align === "right" ? "align-right tabular" : ""}`}
                      >
                        {col.render ? col.render(row) : row[col.key]}
                      </td>
                    ))}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
