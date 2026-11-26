import React from "react";
import { X, Sparkles, Database, Sliders, Shield } from "lucide-react";

export default function SettingsModal({ isOpen, onClose }) {
  if (!isOpen) return null;

  return (
    <div className="modal-backdrop-v2 animate-fade-in" onClick={onClose}>
      <div
        className="modal-card-v2"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-header-v2">
          <div className="modal-title-group">
            <Sliders size={18} color="var(--accent-orange)" />
            <h3>Assistant Settings</h3>
          </div>
          <button className="modal-close-btn" onClick={onClose} title="Close">
            <X size={16} />
          </button>
        </div>

        <div className="modal-body-v2">
          <div className="setting-row">
            <div className="setting-info">
              <span className="setting-label">AI Query Engine</span>
              <span className="setting-desc">Groq High-Speed LLM Inference</span>
            </div>
            <span className="setting-pill">Qwen 3.8</span>
          </div>

          <div className="setting-row">
            <div className="setting-info">
              <span className="setting-label">Database Connection</span>
              <span className="setting-desc">Enterprise Microsoft SQL Server (MIS_AI)</span>
            </div>
            <span className="setting-pill active">Connected</span>
          </div>

          <div className="setting-row">
            <div className="setting-info">
              <span className="setting-label">Voice Language</span>
              <span className="setting-desc">Speech-to-text input language</span>
            </div>
            <span className="setting-pill">English (India)</span>
          </div>
        </div>

        <div className="modal-footer-v2">
          <button className="modal-btn-primary" onClick={onClose}>
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
