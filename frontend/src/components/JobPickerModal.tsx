import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Briefcase, ArrowRight, X } from 'lucide-react';
import { DashboardJobItem } from '../api/dashboard';

export interface JobPickerModalProps {
  isOpen: boolean;
  onClose: () => void;
  jobs: DashboardJobItem[];
}

export const JobPickerModal: React.FC<JobPickerModalProps> = ({
  isOpen,
  onClose,
  jobs,
}) => {
  const navigate = useNavigate();

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="job-picker-title"
    >
      <div className="relative w-full max-w-md rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] p-5 shadow-xl animate-in fade-in zoom-in-95 duration-150 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-[#F0ECE1] dark:border-[#2E2C28]">
          <div>
            <h3 id="job-picker-title" className="text-base font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
              Select a job opening
            </h3>
            <p className="text-xs text-[#736E65] dark:text-[#A8A29E] mt-0.5">
              Choose which position to screen new CVs for
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-1 text-[#736E65] hover:text-[#1A1A17] dark:text-[#A8A29E] dark:hover:text-[#EAE7E1]"
            aria-label="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-72 overflow-y-auto divide-y divide-[#F0ECE1] dark:divide-[#2E2C28]">
          {jobs.map((job) => (
            <button
              key={job.id}
              onClick={() => {
                onClose();
                navigate(`/jobs/${job.id}`);
              }}
              className="w-full text-left py-3 px-2 flex items-center justify-between rounded hover:bg-[#FAF8F5] dark:hover:bg-[#262420] transition-colors group"
            >
              <div className="flex items-center gap-2.5">
                <div className="p-1.5 rounded bg-[#FAF8F5] dark:bg-[#262420] border border-[#E6E1D8] dark:border-[#2E2C28] text-[#1F5D50] dark:text-[#38A189]">
                  <Briefcase className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-sm font-medium text-[#1A1A17] dark:text-[#EAE7E1] group-hover:text-[#1F5D50] dark:group-hover:text-[#38A189] transition-colors">
                    {job.title}
                  </p>
                  <p className="text-xs text-[#736E65] dark:text-[#A8A29E]">
                    {job.candidate_count} candidate{job.candidate_count === 1 ? '' : 's'} screened
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-[#736E65] group-hover:translate-x-0.5 transition-transform" />
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
