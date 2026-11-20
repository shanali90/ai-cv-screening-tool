import React from 'react';
import { HelpCircle, X, Sliders } from 'lucide-react';
import { RecommendationBadge } from './ui/Badge';

export interface ScoringExplanationModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ScoringExplanationModal: React.FC<ScoringExplanationModalProps> = ({
  isOpen,
  onClose,
}) => {
  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="scoring-explanation-title"
    >
      <div className="relative w-full max-w-lg rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] p-6 shadow-xl animate-in fade-in zoom-in-95 duration-150 space-y-5">
        <div className="flex items-center justify-between pb-3 border-b border-[#F0ECE1] dark:border-[#2E2C28]">
          <div className="flex items-center gap-2">
            <div className="p-1.5 rounded bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189]">
              <HelpCircle className="w-4 h-4" />
            </div>
            <h2 id="scoring-explanation-title" className="text-base font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
              How scoring works
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded text-[#736E65] hover:text-[#1A1A17] dark:text-[#A8A29E] dark:hover:text-[#EAE7E1]"
            aria-label="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Weights section */}
        <div className="space-y-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#736E65] dark:text-[#A8A29E]">
            <Sliders className="w-3.5 h-3.5" />
            <span>Deterministic Scoring Formula (0–100)</span>
          </div>
          <p className="text-sm text-[#736E65] dark:text-[#A8A29E]">
            Overall match scores are computed using explicit deterministic weights. AI evaluates sub-scores while code enforces rules.
          </p>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="p-2.5 rounded bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28]">
              <span className="font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">Skills Match</span>
              <span className="float-right font-medium text-[#1F5D50] dark:text-[#38A189]">40%</span>
            </div>
            <div className="p-2.5 rounded bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28]">
              <span className="font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">Experience Relevance</span>
              <span className="float-right font-medium text-[#1F5D50] dark:text-[#38A189]">25%</span>
            </div>
            <div className="p-2.5 rounded bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28]">
              <span className="font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">Overall Profile Fit</span>
              <span className="float-right font-medium text-[#1F5D50] dark:text-[#38A189]">15%</span>
            </div>
            <div className="p-2.5 rounded bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28]">
              <span className="font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">Education Fit</span>
              <span className="float-right font-medium text-[#1F5D50] dark:text-[#38A189]">10%</span>
            </div>
            <div className="col-span-2 p-2.5 rounded bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28]">
              <span className="font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">ML / Technical Quality</span>
              <span className="float-right font-medium text-[#1F5D50] dark:text-[#38A189]">10%</span>
              <p className="text-[11px] text-[#736E65] dark:text-[#A8A29E] mt-1">
                * If a role does not require ML, this 10% is redistributed proportionally across the other criteria.
              </p>
            </div>
          </div>
        </div>

        {/* Verdict thresholds */}
        <div className="space-y-3 pt-2 border-t border-[#F0ECE1] dark:border-[#2E2C28]">
          <div className="text-xs font-semibold uppercase tracking-wider text-[#736E65] dark:text-[#A8A29E]">
            Verdict Thresholds
          </div>

          <div className="space-y-2">
            <div className="p-2.5 rounded border border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <RecommendationBadge recommendation="Shortlist" />
                <span className="text-[#1A1A17] dark:text-[#EAE7E1]">Score &ge; 75</span>
              </div>
              <span className="text-[#736E65] dark:text-[#A8A29E]">Strong match against role requirements</span>
            </div>

            <div className="p-2.5 rounded border border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <RecommendationBadge recommendation="Maybe" />
                <span className="text-[#1A1A17] dark:text-[#EAE7E1]">Score 50–74</span>
              </div>
              <span className="text-[#736E65] dark:text-[#A8A29E]">Moderate fit; human review recommended</span>
            </div>

            <div className="p-2.5 rounded border border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between text-xs">
              <div className="flex items-center gap-2">
                <RecommendationBadge recommendation="Reject" />
                <span className="text-[#1A1A17] dark:text-[#EAE7E1]">Score &lt; 50</span>
              </div>
              <span className="text-[#736E65] dark:text-[#A8A29E]">Significant gaps in required skills or experience</span>
            </div>
          </div>
        </div>

        <div className="pt-2 text-right">
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-medium rounded bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28] text-[#1A1A17] dark:text-[#EAE7E1] hover:bg-[#F0ECE1]"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
};
