import { useEffect, useState } from 'react';
import { authManager } from '~/features/auth';
import { AuthCard } from '~/features/auth/ui/AuthCard';
import { Button, Field, Input, Select } from '~/shared/ui/forms';
import { extractErrorMessage, handleError } from '~/shared/utils/errorHandler';
import { listOrganizations, requestOrganization, type OrganizationOut } from '~/api/client';

type Mode = 'join' | 'new';

interface ChooseOrganizationScreenProps {
  /** Called once the request was accepted, so the caller can move to the pending state. */
  onSubmitted: () => void;
}

/**
 * Shown to brand-new (not-yet-approved) users: pick an existing organization
 * to request joining, or request a brand-new one by name. Either way an
 * admin has to approve before the user gets platform access.
 */
export const ChooseOrganizationScreen = ({ onSubmitted }: ChooseOrganizationScreenProps) => {
  const [mode, setMode] = useState<Mode>('join');
  const [organizations, setOrganizations] = useState<OrganizationOut[]>([]);
  const [loadingOrgs, setLoadingOrgs] = useState(true);
  const [selectedOrgId, setSelectedOrgId] = useState('');
  const [newOrgName, setNewOrgName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const { data, error: loadError } = await listOrganizations();
        if (loadError) {
          handleError(loadError, 'Failed to load organizations', { showUser: false });
          return;
        }
        setOrganizations(data ?? []);
        if (data && data.length > 0) setSelectedOrgId(data[0].id);
      } catch (e) {
        handleError(e, 'Failed to load organizations', { showUser: false });
      } finally {
        setLoadingOrgs(false);
      }
    };
    load();
  }, []);

  const handleSubmit = async () => {
    setError(null);

    if (mode === 'join' && !selectedOrgId) {
      setError('Choose an organization to join.');
      return;
    }
    if (mode === 'new' && !newOrgName.trim()) {
      setError('Enter a name for the new organization.');
      return;
    }

    setSubmitting(true);
    try {
      const { error: reqError } = await requestOrganization({
        body:
          mode === 'join'
            ? { mode: 'join', organization_id: selectedOrgId }
            : { mode: 'new', name: newOrgName.trim() },
      });
      if (reqError) {
        setError(extractErrorMessage(reqError, 'Failed to submit request. Please try again.'));
        return;
      }
      onSubmitted();
    } catch (e) {
      setError(extractErrorMessage(e, 'Failed to submit request. Please try again.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogout = async () => {
    try {
      await authManager.logout();
    } catch (err) {
      handleError(err, 'Logout failed');
    }
  };

  return (
    <AuthCard className="space-y-5">
      <div className="text-center">
        <h1 className="text-xl font-semibold text-neutral-900">Join an organization</h1>
        <p className="text-sm text-neutral-600 mt-2">
          Every account belongs to an organization. Join an existing one, or request a new one -
          an administrator will need to approve it before you get access.
        </p>
      </div>

      <div className="flex rounded-md border border-neutral-300 p-0.5 text-sm">
        <button
          type="button"
          className={`flex-1 rounded px-3 py-1.5 font-medium transition-colors ${
            mode === 'join' ? 'bg-brand-600 text-white' : 'text-neutral-600 hover:bg-neutral-50'
          }`}
          onClick={() => setMode('join')}
        >
          Join existing
        </button>
        <button
          type="button"
          className={`flex-1 rounded px-3 py-1.5 font-medium transition-colors ${
            mode === 'new' ? 'bg-brand-600 text-white' : 'text-neutral-600 hover:bg-neutral-50'
          }`}
          onClick={() => setMode('new')}
        >
          Request new
        </button>
      </div>

      {mode === 'join' ? (
        <Field label="Organization" required>
          {loadingOrgs ? (
            <p className="text-sm text-neutral-500">Loading organizations…</p>
          ) : organizations.length === 0 ? (
            <p className="text-sm text-neutral-500">
              No organizations exist yet - request a new one instead.
            </p>
          ) : (
            <Select value={selectedOrgId} onChange={(e) => setSelectedOrgId(e.target.value)}>
              {organizations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      ) : (
        <Field label="Organization name" required hint='e.g. "Kenya Training"'>
          <Input
            value={newOrgName}
            onChange={(e) => setNewOrgName(e.target.value)}
            placeholder="Kenya Training"
          />
        </Field>
      )}

      {error && <p className="text-xs text-red-600">{error}</p>}

      <div className="space-y-2">
        <Button
          variant="primary"
          className="w-full"
          onClick={handleSubmit}
          disabled={submitting || (mode === 'join' && organizations.length === 0)}
        >
          {submitting ? 'Submitting…' : 'Submit request'}
        </Button>
        <Button variant="quiet" className="w-full" onClick={handleLogout}>
          Sign out
        </Button>
      </div>
    </AuthCard>
  );
};
