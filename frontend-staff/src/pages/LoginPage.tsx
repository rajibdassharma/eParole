import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { login } from '../lib/api/auth';
import {
  getDistricts, getHqUsers, getPrisons, getUsersForPrison,
  type District, type Prison, type UserOption,
} from '../lib/api/master';

const ROLE_LABEL: Record<string, string> = {
  super_admin: 'Super Admin',
  chief_superintendent: 'Chief Superintendent',
  superintendent: 'Superintendent',
  asp: 'ASP',
  jailor: 'Jailor',
  case_worker: 'Case Worker',
  hq_case_worker: 'Case Worker (HQ)',
  office_superintendent: 'Office Superintendent',
  hq_asp: 'HQ ASP',
  aig: 'AIG',
  dg_pcs: 'DG (P&CS)',
  sho: 'SHO',
  commissioner_sp: 'Commissioner / District SP',
};

type Scope = 'prison' | 'hq' | 'police';

/** Staff login form.
 *  Scope picker (Prison / HQ / Police), then a cascading dropdown
 *  chain that ends in a User ID pick + password. Same shape as the
 *  hardened CyberFraud login — no free-text usernames on the login
 *  page, ever. */
export function LoginPage() {
  const [scope, setScope] = useState<Scope>('prison');
  const [districts, setDistricts] = useState<District[]>([]);
  const [prisons, setPrisons] = useState<Prison[]>([]);
  const [users, setUsers] = useState<UserOption[]>([]);
  const [selectedDistrictId, setSelectedDistrictId] = useState<number | ''>('');
  const [selectedPrisonId, setSelectedPrisonId] = useState<number | ''>('');
  const [selectedUsername, setSelectedUsername] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    getDistricts().then(setDistricts).catch(() => toast.error('Failed to load districts'));
  }, []);

  // Reset the chain whenever scope changes.
  useEffect(() => {
    setSelectedDistrictId('');
    setSelectedPrisonId('');
    setUsers([]);
    setPrisons([]);
    setSelectedUsername('');
    if (scope === 'hq') {
      getHqUsers().then(setUsers).catch(() => setUsers([]));
    }
  }, [scope]);

  // District → prisons cascade for the Prison scope.
  useEffect(() => {
    setSelectedPrisonId('');
    setUsers([]);
    setSelectedUsername('');
    if (scope !== 'prison' || selectedDistrictId === '') { setPrisons([]); return; }
    getPrisons(selectedDistrictId).then(setPrisons).catch(() => setPrisons([]));
  }, [scope, selectedDistrictId]);

  // Prison → users cascade for the Prison scope.
  useEffect(() => {
    setUsers([]);
    setSelectedUsername('');
    if (scope !== 'prison' || selectedPrisonId === '') return;
    getUsersForPrison(selectedPrisonId).then((rows) => {
      setUsers(rows);
      if (rows.length === 1) setSelectedUsername(rows[0].username);
    }).catch(() => setUsers([]));
  }, [scope, selectedPrisonId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedUsername) { toast.error('Pick a User ID'); return; }
    setBusy(true);
    try {
      const res = await login(selectedUsername, password);
      toast.success(`Signed in as ${ROLE_LABEL[res.role] ?? res.role}`);
      // Phase 3+: navigate to /queue
      navigate('/');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center px-4" style={{ background: 'var(--ksp-navy)' }}>
      <form onSubmit={handleSubmit} className="rounded-2xl p-8 max-w-md w-full space-y-4" style={{ background: '#fff', border: '3px solid var(--ksp-yellow)' }}>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--ksp-navy)' }}>Staff Portal</h1>
        <p className="text-xs italic" style={{ color: 'var(--ksp-red)' }}>eParole · Karnataka State Prisons</p>

        {/* Scope tabs */}
        <div className="flex gap-2 text-xs font-semibold">
          {(['prison', 'hq', 'police'] as Scope[]).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setScope(s)}
              className="flex-1 py-2 rounded-xl transition"
              style={{
                background: scope === s ? 'var(--ksp-navy)' : 'rgba(11,44,74,0.05)',
                color: scope === s ? 'var(--ksp-yellow)' : 'var(--ksp-navy)',
              }}
            >
              {s === 'prison' ? 'Prison' : s === 'hq' ? 'HQ' : 'Police'}
            </button>
          ))}
        </div>

        {/* Prison scope — District then Prison then User */}
        {scope === 'prison' && (
          <>
            <Select
              label="District"
              value={selectedDistrictId === '' ? '' : String(selectedDistrictId)}
              onChange={(v) => setSelectedDistrictId(v === '' ? '' : Number(v))}
              placeholder="-- Select district --"
              options={districts.map((d) => ({ value: String(d.id), label: d.name }))}
            />
            <Select
              label="Prison"
              value={selectedPrisonId === '' ? '' : String(selectedPrisonId)}
              onChange={(v) => setSelectedPrisonId(v === '' ? '' : Number(v))}
              placeholder={selectedDistrictId === '' ? '-- Pick a district first --' : '-- Select prison --'}
              options={prisons.map((p) => ({ value: String(p.id), label: p.name }))}
              disabled={selectedDistrictId === ''}
            />
          </>
        )}

        {/* Police scope — Phase 4 will add PS-dropdown; for now HQ + Prison cover login. */}
        {scope === 'police' && (
          <p className="text-xs" style={{ color: 'var(--ksp-red)' }}>
            Police-station login lands in Phase 4. Use the Prison or HQ tab for now.
          </p>
        )}

        {/* User dropdown — shared across scopes once users is populated */}
        {(scope === 'prison' || scope === 'hq') && (
          <Select
            label="User ID"
            value={selectedUsername}
            onChange={setSelectedUsername}
            placeholder={
              users.length === 0
                ? scope === 'hq' ? 'Loading…' : '-- Complete the chain above --'
                : '-- Select your User ID --'
            }
            options={users.map((u) => ({
              value: u.username,
              label: `${u.username} — ${ROLE_LABEL[u.role] ?? u.role}`,
            }))}
            disabled={users.length === 0}
          />
        )}

        <div>
          <label className="block text-sm font-semibold mb-1">Password</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete="current-password"
            className="w-full px-4 py-2 rounded-xl text-sm outline-none"
            style={{ border: '2px solid var(--ksp-navy)' }}
          />
        </div>

        <button
          type="submit"
          disabled={busy || !selectedUsername || !password}
          className="w-full py-2 font-bold rounded-xl disabled:opacity-50"
          style={{ background: 'var(--ksp-yellow)', color: '#000' }}
        >
          {busy ? 'Signing in…' : 'Sign In'}
        </button>
      </form>
    </div>
  );
}


// ── Reusable small Select ──────────────────────────────────────────

function Select({
  label, value, onChange, placeholder, options, disabled,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  options: { value: string; label: string }[];
  disabled?: boolean;
}) {
  return (
    <div>
      <label className="block text-sm font-semibold mb-1">{label}</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        required
        className="w-full px-4 py-2 rounded-xl text-sm outline-none disabled:bg-gray-100"
        style={{ border: '2px solid var(--ksp-navy)' }}
      >
        <option value="">{placeholder}</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </div>
  );
}
