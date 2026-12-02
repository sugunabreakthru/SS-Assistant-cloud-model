import React from "react";
import { Sparkles } from "lucide-react";
import SakthiLogo from "./SakthiLogo";

export default function SuggestionCards() {
  return (
    <div className="welcome-hero-v2 animate-fade-in">
      {/* 1. Center Trident Logo Box */}
      <div className="hero-emblem-card">
        <SakthiLogo size={48} />
      </div>

      {/* 2. Operational Intelligence Pill */}
      <div className="hero-intel-badge">
        <Sparkles size={13} className="intel-sparkle-icon" />
        <span>Sakthi Sugars Operational Intelligence</span>
      </div>

      {/* 3. Main Title */}
      <h1 className="hero-title-v2">Sakthi GPT - CMS</h1>

      {/* 4. Subtitle */}
      <p className="hero-subtitle-v2">
        Turning Every Acre, Every Harvest, and Every Number into Intelligence.<br />
        Ask, analyze, and uncover insights across your sugar operations.
      </p>
    </div>
  );
}
