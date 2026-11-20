import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Plus,
  Pencil,
  Trash2,
  Clock,
  Users,
  X,
  Loader2,
  Calendar,
} from 'lucide-react';
import {
  getJobs,
  createJob,
  updateJob,
  deleteJob,
  Job,
  JobCreate,
  JobUpdate,
} from '../api/jobs';
import { useToast } from '../hooks/useToast';
import { ApiError } from '../api/client';
import { formatDate } from '../lib/utils';
import { Button } from '../components/ui/Button';
import { Input, Textarea } from '../components/ui/Input';
import { Card, CardContent } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';

export const JobsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  useEffect(() => {
    document.title = 'Techwave CV Screener | Job Openings';
  }, []);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null);

  // Form states
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [skills, setSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState('');
  const [experience, setExperience] = useState<number>(2);
  const [formError, setFormError] = useState<string | null>(null);

  // Queries
  const {
    data: jobs = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['jobs'],
    queryFn: getJobs,
  });

  // Mutations
  const createMutation = useMutation({
    mutationFn: (data: JobCreate) => createJob(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      toast('Job created successfully.', 'success');
      closeModal();
    },
    onError: (err: unknown) => {
      const msg = err instanceof ApiError ? err.message : 'Failed to create job';
      setFormError(msg);
      toast(msg, 'error');
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: JobUpdate }) => updateJob(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      toast('Job updated successfully.', 'success');
      closeModal();
    },
    onError: (err: unknown) => {
      const msg = err instanceof ApiError ? err.message : 'Failed to update job';
      setFormError(msg);
      toast(msg, 'error');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteJob(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      toast('Job deleted.', 'info');
      setDeleteConfirmId(null);
    },
    onError: (err: unknown) => {
      const msg = err instanceof ApiError ? err.message : 'Failed to delete job';
      toast(msg, 'error');
    },
  });

  const openCreateModal = () => {
    setEditingJob(null);
    setTitle('');
    setDescription('');
    setSkills([]);
    setSkillInput('');
    setExperience(2);
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (job: Job) => {
    setEditingJob(job);
    setTitle(job.title);
    setDescription(job.description);
    setSkills([...job.required_skills]);
    setSkillInput('');
    setExperience(job.required_experience_years);
    setFormError(null);
    setModalOpen(true);
  };

  const closeModal = () => {
    setModalOpen(false);
    setEditingJob(null);
    setFormError(null);
  };

  const handleAddSkill = (e: React.KeyboardEvent | React.MouseEvent) => {
    if ('key' in e && e.key !== 'Enter') return;
    e.preventDefault();
    const trimmed = skillInput.trim();
    if (trimmed && !skills.includes(trimmed)) {
      setSkills([...skills, trimmed]);
      setSkillInput('');
    }
  };

  const handleRemoveSkill = (skillToRemove: string) => {
    setSkills(skills.filter((s) => s !== skillToRemove));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (!title.trim()) {
      setFormError('Job title is required.');
      return;
    }
    if (!description.trim()) {
      setFormError('Job description is required.');
      return;
    }
    if (skills.length === 0) {
      setFormError('At least one required skill must be added.');
      return;
    }

    if (editingJob) {
      updateMutation.mutate({
        id: editingJob.id,
        data: {
          title: title.trim(),
          description: description.trim(),
          required_skills: skills,
          required_experience_years: Number(experience),
        },
      });
    } else {
      createMutation.mutate({
        title: title.trim(),
        description: description.trim(),
        required_skills: skills,
        required_experience_years: Number(experience),
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-3 pb-4 border-b border-[#E6E1D8] dark:border-[#2E2C28]">
        <div>
          <h1 className="text-page-title font-semibold tracking-tight text-ink dark:text-ink-dark">
            Job Openings
          </h1>
          <p className="text-body text-ink-muted dark:text-ink-dark-muted mt-1 max-w-2xl">
            Define requirements and criteria to evaluate candidate profiles.
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={openCreateModal}>
          <Plus className="w-3.5 h-3.5" />
          <span>New role</span>
        </Button>
      </div>

      {/* Main Content State */}
      {isLoading ? (
        <div className="py-20 text-center space-y-2">
          <Loader2 className="w-6 h-6 text-[#1F5D50] animate-spin mx-auto" />
          <p className="text-secondary text-ink-muted dark:text-ink-dark-muted">Loading roles...</p>
        </div>
      ) : isError ? (
        <div className="p-4 rounded-[6px] border border-[#FECACA] dark:border-[#4A2424] bg-[#FEF2F2] dark:bg-[#2E1818] text-[#B91C1C] dark:text-[#F87171] text-secondary space-y-2">
          <p className="font-semibold text-body">Failed to load job listings.</p>
          <p>{(error as Error)?.message || 'Network error'}</p>
          <Button variant="secondary" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      ) : jobs.length === 0 ? (
        <EmptyState
          title="No jobs created yet"
          description="Create your first role to establish requirements and begin screening candidate CVs."
          action={
            <Button variant="primary" size="sm" onClick={openCreateModal}>
              <Plus className="w-3.5 h-3.5" />
              <span>Create role</span>
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {jobs.map((job) => (
            <Card
              key={job.id}
              className="flex flex-col justify-between hover:border-[#1F5D50]/50 dark:hover:border-[#34A08B]/50 transition-colors"
            >
              <CardContent className="p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="text-section-title font-semibold text-ink dark:text-ink-dark truncate">
                      {job.title}
                    </h3>
                    <p className="text-body text-ink-muted dark:text-ink-dark-muted line-clamp-2 mt-1">
                      {job.description}
                    </p>
                  </div>
                  <span className="text-caption px-2 py-0.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] text-ink-muted dark:text-ink-dark-muted shrink-0">
                    v{job.version}
                  </span>
                </div>

                {/* Skills tags */}
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {job.required_skills.slice(0, 4).map((skill, i) => (
                    <span
                      key={i}
                      className="text-caption px-2 py-0.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#F4F1EA]/60 dark:bg-[#262420]/60 text-ink dark:text-ink-dark"
                    >
                      {skill}
                    </span>
                  ))}
                  {job.required_skills.length > 4 && (
                    <span className="text-caption px-1.5 py-0.5 text-ink-muted dark:text-ink-dark-muted">
                      +{job.required_skills.length - 4}
                    </span>
                  )}
                </div>

                {/* Meta details */}
                <div className="pt-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between text-secondary text-ink-muted dark:text-ink-dark-muted">
                  <div className="flex items-center gap-3">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-ink-faint" />
                      <span>{job.required_experience_years}+ yrs</span>
                    </span>
                    <span className="flex items-center gap-1">
                      <Users className="w-3.5 h-3.5 text-ink-faint" />
                      <span>{job.candidate_count ?? 0} CVs</span>
                    </span>
                  </div>
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3.5 h-3.5 text-ink-faint" />
                    <span>{formatDate(job.created_at)}</span>
                  </span>
                </div>
              </CardContent>

              {/* Actions Footer */}
              <div className="px-5 py-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5]/60 dark:bg-[#1E1D1A]/60 flex items-center justify-between">
                <Link to={`/jobs/${job.id}/candidates`}>
                  <Button variant="primary" size="sm">
                    <span>Screen CVs</span>
                  </Button>
                </Link>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => openEditModal(job)}
                    className="p-1.5 rounded-[4px] text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark hover:bg-[#F4F1EA] dark:hover:bg-[#262420] transition-colors"
                    title="Edit job"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => setDeleteConfirmId(job.id)}
                    className="p-1.5 rounded-[4px] text-ink-muted hover:text-[#DC2626] dark:text-ink-dark-muted dark:hover:text-[#F87171] hover:bg-[#FEF2F2] dark:hover:bg-[#331818] transition-colors"
                    title="Delete job"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Create / Edit Job Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#171614]/40 backdrop-blur-[2px]"
            onClick={closeModal}
          />
          <div className="relative w-full max-w-lg bg-white dark:bg-[#201F1C] border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] shadow-xl overflow-hidden z-10 animate-in fade-in duration-150">
            {/* Modal Header */}
            <div className="px-5 py-4 border-b border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between">
              <div>
                <h3 className="text-section-title font-semibold text-ink dark:text-ink-dark">
                  {editingJob ? 'Edit role' : 'Create new role'}
                </h3>
                <p className="text-secondary text-ink-muted dark:text-ink-dark-muted mt-0.5">
                  Set candidate criteria and requirements for AI screening.
                </p>
              </div>
              <button
                onClick={closeModal}
                className="p-1 rounded-[4px] text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Modal Body */}
            <form onSubmit={handleSubmit} className="p-5 space-y-4">
              {formError && (
                <div className="p-3 rounded-[6px] border border-[#FECACA] dark:border-[#4A2424] bg-[#FEF2F2] dark:bg-[#2E1818] text-[#B91C1C] dark:text-[#F87171] text-secondary">
                  {formError}
                </div>
              )}

              <div>
                <label className="block text-secondary font-medium text-ink-muted dark:text-ink-dark-muted mb-1">
                  Job title
                </label>
                <Input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Senior Machine Learning Engineer"
                  required
                />
              </div>

              <div>
                <label className="block text-secondary font-medium text-ink-muted dark:text-ink-dark-muted mb-1">
                  Description
                </label>
                <Textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Summarize the core responsibilities and team context..."
                  required
                />
              </div>

              <div>
                <label className="block text-secondary font-medium text-ink-muted dark:text-ink-dark-muted mb-1">
                  Required skills
                </label>
                <div className="flex gap-2">
                  <Input
                    value={skillInput}
                    onChange={(e) => setSkillInput(e.target.value)}
                    onKeyDown={handleAddSkill}
                    placeholder="Type skill and press Enter..."
                  />
                  <Button type="button" variant="secondary" size="sm" onClick={handleAddSkill}>
                    Add
                  </Button>
                </div>

                <div className="flex flex-wrap gap-1.5 mt-2 max-h-24 overflow-y-auto">
                  {skills.map((s, i) => (
                    <span
                      key={i}
                      className="inline-flex items-center gap-1 text-caption px-2 py-0.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#F4F1EA] dark:bg-[#262420] text-ink dark:text-ink-dark"
                    >
                      <span>{s}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveSkill(s)}
                        className="text-ink-faint hover:text-[#DC2626]"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-secondary font-medium text-ink-muted dark:text-ink-dark-muted mb-1">
                  Minimum experience (years)
                </label>
                <Input
                  type="number"
                  min="0"
                  max="30"
                  value={experience}
                  onChange={(e) => setExperience(Number(e.target.value))}
                />
              </div>

              {/* Modal Footer */}
              <div className="pt-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-end gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={closeModal}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  isLoading={createMutation.isPending || updateMutation.isPending}
                >
                  {createMutation.isPending || updateMutation.isPending ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Saving...</span>
                    </>
                  ) : editingJob ? (
                    'Save changes'
                  ) : (
                    'Create role'
                  )}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteConfirmId !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-[#171614]/40 backdrop-blur-[2px]"
            onClick={() => setDeleteConfirmId(null)}
          />
          <div className="relative w-full max-w-sm bg-white dark:bg-[#201F1C] border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] p-5 shadow-xl space-y-3 z-10 animate-in fade-in duration-150">
            <h4 className="text-section-title font-semibold text-ink dark:text-ink-dark">
              Delete this role?
            </h4>
            <p className="text-body text-ink-muted dark:text-ink-dark-muted leading-relaxed">
              This will remove the job opening and all associated candidate screening records.
            </p>
            <div className="flex items-center justify-end gap-2 pt-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setDeleteConfirmId(null)}
              >
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={() => deleteMutation.mutate(deleteConfirmId)}
                isLoading={deleteMutation.isPending}
              >
                Delete
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
