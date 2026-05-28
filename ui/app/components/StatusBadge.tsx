import { Activity, CheckCircle2, XCircle } from "lucide-react";
import { ScanStatus } from "@/lib/api";

const STYLES: Record<ScanStatus, string> = {
  running: "bg-yellow-500/10 text-yellow-300 border-yellow-500/40",
  done:    "bg-emerald-500/10 text-emerald-300 border-emerald-500/40",
  failed:  "bg-red-500/10 text-red-300 border-red-500/40",
};

const ICONS: Record<ScanStatus, React.ReactNode> = {
  running: <Activity className="w-3 h-3 slow-spin" />,
  done:    <CheckCircle2 className="w-3 h-3" />,
  failed:  <XCircle className="w-3 h-3" />,
};

const LABEL: Record<ScanStatus, string> = {
  running: "RUNNING",
  done:    "DONE",
  failed:  "FAILED",
};

export default function StatusBadge({ status }: { status: ScanStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-[10px] font-bold font-mono tracking-wider ${STYLES[status]}`}
    >
      {ICONS[status]}
      {LABEL[status]}
    </span>
  );
}
