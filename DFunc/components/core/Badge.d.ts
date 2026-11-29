import * as React from "react";

/**
 * Compact status label. Tones map to the operational states used across
 * metering applications.
 * @startingPoint section="Core" subtitle="Estados operacionais em rótulo compacto" viewport="700x120"
 */
export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: "neutral" | "normal" | "watch" | "critical" | "info" | "accent";
  dot?: boolean;
  uppercase?: boolean;
  children?: React.ReactNode;
}
export declare function Badge(props: BadgeProps): JSX.Element;
