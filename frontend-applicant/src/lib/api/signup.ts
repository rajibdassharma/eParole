import { apiFetch, setToken } from './client';

export interface SendOtpResponse {
  session_id: string;
  delivery_hint: string | null;
  is_stub: boolean;
}

export interface VerifyOtpResponse {
  token: string;
  role: string;
  portal: string;
  user_id: number;
  full_name: string | null;
  must_change_password: boolean;
}

export async function sendOtp(mobile: string, aadhaarLast4?: string): Promise<SendOtpResponse> {
  return apiFetch<SendOtpResponse>('/api/v1/apply/signup/send-otp', {
    method: 'POST',
    body: JSON.stringify({ mobile, aadhaar_last_4: aadhaarLast4 || null }),
  });
}

export async function verifyOtp(
  sessionId: string,
  otp: string,
  fullName: string,
  password: string,
): Promise<VerifyOtpResponse> {
  const res = await apiFetch<VerifyOtpResponse>('/api/v1/apply/signup/verify-otp', {
    method: 'POST',
    body: JSON.stringify({
      session_id: sessionId,
      otp,
      full_name: fullName,
      password,
    }),
  });
  setToken(res.token);
  return res;
}
