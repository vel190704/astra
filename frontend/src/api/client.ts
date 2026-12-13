import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Location = components["schemas"]["LocationRead"];
export type LocationCreate = components["schemas"]["LocationCreate"];
export type LocationUpdate = components["schemas"]["LocationUpdate"];
export type Problem = components["schemas"]["Problem"];

/** Typed client for the ASTRA API. Paths already include the /api/v1 prefix. */
export const api = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? "http://127.0.0.1:5173",
  // Look fetch up per call so tests can stub it after import.
  fetch: (request) => globalThis.fetch(request),
});

/** An RFC 9457 problem returned by the API, as a throwable Error. */
export class ApiError extends Error {
  readonly problem: Problem;

  constructor(problem: Problem) {
    const issues = problem.errors?.map((e) => `${e.loc.slice(1).join(".")}: ${e.msg}`) ?? [];
    super([problem.detail ?? problem.title, ...issues].join(" — "));
    this.name = "ApiError";
    this.problem = problem;
  }
}

/** Unwrap an openapi-fetch result: return data, or throw ApiError for problem responses. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined) {
    const err = result.error as Partial<Problem>;
    throw new ApiError({
      type: err.type ?? "about:blank",
      title: err.title ?? result.response.statusText,
      status: err.status ?? result.response.status,
      detail: err.detail ?? null,
      errors: err.errors ?? null,
    });
  }
  return result.data as T;
}

export type SkySummaryResponse = components["schemas"]["SkySummaryResponse"];
export type SkyPlanetsResponse = components["schemas"]["SkyPlanetsResponse"];
export type SkyEventsResponse = components["schemas"]["SkyEventsResponse"];
export type SkyMeta = components["schemas"]["Meta"];
export type PlanetRow = components["schemas"]["PlanetRow"];
export type SkyEvent = components["schemas"]["SkyEvent"];
export type AltitudePoint = components["schemas"]["AltitudePoint"];

export type SearchHit = components["schemas"]["SearchHit"];
export type ObjectDetail = components["schemas"]["ObjectDetail"];
export type ObjectVisibilityResponse = components["schemas"]["ObjectVisibilityResponse"];
export type SkyMapResponse = components["schemas"]["SkyMapResponse"];
export type SkyMapData = components["schemas"]["SkyMap"];
export type TargetsTonightResponse = components["schemas"]["TargetsTonightResponse"];
export type TargetRow = components["schemas"]["TargetRow"];
export type FactorRead = components["schemas"]["FactorRead"];
export type SkyWeatherResponse = components["schemas"]["SkyWeatherResponse"];

export type SessionRead = components["schemas"]["SessionRead"];
export type SessionDetail = components["schemas"]["SessionDetail"];
export type SessionUpdate = components["schemas"]["SessionUpdate"];
export type ObservationRead = components["schemas"]["ObservationRead"];
export type ObservationCreate = components["schemas"]["ObservationCreate"];
export type ObservationUpdate = components["schemas"]["ObservationUpdate"];
export type PlanRequest = components["schemas"]["PlanRequest"];
export type SolarBody = NonNullable<components["schemas"]["PlanRequest"]["body"]>;
