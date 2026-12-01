const LABELS = {
  name: "Name",
  season: "Season",
  format: "Format",
  starts_on: "Start date",
  entry_fee_cents: "Entry fee",
  home_goals: "Home goals",
  away_goals: "Away goals",
  status: "Status",
};

// Turns a Django REST error body into a list of readable messages.
export function errorMessages(res) {
  const data = res?.data;
  if (res?.status === 403 && !data?.detail) {
    return ["Your role does not allow this."];
  }
  if (!data || typeof data !== "object") {
    return ["Something went wrong. Please try again."];
  }
  if (typeof data.detail === "string") return [data.detail];

  const messages = [];
  for (const [field, value] of Object.entries(data)) {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    messages.push(
      field === "non_field_errors" ? text : `${LABELS[field] ?? field}: ${text}`
    );
  }
  return messages.length ? messages : ["Something went wrong. Please try again."];
}

export const NETWORK_MESSAGE = "Could not reach the server. Check your connection and try again.";