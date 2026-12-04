export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export function formatNumber(value: unknown): string {
  return typeof value === "number"
    ? new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value)
    : value === null || value === undefined
      ? "Not measured"
      : String(value);
}
export function parseSSE(buffer: string): {
  events: { event: string; data: unknown }[];
  remainder: string;
} {
  const blocks = buffer.split("\n\n");
  const remainder = blocks.pop() || "";
  const events = blocks.flatMap((block) => {
    const data = block.split("\n").find((line) => line.startsWith("data: "));
    const event =
      block
        .split("\n")
        .find((line) => line.startsWith("event: "))
        ?.slice(7) || "message";
    return data ? [{ event, data: JSON.parse(data.slice(6)) }] : [];
  });
  return { events, remainder };
}
