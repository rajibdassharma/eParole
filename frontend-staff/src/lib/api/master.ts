/** Public master-data endpoints used by the login form dropdowns. */

export interface District { id: number; name: string; }
export interface Prison   { id: number; name: string; kind: string; district_id: number; }
export interface UserOption { username: string; role: string; }

export async function getDistricts(): Promise<District[]> {
  const res = await fetch('/api/v1/staff/districts/public');
  if (!res.ok) throw new Error('Failed to load districts');
  return res.json();
}

export async function getPrisons(district_id: number): Promise<Prison[]> {
  const res = await fetch(`/api/v1/staff/prisons/public?district_id=${district_id}`);
  if (!res.ok) throw new Error('Failed to load prisons');
  return res.json();
}

export async function getUsersForPrison(prison_id: number): Promise<UserOption[]> {
  const res = await fetch(`/api/v1/staff/users/public?prison_id=${prison_id}`);
  if (!res.ok) throw new Error('Failed to load users');
  return res.json();
}

export async function getHqUsers(): Promise<UserOption[]> {
  const res = await fetch('/api/v1/staff/users/public?hq=true');
  if (!res.ok) throw new Error('Failed to load HQ users');
  return res.json();
}
