import Field from "../../components/Field";
import { formatDate, kes } from "../../utils/format";

// The "pay in instalments" options of a competition, shared by the create form and
// the settings form. `feeCents` is only used for the worked example.
export default function InstalmentFields({ value, onChange, feeCents }) {
  const set = (patch) => onChange({ ...value, ...patch });
  const percent = Number(value.minDepositPercent);
  const example =
    feeCents > 0 && percent >= 1 && percent <= 99
      ? `With a ${kes(feeCents)} fee, a club's first payment is at least ${kes(
          Math.min(Math.max(Math.ceil((feeCents / 100) * percent / 100) * 100, 100), feeCents)
        )}.`
      : null;

  return (
    <fieldset className="instalment-fields">
      <legend>Payment</legend>
      <label className="check">
        <input
          type="checkbox"
          checked={value.allow}
          onChange={(e) => set({ allow: e.target.checked })}
        />
        Let clubs pay the entry fee in instalments
      </label>

      {value.allow && (
        <>
          <Field
            id="inst-percent"
            label="Smallest first payment (% of the fee)"
            type="number"
            min="1"
            max="99"
            inputMode="numeric"
            value={value.minDepositPercent}
            onChange={(e) => set({ minDepositPercent: e.target.value })}
            hint={example ?? "A whole number from 1 to 99."}
          />
          <Field
            id="inst-due"
            label="Balance due by"
            type="date"
            required
            value={value.dueOn}
            onChange={(e) => set({ dueOn: e.target.value })}
            hint={
              value.dueOn
                ? `The whole fee must be paid by ${formatDate(value.dueOn)}. After that the entry shows as overdue.`
                : "The date the whole fee must be paid."
            }
          />
          <label className="check">
            <input
              type="checkbox"
              checked={value.lockLineups}
              onChange={(e) => set({ lockLineups: e.target.checked })}
            />
            Stop overdue clubs from saving lineups
          </label>
        </>
      )}
    </fieldset>
  );
}
