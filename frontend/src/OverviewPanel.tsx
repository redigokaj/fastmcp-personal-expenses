import type { Overview } from "./api";

const day = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export default function OverviewPanel({ overview }: { overview: Overview }) {
  const money = new Intl.NumberFormat("en-IE", { style: "currency", currency: overview.currency });
  return (
    <aside className="hidden w-80 shrink-0 overflow-y-auto border-l border-line px-6 py-6 lg:block">
      <h2 className="font-semibold">Everything on file</h2>
      <p className="mt-1 text-sm text-moss">
        {overview.expense_count} expenses, {day(overview.first_date)} to {day(overview.last_date)}
      </p>
      <p className="mt-4 text-3xl font-bold tabular-nums">{money.format(overview.total)}</p>
      <table className="mt-4 w-full text-sm tabular-nums">
        <caption className="sr-only">Total by category</caption>
        <tbody>
          {overview.groups.map((g) => (
            <tr key={g.group} className="border-t border-line">
              <th scope="row" className="py-2 text-left font-normal">{g.group}</th>
              <td className="py-2 text-right">{money.format(g.total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </aside>
  );
}
