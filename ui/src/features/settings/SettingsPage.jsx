import { useState, useEffect } from 'react';
import { createAgentClient } from '@/lib/apiClient';
import { useAuth } from '@/contexts/AuthContext';
const hubClient = createAgentClient('automation-hub-service');
import { UserCog, CheckCircle, XCircle, Shield, Edit2 } from 'lucide-react';

export default function SettingsPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingUser, setEditingUser] = useState(null);

  // Form state for editing
  const [editStatus, setEditStatus] = useState('');
  const [editRoleIds, setEditRoleIds] = useState([]);
  const canUpdateUsers = Boolean(user?.canUpdateUsers);
  const canManageRoles = Boolean(user?.canManageRoles);
  const canEditUsers = canUpdateUsers || canManageRoles;

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [usersRes, rolesRes] = await Promise.all([
        hubClient.get('/api/hub/users'),
        hubClient.get('/api/hub/roles')
      ]);
      setUsers(usersRes.data);
      setRoles(rolesRes.data);
    } catch (err) {
      console.error('Error fetching settings data:', err);
    } finally {
      setLoading(false);
    }
  };

  const openEditModal = (user) => {
    if (!canEditUsers) return;
    setEditingUser(user);
    setEditStatus(user.status || 'active');
    setEditRoleIds(user.roles ? user.roles.map(r => r.id) : []);
  };

  const closeEditModal = () => {
    setEditingUser(null);
    setEditStatus('');
    setEditRoleIds([]);
  };

  const handleRoleToggle = (roleId) => {
    setEditRoleIds(prev => 
      prev.includes(roleId) 
        ? prev.filter(id => id !== roleId)
        : [...prev, roleId]
    );
  };

  const saveUserChanges = async () => {
    if (!editingUser) return;

    const payload = {};

    if (canUpdateUsers) {
      payload.status = editStatus;
    }

    if (canManageRoles) {
      payload.role_ids = editRoleIds;
    }

    if (Object.keys(payload).length === 0) {
      return;
    }

    try {
      await hubClient.put(`/api/hub/users/${editingUser.id}`, payload);
      // Refresh data
      await fetchData();
      closeEditModal();
    } catch (err) {
      console.error('Error saving user:', err);
      alert(err.response?.data?.error || 'Failed to save user changes');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="w-10 h-10 border-4 border-brand border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 w-full h-full p-6 text-text-primary">
      
      {/* Header */}
      <div className="flex items-center gap-3 mb-4">
        <UserCog size={32} className="text-brand" />
        <div>
          <h1 className="text-3xl font-bold">User Management</h1>
          <p className="text-text-secondary">Approve, suspend, and configure Global RBAC policies for users.</p>
          {!canEditUsers && (
            <p className="text-sm text-text-muted mt-2">Read-only access. User edits require user management permissions.</p>
          )}
        </div>
      </div>

      {/* Users Table Container */}
      <div className="glass-panel overflow-hidden flex flex-col flex-1">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead className="bg-white/5 border-b border-glass-border">
              <tr>
                <th className="p-4 font-semibold text-text-muted uppercase tracking-wider text-xs">User</th>
                <th className="p-4 font-semibold text-text-muted uppercase tracking-wider text-xs">Email</th>
                <th className="p-4 font-semibold text-text-muted uppercase tracking-wider text-xs">Status</th>
                <th className="p-4 font-semibold text-text-muted uppercase tracking-wider text-xs">Roles</th>
                <th className="p-4 font-semibold text-text-muted uppercase tracking-wider text-xs">Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map(u => (
                <tr key={u.id} className="border-b border-glass-border/50 hover:bg-white/5 transition-colors">
                  <td className="p-4">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-full bg-brand/20 flex items-center justify-center font-bold text-brand text-xs">
                        {u.display_name ? u.display_name.charAt(0) : u.username.charAt(0)}
                      </div>
                      <span className="font-medium">{u.display_name || u.username}</span>
                    </div>
                  </td>
                  <td className="p-4 text-text-secondary text-sm">{u.email}</td>
                  <td className="p-4">
                    <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium border ${
                      u.status === 'active' 
                        ? 'bg-green-500/10 text-green-500 border-green-500/20' 
                        : 'bg-red-500/10 text-red-500 border-red-500/20'
                    }`}>
                      {u.status === 'active' ? <CheckCircle size={12} /> : <XCircle size={12} />}
                      {u.status}
                    </span>
                  </td>
                  <td className="p-4">
                    <div className="flex flex-wrap gap-2">
                      {u.roles && u.roles.length > 0 ? u.roles.map(r => (
                        <span key={r.id} className="inline-flex items-center gap-1 px-2 py-1 bg-brand/15 text-brand rounded-md text-xs font-semibold border border-brand/20">
                          <Shield size={12} />
                          {r.name}
                        </span>
                      )) : (
                        <span className="text-text-muted text-xs italic">No roles</span>
                      )}
                    </div>
                  </td>
                  <td className="p-4">
                    {canEditUsers ? (
                      <button 
                        onClick={() => openEditModal(u)}
                        className="p-2 text-text-muted hover:text-brand hover:bg-brand/10 rounded-lg transition-colors"
                        title={canManageRoles ? 'Edit User' : 'Update User Status'}
                      >
                        <Edit2 size={16} />
                      </button>
                    ) : (
                      <span className="text-text-muted text-xs">Read only</span>
                    )}
                  </td>
                </tr>
              ))}
              {users.length === 0 && (
                <tr>
                  <td colSpan="5" className="p-8 text-center text-text-muted">No users found in database.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Edit User Modal Overlay */}
      {editingUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
          <div className="glass-panel w-full max-w-md p-6 flex flex-col gap-6 animate-in fade-in zoom-in-95 duration-200">
            
            <div className="flex justify-between items-center border-b border-glass-border pb-4">
              <h3 className="text-xl font-bold">Edit User</h3>
              <button onClick={closeEditModal} className="text-text-muted hover:text-text-primary">
                <XCircle size={24} />
              </button>
            </div>

            <div className="flex flex-col gap-1">
              <div className="font-semibold">{editingUser.display_name || editingUser.username}</div>
              <div className="text-sm text-text-secondary">{editingUser.email}</div>
            </div>

            <div className="flex flex-col gap-4">
              {/* Status Select */}
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Account Status</label>
                <select 
                  value={editStatus}
                  onChange={(e) => setEditStatus(e.target.value)}
                  disabled={!canUpdateUsers}
                  className="bg-background border border-glass-border text-text-primary rounded-md px-3 py-2 outline-none focus:border-brand transition-colors"
                >
                  <option value="active">Active</option>
                  <option value="suspended">Suspended</option>
                  <option value="inactive">Inactive</option>
                  <option value="pending">Pending</option>
                </select>
              </div>

              {/* Roles Multi-Select */}
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-text-secondary">Assigned Roles</label>
                {!canManageRoles && (
                  <p className="text-xs text-text-muted">Only users with role management permission can change assigned roles.</p>
                )}
                <div className="flex flex-col gap-2 max-h-48 overflow-y-auto p-2 bg-black/10 rounded-md border border-glass-border">
                  {roles.map(role => (
                    <label key={role.id} className={`flex items-center gap-3 p-2 rounded transition-colors ${canManageRoles ? 'hover:bg-white/5 cursor-pointer' : 'cursor-not-allowed opacity-70'}`}>
                      <input 
                        type="checkbox" 
                        className="w-4 h-4 rounded border-glass-border text-brand focus:ring-brand focus:ring-offset-background"
                        checked={editRoleIds.includes(role.id)}
                        disabled={!canManageRoles}
                        onChange={() => handleRoleToggle(role.id)}
                      />
                      <div className="flex flex-col">
                        <span className="font-medium text-sm">{role.display_name || role.name}</span>
                        <span className="text-xs text-text-muted">{role.description}</span>
                      </div>
                    </label>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-4 border-t border-glass-border">
              <button onClick={closeEditModal} className="btn btn-glass">Cancel</button>
              <button onClick={saveUserChanges} className="btn btn-primary" disabled={!canEditUsers}>Save Changes</button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
