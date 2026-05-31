"use client";

import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";

/**
 * Map a file path to a Prism language tag. Falls back to "text" for
 * unknown extensions so the block still renders (no colors).
 */
function detectLanguage(path: string): string {
  const lower = path.toLowerCase();
  if (lower.endsWith(".py")) return "python";
  if (lower.endsWith(".ts") || lower.endsWith(".tsx")) return "typescript";
  if (lower.endsWith(".js") || lower.endsWith(".jsx") || lower.endsWith(".mjs"))
    return "javascript";
  if (lower.endsWith(".java")) return "java";
  if (lower.endsWith(".go")) return "go";
  if (lower.endsWith(".rb")) return "ruby";
  if (lower.endsWith(".php")) return "php";
  if (lower.endsWith(".cs")) return "csharp";
  if (lower.endsWith(".cpp") || lower.endsWith(".cc") || lower.endsWith(".cxx"))
    return "cpp";
  if (lower.endsWith(".c") || lower.endsWith(".h")) return "c";
  if (lower.endsWith(".rs")) return "rust";
  if (lower.endsWith(".swift")) return "swift";
  if (lower.endsWith(".kt") || lower.endsWith(".kts")) return "kotlin";
  if (lower.endsWith(".sol")) return "solidity";
  if (lower.endsWith(".scala")) return "scala";
  if (lower.endsWith(".sh") || lower.endsWith(".bash")) return "bash";
  if (lower.endsWith(".sql")) return "sql";
  if (lower.endsWith(".html") || lower.endsWith(".htm")) return "markup";
  if (lower.endsWith(".xml") || lower.endsWith(".xaml") || lower.endsWith(".plist"))
    return "markup";
  if (lower.endsWith(".css") || lower.endsWith(".scss")) return "css";
  if (lower.endsWith(".yaml") || lower.endsWith(".yml")) return "yaml";
  if (lower.endsWith(".json")) return "json";
  if (lower.endsWith(".toml")) return "toml";
  if (lower.endsWith(".gradle") || lower.endsWith(".groovy")) return "groovy";
  if (lower.endsWith("dockerfile") || lower.includes("/dockerfile")) return "docker";
  return "text";
}

export default function HighlightedCode({
  code,
  path,
  startLine,
}: {
  code: string;
  path: string;
  startLine?: number;
}) {
  const language = detectLanguage(path);

  // Override a few VSC Dark+ tokens so the result harmonises with our
  // pure-black background and yellow accent.
  const baseStyle = vscDarkPlus as Record<string, React.CSSProperties>;
  const themed: Record<string, React.CSSProperties> = {
    ...baseStyle,
    'pre[class*="language-"]': {
      ...(baseStyle['pre[class*="language-"]'] ?? {}),
      background: "#000000",
      margin: 0,
      padding: "12px 14px",
      fontSize: "12px",
      fontFamily: "var(--font-mono)",
      borderRadius: 0,
    },
    'code[class*="language-"]': {
      ...(baseStyle['code[class*="language-"]'] ?? {}),
      background: "transparent",
      fontFamily: "var(--font-mono)",
      fontSize: "12px",
    },
  };

  return (
    <div className="rounded-lg overflow-hidden border border-zinc-900 bg-black">
      <SyntaxHighlighter
        language={language}
        style={themed}
        showLineNumbers={typeof startLine === "number"}
        startingLineNumber={startLine ?? 1}
        wrapLines
        wrapLongLines
        lineNumberStyle={{
          color: "#3f3f46",
          fontSize: "10px",
          paddingRight: "10px",
          minWidth: "2.2em",
          userSelect: "none",
        }}
      >
        {code}
      </SyntaxHighlighter>
    </div>
  );
}
