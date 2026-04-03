import { useCallback, useEffect, useMemo, useState } from 'react';
import { Loader2, RefreshCw, FolderKanban, Clock, ListChecks, User, Building2 } from 'lucide-react';
import { createAgentClient } from '@/lib/apiClient';
import { formatDistanceToNow, parseISO } from 'date-fns';

const api = createAgentClient('agent-project-manager');

// ---------------------------------------------------------------------------
// Status config — update labels here if HaloPSA names differ
// ---------------------------------------------------------------------------
const STATUS_CONFIG = {
  2:  { label: 'In Progress', classes: 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' },
  4:  { label: 'Waiting',     classes: 'bg-yellow-500/15 text-yellow-400 border border-yellow-500/30' },
  21: { label: 'In Review',   classes: 'bg-blue-500/15 text-blue-400 border border-blue-500/30' },
  23: { label: 'On Hold',     classes: 'bg-orange-500/15 text-orange-400 border border-orangeald-500/30' },
};

const ALL_FILTER = 'All';

function getStatusConfig(statusId) {
  return STATUS_CONFIG[statusId] ?? { label: `Status ${statusId}`, classes: 'bg-white/10 text-text-secondary border border-white/10' };
}

function formatDate(dateStr) {
  if (!dateStr) return '—';
  try {
    const d = parseISO(dateStr);
    if (d.getFullYear() < 1950) return '—';
    return formatDistanceToNow(d, { addSuffix: true });
  } catch {
    return '—';
  }
}

// ---------------------------------------------------------------------------
// ProjectCard
// ---------------------------------------------------------------------------
function ProjectCard({ project }) {
  const status = getStatusConfig(project.status_id);

  return (
    <div className="glass-panel p-5 flex flex-col gap-4">
      {/* Header row */}
      <div className="flex items-start justify-between gap-3">
        <span className={`text-xs font-semibold px-2 py-1 rounded-full shrink-0 ${status.classes}`}>
          {status.label}
        </span>
        <span className="text-xs text-text-secondary font-mono">#{project.id}</span>
      </div>

      {/* Title */}
      <h3 className="text-base font-semibold text-text-primary leading-snug line-clamp-2">
        {project.summary}
      </h3>

      {/* Meta grid */}
      <div className="flex flex-col gap-2 text-sm text-text-secondary">
        {project.client_name && (
          <div className="flex items-center gap-2">
            <Building2 size={13} className="shrink-0 text-text-secondary/60" />
            <span className="truncate">{project.client_name}</span>
          </div>
        )}
        {project.agent_name && (
          <div className="flex items-center gap-2">
            <User size={13} className="shrink-0 text-text-secondary/60" />
            <span className="truncate">{project.agent_name}</span>
          </div>
        )}
      </div>

      {/* Tags (userdef1 = environment/division) */}
      {project.userdef1 && (
        <div>
          <span className="text-xs font-medium px-2 py-0.5 rounded bg-white/5 border border-white/10 text-text-secondary">
            {project.userdef1}
          </span>
        </div>
      )}

      {/* Footer stats */}
      <div className="mt-auto pt-3 border-t border-white/5 flex items-center justify-between text-xs text-text-secondary">
        <div className="flex items-center gap-3">
          {project.child_count > 0 && (
            <span className="flex items-center gap-1">
              <ListChecks size={12} />
              {project.child_count} {project.child_count === 1 ? 'task' : 'tasks'}
            </span>
          )}
          {project.projecttimeactual > 0 && (
            <span className="flex items-center gap-1">
              <Clock size={12} />
              {project.projecttimeactual.toFixed(1)}h
            </span>
          )}
        </div>
        <span title={project.lastactiondate}>
          {formatDate(project.lastactiondate)}
        </span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
export default function ProjectsPage() {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeFilter, setActiveFilter] = useState(ALL_FILTER);

  const fetchProjects = useCallback(async (forceRefreshAuth = false) => {
    setLoading(true);
    setError('');
    try {
      const { data } = await api.get('/projects', {
        params: forceRefreshAuth ? { force_refresh: true } : {},
      });
      setProjects(data.projects ?? []);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === 'string'
          ? detail
          : detail?.message ?? err.message ?? 'Failed to load projects',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchProjects();
  }, [fetchProjects]);

  // Derive filter tabs from what actually exists in the data
  const filterTabs = useMemo(() => {
    const counts = {};
    for (const p of projects) {
      const cfg = getStatusConfig(p.status_id);
      counts[cfg.label] = (counts[cfg.label] ?? 0) + 1;
    }
    return counts;
  }, [projects]);

  const visibleProjects = useMemo(() => {
    if (activeFilter === ALL_FILTER) return projects;
    return projects.filter((p) => getStatusConfig(p.status_id).label === activeFilter);
  }, [projects, activeFilter]);

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------
  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      {/* Page header */}
      <div className="flex items-center justify-between mb-8 gap-4">
        <div className="flex items-center gap-3">
          <FolderKanban size={28} className="text-brand" />
          <div>
            <h1 className="text-3xl font-black tracking-tight text-text-primary">Project Manager</h1>
            {!loading && !error && (
              <p className="text-sm text-text-secondary mt-0.5">
                {projects.length} {projects.length === 1 ? 'project' : 'projects'} · Automation &amp; AI team
              </p>
            )}
          </div>
        </div>
        <button
          type="button"
          onClick={() => fetchProjects(true)}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-white/5 border border-white/10 text-text-secondary hover:text-text-primary hover:bg-white/10 transition-colors disabled:opacity-40"
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      {/* Loading */}
      {loading && (
        <div className="flex items-center justify-center py-24 gap-3 text-text-secondary">
          <Loader2 size={20} className="animate-spin" />
          <span>Loading projects from HaloPSA…</span>
        </div>
      )}

      {/* Error */}
      {!loading && error && (
        <div className="glass-panel p-6 border-red-500/30 text-center">
          <p className="text-red-400 font-medium">{error}</p>
          <button
            type="button"
            onClick={() => fetchProjects()}
            className="mt-4 text-sm text-text-secondary hover:text-text-primary underline"
          >
            Try again
          </button>
        </div>
      )}

      {/* Content */}
      {!loading && !error && (
        <>
          {/* Status filter tabs */}
          {projects.length > 0 && (
            <div className="glass-panel p-1 inline-flex flex-wrap gap-1 mb-6">
              <button
                type="button"
                onClick={() => setActiveFilter(ALL_FILTER)}
                className={`px-4 py-2 rounded-md text-sm font-semibold transition-colors ${
                  activeFilter === ALL_FILTER
                    ? 'bg-brand text-primary-foreground'
                    : 'text-text-secondary hover:text-text-primary hover:bg-white/5'
                }`}
              >
                All
                <span className="ml-1.5 text-xs opacity-70">({projects.length})</span>
              </button>
              {Object.entries(filterTabs).map(([label, count]) => (
                <button
                  key={label}
                  type="button"
                  onClick={() => setActiveFilter(label)}
                  className={`px-4 py-2 rounded-md text-sm font-semibold transition-colors ${
                    activeFilter === label
                      ? 'bg-brand text-primary-foreground'
                      : 'text-text-secondary hover:text-text-primary hover:bg-white/5'
                  }`}
                >
                  {label}
                  <span className="ml-1.5 text-xs opacity-70">({count})</span>
                </button>
              ))}
            </div>
          )}

          {/* Project grid */}
          {visibleProjects.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {visibleProjects.map((project) => (
                <ProjectCard key={project.id} project={project} />
              ))}
            </div>
          ) : (
            <div className="text-center py-16 text-text-secondary">
              {projects.length === 0
                ? 'No projects found for the Automation & AI team.'
                : `No projects match the "${activeFilter}" filter.`}
            </div>
          )}
        </>
      )}
    </div>
  );
}
