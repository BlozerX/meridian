import { describe, expect, it } from "vitest";
import { formatNumber, parseSSE } from "./lib";
describe("stream parsing", () => {
  it("preserves partial frames and skips heartbeats", () => {
    const first = parseSSE(': heartbeat\n\ndata: {"node":"sql"}\n\ndata: {"no');
    expect(first.events).toEqual([{ event: "message", data: { node: "sql" } }]);
    const second = parseSSE(
      first.remainder +
        'de":"reporting"}\n\nevent: done\ndata: {"status":"completed"}\n\n',
    );
    expect(second.events[1].event).toBe("done");
  });
  it("never presents missing metrics as zero", () => {
    expect(formatNumber(null)).toBe("Not measured");
    expect(formatNumber(0)).toBe("0");
  });
});
