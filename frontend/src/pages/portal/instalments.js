export const NO_INSTALMENTS = { allow: false, minDepositPercent: "50", dueOn: "", lockLineups: false };

export function instalmentsFrom(competition) {
  return {
    allow: Boolean(competition.allow_instalments),
    minDepositPercent: String(competition.min_deposit_percent ?? 50),
    dueOn: competition.balance_due_on ?? "",
    lockLineups: Boolean(competition.lock_lineups_when_overdue),
  };
}

// What to send to the server, or an error message.
export function instalmentsBody(value, feeCents) {
  if (!value.allow) return { body: { allow_instalments: false } };
  if (feeCents === 0) return { error: "A free competition has nothing to pay in instalments." };
  const percent = Number(value.minDepositPercent);
  if (!Number.isInteger(percent) || percent < 1 || percent > 99) {
    return { error: "Smallest first payment: enter a whole number from 1 to 99." };
  }
  if (!value.dueOn) return { error: "Choose the date the balance is due." };
  return {
    body: {
      allow_instalments: true,
      min_deposit_percent: percent,
      balance_due_on: value.dueOn,
      lock_lineups_when_overdue: value.lockLineups,
    },
  };
}
