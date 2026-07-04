import { Link } from 'react-router';
import { useEffect, useState } from 'react';
import { getFeatures, type Features } from '../lib/api/features';

/** Public landing — the front door for family members applying for
 *  parole on behalf of a convict. Phase 0 renders a status card + a
 *  facade-mode banner when providers are still stubbed. */
export function LandingPage() {
  const [features, setFeatures] = useState<Features | null>(null);

  useEffect(() => {
    getFeatures().then(setFeatures).catch(() => setFeatures(null));
  }, []);

  const inStubMode = features?.esign_is_stub || features?.identity_is_stub;

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4" style={{ background: 'var(--ksp-navy)' }}>
      <div className="rounded-2xl p-8 max-w-lg w-full space-y-4" style={{ background: '#fff', border: '3px solid var(--ksp-yellow)' }}>
        <h1 className="text-3xl font-bold" style={{ color: 'var(--ksp-navy)' }}>eParole</h1>
        <p className="text-sm italic" style={{ color: 'var(--ksp-red)' }}>Karnataka State Prisons</p>
        <p className="text-sm">Apply for ordinary, extension, or emergency parole online. Submit once — track the file through prison verification, police check, HQ scrutiny, and release.</p>

        {inStubMode && (
          <div className="rounded-lg p-3 text-xs" style={{ background: '#fff8e0', border: '1px solid var(--ksp-yellow-border)' }}>
            <strong>Test mode:</strong> identity verification and digital signatures are running as stubs.
            Real Aadhaar OTP + eSign will be wired in a later phase.
          </div>
        )}

        <div className="flex gap-2 pt-2">
          <Link to="/login" className="px-4 py-2 rounded-xl text-sm font-bold" style={{ background: 'var(--ksp-navy)', color: 'var(--ksp-yellow)' }}>
            Applicant Login
          </Link>
          <Link to="/signup" className="px-4 py-2 rounded-xl text-sm font-bold" style={{ background: 'var(--ksp-yellow)', color: 'var(--ksp-navy)' }}>
            Create Account
          </Link>
        </div>
      </div>
    </div>
  );
}
