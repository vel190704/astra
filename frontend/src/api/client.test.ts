import { describe, expect, it } from "vitest";
import { ApiError, unwrap } from "./client";

const response = (status: number) => new Response(null, { status, statusText: "Conflict" });

describe("unwrap", () => {
  it("returns data on success", () => {
    expect(unwrap({ data: { a: 1 }, response: response(200) })).toEqual({ a: 1 });
  });

  it("throws ApiError carrying the problem detail", () => {
    const problem = { type: "/problems/conflict", title: "Conflict", status: 409, detail: "dup" };
    let thrown: unknown;
    try {
      unwrap({ error: problem, response: response(409) });
    } catch (e) {
      thrown = e;
    }
    expect(thrown).toBeInstanceOf(ApiError);
    expect((thrown as ApiError).message).toBe("dup");
    expect((thrown as ApiError).problem.status).toBe(409);
  });

  it("includes validation issues in the message", () => {
    const err = new ApiError({
      type: "/problems/validation-error",
      title: "Unprocessable Content",
      status: 422,
      detail: "Request validation failed",
      errors: [{ loc: ["body", "lat_deg"], msg: "too big", type: "x" }],
    });
    expect(err.message).toBe("Request validation failed — lat_deg: too big");
  });
});
