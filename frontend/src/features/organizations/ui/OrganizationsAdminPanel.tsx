import { useCallback, useEffect, useState } from 'react';
import {
  addGroupMembers,
  approveMembership,
  approveOrganization,
  createGroup,
  listGroupMembers,
  listGroups,
  listOrganizationMembers,
  listOrganizations,
  listPendingOrganizations,
  rejectMembership,
  rejectOrganization,
  removeGroupMember,
  type GroupMembershipOut,
  type OrganizationGroupOut,
  type OrganizationMembershipOut,
  type OrganizationOut,
} from '~/api/client';
import { Badge } from '~/shared/ui/Badge';
import { Button, Input, Select } from '~/shared/ui/forms';
import { useLayoutStore } from '~/features/layout/layout.store';
import { handleError } from '~/shared/utils/errorHandler';

const rowActionCls =
  'inline-flex items-center h-7 px-2.5 text-[11px] font-medium rounded-md transition-colors disabled:opacity-40 disabled:cursor-not-allowed';

/**
 * Admin panel for organization requests, membership approvals, and groups.
 * Org/membership approval is platform-admin only; group management is
 * technically self-service for any org member (see require_organization_member
 * on the backend) but this panel is only wired into the admin-only
 * "Organizations" settings tab for now.
 */
export const OrganizationsAdminPanel = () => {
  const showAlert = useLayoutStore((s) => s.showAlert);

  const [pendingOrgs, setPendingOrgs] = useState<OrganizationOut[]>([]);
  const [orgs, setOrgs] = useState<OrganizationOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [processing, setProcessing] = useState(false);

  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [members, setMembers] = useState<OrganizationMembershipOut[]>([]);
  const [groups, setGroups] = useState<OrganizationGroupOut[]>([]);
  const [groupMembers, setGroupMembers] = useState<Record<string, GroupMembershipOut[]>>({});
  const [expandedGroupId, setExpandedGroupId] = useState<string | null>(null);
  const [newGroupName, setNewGroupName] = useState('');
  const [addMemberSelection, setAddMemberSelection] = useState<Record<string, string>>({});

  const loadOrgs = useCallback(async () => {
    setLoading(true);
    try {
      const [pendingResult, approvedResult] = await Promise.all([
        listPendingOrganizations(),
        listOrganizations(),
      ]);
      if (pendingResult.error) {
        handleError(pendingResult.error, 'Failed to load pending organizations');
      }
      if (approvedResult.error) {
        handleError(approvedResult.error, 'Failed to load organizations');
      }
      setPendingOrgs(pendingResult.data ?? []);
      setOrgs(approvedResult.data ?? []);
    } catch (e) {
      handleError(e, 'Failed to load organizations');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadOrgDetail = useCallback(async (orgId: string) => {
    try {
      const [membersResult, groupsResult] = await Promise.all([
        listOrganizationMembers({ path: { organization_id: orgId } }),
        listGroups({ path: { organization_id: orgId } }),
      ]);
      if (membersResult.error) {
        handleError(membersResult.error, 'Failed to load organization members');
      }
      if (groupsResult.error) {
        handleError(groupsResult.error, 'Failed to load organization groups');
      }
      setMembers(membersResult.data ?? []);
      setGroups(groupsResult.data ?? []);
      setGroupMembers({});
      setExpandedGroupId(null);
    } catch (e) {
      handleError(e, 'Failed to load organization detail');
    }
  }, []);

  useEffect(() => {
    loadOrgs();
  }, [loadOrgs]);

  useEffect(() => {
    if (selectedOrgId) loadOrgDetail(selectedOrgId);
  }, [selectedOrgId, loadOrgDetail]);

  const handleApproveOrg = async (orgId: string) => {
    setProcessing(true);
    try {
      const { error } = await approveOrganization({ path: { organization_id: orgId } });
      if (error) {
        handleError(error, 'Failed to approve organization');
        return;
      }
      showAlert('Organization approved', 'success');
      await loadOrgs();
    } catch (e) {
      handleError(e, 'Failed to approve organization');
    } finally {
      setProcessing(false);
    }
  };

  const handleRejectOrg = async (orgId: string) => {
    setProcessing(true);
    try {
      const { error } = await rejectOrganization({ path: { organization_id: orgId } });
      if (error) {
        handleError(error, 'Failed to reject organization');
        return;
      }
      showAlert('Organization rejected', 'success');
      await loadOrgs();
    } catch (e) {
      handleError(e, 'Failed to reject organization');
    } finally {
      setProcessing(false);
    }
  };

  const handleApproveMembership = async (userId: string) => {
    if (!selectedOrgId) return;
    setProcessing(true);
    try {
      const { error } = await approveMembership({
        path: { organization_id: selectedOrgId, user_id: userId },
      });
      if (error) {
        handleError(error, 'Failed to approve member');
        return;
      }
      showAlert('Member approved', 'success');
      await loadOrgDetail(selectedOrgId);
    } catch (e) {
      handleError(e, 'Failed to approve member');
    } finally {
      setProcessing(false);
    }
  };

  const handleRejectMembership = async (userId: string) => {
    if (!selectedOrgId) return;
    setProcessing(true);
    try {
      const { error } = await rejectMembership({
        path: { organization_id: selectedOrgId, user_id: userId },
      });
      if (error) {
        handleError(error, 'Failed to reject member');
        return;
      }
      showAlert('Member request rejected', 'success');
      await loadOrgDetail(selectedOrgId);
    } catch (e) {
      handleError(e, 'Failed to reject member');
    } finally {
      setProcessing(false);
    }
  };

  const handleCreateGroup = async () => {
    if (!selectedOrgId || !newGroupName.trim()) return;
    setProcessing(true);
    try {
      const { error } = await createGroup({
        path: { organization_id: selectedOrgId },
        body: { name: newGroupName.trim() },
      });
      if (error) {
        handleError(error, 'Failed to create group');
        return;
      }
      setNewGroupName('');
      await loadOrgDetail(selectedOrgId);
    } catch (e) {
      handleError(e, 'Failed to create group');
    } finally {
      setProcessing(false);
    }
  };

  const toggleExpandGroup = async (groupId: string) => {
    if (expandedGroupId === groupId) {
      setExpandedGroupId(null);
      return;
    }
    setExpandedGroupId(groupId);
    if (!groupMembers[groupId] && selectedOrgId) {
      const { data, error } = await listGroupMembers({
        path: { organization_id: selectedOrgId, group_id: groupId },
      });
      if (error) {
        handleError(error, 'Failed to load group members');
        return;
      }
      setGroupMembers((prev) => ({ ...prev, [groupId]: data ?? [] }));
    }
  };

  const handleAddGroupMember = async (groupId: string) => {
    const userId = addMemberSelection[groupId];
    if (!userId || !selectedOrgId) return;
    setProcessing(true);
    try {
      const { error } = await addGroupMembers({
        path: { organization_id: selectedOrgId, group_id: groupId },
        body: { user_ids: [userId] },
      });
      if (error) {
        handleError(error, 'Failed to add group member');
        return;
      }
      const { data } = await listGroupMembers({
        path: { organization_id: selectedOrgId, group_id: groupId },
      });
      setGroupMembers((prev) => ({ ...prev, [groupId]: data ?? [] }));
      setAddMemberSelection((prev) => ({ ...prev, [groupId]: '' }));
    } catch (e) {
      handleError(e, 'Failed to add group member');
    } finally {
      setProcessing(false);
    }
  };

  const handleRemoveGroupMember = async (groupId: string, userId: string) => {
    if (!selectedOrgId) return;
    setProcessing(true);
    try {
      const { error } = await removeGroupMember({
        path: { organization_id: selectedOrgId, group_id: groupId, user_id: userId },
      });
      if (error) {
        handleError(error, 'Failed to remove group member');
        return;
      }
      setGroupMembers((prev) => ({
        ...prev,
        [groupId]: (prev[groupId] ?? []).filter((m) => m.user.id !== userId),
      }));
    } catch (e) {
      handleError(e, 'Failed to remove group member');
    } finally {
      setProcessing(false);
    }
  };

  const selectedOrg = orgs.find((o) => o.id === selectedOrgId) ?? null;
  const approvedMembers = members.filter((m) => m.status === 'approved');
  const pendingMembers = members.filter((m) => m.status === 'pending');

  if (loading) {
    return <p className="text-sm text-neutral-500">Loading organizations…</p>;
  }

  return (
    <div className="space-y-6">
      {pendingOrgs.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xs font-medium text-neutral-600 uppercase tracking-wider">
            Pending organization requests ({pendingOrgs.length})
          </h3>
          <div className="border border-neutral-200 rounded-xl shadow-sm bg-white divide-y divide-neutral-100">
            {pendingOrgs.map((org) => (
              <div key={org.id} className="px-4 py-3 flex items-center justify-between gap-3">
                <span className="text-sm text-neutral-900 font-medium">{org.name}</span>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleApproveOrg(org.id)}
                    disabled={processing}
                    className={`${rowActionCls} bg-white text-neutral-700 border border-neutral-300 hover:bg-neutral-50`}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRejectOrg(org.id)}
                    disabled={processing}
                    className={`${rowActionCls} text-red-600 hover:bg-red-50`}
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-3">
        <h3 className="text-xs font-medium text-neutral-600 uppercase tracking-wider">
          Organizations ({orgs.length})
        </h3>
        {orgs.length === 0 ? (
          <p className="text-sm text-neutral-500">No approved organizations yet.</p>
        ) : (
          <div className="flex gap-4">
            <div className="w-56 shrink-0 border border-neutral-200 rounded-xl shadow-sm bg-white divide-y divide-neutral-100">
              {orgs.map((org) => (
                <button
                  key={org.id}
                  type="button"
                  onClick={() => setSelectedOrgId(org.id)}
                  className={`w-full text-left px-3 py-2.5 text-sm transition-colors ${
                    selectedOrgId === org.id
                      ? 'bg-brand-50 text-brand-800 font-medium'
                      : 'text-neutral-700 hover:bg-neutral-50'
                  }`}
                >
                  {org.name}
                </button>
              ))}
            </div>

            <div className="flex-1 min-w-0 space-y-5">
              {!selectedOrg ? (
                <p className="text-sm text-neutral-500">Select an organization to manage it.</p>
              ) : (
                <>
                  <div>
                    <h4 className="text-sm font-semibold text-neutral-900 mb-2">
                      {selectedOrg.name} - members
                    </h4>
                    {pendingMembers.length > 0 && (
                      <div className="border border-amber-200 rounded-lg bg-amber-50/60 divide-y divide-amber-100 mb-3">
                        {pendingMembers.map((m) => (
                          <div
                            key={m.user.id}
                            className="px-3 py-2 flex items-center justify-between gap-3"
                          >
                            <span className="text-sm text-neutral-800">
                              {m.user.display_name || m.user.email}
                            </span>
                            <div className="flex gap-1.5">
                              <button
                                type="button"
                                onClick={() => handleApproveMembership(m.user.id)}
                                disabled={processing}
                                className={`${rowActionCls} bg-white text-neutral-700 border border-neutral-300 hover:bg-neutral-50`}
                              >
                                Approve
                              </button>
                              <button
                                type="button"
                                onClick={() => handleRejectMembership(m.user.id)}
                                disabled={processing}
                                className={`${rowActionCls} text-red-600 hover:bg-red-50`}
                              >
                                Reject
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                    <div className="border border-neutral-200 rounded-lg divide-y divide-neutral-100">
                      {approvedMembers.length === 0 ? (
                        <p className="px-3 py-3 text-sm text-neutral-500">No approved members.</p>
                      ) : (
                        approvedMembers.map((m) => (
                          <div
                            key={m.user.id}
                            className="px-3 py-2 flex items-center justify-between gap-3"
                          >
                            <span className="text-sm text-neutral-800">
                              {m.user.display_name || m.user.email}
                            </span>
                            <Badge tone={m.is_admin ? 'brand' : 'neutral'}>
                              {m.is_admin ? 'Org admin' : 'Member'}
                            </Badge>
                          </div>
                        ))
                      )}
                    </div>
                  </div>

                  <div>
                    <h4 className="text-sm font-semibold text-neutral-900 mb-2">
                      {selectedOrg.name} - groups
                    </h4>
                    <div className="flex gap-2 mb-3">
                      <Input
                        value={newGroupName}
                        onChange={(e) => setNewGroupName(e.target.value)}
                        placeholder="New group name (e.g. Group 1)"
                      />
                      <Button
                        variant="secondary"
                        onClick={handleCreateGroup}
                        disabled={processing || !newGroupName.trim()}
                      >
                        Create group
                      </Button>
                    </div>

                    {groups.length === 0 ? (
                      <p className="text-sm text-neutral-500">No groups yet in this organization.</p>
                    ) : (
                      <div className="border border-neutral-200 rounded-lg divide-y divide-neutral-100">
                        {groups.map((group) => {
                          const gMembers = groupMembers[group.id] ?? [];
                          const gMemberIds = new Set(gMembers.map((m) => m.user.id));
                          const addable = approvedMembers.filter(
                            (m) => !gMemberIds.has(m.user.id)
                          );
                          const expanded = expandedGroupId === group.id;
                          return (
                            <div key={group.id}>
                              <button
                                type="button"
                                onClick={() => toggleExpandGroup(group.id)}
                                className="w-full flex items-center justify-between px-3 py-2.5 text-sm text-neutral-800 hover:bg-neutral-50 transition-colors"
                              >
                                <span className="font-medium">{group.name}</span>
                                <span className="text-neutral-400 text-xs">
                                  {expanded ? 'Hide' : 'Manage'}
                                </span>
                              </button>
                              {expanded && (
                                <div className="px-3 pb-3 space-y-2">
                                  {gMembers.length === 0 ? (
                                    <p className="text-xs text-neutral-500">No members yet.</p>
                                  ) : (
                                    <ul className="space-y-1">
                                      {gMembers.map((m) => (
                                        <li
                                          key={m.user.id}
                                          className="flex items-center justify-between text-sm text-neutral-700"
                                        >
                                          <span>{m.user.display_name || m.user.email}</span>
                                          <button
                                            type="button"
                                            onClick={() =>
                                              handleRemoveGroupMember(group.id, m.user.id)
                                            }
                                            disabled={processing}
                                            className="text-xs text-red-600 hover:underline disabled:opacity-40"
                                          >
                                            Remove
                                          </button>
                                        </li>
                                      ))}
                                    </ul>
                                  )}
                                  {addable.length > 0 && (
                                    <div className="flex gap-2 pt-1">
                                      <Select
                                        size="sm"
                                        value={addMemberSelection[group.id] ?? ''}
                                        onChange={(e) =>
                                          setAddMemberSelection((prev) => ({
                                            ...prev,
                                            [group.id]: e.target.value,
                                          }))
                                        }
                                      >
                                        <option value="">Add a member…</option>
                                        {addable.map((m) => (
                                          <option key={m.user.id} value={m.user.id}>
                                            {m.user.display_name || m.user.email}
                                          </option>
                                        ))}
                                      </Select>
                                      <Button
                                        size="sm"
                                        variant="secondary"
                                        onClick={() => handleAddGroupMember(group.id)}
                                        disabled={processing || !addMemberSelection[group.id]}
                                      >
                                        Add
                                      </Button>
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
