// Shared mock data utilities for consistent timestamps across SSR/client
// All timestamps are generated from fixed base times to prevent hydration mismatches

export const MOCK_BASE_TIME = new Date('2026-12-19T05:00:00.000Z').getTime();
export const MOCK_BASE_TIME_SECURITY = new Date('2026-12-19T04:00:00.000Z').getTime();
export const MOCK_BASE_TIME_AUDIT = new Date('2026-12-19T03:00:00.000Z').getTime();
export const MOCK_BASE_TIME_SEARCH = new Date('2026-12-19T04:30:00.000Z').getTime();
export const MOCK_BASE_TIME_SKILLS = new Date('2026-12-19T02:00:00.000Z').getTime();
export const MOCK_BASE_TIME_APPROVALS = new Date('2026-12-19T05:30:00.000Z').getTime();
export const MOCK_BASE_TIME_KNOWLEDGE = new Date('2026-12-19T01:00:00.000Z').getTime();
export const MOCK_BASE_TIME_MODELS = new Date('2026-12-19T06:00:00.000Z').getTime();
export const MOCK_BASE_TIME_RUNS = new Date('2026-12-19T06:30:00.000Z').getTime();
export const MOCK_BASE_TIME_AGENTS = new Date('2026-12-19T07:00:00.000Z').getTime();
export const MOCK_BASE_TIME_ASSESSMENTS = new Date('2026-12-19T07:30:00.000Z').getTime();
export const MOCK_BASE_TIME_DICTIONARY = new Date('2026-12-19T08:00:00.000Z').getTime();
export const MOCK_BASE_TIME_ANALYTICS = new Date('2026-12-19T08:30:00.000Z').getTime();
export const MOCK_BASE_TIME_SETTINGS = new Date('2026-12-19T09:00:00.000Z').getTime();

export function iso(base: number, offsetMs: number): string {
  return new Date(base + offsetMs).toISOString();
}

export function pastMinutes(base: number, minutes: number): string {
  return iso(base, -minutes * 60 * 1000);
}

export function pastHours(base: number, hours: number): string {
  return iso(base, -hours * 60 * 60 * 1000);
}

export function pastDays(base: number, days: number): string {
  return iso(base, -days * 24 * 60 * 60 * 1000);
}

export function futureMinutes(base: number, minutes: number): string {
  return iso(base, minutes * 60 * 1000);
}

export function futureHours(base: number, hours: number): string {
  return iso(base, hours * 60 * 60 * 1000);
}

export function futureDays(base: number, days: number): string {
  return iso(base, days * 24 * 60 * 60 * 1000);
}