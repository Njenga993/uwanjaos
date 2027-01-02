// Money is stored as integer cents (KES 500 = 50000).
export function formatFee(cents, currency = "KES") {
  if (!cents) return "Free";
  const amount = cents / 100;
  return `${currency} ${amount.toLocaleString("en-KE", {
    minimumFractionDigits: Number.isInteger(amount) ? 0 : 2,
  })}`;
}

// Whole shillings from cents, with no "Free" for zero: 25000 -> "KES 250".
export function kes(cents, currency = "KES") {
  return `${currency} ${Math.round((cents ?? 0) / 100).toLocaleString("en-KE")}`;
}

// "500" -> 50000. M-Pesa only takes whole shillings, so decimals are invalid.
// Returns NaN if it is not a valid amount.
export function centsFromKes(text) {
  const clean = String(text).trim().replace(/,/g, "");
  if (!/^\d+$/.test(clean)) return NaN;
  return Number(clean) * 100;
}

export function kesFromCents(cents) {
  const amount = (cents ?? 0) / 100;
  return Number.isInteger(amount) ? String(amount) : amount.toFixed(2);
}

const KENYA = "Africa/Nairobi";

export function formatKickoff(iso) {
  if (!iso) return "Date to be confirmed";
  return new Date(iso).toLocaleString("en-KE", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: KENYA,
  });
}

export function formatDate(isoDate) {
  if (!isoDate) return "Not set";
  // A bare date (2026-12-05) must not shift with the time zone.
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-KE", {
    dateStyle: "medium",
    timeZone: "UTC",
  });
}

// A timestamp as a day, in Kenyan time ("19 Dec 2026").
export function formatDay(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en-KE", { dateStyle: "medium", timeZone: KENYA });
}
