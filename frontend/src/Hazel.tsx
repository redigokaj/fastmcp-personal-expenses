/** Hazel, Expense Tracker's squirrel. `busy` makes her swish her tail and read. */
export default function Hazel({ busy = false, className = "" }: { busy?: boolean; className?: string }) {
  return (
    <svg
      viewBox="0 0 128 128"
      role="img"
      aria-label={busy ? "Hazel is checking the receipts" : "Hazel the squirrel"}
      className={`${busy ? "hazel-busy" : ""} ${className}`}
    >
      <circle cx="64" cy="64" r="64" fill="#bfd8c9" />
      <clipPath id="hazel-clip">
        <circle cx="64" cy="64" r="64" />
      </clipPath>
      <g clipPath="url(#hazel-clip)">
        <g className="hazel-tail">
          <path d="M84 122c34-6 42-40 32-64-7-17-28-19-32-5-3 11 9 13 8 24-1 12-14 18-20 26z" fill="#9c4f1f" />
          <path d="M92 112c18-10 24-32 17-48-4-9-14-9-15-2-1 6 7 11 6 21-1 11-9 17-14 22z" fill="#c97a3d" />
        </g>
        {/* waistcoat */}
        <path d="M24 134c0-26 14-38 34-38s34 12 34 38z" fill="#1d5c45" />
        <path d="M46 97l12 22 12-22z" fill="#fff6ea" />
        {/* ears */}
        <path d="M31 46C24 30 26 18 30 12c9 5 16 14 18 25z" fill="#b9652b" />
        <path d="M85 46c7-16 5-28 1-34-9 5-16 14-18 25z" fill="#b9652b" />
        <path d="M34 38c-3-8-3-14-2-18 4 4 8 9 9 15zM82 38c3-8 3-14 2-18-4 4-8 9-9 15z" fill="#f0c49b" />
        {/* head and cheeks */}
        <ellipse cx="58" cy="64" rx="35" ry="33" fill="#b9652b" />
        <ellipse cx="44" cy="78" rx="17" ry="14" fill="#fff6ea" />
        <ellipse cx="72" cy="78" rx="17" ry="14" fill="#fff6ea" />
        {/* eyes behind reading glasses */}
        <g className="hazel-eyes">
          <circle cx="44" cy="60" r="8" fill="#fff" />
          <circle cx="72" cy="60" r="8" fill="#fff" />
          <g className="hazel-pupils" fill="#15261e">
            <circle cx="45" cy="61" r="5" />
            <circle cx="71" cy="61" r="5" />
          </g>
          <circle cx="47" cy="59" r="1.6" fill="#fff" />
          <circle cx="73" cy="59" r="1.6" fill="#fff" />
        </g>
        <g fill="none" stroke="#15261e" strokeWidth="2.5">
          <circle cx="44" cy="60" r="11.5" />
          <circle cx="72" cy="60" r="11.5" />
          <path d="M55.500 59q2.500-2 5 0" />
        </g>
        {/* nose, smile, teeth */}
        <path d="M54 86h8v6q-4 2-8 0z" fill="#fff" stroke="#15261e" strokeWidth="1" />
        <ellipse cx="58" cy="75" rx="4.500" ry="3.200" fill="#15261e" />
        <path d="M58 78v5M48 82q5 6 10 1 5 5 10-1" fill="none" stroke="#15261e" strokeWidth="2.200" strokeLinecap="round" />
      </g>
    </svg>
  );
}
