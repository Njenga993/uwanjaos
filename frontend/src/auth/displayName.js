// "Wanjiru Kamau" if the person has added a name, otherwise their email.
export function fullName(user) {
  return [user?.first_name, user?.last_name].filter(Boolean).join(" ").trim();
}

export function displayName(user) {
  return fullName(user) || user?.email || "";
}

export function initialOf(user) {
  return (fullName(user) || user?.email || "?").charAt(0);
}
