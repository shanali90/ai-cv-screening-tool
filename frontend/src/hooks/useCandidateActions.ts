import { useState, useCallback } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  CandidateDetail,
  deleteCandidate,
  reanalyzeCandidate,
  reviewCandidate,
} from '../api/candidates';
import { useToast } from './useToast';

export interface TargetCandidate {
  id: number;
  name: string;
}

export interface UseCandidateActionsOptions {
  onCandidateDeleted?: (candidateId: number) => void;
  onCandidateRescreened?: (candidate: CandidateDetail) => void;
  onCandidateReviewed?: (candidate: CandidateDetail) => void;
}

export function useCandidateActions(options: UseCandidateActionsOptions = {}) {
  const { onCandidateDeleted, onCandidateRescreened, onCandidateReviewed } = options;
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [deleteTarget, setDeleteTarget] = useState<TargetCandidate | null>(null);
  const [rescreenTarget, setRescreenTarget] = useState<TargetCandidate | null>(null);

  // Invalidate all related caches to keep the UI in sync everywhere
  const invalidateCandidateCaches = useCallback(
    (candidateId?: number) => {
      queryClient.invalidateQueries({ queryKey: ['candidates'] });
      queryClient.invalidateQueries({ queryKey: ['all-candidates'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      if (candidateId) {
        queryClient.invalidateQueries({ queryKey: ['candidate-detail', candidateId] });
      }
    },
    [queryClient]
  );

  // 1. Delete Candidate Mutation
  const deleteMutation = useMutation({
    mutationFn: (candidateId: number) => deleteCandidate(candidateId),
    onSuccess: (_, candidateId) => {
      invalidateCandidateCaches(candidateId);
      const name = deleteTarget?.name || 'Candidate';
      toast(`${name} was deleted successfully`, 'success');
      setDeleteTarget(null);
      if (onCandidateDeleted) {
        onCandidateDeleted(candidateId);
      }
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.detail || err?.message || 'Failed to delete candidate';
      toast(msg, 'error');
    },
  });

  // 2. Re-screen Candidate Mutation
  const rescreenMutation = useMutation({
    mutationFn: (candidateId: number) => reanalyzeCandidate(candidateId),
    onSuccess: (updatedCandidate) => {
      invalidateCandidateCaches(updatedCandidate.id);
      const name = rescreenTarget?.name || updatedCandidate.filename;
      toast(`${name} re-screened successfully`, 'success');
      setRescreenTarget(null);
      if (onCandidateRescreened) {
        onCandidateRescreened(updatedCandidate);
      }
    },
    onError: (err: any) => {
      const msg =
        err?.response?.data?.detail ||
        err?.message ||
        'AI screening failed. Check quota or try again.';
      toast(msg, 'error');
    },
  });

  // 3. HR Review & Notes Mutation
  const reviewMutation = useMutation({
    mutationFn: ({
      candidateId,
      hr_override_status,
      hr_notes,
    }: {
      candidateId: number;
      hr_override_status?: 'Shortlist' | 'Maybe' | 'Reject' | null;
      hr_notes?: string | null;
    }) => reviewCandidate(candidateId, { hr_override_status, hr_notes }),
    onSuccess: (updatedCandidate) => {
      invalidateCandidateCaches(updatedCandidate.id);
      toast('HR review saved', 'success');
      if (onCandidateReviewed) {
        onCandidateReviewed(updatedCandidate);
      }
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.detail || err?.message || 'Failed to update review';
      toast(msg, 'error');
    },
  });

  // Public action triggers
  const requestDelete = useCallback((candidate: TargetCandidate) => {
    setDeleteTarget(candidate);
  }, []);

  const confirmDelete = useCallback(() => {
    if (deleteTarget) {
      deleteMutation.mutate(deleteTarget.id);
    }
  }, [deleteTarget, deleteMutation]);

  const cancelDelete = useCallback(() => {
    setDeleteTarget(null);
  }, []);

  const requestRescreen = useCallback((candidate: TargetCandidate) => {
    setRescreenTarget(candidate);
  }, []);

  const confirmRescreen = useCallback(() => {
    if (rescreenTarget) {
      rescreenMutation.mutate(rescreenTarget.id);
    }
  }, [rescreenTarget, rescreenMutation]);

  const cancelRescreen = useCallback(() => {
    setRescreenTarget(null);
  }, []);

  const saveReview = useCallback(
    (params: {
      candidateId: number;
      hr_override_status?: 'Shortlist' | 'Maybe' | 'Reject' | null;
      hr_notes?: string | null;
    }) => {
      return reviewMutation.mutateAsync(params);
    },
    [reviewMutation]
  );

  return {
    // Action modal states
    deleteTarget,
    rescreenTarget,
    requestDelete,
    confirmDelete,
    cancelDelete,
    requestRescreen,
    confirmRescreen,
    cancelRescreen,

    // Review action
    saveReview,

    // Loading statuses
    isDeleting: deleteMutation.isPending,
    isRescreening: rescreenMutation.isPending,
    isReviewing: reviewMutation.isPending,
  };
}
