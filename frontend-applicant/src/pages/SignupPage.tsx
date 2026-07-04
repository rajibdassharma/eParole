import { useState } from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { sendOtp, verifyOtp } from '../lib/api/signup';

/** Two-step signup:
 *   Step 1 — mobile (+ optional Aadhaar last 4) → send OTP
 *   Step 2 — OTP + full name + password → verify + create account
 *
 *  While the identity facade is in stub mode the server returns
 *  is_stub=true; the SPA shows a "test-mode: OTP = last 4 of mobile"
 *  hint so nobody guesses in the dark during dev. */
export function SignupPage() {
  const [step, setStep] = useState<'mobile' | 'otp'>('mobile');
  const [mobile, setMobile] = useState('');
  const [aadhaarLast4, setAadhaarLast4] = useState('');
  const [sessionId, setSessionId] = useState('');
  const [isStub, setIsStub] = useState(false);
  const [otp, setOtp] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^\d{10}$/.test(mobile)) { toast.error('Mobile must be exactly 10 digits'); return; }
    setBusy(true);
    try {
      const res = await sendOtp(mobile, aadhaarLast4 || undefined);
      setSessionId(res.session_id);
      setIsStub(res.is_stub);
      setStep('otp');
      if (res.is_stub) {
        toast.info(`Test mode — OTP is the last 4 digits of your mobile (${mobile.slice(-4)}).`);
      } else if (res.delivery_hint) {
        toast.info(res.delivery_hint);
      } else {
        toast.info('OTP sent to your mobile.');
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to send OTP');
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password.length < 12) { toast.error('Password must be at least 12 characters'); return; }
    setBusy(true);
    try {
      await verifyOtp(sessionId, otp, fullName, password);
      toast.success('Account created. Welcome!');
      navigate('/');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-8" style={{ background: 'var(--ksp-navy)' }}>
      <div className="rounded-2xl p-8 max-w-sm w-full space-y-4" style={{ background: '#fff', border: '3px solid var(--ksp-yellow)' }}>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--ksp-navy)' }}>Create Account</h1>
        <p className="text-xs italic" style={{ color: 'var(--ksp-red)' }}>eParole · Karnataka State Prisons</p>

        {step === 'mobile' ? (
          <form onSubmit={handleSendOtp} className="space-y-3">
            <div>
              <label className="block text-sm font-semibold mb-1">Mobile Number</label>
              <input
                type="tel"
                value={mobile}
                onChange={(e) => setMobile(e.target.value.replace(/\D/g, '').slice(0, 10))}
                required
                placeholder="10-digit mobile"
                className="w-full px-4 py-2 rounded-xl text-sm outline-none"
                style={{ border: '2px solid var(--ksp-navy)' }}
              />
            </div>

            <div>
              <label className="block text-sm font-semibold mb-1">Aadhaar (last 4 digits, optional)</label>
              <input
                type="text"
                value={aadhaarLast4}
                onChange={(e) => setAadhaarLast4(e.target.value.replace(/\D/g, '').slice(0, 4))}
                placeholder="XXXX"
                className="w-full px-4 py-2 rounded-xl text-sm outline-none"
                style={{ border: '2px solid var(--ksp-navy)' }}
              />
              <p className="text-[10px] opacity-60 mt-1">Required for OTP verification in production.</p>
            </div>

            <button
              type="submit"
              disabled={busy || mobile.length !== 10}
              className="w-full py-2 font-bold rounded-xl disabled:opacity-50"
              style={{ background: 'var(--ksp-yellow)', color: '#000' }}
            >
              {busy ? 'Sending OTP…' : 'Send OTP'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="space-y-3">
            {isStub && (
              <div className="rounded-lg p-2 text-xs" style={{ background: '#fff8e0', border: '1px solid var(--ksp-yellow-border)' }}>
                <strong>Test mode:</strong> OTP = last 4 digits of your mobile ({mobile.slice(-4)}).
              </div>
            )}

            <div>
              <label className="block text-sm font-semibold mb-1">OTP</label>
              <input
                type="text"
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 8))}
                required
                className="w-full px-4 py-2 rounded-xl text-sm outline-none"
                style={{ border: '2px solid var(--ksp-navy)' }}
              />
            </div>

            <div>
              <label className="block text-sm font-semibold mb-1">Full Name</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                className="w-full px-4 py-2 rounded-xl text-sm outline-none"
                style={{ border: '2px solid var(--ksp-navy)' }}
              />
            </div>

            <div>
              <label className="block text-sm font-semibold mb-1">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="new-password"
                placeholder="At least 12 characters"
                className="w-full px-4 py-2 rounded-xl text-sm outline-none"
                style={{ border: '2px solid var(--ksp-navy)' }}
              />
            </div>

            <button
              type="submit"
              disabled={busy || !otp || !fullName || password.length < 12}
              className="w-full py-2 font-bold rounded-xl disabled:opacity-50"
              style={{ background: 'var(--ksp-yellow)', color: '#000' }}
            >
              {busy ? 'Verifying…' : 'Create Account'}
            </button>

            <button
              type="button"
              onClick={() => setStep('mobile')}
              disabled={busy}
              className="w-full text-xs underline"
              style={{ color: 'var(--ksp-navy)' }}
            >
              ← Back / resend OTP
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
