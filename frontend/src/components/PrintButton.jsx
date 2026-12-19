// Opens the browser's print dialog. "Save as PDF" in that dialog gives the
// file to keep or send on WhatsApp. The page title becomes the file name.
export function printPage(title) {
  const original = document.title;
  const restore = () => {
    document.title = original;
    window.removeEventListener("afterprint", restore);
  };
  if (title) {
    document.title = title;
    window.addEventListener("afterprint", restore);
  }
  window.print();
}

export default function PrintButton({ title, label = "Print or save as PDF" }) {
  return (
    <button type="button" className="btn secondary small print-button no-print" onClick={() => printPage(title)}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M6 9V3h12v6" />
        <rect x="6" y="14" width="12" height="7" rx="1" />
        <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
      </svg>
      {label}
    </button>
  );
}
