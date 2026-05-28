import { ScanStatus } from "@/lib/api";

const STYLES: Record<ScanStatus, string> = {
  running: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  done:    "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  failed:  "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

const DOT: Record<ScanStatus, string> = {
  running: "bg-sky-400 pulse-dot",
  done:    "bg-emerald-400",
  failed:  "bg-rose-400",
};

const LABEL: Record<ScanStatus, string> = {
  running: "Running",
  done:    "Done",
  failed:  "Failed",
};

export default function StatusBadge({ status }: { status: ScanStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-2 px-2.5 py-1 rounded-md border text-xs font-medium ${STYLES[status]}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${DOT[status]}`} />
      {LABEL[status]}
    </span>
  );
}
