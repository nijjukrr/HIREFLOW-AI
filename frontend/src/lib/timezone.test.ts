import { describe, expect, test } from "vitest";
import { zonedLocalToUtc } from "./timezone";

describe("zonedLocalToUtc", () => {
  test("uses Asia Kolkata rather than the browser zone", () => {
    expect(zonedLocalToUtc("2027-01-15T10:00", "Asia/Kolkata")).toBe("2027-01-15T04:30:00.000Z");
  });
  test("handles a valid daylight-saving boundary", () => {
    expect(zonedLocalToUtc("2027-11-07T03:30", "America/New_York")).toBe("2027-11-07T08:30:00.000Z");
  });
  test("rejects a nonexistent daylight-saving time", () => {
    expect(() => zonedLocalToUtc("2027-03-14T02:30", "America/New_York")).toThrow(/does not exist/);
  });
});
