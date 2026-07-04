export interface Features {
  esign_provider: string;
  identity_verifier: string;
  esign_is_stub: boolean;
  identity_is_stub: boolean;
}

export async function getFeatures(): Promise<Features> {
  const res = await fetch('/api/v1/features');
  if (!res.ok) throw new Error('Failed to load features');
  return res.json();
}
