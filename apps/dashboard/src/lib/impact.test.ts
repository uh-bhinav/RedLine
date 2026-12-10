import { describe, expect, it } from "vitest";
import { baseName, dirName, layoutGraph, type GraphNode } from "@/lib/impact";

const node = (id: string, depth: number): GraphNode => ({ id, depth, changed: depth === 0, is_test: false, language: "python" });

describe("layoutGraph", () => {
  const opts = { colWidth: 100, rowHeight: 10, padX: 5, padY: 2 };

  it("puts each import depth in its own column, in depth order", () => {
    const { positions, columns } = layoutGraph([node("b/x.py", 2), node("a/core.py", 0), node("a/svc.py", 1)], opts);
    expect(columns).toBe(3);
    expect(positions.get("a/core.py")!.x).toBe(5);
    expect(positions.get("a/svc.py")!.x).toBe(105);
    expect(positions.get("b/x.py")!.x).toBe(205);
  });

  it("groups rows by directory and is deterministic", () => {
    const nodes = [node("z/a.py", 1), node("a/b.py", 1), node("a/a.py", 1)];
    const one = layoutGraph(nodes, opts);
    const two = layoutGraph([...nodes].reverse(), opts);
    expect(one.positions.get("a/a.py")!.y).toBe(2);
    expect(one.positions.get("a/b.py")!.y).toBe(12);
    expect(one.positions.get("z/a.py")!.y).toBe(22);
    expect([...two.positions.entries()].sort()).toEqual([...one.positions.entries()].sort());
  });

  it("sizes the canvas from the widest column", () => {
    const { width, height } = layoutGraph([node("a", 0), node("b", 1), node("c", 1), node("d", 1)], opts);
    expect(width).toBe(5 * 2 + 100);
    expect(height).toBe(2 * 2 + 2 * 10);
  });

  it("handles an empty graph", () => {
    expect(layoutGraph([], opts).columns).toBe(0);
  });
});

describe("path helpers", () => {
  it("splits paths", () => {
    expect(baseName("a/b/c.ts")).toBe("c.ts");
    expect(dirName("a/b/c.ts")).toBe("a/b");
    expect(baseName("x.py")).toBe("x.py");
    expect(dirName("x.py")).toBe("");
  });
});

describe("nodeLabel", () => {
  it("disambiguates package entry files with their folder", async () => {
    const { nodeLabel } = await import("@/lib/impact");
    expect(nodeLabel("src/flask/__init__.py")).toBe("flask/__init__.py");
    expect(nodeLabel("web/src/lib/index.ts")).toBe("lib/index.ts");
    expect(nodeLabel("src/flask/app.py")).toBe("app.py");
  });
});
