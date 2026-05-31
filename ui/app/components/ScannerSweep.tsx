/**
 * Decorative top-level scanning line that traverses the viewport from
 * left to right while a scan is running. Sits behind the rest of the
 * UI (z-index 0) and is positioned absolutely so it does not affect
 * layout. Render only when needed (caller controls).
 */
export default function ScannerSweep() {
  return (
    <div
      aria-hidden
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
    >
      <div className="scanner-sweep" />
      <style jsx>{`
        @keyframes sweep {
          0%   { transform: translateX(-30vw); opacity: 0; }
          10%  { opacity: 0.7; }
          90%  { opacity: 0.7; }
          100% { transform: translateX(130vw); opacity: 0; }
        }
        .scanner-sweep {
          position: absolute;
          top: 0;
          left: 0;
          width: 30vw;
          height: 100%;
          background: linear-gradient(
            90deg,
            transparent 0%,
            rgba(250, 204, 21, 0) 30%,
            rgba(250, 204, 21, 0.08) 50%,
            rgba(250, 204, 21, 0) 70%,
            transparent 100%
          );
          animation: sweep 5.5s ease-in-out infinite;
        }
      `}</style>
    </div>
  );
}
