import { authManager } from '~/features/auth';
import { AuthCard } from '~/features/auth/ui/AuthCard';
import { Button } from '~/shared/ui/forms';
import { handleError } from '~/shared/utils/errorHandler';
import type { OrganizationMembershipOut } from '~/api/client';

interface OrganizationPendingScreenProps {
  membership: OrganizationMembershipOut;
  onChooseAnother: () => void;
}

/**
 * Shown to a not-yet-approved user who has already submitted an organization
 * request. Reflects both approval gates (the org itself, and this user's own
 * membership in it) in a single status message.
 */
export const OrganizationPendingScreen = ({
  membership,
  onChooseAnother,
}: OrganizationPendingScreenProps) => {
  const handleLogout = async () => {
    try {
      await authManager.logout();
    } catch (error) {
      handleError(error, 'Logout failed');
    }
  };

  const orgName = membership.organization.name;
  const rejected =
    membership.status === 'rejected' || membership.organization.status === 'rejected';

  const message = rejected
    ? `Your request for "${orgName}" was not approved.`
    : membership.organization.status === 'pending'
      ? `Your request to create "${orgName}" and join it is awaiting admin approval.`
      : `Your request to join "${orgName}" is awaiting admin approval.`;

  return (
    <AuthCard>
      <div className="text-center">
        <div className="mb-4">
          <svg
            className={`w-16 h-16 mx-auto ${rejected ? 'text-red-500' : 'text-amber-500'}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
        </div>

        <h1 className="text-2xl font-semibold text-neutral-900 mb-3">
          {rejected ? 'Request not approved' : 'Approval Pending'}
        </h1>

        <p className="text-neutral-600 mb-6">{message}</p>

        {!rejected && (
          <p className="text-sm text-neutral-500 mb-8">
            You will receive an email notification once your account is approved. You can also
            try refreshing this page later.
          </p>
        )}

        <div className="space-y-3">
          {rejected ? (
            <Button variant="primary" className="w-full" onClick={onChooseAnother}>
              Choose a different organization
            </Button>
          ) : (
            <Button variant="primary" className="w-full" onClick={() => window.location.reload()}>
              Refresh Status
            </Button>
          )}

          <Button variant="secondary" className="w-full" onClick={handleLogout}>
            Sign Out
          </Button>
        </div>
      </div>
    </AuthCard>
  );
};
