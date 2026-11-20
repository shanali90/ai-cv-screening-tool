import React, { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { X, Plus } from 'lucide-react';
import { createJob, JobCreate, Job } from '../api/jobs';
import { useToast } from '../hooks/useToast';
import { Button } from './ui/Button';
import { Input, Textarea } from './ui/Input';

export interface CreateJobModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated?: (job: Job) => void;
}

export const CreateJobModal: React.FC<CreateJobModalProps> = ({
  isOpen,
  onClose,
  onCreated,
}) => {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [skills, setSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState('');
  const [experience, setExperience] = useState<number>(2);
  const [formError, setFormError] = useState<string | null>(null);

  const resetForm = () => {
    setTitle('');
    setDescription('');
    setSkills([]);
    setSkillInput('');
    setExperience(2);
    setFormError(null);
  };

  const createMutation = useMutation({
    mutationFn: (data: JobCreate) => createJob(data),
    onSuccess: (newJob) => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      toast('Job created successfully.', 'success');
      resetForm();
      onClose();
      if (onCreated) {
        onCreated(newJob);
      }
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.detail || err?.message || 'Failed to create job';
      setFormError(msg);
      toast(msg, 'error');
    },
  });

  if (!isOpen) return null;

  const handleAddSkill = (e: React.KeyboardEvent | React.MouseEvent) => {
    if ('key' in e && e.key !== 'Enter' && e.key !== ',') return;
    e.preventDefault();
    const trimmed = skillInput.trim().replace(/^,+|,+$/g, '');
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
    if (!title.trim()) {
      setFormError('Job title is required.');
      return;
    }
    if (!description.trim()) {
      setFormError('Job description is required.');
      return;
    }
    if (skills.length === 0) {
      setFormError('Add at least one required skill.');
      return;
    }

    createMutation.mutate({
      title: title.trim(),
      description: description.trim(),
      required_skills: skills,
      required_experience_years: Number(experience) || 0,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-job-modal-title"
    >
      <div className="relative w-full max-w-lg rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] p-6 shadow-xl animate-in fade-in zoom-in-95 duration-150 space-y-5">
        <div className="flex items-center justify-between pb-3 border-b border-[#F0ECE1] dark:border-[#2E2C28]">
          <h2 id="create-job-modal-title" className="text-base font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
            Create new job opening
          </h2>
          <button
            onClick={() => {
              resetForm();
              onClose();
            }}
            className="p-1 rounded text-[#736E65] hover:text-[#1A1A17] dark:text-[#A8A29E] dark:hover:text-[#EAE7E1]"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {formError && (
          <div className="p-3 text-sm text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-950/30 rounded border border-red-200 dark:border-red-900/50">
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-[#736E65] dark:text-[#A8A29E] mb-1">
              Job title <span className="text-red-500">*</span>
            </label>
            <Input
              type="text"
              placeholder="e.g. Senior Backend Engineer"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#736E65] dark:text-[#A8A29E] mb-1">
              Job description <span className="text-red-500">*</span>
            </label>
            <Textarea
              placeholder="Provide role background, core responsibilities, and team context..."
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#736E65] dark:text-[#A8A29E] mb-1">
              Required skills <span className="text-red-500">*</span>
            </label>
            <div className="flex gap-2 mb-2">
              <Input
                type="text"
                placeholder="Type a skill and press Enter"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={handleAddSkill}
              />
              <Button type="button" variant="secondary" size="sm" onClick={handleAddSkill}>
                <Plus className="w-4 h-4" />
                <span>Add</span>
              </Button>
            </div>
            {skills.length > 0 && (
              <div className="flex flex-wrap gap-1.5 p-2 bg-[#FAF8F5] dark:bg-[#161513] rounded border border-[#E6E1D8] dark:border-[#2E2C28]">
                {skills.map((s) => (
                  <span
                    key={s}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs bg-white dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28] text-[#1A1A17] dark:text-[#EAE7E1]"
                  >
                    {s}
                    <button
                      type="button"
                      onClick={() => handleRemoveSkill(s)}
                      className="text-[#736E65] hover:text-red-600"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-[#736E65] dark:text-[#A8A29E] mb-1">
              Minimum years of experience
            </label>
            <Input
              type="number"
              min={0}
              max={30}
              value={experience}
              onChange={(e) => setExperience(Number(e.target.value))}
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#F0ECE1] dark:border-[#2E2C28]">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => {
                resetForm();
                onClose();
              }}
              disabled={createMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={createMutation.isPending}
            >
              Create job opening
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
