import React from "react";
import sakthiLogoImg from "../assets/sakthi-logo.png";

/**
 * Exact Sakthi Sugars Trident Logo with 100% Transparent Background.
 */
export default function SakthiLogo({
  size = 24,
  className = "",
  style = {},
  alt = "Sakthi Sugars Logo",
}) {
  const pixelSize = typeof size === "number" ? `${size}px` : size;

  return (
    <img
      src={sakthiLogoImg}
      alt={alt}
      width={pixelSize}
      height={pixelSize}
      className={`sakthi-exact-logo ${className}`}
      style={{
        width: pixelSize,
        height: pixelSize,
        objectFit: "contain",
        display: "inline-block",
        verticalAlign: "middle",
        flexShrink: 0,
        backgroundColor: "transparent",
        ...style,
      }}
    />
  );
}
