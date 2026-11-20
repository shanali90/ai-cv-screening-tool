import React from 'react';
import { AlertTriangle, Sparkles, X } from 'lucide-react';
import { Button } from './ui/Button';
import { TargetCandidate } from '../hooks/useCandidateActions';

export interface CandidateActionModalsProps {
  deleteTarget: TargetCandidate | null;
  rescreenTarget: TargetCandidate | null;
  isDeleting: boolean;
  isRescreening: boolean;
  onConfirmDelete: () => void;
  onCancelDelete: () => void;
  onConfirmRescreen: () => void;
  onCancelRescreen: () => void;
}

export const CandidateActionModals: React.FC<CandidateActionModalsProps> = ({
  deleteTarget,
  rescreenTarget,
  isDeleting,
  isRescreening,
  onConfirmDelete,
  onCancelDelete,
  onConfirmRescreen,
  onCancelRescreen,
}) => {
  return (
    <>
      {/* 1. Delete Confirmation Modal */}
      {deleteTarget && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/40 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-candidate-title"
        >
          <div className="relative w-full max-w-md bg-white dark:bg-[#1E1D1A] rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] shadow-xl p-5 space-y-4">
            <div className="flex items-start gap-3">
              <div className="p-2 rounded-full bg-red-50 dark:bg-red-950/40 text-red-600 dark:text-red-400 shrink-0">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div className="flex-1 min-w-0">
                <h3
                  id="delete-candidate-title"
                  className="text-base font-semibold text-[#1A1A17] dark:text-[#EAE7E1]"
                >
                  Delete candidate?
                </h3>
                <p className="mt-1 text-sm text-[#736E65] dark:text-[#A8A29E] leading-relaxed">
                  Delete <span className="font-medium text-[#1A1A17] dark:text-[#EAE7E1]">{deleteTarget.name}</span>? This removes the CV text and result permanently.
                </p>
              </div>
              <button
                onClick={onCancelDelete}
                className="text-[#736E65] hover:text-[#1A1A17] dark:text-[#A8A29E] dark:hover:text-[#EAE7E1] p-1"
                aria-label="Close"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-[#F0ECE1] dark:border-[#2E2C28]">
              <Button
                variant="secondary"
                size="sm"
                onClick={onCancelDelete}
                disabled={isDeleting}
              >
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={onConfirmDelete}
                isLoading={isDeleting}
              >
                Delete permanently
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* 2. Re-screen Confirmation Modal */}
      {rescreenTarget && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/40 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="rescreen-candidate-title"
        >
          <div className="relative w-full max-w-md bg-white dark:bg-[#1E1D1A] rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] shadow-xl p-5 space-y-4">
            <div className="flex items-start gap-3">
              <div className="p-2 rounded-full bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189] shrink-0">
                <Sparkles className="w-5 h-5" />
              </div>
              <div className="flex-1 min-w-0">
                <h3
                  id="rescreen-candidate-title"
                  className="text-base font-semibold text-[#1A1A17] dark:text-[#EAE7E1]"
                >
                  Re-screen candidate?
                </h3>
                <p className="mt-1 text-sm text-[#736E65] dark:text-[#A8A29E] leading-relaxed">
                  Re-screen <span className="font-medium text-[#1A1A17] dark:text-[#EAE7E1]">{rescreenTarget.name}</span>? This will re-analyze their CV against the job requirements using <span className="font-medium text-[#1A1A17] dark:text-[#EAE7E1]">one AI request</span>. Existing results will be updated in-place.
                </p>
              </div>
              <button
                onClick={onCancelRescreen}
                className="text-[#736E65] hover:text-[#1A1A17] dark:text-[#A8A29E] dark:hover:text-[#EAE7E1] p-1"
                aria-label="Close"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-[#F0ECE1] dark:border-[#2E2C28]">
              <Button
                variant="secondary"
                size="sm"
                onClick={onCancelRescreen}
                disabled={isRescreening}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={onConfirmRescreen}
                isLoading={isRescreening}
              >
                Re-screen candidate
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
