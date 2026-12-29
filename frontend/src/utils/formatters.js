export function formatCurrency(amount, currency = "INR", decimals = 2) {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return "Unavailable";
  }
  const num = Number(amount);
  const symbol = currency === "INR" ? "₹" : `${currency} `;
  return `${symbol}${num.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

export function formatUnitCost(amount, currency = "INR", decimals = 4) {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return "Unavailable";
  }
  const num = Number(amount);
  const symbol = currency === "INR" ? "₹" : `${currency} `;
  return `${symbol}${num.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

export function formatInteger(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return Number(value).toLocaleString("en-IN");
}

export function formatPercent(value, decimals = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return `${Number(value).toFixed(decimals)}%`;
}

export function formatShortDate(isoDate) {
  if (!isoDate) return "";
  const parts = isoDate.split("-");
  const months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  if (parts.length === 2) {
    return `${months[Number(parts[1])] || parts[1]} ${parts[0]}`;
  }
  return `${months[Number(parts[1])] || parts[1]} ${Number(parts[2])}`;
}
