import { it, expect } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Badge } from "./Analysis";
import { format } from "./api";
it("null stays distinct from zero", () => {
  expect(format(null)).toBe("—");
  expect(format(0)).toBe("0");
});
it("text status escapes markup", () => {
  expect(renderToStaticMarkup(<Badge value="<img>" />)).toContain(
    "&lt;img&gt;",
  );
});
